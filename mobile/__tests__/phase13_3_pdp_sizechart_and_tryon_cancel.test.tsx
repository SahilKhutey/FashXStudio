import React from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import GarmentDetailScreen from "../app/garment/[id]";
import TryOnJobScreen from "../app/tryon/[jobId]";
import ExploreScreen from "../app/(tabs)/explore";
import { api } from "../src/api/client";
import { useAuthStore } from "../src/features/auth/authStore";
import { useFitStore } from "../src/features/fit/store/fitStore";

const mockPush = jest.fn();
const mockReplace = jest.fn();
const mockBack = jest.fn();
let mockParams: Record<string, string> = {};

jest.mock("expo-router", () => ({
  router: {
    push: (...args: unknown[]) => mockPush(...args),
    replace: (...args: unknown[]) => mockReplace(...args),
    back: (...args: unknown[]) => mockBack(...args),
  },
  useRouter: () => ({
    push: (...args: unknown[]) => mockPush(...args),
    replace: (...args: unknown[]) => mockReplace(...args),
    back: (...args: unknown[]) => mockBack(...args),
  }),
  useLocalSearchParams: () => mockParams,
  useFocusEffect: (effect: () => void | (() => void)) => {
    // eslint-disable-next-line @typescript-eslint/no-require-imports
    const r = require("react") as typeof React;
    r.useEffect(() => effect(), [effect]);
  },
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

describe("Phase 13.3 PDP size chart, try-on cancel & explore save UX", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockParams = {};
    useAuthStore.setState({
      me: {
        user_id: "user-123",
        email: "shopper@example.com",
        roles: ["user"],
        onboarding: {
          complete: true,
          missing: [],
          consent_version_required: "2026.1",
          consented_version: "2026.1",
        },
        profile_photo: {
          uploaded: true,
          photo_id: "photo-1",
          status: "accepted",
        },
        fit_profile_complete: true,
      },
    } as never);
    useFitStore.setState({
      recommendation: null,
      loading: false,
      submittingFeedback: false,
      feedbackSubmitted: false,
      error: null,
    });
  });

  it("renders verified ProductSizeChart on GarmentDetailScreen and switches units", async () => {
    mockParams = { id: "garment-chart-1" };

    (api as jest.Mock).mockImplementation(async (path: string) => {
      if (path === "/garments/garment-chart-1") {
        return {
          id: "garment-chart-1",
          brand_name: "Atelier One",
          title: "Structured Jacket",
          category: "jackets",
          gender: "women",
          price_minor: 459900,
          images: ["https://cdn.example.com/jacket.jpg"],
          sizes_in_stock: ["S", "M"],
          tryon_supported: true,
          offers: [{ id: "offer-1", price_minor: 459900, currency: "INR", in_stock: true }],
        };
      }
      if (path === "/fit/recommendations") {
        return {
          recommendation_id: "rec-1",
          status: "RECOMMENDED",
          recommended_size: "M",
          alternative_sizes: ["S"],
          confidence: { score: "0.85", type: "INTERNAL_EVIDENCE_SCORE", display_to_shopper: true },
          reason_codes: ["WITHIN_MEASUREMENT_RANGE"],
          missing_information: [],
          explanations: ["Matches your chest measurement."],
          explanation: "Size M is recommended based on your chest measurement.",
          evidence: { product_id: "garment-chart-1", evidence_items: [] },
          is_valid: true,
          fit_guaranteed: false,
          disclaimer_code: "SIZE_GUIDANCE_NOT_FIT_GUARANTEE",
          disclaimer: "Size guidance does not guarantee physical fit.",
          next_actions: [],
          created_at: new Date().toISOString(),
        };
      }
      if (path.startsWith("/products/garment-chart-1/size-chart")) {
        const isInch = path.includes("unit=INCH");
        return {
          chart_id: "chart-1",
          merchant_product_id: "mp-1",
          merchant_id: "merch-1",
          version: 2,
          content_fingerprint: "fp-hash-1",
          size_system: {
            code: "US_WOMEN",
            system_type: "ALPHA",
            display_name: "US Women",
            mapping_status: "NATIVE",
          },
          measurement_basis: "GARMENT",
          display_unit: isInch ? "INCH" : "CM",
          status: "AVAILABLE",
          is_stale: false,
          provenance: {
            source_id: "shopify_sync",
            retrieved_at: "2026-12-01T00:00:00Z",
          },
          rows: [
            {
              merchant_size: "M",
              mapped_size: null,
              sort_order: 2,
              measurements: [
                {
                  field_code: "chest",
                  display_name: "Chest",
                  value: isInch ? 38 : 96.52,
                  unit: isInch ? "INCH" : "CM",
                  normalized_cm: 96.52,
                },
              ],
            },
          ],
          last_verified_at: "2026-12-01T00:00:00Z",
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
            <GarmentDetailScreen />
          </QueryClientProvider>,
        );
      });
      await flushQueries();

      const initialText = collectText(tree.root);
      expect(initialText).toContain("Size and dimensions");
      expect(initialText).toContain("Garment measurements");
      expect(initialText).toContain("US Women");
      expect(initialText).toContain("Chest");
      expect(initialText).toContain("96.52");
      expect(initialText).toContain("shopify_sync");
      expect(api).toHaveBeenCalledWith("/products/garment-chart-1/size-chart");

      const inchBtn = requireNode(
        tree.root.findAllByProps({
          accessibilityLabel: "Show measurements in inches",
        }),
        "Show measurements in inches",
      );

      await TestRenderer.act(async () => {
        (inchBtn.props.onPress as () => void)();
      });
      await flushQueries();

      expect(api).toHaveBeenCalledWith("/products/garment-chart-1/size-chart?unit=INCH");
      expect(collectText(tree.root)).toContain("38");
    } finally {
      await TestRenderer.act(async () => {
        tree?.unmount();
      });
      qc.clear();
    }
  });

  it("renders fail-closed SizeChartUnavailable state when merchant chart is unavailable", async () => {
    mockParams = { id: "garment-no-chart" };

    (api as jest.Mock).mockImplementation(async (path: string) => {
      if (path === "/garments/garment-no-chart") {
        return {
          id: "garment-no-chart",
          brand_name: "Atelier One",
          title: "Wrap Skirt",
          category: "skirts",
          gender: "women",
          price_minor: 299900,
          images: ["https://cdn.example.com/skirt.jpg"],
          sizes_in_stock: ["S"],
          tryon_supported: true,
          offers: [],
        };
      }
      if (path === "/fit/recommendations") {
        return {
          recommendation_id: "rec-2",
          status: "UNAVAILABLE_NO_VERIFIED_CHART",
          recommended_size: null,
          alternative_sizes: [],
          confidence: { score: "0.0", type: "INTERNAL_EVIDENCE_SCORE", display_to_shopper: false },
          reason_codes: ["NO_VERIFIED_CHART"],
          missing_information: ["MERCHANT_SIZE_CHART_UNAVAILABLE"],
          explanations: [],
          explanation: "Merchant size chart is currently unavailable.",
          evidence: { product_id: "garment-no-chart", evidence_items: [] },
          is_valid: true,
          fit_guaranteed: false,
          disclaimer_code: "SIZE_GUIDANCE_NOT_FIT_GUARANTEE",
          disclaimer: "Size guidance does not guarantee physical fit.",
          next_actions: [],
          created_at: new Date().toISOString(),
        };
      }
      if (path.startsWith("/products/garment-no-chart/size-chart")) {
        return {
          product_id: "garment-no-chart",
          status: "UNAVAILABLE",
          message: "No verified chart available.",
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
            <GarmentDetailScreen />
          </QueryClientProvider>,
        );
      });
      await flushQueries();

      const text = collectText(tree.root);
      expect(text).toContain("Size chart not available");
      expect(text).toContain("does not infer, generate, or approximate missing dimensions");
    } finally {
      await TestRenderer.act(async () => {
        tree?.unmount();
      });
      qc.clear();
    }
  });

  it("renders Cancel try-on during active TryOnJobScreen and transitions cleanly on cancel", async () => {
    mockParams = { jobId: "job-cancel-1" };

    (api as jest.Mock).mockImplementation(async (path: string, opts?: { method?: string }) => {
      if (path === "/tryon/jobs/job-cancel-1" && (!opts || opts.method !== "POST")) {
        return {
          job_id: "job-cancel-1",
          garment_id: "garment-1",
          status: "processing",
          provider: "fashn_api",
        };
      }
      if (path === "/tryon/jobs/job-cancel-1/cancel" && opts?.method === "POST") {
        return {
          job_id: "job-cancel-1",
          garment_id: "garment-1",
          status: "cancelled",
          failure_reason: "Cancelled by user.",
          provider: "fashn_api",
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
            <TryOnJobScreen />
          </QueryClientProvider>,
        );
      });
      await flushQueries();

      const processingText = collectText(tree.root);
      expect(processingText).toContain("Pipeline phase:");
      expect(processingText).toContain("processing");
      const cancelBtn = requireNode(
        tree.root.findAllByProps({
          accessibilityLabel: "Cancel try-on",
        }),
        "Cancel try-on",
      );

      await TestRenderer.act(async () => {
        await (cancelBtn.props.onPress as () => Promise<void>)();
      });
      await flushQueries();

      expect(api).toHaveBeenCalledWith(
        "/tryon/jobs/job-cancel-1/cancel",
        expect.objectContaining({ method: "POST" }),
      );
      const renderedText = collectText(tree.root);
      expect(renderedText).toContain("Try-on cancelled");
      expect(renderedText).toContain("Cancelled by user.");
    } finally {
      await TestRenderer.act(async () => {
        tree?.unmount();
      });
      qc.clear();
    }
  });

  it("displays inline cancel error if TryOnJobScreen cancel request fails", async () => {
    mockParams = { jobId: "job-cancel-err" };

    (api as jest.Mock).mockImplementation(async (path: string) => {
      if (path === "/tryon/jobs/job-cancel-err") {
        return {
          job_id: "job-cancel-err",
          garment_id: "garment-1",
          status: "queued",
          provider: "fashn_api",
        };
      }
      if (path === "/tryon/jobs/job-cancel-err/cancel") {
        throw new Error("Network timeout during cancellation");
      }
      throw new Error(`Unexpected path: ${path}`);
    });

    const qc = makeQueryClient();
    let tree!: { root: TestNode; unmount: () => void };

    try {
      await TestRenderer.act(async () => {
        tree = TestRenderer.create(
          <QueryClientProvider client={qc}>
            <TryOnJobScreen />
          </QueryClientProvider>,
        );
      });
      await flushQueries();

      const queuedText = collectText(tree.root);
      expect(queuedText).toContain("Pipeline phase:");
      expect(queuedText).toContain("queued");
      const cancelBtn = requireNode(
        tree.root.findAllByProps({
          accessibilityLabel: "Cancel try-on",
        }),
        "Cancel try-on",
      );
      await TestRenderer.act(async () => {
        await (cancelBtn.props.onPress as () => Promise<void>)();
      });
      await flushQueries();

      expect(collectText(tree.root)).toContain("Network timeout during cancellation");
    } finally {
      await TestRenderer.act(async () => {
        tree?.unmount();
      });
      qc.clear();
    }
  });

  it("wires Try On shortcut and dismissible Save error banner on ExploreScreen", async () => {
    (api as jest.Mock).mockImplementation(async (path: string, opts?: { method?: string }) => {
      if (path.startsWith("/search/products")) {
        return {
          search_id: "search-1",
          items: [
            {
              product_id: "garment-exp-1",
              merchant_product_id: "mp-exp-1",
              title: "Merino Sweater",
              brand: { id: "brand-1", name: "Nord Studio" },
              price: { amount: 2499, currency: "INR" },
              availability: "IN_STOCK",
              primary_image_url: "https://cdn.example.com/sweater.jpg",
              tryon_supported: true,
            },
          ],
          total: 1,
          next_cursor: null,
        };
      }
      if (path === "/wardrobe/items" && opts?.method === "POST") {
        throw new Error("Unable to save item right now");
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

      const tryOnBtn = requireNode(
        tree.root.findAll(
          (n) => typeof n.props.onPress === "function" && collectText(n).trim() === "Try On",
        ),
        "Try On button",
      );
      await TestRenderer.act(async () => {
        (tryOnBtn.props.onPress as () => void)();
      });
      expect(mockPush).toHaveBeenCalledWith("/garment/garment-exp-1");

      const saveBtn = requireNode(
        tree.root.findAll(
          (n) => typeof n.props.onPress === "function" && collectText(n).trim() === "Save",
        ),
        "Save button",
      );

      await TestRenderer.act(async () => {
        (saveBtn.props.onPress as () => void)();
      });
      await flushQueries();

      expect(collectText(tree.root)).toContain("Unable to save item right now");

      const dismissBtn = requireNode(
        tree.root.findAllByProps({
          accessibilityLabel: "Dismiss save error",
        }),
        "Dismiss save error",
      );
      await TestRenderer.act(async () => {
        (dismissBtn.props.onPress as () => void)();
      });
      expect(collectText(tree.root)).not.toContain("Unable to save item right now");
    } finally {
      await TestRenderer.act(async () => {
        tree?.unmount();
      });
      qc.clear();
    }
  });
});
