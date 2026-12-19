import React from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import ExploreScreen from "../app/(tabs)/explore";
import FeedScreen from "../app/(tabs)/feed";
import LooksScreen from "../app/(tabs)/looks";
import TryOnJobScreen from "../app/tryon/[jobId]";
import { api } from "../src/api/client";
import { useAuthStore } from "../src/features/auth/authStore";

const mockPush = jest.fn();
const mockReplace = jest.fn();
const mockBack = jest.fn();
const mockCanGoBack = jest.fn(() => true);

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
  useLocalSearchParams: () => ({ jobId: "job-completed-1" }),
  useFocusEffect: (cb: () => void | (() => void)) => {
    // eslint-disable-next-line @typescript-eslint/no-require-imports
    const ReactMod = require("react") as typeof React;
    ReactMod.useEffect(() => cb(), [cb]);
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

describe("Phase 13.7 Shopper Loop Polish", () => {
  beforeEach(() => {
    jest.clearAllMocks();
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
  });

  it("keeps Explore filter controls mounted during initial loading", async () => {
    (api as jest.Mock).mockImplementation(() => new Promise(() => {}));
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

      expect(
        tree.root.findAllByProps({ accessibilityLabel: "Filter by Filters" }).length,
      ).toBeGreaterThan(0);
      expect(
        tree.root.findAllByProps({ accessibilityLabel: "Filter by In Stock" }).length,
      ).toBeGreaterThan(0);
    } finally {
      await TestRenderer.act(async () => {
        tree?.unmount();
      });
      qc.clear();
    }
  });

  it("defaults Feed tryOnSupported to false, supports Undo on hide, and resets empty category filter", async () => {
    (api as jest.Mock).mockImplementation(async (path: string) => {
      if (path.startsWith("/feed")) {
        return {
          user_id: "user-123",
          items: [
            {
              garment_id: "g-1",
              category: "top",
              subcategory: "kurta",
              price_minor: 249900,
              dominant_color: "black",
              silhouette: "straight",
              relevance_score: 0.9,
              stylist_explanation: "Matches your palette",
              title: "Cotton Kurta",
              brand: "Label A",
              image_url: "https://cdn.example.com/kurta.jpg",
            },
          ],
          total_candidates: 1,
          filtered_candidates: 1,
          next_cursor: null,
          relaxed: [],
          empty_reason: null,
        };
      }
      if (path === "/analytics/session-events") {
        return { status: "ok", count: 0 };
      }
      throw new Error(`Unexpected path: ${path}`);
    });

    const qc = makeQueryClient();
    let tree!: { root: TestNode; unmount: () => void };

    try {
      await TestRenderer.act(async () => {
        tree = TestRenderer.create(
          <QueryClientProvider client={qc}>
            <FeedScreen />
          </QueryClientProvider>,
        );
      });
      await flushQueries();

      const cardNodes = tree.root.findAll(
        (n) => typeof n.props.tryOnSupported === "boolean",
      );
      expect(cardNodes.length).toBeGreaterThan(0);
      expect(cardNodes[0]?.props.tryOnSupported).toBe(false);

      const hideBtn = requireNode(
        tree.root.findAllByProps({ accessibilityLabel: "Not interested" }),
        "Not interested",
      );
      await TestRenderer.act(async () => {
        (hideBtn.props.onPress as () => void)();
      });
      expect(collectText(tree.root)).toContain("Hidden from your feed.");

      const undoBtn = requireNode(
        tree.root.findAllByProps({ accessibilityLabel: "Undo hide item" }),
        "Undo hide item",
      );
      await TestRenderer.act(async () => {
        (undoBtn.props.onPress as () => void)();
      });
      expect(collectText(tree.root)).not.toContain("Hidden from your feed.");
      expect(collectText(tree.root)).toContain("Cotton Kurta");

      const outerwearChip = requireNode(
        tree.root.findAllByProps({ accessibilityLabel: "Filter by Outerwear" }),
        "Outerwear chip",
      );
      await TestRenderer.act(async () => {
        (outerwearChip.props.onPress as () => void)();
      });
      expect(collectText(tree.root)).toContain("No Outerwear items right now");

      const resetBtn = requireNode(
        tree.root.findAllByProps({ accessibilityLabel: "Show For You" }),
        "Show For You",
      );
      await TestRenderer.act(async () => {
        (resetBtn.props.onPress as () => void)();
      });
      expect(collectText(tree.root)).toContain("Cotton Kurta");
    } finally {
      await TestRenderer.act(async () => {
        tree?.unmount();
      });
      qc.clear();
    }
  });

  it("shows mock preview badge, failure reason, garment shortcut, and accurate filtered empty state on Looks", async () => {
    (api as jest.Mock).mockImplementation(async (path: string) => {
      if (path.startsWith("/tryon/jobs")) {
        return [
          {
            job_id: "job-mock-12345678",
            garment_id: "garment-mock-1",
            status: "completed",
            artifact_key: "art-1",
            result_url: "https://cdn.example.com/mock.jpg",
            failure_reason: null,
            model_version: "mock-v1",
            pipeline_version: "1",
            created_at: "2026-12-17T08:00:00Z",
            provider: "mock",
          },
          {
            job_id: "job-fail-12345678",
            garment_id: "garment-fail-1",
            status: "failed",
            artifact_key: "art-2",
            result_url: null,
            failure_reason: "pose_detection_failed",
            model_version: "fashn-v1",
            pipeline_version: "1",
            created_at: "2026-12-17T09:00:00Z",
            provider: "fashn_api",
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
            <LooksScreen />
          </QueryClientProvider>,
        );
      });
      await flushQueries();

      const text = collectText(tree.root);
      expect(text).toContain("PREVIEW ONLY");
      expect(text).toContain("pose detection failed");
      expect(text).toContain("2 of 2 looks");

      const viewGarmentBtn = requireNode(
        tree.root.findAllByProps({
          accessibilityLabel: "View garment for job job-fail-12345678",
        }),
        "View garment shortcut",
      );
      await TestRenderer.act(async () => {
        (viewGarmentBtn.props.onPress as () => void)();
      });
      expect(mockPush).toHaveBeenCalledWith("/garment/garment-fail-1");

      const cancelledChip = requireNode(
        tree.root.findAllByProps({ accessibilityLabel: "Filter by Cancelled" }),
        "Cancelled filter",
      );
      await TestRenderer.act(async () => {
        (cancelledChip.props.onPress as () => void)();
      });
      expect(collectText(tree.root)).toContain("No cancelled looks");

      const showAllBtn = requireNode(
        tree.root.findAllByProps({ accessibilityLabel: "Show all looks" }),
        "Show all looks",
      );
      await TestRenderer.act(async () => {
        (showAllBtn.props.onPress as () => void)();
      });
      expect(collectText(tree.root)).toContain("2 of 2 looks");
    } finally {
      await TestRenderer.act(async () => {
        tree?.unmount();
      });
      qc.clear();
    }
  });

  it("shows dismissible Save Look error and navigates to garment PDP from completed TryOnJobScreen", async () => {
    (api as jest.Mock).mockImplementation(async (path: string, opts?: { method?: string }) => {
      if (path === "/tryon/jobs/job-completed-1") {
        return {
          job_id: "job-completed-1",
          garment_id: "garment-99",
          status: "completed",
          result_url: "https://cdn.example.com/result.jpg",
          artifact_id: "artifact-99",
          provider: "fashn_api",
        };
      }
      if (path === "/wardrobe/items" && opts?.method === "POST") {
        throw new Error("Closet sync failed");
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

      const saveBtn = requireNode(
        tree.root.findAllByProps({ accessibilityLabel: "Save look to closet" }),
        "Save look to closet",
      );
      await TestRenderer.act(async () => {
        (saveBtn.props.onPress as () => void)();
      });
      await flushQueries();

      expect(collectText(tree.root)).toContain("Closet sync failed");

      const dismissBtn = requireNode(
        tree.root.findAllByProps({ accessibilityLabel: "Dismiss save look error" }),
        "Dismiss save look error",
      );
      await TestRenderer.act(async () => {
        (dismissBtn.props.onPress as () => void)();
      });
      expect(collectText(tree.root)).not.toContain("Closet sync failed");

      const shopBtn = requireNode(
        tree.root.findAllByProps({ accessibilityLabel: "View garment and shop" }),
        "View garment and shop",
      );
      await TestRenderer.act(async () => {
        (shopBtn.props.onPress as () => void)();
      });
      expect(mockPush).toHaveBeenCalledWith("/garment/garment-99");
    } finally {
      await TestRenderer.act(async () => {
        tree?.unmount();
      });
      qc.clear();
    }
  });
});
