import React from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import GarmentDetailScreen from "../app/garment/[id]";
import CreateLookRoute from "../app/wardrobe/looks/create";
import { CreateLookForm } from "../src/features/wardrobe/components/CreateLookForm";
import { api } from "../src/api/client";
import { useAuthStore } from "../src/features/auth/authStore";
import { useFitStore } from "../src/features/fit/store/fitStore";

const mockPush = jest.fn();
const mockReplace = jest.fn();
const mockBack = jest.fn();
const mockCanGoBack = jest.fn(() => true);
let mockParams: Record<string, string> = {};

jest.mock("expo-router", () => ({
  router: {
    push: (...args: unknown[]) => mockPush(...args),
    replace: (...args: unknown[]) => mockReplace(...args),
    back: (...args: unknown[]) => mockBack(...args),
    canGoBack: () => mockCanGoBack(),
  },
  useRouter: () => ({
    push: (...args: unknown[]) => mockPush(...args),
    replace: (...args: unknown[]) => mockReplace(...args),
    back: (...args: unknown[]) => mockBack(...args),
    canGoBack: () => mockCanGoBack(),
  }),
  useLocalSearchParams: () => mockParams,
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

describe("Phase 13.5 PDP buy-click error UX & Saved Looks gating", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockParams = {};
    mockCanGoBack.mockReturnValue(true);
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
    useFitStore.setState({
      recommendation: null,
      loading: false,
      submittingFeedback: false,
      feedbackSubmitted: false,
      error: null,
    });
  });

  it("displays and dismisses buy-click errors on GarmentDetailScreen", async () => {
    mockParams = { id: "garment-buy-1" };

    (api as jest.Mock).mockImplementation(async (path: string, opts?: { method?: string }) => {
      if (path === "/garments/garment-buy-1") {
        return {
          id: "garment-buy-1",
          brand_name: "Studio Brand",
          title: "Tailored Blazer",
          category: "outerwear",
          gender: "women",
          price_minor: 599900,
          images: ["https://cdn.example.com/blazer.jpg"],
          sizes_in_stock: ["M"],
          tryon_supported: true,
          offers: [
            {
              id: "offer-buy-1",
              merchant_name: "Authorized Shop",
              price_minor: 599900,
              currency: "INR",
              in_stock: true,
            },
          ],
        };
      }
      if (path === "/fit/recommendations") {
        return {
          recommendation_id: "rec-buy-1",
          status: "UNAVAILABLE_NO_VERIFIED_CHART",
          recommended_size: null,
          alternative_sizes: [],
          confidence: { score: "0.0", type: "INTERNAL_EVIDENCE_SCORE", display_to_shopper: false },
          reason_codes: ["NO_VERIFIED_CHART"],
          missing_information: ["MERCHANT_SIZE_CHART_UNAVAILABLE"],
          explanations: [],
          explanation: "Merchant size chart is unavailable.",
          evidence: { product_id: "garment-buy-1", evidence_items: [] },
          is_valid: true,
          fit_guaranteed: false,
          disclaimer_code: "SIZE_GUIDANCE_NOT_FIT_GUARANTEE",
          disclaimer: "Size guidance does not guarantee physical fit.",
          next_actions: [],
          created_at: new Date().toISOString(),
        };
      }
      if (path.startsWith("/products/garment-buy-1/size-chart")) {
        return {
          product_id: "garment-buy-1",
          status: "UNAVAILABLE",
          message: "Unavailable",
        };
      }
      if (path === "/commerce/buy-clicks" && opts?.method === "POST") {
        throw new Error("Retailer host is not authorized");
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

      const offerBtn = requireNode(
        tree.root.findAll(
          (n) => typeof n.props.onPress === "function" && collectText(n).includes("Authorized Shop"),
        ),
        "Authorized Shop offer",
      );
      await TestRenderer.act(async () => {
        (offerBtn.props.onPress as () => void)();
      });

      const continueBtn = requireNode(
        tree.root.findAll(
          (n) => typeof n.props.onPress === "function" && collectText(n).includes("Continue to retailer"),
        ),
        "Continue to retailer",
      );
      await TestRenderer.act(async () => {
        (continueBtn.props.onPress as () => void)();
      });
      await flushQueries();

      expect(collectText(tree.root)).toContain("Retailer host is not authorized");

      const dismissBtn = requireNode(
        tree.root.findAllByProps({ accessibilityLabel: "Dismiss retailer error" }),
        "Dismiss retailer error",
      );
      await TestRenderer.act(async () => {
        (dismissBtn.props.onPress as () => void)();
      });
      expect(collectText(tree.root)).not.toContain("Retailer host is not authorized");
    } finally {
      await TestRenderer.act(async () => {
        tree?.unmount();
      });
      qc.clear();
    }
  });

  it("gates CreateLookRoute honestly without calling missing /wardrobe/looks", async () => {
    let tree!: { root: TestNode; unmount: () => void };

    try {
      await TestRenderer.act(async () => {
        tree = TestRenderer.create(<CreateLookRoute />);
      });
      const text = collectText(tree.root);
      expect(text).toContain("Saved looks coming soon");
      expect(api).not.toHaveBeenCalled();

      const backBtn = requireNode(
        tree.root.findAllByProps({ accessibilityLabel: "Return to Closet" }),
        "Return to Closet",
      );
      await TestRenderer.act(async () => {
        (backBtn.props.onPress as () => void)();
      });
      expect(mockBack).toHaveBeenCalled();

      mockCanGoBack.mockReturnValue(false);
      await TestRenderer.act(async () => {
        (backBtn.props.onPress as () => void)();
      });
      expect(mockReplace).toHaveBeenCalledWith("/(tabs)/closet");
    } finally {
      await TestRenderer.act(async () => {
        tree?.unmount();
      });
    }
  });

  it("catches CreateLookForm submission errors without unhandled rejection", async () => {
    (api as jest.Mock).mockRejectedValue(new Error("Saved looks backend unavailable"));
    const qc = makeQueryClient();
    let tree!: { root: TestNode; unmount: () => void };

    try {
      await TestRenderer.act(async () => {
        tree = TestRenderer.create(
          <QueryClientProvider client={qc}>
            <CreateLookForm selectedItemIds={["item-1"]} onCreated={jest.fn()} />
          </QueryClientProvider>,
        );
      });

      const nameInput = requireNode(
        tree.root.findAllByProps({ accessibilityLabel: "Look name" }),
        "Look name",
      );
      await TestRenderer.act(async () => {
        (nameInput.props.onChangeText as (v: string) => void)("Weekend Look");
      });

      const submitBtn = requireNode(
        tree.root.findAll(
          (n) => typeof n.props.onPress === "function" && collectText(n).trim() === "Save look",
        ),
        "Save look",
      );
      await TestRenderer.act(async () => {
        (submitBtn.props.onPress as () => void)();
      });
      await flushQueries();

      expect(collectText(tree.root)).toContain("Saved looks backend unavailable");
    } finally {
      await TestRenderer.act(async () => {
        tree?.unmount();
      });
      qc.clear();
    }
  });
});
