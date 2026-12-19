import React from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import SettingsScreen from "../app/settings/index";
import GarmentDetailScreen from "../app/garment/[id]";
import StyleQuizScreen from "../app/onboarding/quiz";
import OnboardingProfileScreen from "../app/onboarding/profile";
import { api } from "../src/api/client";
import { useAuthStore } from "../src/features/auth/authStore";
import { fitProfileApi } from "../src/features/fit-profile/api/fitProfileApi";

const mockPush = jest.fn();
const mockReplace = jest.fn();
const mockBack = jest.fn();
const mockCanGoBack = jest.fn(() => false);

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
  useLocalSearchParams: () => ({ id: "garment-42" }),
}));

jest.mock("react-i18next", () => ({
  useTranslation: () => ({
    t: (k: string, fallback?: string) => (typeof fallback === "string" ? fallback : k),
  }),
}));

jest.mock("expo-image", () => ({
  Image: "Image",
}));

jest.mock("../src/api/client", () => ({
  api: jest.fn(),
  apiClient: jest.fn(),
}));

jest.mock("../src/features/fit/hooks/useFitRecommendation", () => ({
  useFitRecommendation: () => ({
    recommendation: null,
    loading: false,
    submittingFeedback: false,
    feedbackSubmitted: false,
    error: null,
    fetchRecommendation: jest.fn(),
    sendFeedback: jest.fn(),
    resetFitState: jest.fn(),
  }),
}));

jest.mock("../src/features/product-size", () => ({
  ProductSizeChart: () => null,
  useProductSizeChart: () => ({ data: null, isLoading: false }),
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

describe("Phase 13.8 Onboarding Persistence, Settings Error Truth & PDP Recovery", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockCanGoBack.mockReturnValue(false);
    useAuthStore.setState({
      hasSession: true,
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

  it("shows retryable error states on Settings instead of false NOT GRANTED / INCOMPLETE badges", async () => {
    (api as jest.Mock).mockRejectedValue(new Error("Profile API down"));
    const fitSpy = jest
      .spyOn(fitProfileApi, "getProfile")
      .mockRejectedValue(new Error("Fit API down"));

    const qc = makeQueryClient();
    let tree!: { root: TestNode; unmount: () => void };

    try {
      await TestRenderer.act(async () => {
        tree = TestRenderer.create(
          <QueryClientProvider client={qc}>
            <SettingsScreen />
          </QueryClientProvider>,
        );
      });
      await flushQueries();

      const text = collectText(tree.root);
      expect(text).toContain("Unable to load portrait status right now.");
      expect(text).toContain("Unable to load fit profile status.");
      expect(text).toContain("Unable to load consent statuses. Retry above to refresh.");
      expect(text).not.toContain("NOT GRANTED");
      expect(text).not.toContain("INCOMPLETE");
    } finally {
      fitSpy.mockRestore();
      await TestRenderer.act(async () => {
        tree?.unmount();
      });
      qc.clear();
    }
  });

  it("offers Back to Explore fallback and Consent recovery + dismiss on GarmentDetailScreen", async () => {
    let failLoad = true;
    (api as jest.Mock).mockImplementation(async (path: string, opts?: { method?: string }) => {
      if (path.startsWith("/garments/")) {
        if (failLoad) {
          throw new Error("Garment missing");
        }
        return {
          id: "garment-42",
          title: "Linen Shirt",
          brand_name: "Studio Two",
          category: "top",
          subcategory: "shirt",
          gender: "unisex",
          price_minor: 199900,
          sizes_in_stock: ["M", "L"],
          images: ["https://cdn.example.com/shirt.jpg"],
          tryon_supported: true,
          offers: [],
        };
      }
      if (path === "/tryon/jobs" && opts?.method === "POST") {
        throw new Error("THIRD_PARTY_VTO_PROCESSING consent required");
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

      const backBtn = requireNode(
        tree.root.findAllByProps({ accessibilityLabel: "Back to Explore" }),
        "Back to Explore",
      );
      await TestRenderer.act(async () => {
        (backBtn.props.onPress as () => void)();
      });
      expect(mockReplace).toHaveBeenCalledWith("/(tabs)/explore");

      failLoad = false;
      const qc2 = makeQueryClient();
      await TestRenderer.act(async () => {
        tree.unmount();
      });
      await TestRenderer.act(async () => {
        tree = TestRenderer.create(
          <QueryClientProvider client={qc2}>
            <GarmentDetailScreen />
          </QueryClientProvider>,
        );
      });
      await flushQueries();

      const tryOnBtn = requireNode(
        tree.root.findAllByProps({ accessibilityLabel: "garment.tryonButton" }),
        "Try on button",
      );
      await TestRenderer.act(async () => {
        await (tryOnBtn.props.onPress as () => Promise<void>)();
      });
      await flushQueries();

      const consentBtn = requireNode(
        tree.root.findAllByProps({ accessibilityLabel: "Review Privacy and Consent" }),
        "Review Privacy and Consent",
      );
      await TestRenderer.act(async () => {
        (consentBtn.props.onPress as () => void)();
      });
      expect(mockPush).toHaveBeenCalledWith("/onboarding/consent");

      const dismissBtn = requireNode(
        tree.root.findAllByProps({ accessibilityLabel: "Dismiss try-on error" }),
        "Dismiss try-on error",
      );
      await TestRenderer.act(async () => {
        (dismissBtn.props.onPress as () => void)();
      });
      expect(collectText(tree.root)).not.toContain("consent required");
      qc2.clear();
    } finally {
      await TestRenderer.act(async () => {
        tree?.unmount();
      });
      qc.clear();
    }
  });

  it("shows Retry on empty StyleQuiz catalog and surfaces save error", async () => {
    let returnEmpty = true;
    (api as jest.Mock).mockImplementation(async (path: string, opts?: { method?: string }) => {
      if (path.startsWith("/onboarding/style-quiz?")) {
        return {
          garments: returnEmpty
            ? []
            : [
                { id: "q-1", title: "Item 1", category: "top" },
                { id: "q-2", title: "Item 2", category: "bottom" },
                { id: "q-3", title: "Item 3", category: "outerwear" },
              ],
        };
      }
      if (path === "/onboarding/style-quiz/picks" && opts?.method === "POST") {
        throw new Error("Could not save quiz picks");
      }
      throw new Error(`Unexpected path: ${path}`);
    });

    const qc = makeQueryClient();
    let tree!: { root: TestNode; unmount: () => void };

    try {
      await TestRenderer.act(async () => {
        tree = TestRenderer.create(
          <QueryClientProvider client={qc}>
            <StyleQuizScreen />
          </QueryClientProvider>,
        );
      });
      await flushQueries();

      returnEmpty = false;
      const retryBtn = requireNode(
        tree.root.findAllByProps({ accessibilityLabel: "common.retry" }),
        "Retry empty catalog",
      );
      await TestRenderer.act(async () => {
        (retryBtn.props.onPress as () => void)();
      });
      await flushQueries();

      for (const label of ["Item 1, top", "Item 2, bottom", "Item 3, outerwear"]) {
        const tile = requireNode(
          tree.root.findAllByProps({ accessibilityLabel: label }),
          label,
        );
        await TestRenderer.act(async () => {
          (tile.props.onPress as () => void)();
        });
      }

      const continueBtn = requireNode(
        tree.root.findAllByProps({ accessibilityLabel: "common.continue" }),
        "Continue quiz",
      );
      await TestRenderer.act(async () => {
        (continueBtn.props.onPress as () => void)();
      });
      await flushQueries();

      expect(collectText(tree.root)).toContain("Could not save quiz picks");
    } finally {
      await TestRenderer.act(async () => {
        tree?.unmount();
      });
      qc.clear();
    }
  });

  it("persists Step 0 Top and Bottom sizes to /profile/me/category-sizes during onboarding", async () => {
    (api as jest.Mock).mockImplementation(async (path: string) => {
      if (path === "/me") {
        return {
          user_id: "user-123",
          roles: ["user"],
          onboarding: {
            complete: false,
            missing: ["style_quiz"],
            consent_version_required: "2026.1",
            consented_version: "2026.1",
          },
        };
      }
      return { ok: true };
    });

    const qc = makeQueryClient();
    let tree!: { root: TestNode; unmount: () => void };

    try {
      await TestRenderer.act(async () => {
        tree = TestRenderer.create(
          <QueryClientProvider client={qc}>
            <OnboardingProfileScreen />
          </QueryClientProvider>,
        );
      });
      await flushQueries();

      // Step 0 -> Step 1
      const step0Next = requireNode(
        tree.root.findAllByProps({ accessibilityLabel: "Continue" }),
        "Step 0 Continue",
      );
      await TestRenderer.act(async () => {
        await (step0Next.props.onPress as () => Promise<void>)();
      });
      await flushQueries();

      // Step 1 -> Step 2
      const step1Next = requireNode(
        tree.root.findAllByProps({ accessibilityLabel: "Continue" }),
        "Step 1 Continue",
      );
      await TestRenderer.act(async () => {
        await (step1Next.props.onPress as () => Promise<void>)();
      });
      await flushQueries();

      // Step 2 -> Save preferences + category sizes
      const step2Next = requireNode(
        tree.root.findAllByProps({ accessibilityLabel: "Continue to Style Quiz" }),
        "Step 2 Continue",
      );
      await TestRenderer.act(async () => {
        await (step2Next.props.onPress as () => Promise<void>)();
      });
      await flushQueries();

      expect(api).toHaveBeenCalledWith(
        "/profile/me/category-sizes",
        expect.objectContaining({
          method: "PUT",
          body: JSON.stringify({
            sizes: [
              { category_code: "TOPS", size_system: "IN", size_label: "M" },
              { category_code: "BOTTOMS", size_system: "IN", size_label: "M" },
            ],
          }),
        }),
      );
      expect(mockReplace).toHaveBeenCalledWith("/onboarding/quiz");
    } finally {
      await TestRenderer.act(async () => {
        tree?.unmount();
      });
      qc.clear();
    }
  });
});
