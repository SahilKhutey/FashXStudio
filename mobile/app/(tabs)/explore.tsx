import React, { useMemo, useState } from "react";
import {
  FlatList,
  Modal,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from "react-native";
import { useRouter } from "expo-router";
import { useDebouncedValue } from "../../src/hooks/useDebouncedValue";
import {
  useProductSearch,
  useSearchFacets,
} from "../../src/features/search/search.queries";
import {
  clearSearchFilters,
  defaultSearchFilters,
  updateSearchSort,
  validatePriceRange,
} from "../../src/features/search/search.filters";
import { flattenSearchPages } from "../../src/features/catalog/flatten-pages";
import type {
  ProductSearchItem,
  SearchFilters,
  SearchSortOption,
} from "../../src/features/catalog/catalog.types";
import { priceToMinorUnits } from "../../src/features/catalog/utils/product-links";
import { useSaveToWardrobe } from "../../src/features/wardrobe/hooks";
import {
  useDesignTokens,
  ProductCard,
  SearchBar,
  CategoryChip,
  ProductSkeleton,
  spacing,
} from "../../src/design-system";
import { EmptyState, ErrorState } from "../../src/components/states";

const SORT_OPTIONS: { id: SearchSortOption; label: string }[] = [
  { id: "relevance", label: "Relevance" },
  { id: "price_low", label: "Price: Low" },
  { id: "price_high", label: "Price: High" },
  { id: "newest", label: "Newest" },
];

const SIZE_OPTIONS = ["XS", "S", "M", "L", "XL", "XXL"];

export default function ExploreScreen() {
  const router = useRouter();
  const { colors } = useDesignTokens();
  const [filters, setFilters] = useState<SearchFilters>(defaultSearchFilters);
  const [savedIds, setSavedIds] = useState<Set<string>>(new Set());
  const [savingId, setSavingId] = useState<string | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);

  const [filterModalOpen, setFilterModalOpen] = useState(false);
  const [draftBrandId, setDraftBrandId] = useState<string | undefined>(undefined);
  const [draftSize, setDraftSize] = useState<string | undefined>(undefined);
  const [draftMinPrice, setDraftMinPrice] = useState("");
  const [draftMaxPrice, setDraftMaxPrice] = useState("");
  const [draftInStock, setDraftInStock] = useState(false);
  const [priceError, setPriceError] = useState<string | null>(null);

  const debouncedQuery = useDebouncedValue(filters.query, 350);
  const activeFilters = useMemo<SearchFilters>(
    () => ({ ...filters, query: debouncedQuery }),
    [filters, debouncedQuery],
  );

  const {
    data,
    isLoading,
    isFetching,
    isPlaceholderData,
    isError,
    refetch,
    isRefetching,
    fetchNextPage,
    hasNextPage,
    isFetchingNextPage,
  } = useProductSearch(activeFilters);

  const { data: facetsData } = useSearchFacets({
    query: activeFilters.query,
    categoryId: activeFilters.categoryId,
  });

  const brandFacets = useMemo(() => {
    const raw = facetsData?.facets?.brands;
    if (!Array.isArray(raw)) return [];
    return raw
      .map((entry) => ({
        id: typeof entry.id === "string" ? entry.id : "",
        name: typeof entry.name === "string" ? entry.name : "",
        count: typeof entry.count === "number" ? entry.count : 0,
      }))
      .filter((b) => b.id && b.name);
  }, [facetsData]);

  const priceFacetHint = useMemo(() => {
    const raw = facetsData?.facets?.price_range;
    if (!Array.isArray(raw) || raw.length === 0) return null;
    const first = raw[0];
    if (!first || typeof first !== "object") return null;
    const minVal = first.min_price;
    const maxVal = first.max_price;
    if (minVal === undefined || maxVal === undefined) return null;
    return `Available: ₹${String(minVal)} – ₹${String(maxVal)}`;
  }, [facetsData]);

  const activeFilterCount =
    (filters.inStock ? 1 : 0) +
    (filters.brandId ? 1 : 0) +
    (filters.size ? 1 : 0) +
    (filters.minPrice !== undefined || filters.maxPrice !== undefined ? 1 : 0);

  const saveMutation = useSaveToWardrobe();

  const items: ProductSearchItem[] = useMemo(
    () => flattenSearchPages(data?.pages ?? []),
    [data],
  );

  const openFilterModal = () => {
    setDraftBrandId(filters.brandId);
    setDraftSize(filters.size);
    setDraftMinPrice(
      filters.minPrice !== undefined ? String(filters.minPrice) : "",
    );
    setDraftMaxPrice(
      filters.maxPrice !== undefined ? String(filters.maxPrice) : "",
    );
    setDraftInStock(filters.inStock === true);
    setPriceError(null);
    setFilterModalOpen(true);
  };

  const applyDraftFilters = () => {
    const parsedMin = draftMinPrice.trim()
      ? Number(draftMinPrice.trim())
      : undefined;
    const parsedMax = draftMaxPrice.trim()
      ? Number(draftMaxPrice.trim())
      : undefined;

    if (!validatePriceRange(parsedMin, parsedMax)) {
      setPriceError("Enter a valid non-negative price range (min ≤ max).");
      return;
    }

    setPriceError(null);
    setFilters((cur) => ({
      ...cur,
      brandId: draftBrandId,
      size: draftSize,
      minPrice: parsedMin,
      maxPrice: parsedMax,
      inStock: draftInStock ? true : undefined,
      cursor: undefined,
    }));
    setFilterModalOpen(false);
  };

  const clearDraftFilters = () => {
    setDraftBrandId(undefined);
    setDraftSize(undefined);
    setDraftMinPrice("");
    setDraftMaxPrice("");
    setDraftInStock(false);
    setPriceError(null);
    setFilters((cur) => clearSearchFilters(cur));
    setFilterModalOpen(false);
  };

  const handleSave = async (item: ProductSearchItem) => {
    if (savedIds.has(item.product_id) || savingId === item.product_id) return;
    setSavingId(item.product_id);
    setSaveError(null);
    try {
      await saveMutation.mutateAsync({
        garmentId: item.product_id,
      });
      setSavedIds((prev) => new Set(prev).add(item.product_id));
    } catch (error: unknown) {
      const message =
        error instanceof Error
          ? error.message
          : "Unable to save garment to closet. Please try again.";
      setSaveError(message);
    } finally {
      setSavingId(null);
    }
  };

  const renderProduct = ({ item }: { item: ProductSearchItem }) => {
    const isSaved = savedIds.has(item.product_id);
    const isSaving = savingId === item.product_id;

    return (
      <View style={styles.cardWrapper}>
        <ProductCard
          id={item.product_id}
          title={item.title}
          brand={item.brand.name}
          imageUrl={item.primary_image_url}
          priceMinor={priceToMinorUnits(item.price.amount)}
          currency={item.price.currency}
          tryOnSupported={item.tryon_supported ?? false}
          saved={isSaved}
          saving={isSaving}
          onOpen={() => router.push(`/garment/${item.product_id}` as never)}
          onSave={() => {
            void handleSave(item);
          }}
          onTryOn={() => router.push(`/garment/${item.product_id}` as never)}
        />
      </View>
    );
  };

  const isUpdatingResults =
    !isLoading && (isPlaceholderData || (isFetching && !isFetchingNextPage));

  return (
    <View style={[styles.container, { backgroundColor: colors.background }]}>
      <View style={styles.searchHeader}>
        <SearchBar
          value={filters.query}
          onChangeText={(query) =>
            setFilters((cur) => ({ ...cur, query, cursor: undefined }))
          }
          placeholder="Search styles, brands, garments..."
          onClear={() =>
            setFilters((cur) => ({ ...cur, query: "", cursor: undefined }))
          }
        />
        <ScrollView
          horizontal
          showsHorizontalScrollIndicator={false}
          contentContainerStyle={styles.categoryScroll}
        >
          <CategoryChip
            label={
              activeFilterCount > 0
                ? `Filters (${activeFilterCount})`
                : "Filters"
            }
            selected={activeFilterCount > 0}
            onPress={openFilterModal}
            style={styles.chip}
          />
          {SORT_OPTIONS.map((opt) => (
            <CategoryChip
              key={opt.id}
              label={opt.label}
              selected={filters.sort === opt.id}
              onPress={() => setFilters((cur) => updateSearchSort(cur, opt.id))}
              style={styles.chip}
            />
          ))}
          <CategoryChip
            label="In Stock"
            selected={filters.inStock === true}
            onPress={() =>
              setFilters((cur) => ({
                ...cur,
                inStock: cur.inStock ? undefined : true,
                cursor: undefined,
              }))
            }
            style={styles.chip}
          />
          {activeFilterCount > 0 ? (
            <CategoryChip
              label="Clear"
              selected={false}
              onPress={() => setFilters((cur) => clearSearchFilters(cur))}
              style={styles.chip}
            />
          ) : null}
        </ScrollView>
      </View>

      {isUpdatingResults ? (
        <View style={styles.updatingBanner}>
          <Text style={styles.updatingText}>Updating results...</Text>
        </View>
      ) : null}

      {saveError ? (
        <View style={styles.saveErrorBanner}>
          <Text style={styles.saveErrorText}>{saveError}</Text>
          <TouchableOpacity
            onPress={() => setSaveError(null)}
            accessibilityRole="button"
            accessibilityLabel="Dismiss save error"
          >
            <Text style={styles.saveErrorDismiss}>Dismiss</Text>
          </TouchableOpacity>
        </View>
      ) : null}

      {isLoading ? (
        <View style={styles.skeletonGrid}>
          <View style={styles.cardWrapper}>
            <ProductSkeleton />
          </View>
          <View style={styles.cardWrapper}>
            <ProductSkeleton />
          </View>
        </View>
      ) : isError && items.length === 0 ? (
        <ErrorState onRetry={() => void refetch()} />
      ) : (
        <FlatList
        data={items}
        renderItem={renderProduct}
        keyExtractor={(item) => `${item.product_id}:${item.merchant_product_id}`}
        numColumns={2}
        contentContainerStyle={styles.gridContent}
        columnWrapperStyle={styles.columnWrapper}
        onEndReached={() => {
          if (hasNextPage && !isFetchingNextPage) {
            void fetchNextPage();
          }
        }}
        onEndReachedThreshold={0.5}
        refreshControl={
          <RefreshControl
            refreshing={isRefetching}
            onRefresh={() => void refetch()}
            tintColor={colors.brand}
          />
        }
        ListFooterComponent={
          isFetchingNextPage ? (
            <Text style={styles.footerText}>Loading more products...</Text>
          ) : null
        }
        ListEmptyComponent={
          <EmptyState
            icon="⌕"
            title="No matching styles"
            message={
              filters.query
                ? `No products found matching "${filters.query}". Try a different keyword or clear filters.`
                : "No products match your current filters."
            }
            actionLabel="Clear Filters"
            onAction={() => setFilters((cur) => clearSearchFilters(cur))}
          />
        }
      />
      )}

      <Modal
        visible={filterModalOpen}
        animationType="slide"
        transparent
        onRequestClose={() => setFilterModalOpen(false)}
      >
        <View style={styles.modalOverlay}>
          <View style={styles.modalSheet}>
            <View style={styles.modalHeader}>
              <Text style={styles.modalTitle}>Filter Catalog</Text>
              <TouchableOpacity
                onPress={() => setFilterModalOpen(false)}
                accessibilityRole="button"
                accessibilityLabel="Close filters"
              >
                <Text style={styles.modalCloseText}>Close</Text>
              </TouchableOpacity>
            </View>

            <ScrollView contentContainerStyle={styles.modalBody}>
              <Text style={styles.filterLabel}>Availability</Text>
              <View style={styles.filterChipsRow}>
                <CategoryChip
                  label="In Stock Only"
                  selected={draftInStock}
                  onPress={() => setDraftInStock((prev) => !prev)}
                />
              </View>

              <Text style={styles.filterLabel}>Size</Text>
              <View style={styles.filterChipsRow}>
                {SIZE_OPTIONS.map((sz) => (
                  <CategoryChip
                    key={sz}
                    label={sz}
                    selected={draftSize === sz}
                    onPress={() =>
                      setDraftSize((prev) => (prev === sz ? undefined : sz))
                    }
                  />
                ))}
              </View>

              <Text style={styles.filterLabel}>Price Range (₹ INR)</Text>
              {priceFacetHint ? (
                <Text style={styles.filterHint}>{priceFacetHint}</Text>
              ) : null}
              <View style={styles.priceRow}>
                <TextInput
                  style={styles.priceInput}
                  value={draftMinPrice}
                  onChangeText={setDraftMinPrice}
                  placeholder="Min ₹"
                  keyboardType="numeric"
                  accessibilityLabel="Minimum price"
                />
                <Text style={styles.priceDash}>–</Text>
                <TextInput
                  style={styles.priceInput}
                  value={draftMaxPrice}
                  onChangeText={setDraftMaxPrice}
                  placeholder="Max ₹"
                  keyboardType="numeric"
                  accessibilityLabel="Maximum price"
                />
              </View>
              {priceError ? (
                <Text style={styles.priceErrorText} accessibilityRole="alert">
                  {priceError}
                </Text>
              ) : null}

              {brandFacets.length > 0 ? (
                <>
                  <Text style={styles.filterLabel}>Brands</Text>
                  <View style={styles.filterChipsRow}>
                    {brandFacets.map((brand) => (
                      <CategoryChip
                        key={brand.id}
                        label={`${brand.name} (${brand.count})`}
                        selected={draftBrandId === brand.id}
                        onPress={() =>
                          setDraftBrandId((prev) =>
                            prev === brand.id ? undefined : brand.id,
                          )
                        }
                      />
                    ))}
                  </View>
                </>
              ) : null}
            </ScrollView>

            <View style={styles.modalFooter}>
              <TouchableOpacity
                style={styles.clearButton}
                onPress={clearDraftFilters}
                accessibilityRole="button"
                accessibilityLabel="Reset filters"
              >
                <Text style={styles.clearButtonText}>Clear All</Text>
              </TouchableOpacity>
              <TouchableOpacity
                style={styles.applyButton}
                onPress={applyDraftFilters}
                accessibilityRole="button"
                accessibilityLabel="Apply filters"
              >
                <Text style={styles.applyButtonText}>Apply Filters</Text>
              </TouchableOpacity>
            </View>
          </View>
        </View>
      </Modal>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
  },
  searchHeader: {
    paddingHorizontal: spacing[4],
    paddingTop: spacing[3],
    paddingBottom: spacing[2],
  },
  categoryScroll: {
    paddingVertical: spacing[2],
    gap: spacing[2],
  },
  chip: {
    marginRight: spacing[2],
  },
  gridContent: {
    padding: spacing[3],
    flexGrow: 1,
  },
  columnWrapper: {
    gap: spacing[3],
    marginBottom: spacing[3],
  },
  cardWrapper: {
    flex: 1,
  },
  skeletonGrid: {
    flexDirection: "row",
    padding: spacing[3],
    gap: spacing[3],
  },
  footerText: {
    textAlign: "center",
    paddingVertical: spacing[3],
    color: "#6B7280",
    fontSize: 12,
  },
  updatingBanner: {
    paddingHorizontal: spacing[4],
    paddingVertical: spacing[1],
    backgroundColor: "#EEF2FF",
  },
  updatingText: {
    fontSize: 12,
    color: "#3730A3",
    fontWeight: "500",
  },
  saveErrorBanner: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    backgroundColor: "#FEF2F2",
    borderBottomWidth: 1,
    borderBottomColor: "#FECACA",
    paddingHorizontal: spacing[4],
    paddingVertical: spacing[2],
    gap: spacing[2],
  },
  saveErrorText: {
    flex: 1,
    color: "#B91C1C",
    fontSize: 12,
    fontWeight: "500",
  },
  saveErrorDismiss: {
    color: "#7F1D1D",
    fontSize: 12,
    fontWeight: "700",
  },
  modalOverlay: {
    flex: 1,
    justifyContent: "flex-end",
    backgroundColor: "rgba(0, 0, 0, 0.4)",
  },
  modalSheet: {
    backgroundColor: "#FFFFFF",
    borderTopLeftRadius: 20,
    borderTopRightRadius: 20,
    maxHeight: "80%",
  },
  modalHeader: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    paddingHorizontal: spacing[4],
    paddingVertical: spacing[3],
    borderBottomWidth: 1,
    borderBottomColor: "#E5E7EB",
  },
  modalTitle: {
    fontSize: 17,
    fontWeight: "700",
    color: "#111827",
  },
  modalCloseText: {
    fontSize: 14,
    fontWeight: "600",
    color: "#4B5563",
  },
  modalBody: {
    padding: spacing[4],
    gap: 10,
  },
  filterLabel: {
    fontSize: 14,
    fontWeight: "700",
    color: "#111827",
    marginTop: 6,
  },
  filterHint: {
    fontSize: 12,
    color: "#6B7280",
  },
  filterChipsRow: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 8,
  },
  priceRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
  },
  priceInput: {
    flex: 1,
    borderWidth: 1,
    borderColor: "#D1D5DB",
    borderRadius: 8,
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 14,
    color: "#111827",
  },
  priceDash: {
    color: "#6B7280",
    fontWeight: "700",
  },
  priceErrorText: {
    fontSize: 12,
    color: "#B91C1C",
    fontWeight: "500",
  },
  modalFooter: {
    flexDirection: "row",
    gap: 12,
    padding: spacing[4],
    borderTopWidth: 1,
    borderTopColor: "#E5E7EB",
  },
  clearButton: {
    flex: 1,
    paddingVertical: 12,
    borderRadius: 10,
    borderWidth: 1,
    borderColor: "#D1D5DB",
    alignItems: "center",
  },
  clearButtonText: {
    color: "#111827",
    fontSize: 14,
    fontWeight: "600",
  },
  applyButton: {
    flex: 2,
    paddingVertical: 12,
    borderRadius: 10,
    backgroundColor: "#111827",
    alignItems: "center",
  },
  applyButtonText: {
    color: "#FFFFFF",
    fontSize: 14,
    fontWeight: "700",
  },
});
