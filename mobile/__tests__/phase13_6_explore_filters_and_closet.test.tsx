import React from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import ExploreScreen from "../app/(tabs)/explore";
import ClosetScreen from "../app/(tabs)/closet";
import { api } from "../src/api/client";
import { useAuthStore } from "../src/features/auth/authStore";

const mockPush = jest.fn();

jest.mock("expo-router", () => ({
  router: {
    push: (...args: unknown[]) => mockPush(...args),
  },
  useRouter: () => ({
    push: (...args: unknown[]) => mockPush(...args),
  }),
}));

jest.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (k: string) => k }),
}));

jest.mock("expo-image", () => ({
  Image: "Image",
}));

jest.mock("../src/api/client", () => ({
  api: jest.fn(),
  apiClient: jest.fn(),
}));

type TestNode = {
  props: Record<string, unknown>;
  children?: Array<TestNode | string>;
  findAll: (predicate: (node: TestNode) => boolean) => TestNode[];
  findAllByProps: (props: Record<string, unknown>) => TestNode[];
};

// eslint-disable-next-line @typescript-eslint/no-require-imports
const TestRenderer = require("react-test-renderer") as {
  create: (element: React.ReactElement) => {
    root: TestNode;
    unmount: () => void;
  };
  act: (callback: () => void | Promise<void>) => Promise<void>;
};

function collectText(node: TestNode | string): string {
  if (typeof node === "string") return node;
  if (!Array.isArray(node.children)) return "";
  return node.children.map((c) => collectText(c)).join(" ");
}

function requireNode(nodes: TestNode[], label: string): TestNode {
  const first = nodes[0];
  if (!first) {
    throw new Error(`Expected node for "${label}" to be rendered.`);
  }
  return first;
}

async function flushQueries() {
  for (let i = 0; i < 6; i += 1) {
    await TestRenderer.act(async () => {
      await new Promise<void>((resolve) => setTimeout(resolve, 0));
    });
  }
}

function makeQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: { retry: false, gcTime: 0 },
      mutations: { gcTime: 0 },
    },
  });
}

describe("Phase 13.6 Explore faceted filters & Closet filter / try-on shortcut", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    useAuthStore.setState({
      me: {
        user_id: "user-123",
        roles: ["user"],
        onboarding: {
          complete: true,
          missing: [],
          consent_version_required: "2026.1",
          consented_version: "2026.1",
        },
      },
    } as never);
  });

  it("opens Explore filter modal, validates price range, applies facets, and resets cleanly", async () => {
    (api as jest.Mock).mockImplementation(async (path: string) => {
      if (path.startsWith("/search/facets")) {
        return {
          facets: {
            brands: [{ id: "brand-uuid-1", name: "Studio One", count: 4 }],
            categories: [],
            price_range: [{ min_price: "999", max_price: "4999" }],
          },
        };
      }
      if (path.startsWith("/search/products")) {
        return {
          search_id: "s-1",
          items: [
            {
              product_id: "garment-1",
              merchant_product_id: "mp-1",
              title: "Silk Kurta",
              brand: { id: "brand-uuid-1", name: "Studio One" },
              price: { amount: 2499, currency: "INR" },
              availability: "IN_STOCK",
              primary_image_url: "https://cdn.example.com/kurta.jpg",
              tryon_supported: true,
            },
          ],
          total: 1,
          next_cursor: null,
        };
      }
      throw new Error(`Unexpected path: ${path}`);
    });

    const qc = makeQueryClient();
    let tree!: { root: TestNode; unmount: () => void };

    try {
      await TestRenderer.act(async () => {
        tree = TestRenderer.create(
          <QueryClientProvider client={qc}>
            <ExploreScreen />
          </QueryClientProvider>,
        );
      });
      await flushQueries();

      const filtersChip = requireNode(
        tree.root.findAllByProps({ accessibilityLabel: "Filter by Filters" }),
        "Filters chip",
      );
      await TestRenderer.act(async () => {
        (filtersChip.props.onPress as () => void)();
      });
      await flushQueries();

      expect(collectText(tree.root)).toContain("Filter Catalog");
      expect(collectText(tree.root)).toContain("Available: ₹999 – ₹4999");

      const minInput = requireNode(
        tree.root.findAllByProps({ accessibilityLabel: "Minimum price" }),
        "Minimum price",
      );
      const maxInput = requireNode(
        tree.root.findAllByProps({ accessibilityLabel: "Maximum price" }),
        "Maximum price",
      );
      await TestRenderer.act(async () => {
        (minInput.props.onChangeText as (v: string) => void)("5000");
        (maxInput.props.onChangeText as (v: string) => void)("1000");
      });

      const applyBtn = requireNode(
        tree.root.findAllByProps({ accessibilityLabel: "Apply filters" }),
        "Apply filters",
      );
      await TestRenderer.act(async () => {
        (applyBtn.props.onPress as () => void)();
      });
      expect(collectText(tree.root)).toContain(
        "Enter a valid non-negative price range (min ≤ max).",
      );

      await TestRenderer.act(async () => {
        (minInput.props.onChangeText as (v: string) => void)("1000");
        (maxInput.props.onChangeText as (v: string) => void)("3000");
      });
      const sizeM = requireNode(
        tree.root.findAllByProps({ accessibilityLabel: "Filter by M" }),
        "Size M chip",
      );
      const brandChip = requireNode(
        tree.root.findAllByProps({
          accessibilityLabel: "Filter by Studio One (4)",
        }),
        "Studio One facet chip",
      );
      await TestRenderer.act(async () => {
        (sizeM.props.onPress as () => void)();
        (brandChip.props.onPress as () => void)();
      });

      await TestRenderer.act(async () => {
        (applyBtn.props.onPress as () => void)();
      });
      await flushQueries();

      expect(api).toHaveBeenCalledWith(
        expect.stringContaining("brand_id=brand-uuid-1"),
        expect.anything(),
      );
      expect(api).toHaveBeenCalledWith(
        expect.stringContaining("size=M"),
        expect.anything(),
      );
      expect(api).toHaveBeenCalledWith(
        expect.stringContaining("min_price=1000"),
        expect.anything(),
      );
      expect(api).toHaveBeenCalledWith(
        expect.stringContaining("max_price=3000"),
        expect.anything(),
      );
      expect(collectText(tree.root)).toContain("Filters (3)");

      const clearChip = requireNode(
        tree.root.findAllByProps({ accessibilityLabel: "Filter by Clear" }),
        "Clear chip",
      );
      await TestRenderer.act(async () => {
        (clearChip.props.onPress as () => void)();
      });
      await flushQueries();
      expect(collectText(tree.root)).not.toContain("Filters (3)");
    } finally {
      await TestRenderer.act(async () => {
        tree?.unmount();
      });
      qc.clear();
    }
  });

  it("filters Closet items between Try-On Looks and Garments and links to PDP", async () => {
    (api as jest.Mock).mockImplementation(async (path: string) => {
      if (path.startsWith("/wardrobe/items?")) {
        return [
          {
            item_id: "item-look-1",
            user_id: "user-123",
            garment_id: "garment-look-1",
            snapshot_title: "Embroidered Saree",
            snapshot_price_minor: 459900,
            snapshot_currency: "INR",
            snapshot_image_key: "https://cdn.example.com/saree.jpg",
            tryon_artifact_id: "artifact-1",
            saved_at: "2026-12-17T08:00:00Z",
          },
          {
            item_id: "item-garm-1",
            user_id: "user-123",
            garment_id: "garment-plain-1",
            snapshot_title: "Denim Jacket",
            snapshot_price_minor: 299900,
            snapshot_currency: "INR",
            snapshot_image_key: "https://cdn.example.com/jacket.jpg",
            tryon_artifact_id: null,
            saved_at: "2026-12-17T09:00:00Z",
          },
        ];
      }
      throw new Error(`Unexpected path: ${path}`);
    });

    const qc = makeQueryClient();
    let tree!: { root: TestNode; unmount: () => void };

    try {
      await TestRenderer.act(async () => {
        tree = TestRenderer.create(
          <QueryClientProvider client={qc}>
            <ClosetScreen />
          </QueryClientProvider>,
        );
      });
      await flushQueries();

      expect(collectText(tree.root)).toContain("Embroidered Saree");
      expect(collectText(tree.root)).toContain("Denim Jacket");

      const looksChip = requireNode(
        tree.root.findAllByProps({
          accessibilityLabel: "Filter by Try-On Looks",
        }),
        "Try-On Looks filter",
      );
      await TestRenderer.act(async () => {
        (looksChip.props.onPress as () => void)();
      });
      expect(collectText(tree.root)).toContain("Embroidered Saree");
      expect(collectText(tree.root)).not.toContain("Denim Jacket");

      const tryOnShortcut = requireNode(
        tree.root.findAllByProps({
          accessibilityLabel: "Try on Embroidered Saree",
        }),
        "Try on Embroidered Saree",
      );
      await TestRenderer.act(async () => {
        (tryOnShortcut.props.onPress as () => void)();
      });
      expect(mockPush).toHaveBeenCalledWith("/garment/garment-look-1");

      const garmentsChip = requireNode(
        tree.root.findAllByProps({ accessibilityLabel: "Filter by Garments" }),
        "Garments filter",
      );
      await TestRenderer.act(async () => {
        (garmentsChip.props.onPress as () => void)();
      });
      expect(collectText(tree.root)).not.toContain("Embroidered Saree");
      expect(collectText(tree.root)).toContain("Denim Jacket");
    } finally {
      await TestRenderer.act(async () => {
        tree?.unmount();
      });
      qc.clear();
    }
  });
});
