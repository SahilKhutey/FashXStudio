import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import numpy as np
from sqlalchemy import select

from database.models.catalog import Brand, StyleQuizPick
from database.models.commerce_feedback import FeedExclusion, WardrobeItem
from database.models.feed import FeedSignal
from fashx.catalog.repositories.catalog_repository import CatalogUnitOfWork
from fashx.core.errors import EntityNotFoundError
from fashx.discovery.taste import SignalEvent, compute_taste_vector
from fashx.profile.repositories.profile_repository import ProfileUnitOfWork
from fashx.recommendation.compatibility import CompatibilityMatrix
from fashx.recommendation.filters import (
    CandidateItem,
    DeterministicFilter,
    FilterCriteria,
)
from fashx.recommendation.ranker import (
    PersonalizedRanker,
    ScoredItem,
)
from fashx.recommendation.stylist_explainer import StylistExplainer

logger = logging.getLogger(__name__)


@dataclass
class GenerateFeedCommand:
    user_id: UUID
    limit: int = 20
    diversity_lambda: float = 0.7


@dataclass
class FeedItemResult:
    garment_id: UUID
    category: str
    subcategory: str | None
    price_minor: int
    dominant_color: str | None
    silhouette: str | None
    relevance_score: float
    stylist_explanation: str
    title: str = ""
    brand: str = ""
    image_url: str | None = None
    price_updated_at: Any = None
    reason_chips: list[str] = field(default_factory=list)
    tryon_supported: bool = True


@dataclass
class GenerateFeedResult:
    user_id: UUID
    items: list[FeedItemResult] = field(default_factory=list)
    total_candidates: int = 0
    filtered_candidates: int = 0
    empty_reason: str | None = None
    relaxed: list[str] = field(default_factory=list)


class GenerateFeedUseCase:
    """Orchestrates 3-stage personalized recommendation and explainable feed generation."""

    def __init__(
        self,
        profile_uow: ProfileUnitOfWork,
        catalog_uow: CatalogUnitOfWork,
    ) -> None:
        self.profile_uow = profile_uow
        self.catalog_uow = catalog_uow

    async def execute(self, cmd: GenerateFeedCommand) -> GenerateFeedResult:
        # 1. Fetch User Profile, Preferences & Interaction Signals
        user_styles: list[str] | None = None
        raw_signals: list[tuple[UUID, str, datetime | None]] = []
        now = datetime.now(UTC)

        async with self.profile_uow:
            user = await self.profile_uow.users.get_by_id(cmd.user_id)
            if user is None:
                raise EntityNotFoundError("User", cmd.user_id)

            body = await self.profile_uow.body_profiles.get_by_user_id(cmd.user_id)
            pref = await self.profile_uow.preferences.get_by_user_id(cmd.user_id)

            # Style quiz archetype preferences
            onboarding = await self.profile_uow.onboarding_profiles.get_by_user_id(cmd.user_id)
            if onboarding and onboarding.styles:
                user_styles = list(onboarding.styles)

            # Feed interaction signals (likes, hides, not_interested)
            res_sig = await self.profile_uow.session.scalars(
                select(FeedSignal).where(FeedSignal.user_id == cmd.user_id)
            )
            for signal in res_sig.all():
                raw_signals.append((signal.garment_id, signal.action, signal.created_at))

            # Saved wardrobe items (positive interaction signal)
            res_wardrobe = await self.profile_uow.session.scalars(
                select(WardrobeItem).where(WardrobeItem.user_id == cmd.user_id)
            )
            for item in res_wardrobe.all():
                raw_signals.append((item.garment_id, "like", item.saved_at))

            # Style quiz picks (positive and negative customer preference signals)
            res_quiz = await self.profile_uow.session.scalars(
                select(StyleQuizPick).where(StyleQuizPick.user_id == cmd.user_id)
            )
            for q in res_quiz.all():
                action = "like" if q.liked else "not_interested"
                raw_signals.append((q.garment_id, action, q.created_at))

            # User exclusions (Rule I06 / Feed Exclusions)
            feed_exclusions: set[UUID] = set()
            res_ex = await self.profile_uow.session.scalars(
                select(FeedExclusion).where(FeedExclusion.user_id == cmd.user_id)
            )
            for ex in res_ex.all():
                feed_exclusions.add(ex.garment_id)

            user_build = body.build if body else "regular"
            # Do not infer a warm undertone solely from uploading a try-on photo.
            # Default to neutral until a real calibrated skin undertone is persisted.
            undertone = "neutral"

            budget_min = pref.budget_min if pref else None
            budget_max = pref.budget_max if pref else None
            favored_colors = list(pref.colors_favored) if pref and pref.colors_favored else []
            avoided_colors = list(pref.colors_avoided) if pref and pref.colors_avoided else []
            allowed_categories = list(pref.categories) if pref and pref.categories else None

        # 2. Fetch Catalog Candidates (Gated: cleared sources + active products)
        async with self.catalog_uow:
            # Resolve garment embeddings for raw interaction signals without fabricating fake embeddings
            signal_events: list[SignalEvent] = []
            for g_id, action, dt in raw_signals:
                enrichment = await self.catalog_uow.enrichments.get_by_garment_id(g_id)
                raw_emb = (
                    enrichment.embedding
                    if (enrichment and enrichment.embedding is not None)
                    else None
                )
                if raw_emb is None:
                    logger.debug(
                        "Skipping interaction without resolvable embedding: garment_id=%s",
                        g_id,
                    )
                    continue
                emb = np.asarray(raw_emb, dtype=np.float32)
                if emb.ndim != 1 or not np.all(np.isfinite(emb)):
                    logger.warning(
                        "Invalid garment embedding; skipping signal: garment_id=%s",
                        g_id,
                    )
                    continue
                signal_events.append(
                    SignalEvent(
                        garment_id=str(g_id),
                        action=action,
                        timestamp=dt or now,
                        embedding=emb,
                    )
                )

            # Compute taste vector blending cold-start archetypes with interaction signals
            taste_vector = compute_taste_vector(signal_events, user_styles=user_styles, now=now)
            taste_vector_list = taste_vector.tolist()

            garments = await self.catalog_uow.canonical_garments.list_feed_candidates(limit=200)
            candidates: list[CandidateItem] = []

            for g in garments:
                offers = await self.catalog_uow.offers.list_for_garment(g.id)
                if not offers:
                    continue

                def _offer_sort_key(offer: Any) -> tuple[bool, float]:
                    ts = (
                        getattr(offer, "price_checked_at", None)
                        or getattr(offer, "last_synced_at", None)
                        or getattr(offer, "updated_at", None)
                    )
                    if isinstance(ts, datetime):
                        epoch = (
                            ts.replace(tzinfo=UTC).timestamp()
                            if ts.tzinfo is None
                            else ts.astimezone(UTC).timestamp()
                        )
                    else:
                        epoch = 0.0
                    return (bool(getattr(offer, "in_stock", False)), epoch)

                top_offer = max(offers, key=_offer_sort_key)
                enrichment = await self.catalog_uow.enrichments.get_by_garment_id(g.id)
                attrs = enrichment.attributes_json if enrichment else {}
                emb = enrichment.embedding if enrichment else None

                brand_name = ""
                if g.brand_id:
                    brand_obj = await self.catalog_uow.session.get(Brand, g.brand_id)
                    if brand_obj:
                        brand_name = brand_obj.name

                images_rec = await self.catalog_uow.images.list_for_garment(g.id)
                image_url = images_rec[0].image_url if images_rec and images_rec[0].image_url else None
                title = g.display_name or f"{g.category.capitalize()} {g.subcategory or ''}".strip()
                tryon_supported = bool(getattr(g, "tryon_supported", True))
                price_updated_at = getattr(top_offer, "price_checked_at", None) or getattr(top_offer, "updated_at", None)

                candidates.append(
                    CandidateItem(
                        garment_id=g.id,
                        category=g.category,
                        subcategory=g.subcategory,
                        price_minor=top_offer.price_minor,
                        in_stock=top_offer.in_stock,
                        dominant_color=attrs.get("dominant_color"),
                        silhouette=attrs.get("silhouette"),
                        formality=attrs.get("formality"),
                        attributes=attrs,
                        embedding=emb,
                        title=title,
                        brand=brand_name,
                        image_url=image_url,
                        price_updated_at=price_updated_at,
                        tryon_supported=tryon_supported,
                    )
                )

        total_candidates = len(candidates)
        logger.info(
            "Feed catalog retrieval completed: user_id=%s candidates=%s",
            cmd.user_id,
            total_candidates,
        )

        # Collect negative interaction signals (hide, not_interested, dislike) and feed exclusions
        excluded_ids = feed_exclusions | {
            s[0] for s in raw_signals if s[1] in ("hide", "not_interested", "dislike")
        }

        # 3. Stage 1: Deterministic Filtering
        criteria = FilterCriteria(
            budget_min=budget_min,
            budget_max=budget_max,
            allowed_categories=allowed_categories,
            avoided_colors=avoided_colors,
            excluded_garment_ids=excluded_ids,
        )
        surviving = DeterministicFilter.filter_candidates(candidates, criteria)
        filtered_count = len(surviving)

        logger.info(
            "Feed filtering completed: user_id=%s before=%s after=%s",
            cmd.user_id,
            total_candidates,
            filtered_count,
        )

        if not surviving:
            empty_reason = (
                "catalog_empty" if total_candidates == 0 else "all_candidates_filtered"
            )
            logger.info(
                "Feed returned no products: user_id=%s total_candidates=%s filtered_candidates=%s reason=%s",
                cmd.user_id,
                total_candidates,
                filtered_count,
                empty_reason,
            )
            return GenerateFeedResult(
                user_id=cmd.user_id,
                items=[],
                total_candidates=total_candidates,
                filtered_candidates=filtered_count,
                empty_reason=empty_reason,
            )

        # 4. Stage 2: Explicit preference, compatibility, and taste vector scoring
        from fashx.recommendation.scoring import compute_explainable_score

        scored_items: list[ScoredItem] = []
        has_taste_signal = bool(user_styles or signal_events)

        for cand in surviving:
            compat = CompatibilityMatrix.evaluate(
                user_undertone=undertone,
                user_build=user_build,
                garment_color=cand.dominant_color,
                garment_cut=cand.silhouette,
                favored_colors=favored_colors,
                favored_categories=allowed_categories,
                category=cand.category,
            )

            scoring = compute_explainable_score(
                item=cand,
                compatibility=compat,
                taste_vector=taste_vector_list,
                has_taste_signal=has_taste_signal,
            )

            scored_items.append(
                ScoredItem(
                    item=cand,
                    compatibility=compat,
                    relevance_score=scoring.relevance_score,
                    reason_chips=scoring.reason_chips,
                )
            )

        # 5. Stage 3: MMR Ranking and Diversification
        ranked = PersonalizedRanker.rank_and_diversify(
            scored_items=scored_items,
            top_k=cmd.limit,
            diversity_lambda=cmd.diversity_lambda,
        )

        # 6. Generate Natural Language Explanations
        feed_items: list[FeedItemResult] = []
        for s in ranked:
            explanation = StylistExplainer.generate_explanation(
                item=s.item,
                compatibility=s.compatibility,
                user_build=user_build,
                user_undertone=undertone,
            )
            reason_chips = list(s.reason_chips) if s.reason_chips else []
            if not reason_chips:
                if s.item.category:
                    reason_chips.append(s.item.category.capitalize())
                if s.item.dominant_color:
                    reason_chips.append(s.item.dominant_color.capitalize())
                elif s.item.silhouette:
                    reason_chips.append(s.item.silhouette.replace("_", " ").capitalize())

            feed_items.append(
                FeedItemResult(
                    garment_id=s.item.garment_id,
                    category=s.item.category,
                    subcategory=s.item.subcategory,
                    price_minor=s.item.price_minor,
                    dominant_color=s.item.dominant_color,
                    silhouette=s.item.silhouette,
                    relevance_score=s.relevance_score,
                    stylist_explanation=explanation,
                    title=s.item.title,
                    brand=s.item.brand,
                    image_url=s.item.image_url,
                    price_updated_at=s.item.price_updated_at,
                    reason_chips=reason_chips[:3],
                    tryon_supported=s.item.tryon_supported,
                )
            )

        empty_reason = None
        if not feed_items:
            empty_reason = "catalog_empty" if total_candidates == 0 else "no_matches_in_size_or_budget"

        return GenerateFeedResult(
            user_id=cmd.user_id,
            items=feed_items,
            total_candidates=total_candidates,
            filtered_candidates=filtered_count,
            empty_reason=empty_reason,
        )
