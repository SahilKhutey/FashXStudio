import React from "react";
import { Alert } from "react-native";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import ShopperProfileRoute from "../app/profile/index";
import SettingsScreen from "../app/settings/index";
import LooksScreen from "../app/(tabs)/looks";
import ClosetScreen from "../app/(tabs)/closet";
import { api } from "../src/api/client";
import { useAuthStore } from "../src/features/auth/authStore";
import { useProfileStore } from "../src/features/profile/store/profileStore";
import { fitProfileApi } from "../src/features/fit-profile/api/fitProfileApi";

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

describe("Phase 13.4 Shopper Profile route, Settings link, Looks cancelled state & Closet error banner", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockCanGoBack.mockReturnValue(true);
    useProfileStore.getState().clearProfile();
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

  it("mounts ShopperProfileRoute with error recovery, edit flow, and back navigation", async () => {
    let shouldFail = true;
    const baseProfile = {
      id: "prof-1",
      user_id: "user-123",
      height_cm: 172,
      weight_kg: 66,
      preferred_size_system: "IN",
      preferred_fit: "REGULAR",
      style_preferences: ["MINIMALIST"],
      preferred_colors: ["BLACK", "NAVY"],
      product_categories: ["TOPS"],
      shopping_preferences: {
        budget: { min: 1000, max: 4000, currency: "INR" },
        shopping_intents: ["WORK"],
        preferred_brands: ["Studio One"],
        avoid_materials: [],
        sustainability_preference: true,
      },
      category_sizes: [],
      version: 3,
      created_at: "2026-12-01T00:00:00Z",
      updated_at: "2026-12-01T00:00:00Z",
    };

    (api as jest.Mock).mockImplementation(async (path: string, opts?: { method?: string; body?: string }) => {
      if (path === "/profile/me" && (!opts || opts.method !== "PATCH")) {
        if (shouldFail) {
          throw new Error("Profile service unavailable");
        }
        return baseProfile;
      }
      if (path === "/profile/me/completeness") {
        return {
          overall_percentage: 80,
          features: {
            product_discovery: { ready: true, missing_fields: [] },
          },
        };
      }
      if (path === "/profile/me" && opts?.method === "PATCH") {
        return {
          ...baseProfile,
          preferred_fit: "RELAXED",
          version: 4,
        };
      }
      throw new Error(`Unexpected path: ${path}`);
    });

    const alertSpy = jest.spyOn(Alert, "alert").mockImplementation(() => {});
    let tree!: { root: TestNode; unmount: () => void };

    try {
      await TestRenderer.act(async () => {
        tree = TestRenderer.create(<ShopperProfileRoute />);
      });
      await flushQueries();

      expect(collectText(tree.root)).toContain("Profile service unavailable");

      shouldFail = false;
      const retryBtn = requireNode(
        tree.root.findAllByProps({ accessibilityLabel: "Retry loading profile" }),
        "Retry loading profile",
      );
      await TestRenderer.act(async () => {
        (retryBtn.props.onPress as () => void)();
      });
      await flushQueries();

      const loadedText = collectText(tree.root);
      expect(loadedText).toContain("172 cm");
      expect(loadedText).toContain("Studio One");
      expect(loadedText).toMatch(/80\s*%/);

      const editPhysicalBtn = requireNode(
        tree.root.findAllByProps({ accessibilityLabel: "Edit physical profile" }),
        "Edit physical profile",
      );
      await TestRenderer.act(async () => {
        (editPhysicalBtn.props.onPress as () => void)();
      });
      await flushQueries();

      const saveBtn = requireNode(
        tree.root.findAll(
          (n) => typeof n.props.onPress === "function" && collectText(n).trim() === "Save Changes",
        ),
        "Save Changes",
      );
      await TestRenderer.act(async () => {
        await (saveBtn.props.onPress as () => Promise<void>)();
      });
      await flushQueries();

      expect(api).toHaveBeenCalledWith(
        "/profile/me",
        expect.objectContaining({
          method: "PATCH",
        }),
      );
      expect(collectText(tree.root)).toContain("RELAXED");

      const backBtn = requireNode(
        tree.root.findAllByProps({ accessibilityLabel: "Back from shopper profile" }),
        "Back from shopper profile",
      );
      await TestRenderer.act(async () => {
        (backBtn.props.onPress as () => void)();
      });
      expect(mockBack).toHaveBeenCalled();

      mockCanGoBack.mockReturnValue(false);
      await TestRenderer.act(async () => {
        (backBtn.props.onPress as () => void)();
      });
      expect(mockReplace).toHaveBeenCalledWith("/settings");
    } finally {
      alertSpy.mockRestore();
      await TestRenderer.act(async () => {
        tree?.unmount();
      });
    }
  });

  it("navigates from SettingsScreen to /profile when tapping Style & Budget Preferences", async () => {
    (api as jest.Mock).mockResolvedValue({
      user_id: "user-123",
      photos: [],
      consents: {},
    });
    const fitSpy = jest.spyOn(fitProfileApi, "getProfile").mockResolvedValue({
      status: "PROFILE_INCOMPLETE",
      profile_id: "fp-1",
      schema_version: "1.0",
      preferred_unit: "CM",
      default_fit_preference: "REGULAR",
      measurements: [],
      category_preferences: [],
      category_readiness: {},
      consents: { fit_profile_storage: false, fit_recommendation_processing: false },
      version: 1,
    });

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

      const styleBtn = requireNode(
        tree.root.findAllByProps({
          accessibilityLabel: "Edit style and shopping preferences",
        }),
        "Edit style and shopping preferences",
      );
      await TestRenderer.act(async () => {
        (styleBtn.props.onPress as () => void)();
      });
      expect(mockPush).toHaveBeenCalledWith("/profile");
    } finally {
      fitSpy.mockRestore();
      await TestRenderer.act(async () => {
        tree?.unmount();
      });
      qc.clear();
    }
  });

  it("renders Cancelled status filter and indicator on LooksScreen", async () => {
    (api as jest.Mock).mockImplementation(async (path: string) => {
      if (path.startsWith("/tryon/jobs")) {
        return [
          {
            job_id: "job-cancelled-1",
            status: "cancelled",
            result_url: null,
            created_at: "2026-12-07T08:00:00Z",
          },
          {
            job_id: "job-done-1",
            status: "completed",
            result_url: "https://cdn.example.com/look.jpg",
            created_at: "2026-12-07T09:00:00Z",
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

      const textAll = collectText(tree.root);
      expect(textAll).toContain("CANCELLED");
      expect(textAll).toContain("COMPLETED");
      expect(textAll).toContain("⊘");

      const cancelledChip = requireNode(
        tree.root.findAll(
          (n) => typeof n.props.onPress === "function" && collectText(n).trim() === "Cancelled",
        ),
        "Cancelled filter chip",
      );
      await TestRenderer.act(async () => {
        (cancelledChip.props.onPress as () => void)();
      });

      const filteredText = collectText(tree.root);
      expect(filteredText).toContain("CANCELLED");
      expect(filteredText).not.toContain("COMPLETED");
    } finally {
      await TestRenderer.act(async () => {
        tree?.unmount();
      });
      qc.clear();
    }
  });

  it("shows dismissible error banner when removing a garment from ClosetScreen fails", async () => {
    (api as jest.Mock).mockImplementation(async (path: string, opts?: { method?: string }) => {
      if (path.startsWith("/wardrobe/items?") && (!opts || opts.method !== "DELETE")) {
        return [
          {
            item_id: "item-rm-1",
            user_id: "user-123",
            garment_id: "garment-1",
            snapshot_title: "Cotton Kurta",
            snapshot_price_minor: 149900,
            snapshot_currency: "INR",
            snapshot_image_key: "https://cdn.example.com/kurta.jpg",
            saved_at: "2026-12-07T08:00:00Z",
          },
        ];
      }
      if (path === "/wardrobe/items/item-rm-1" && opts?.method === "DELETE") {
        throw new Error("Could not remove item from server");
      }
      throw new Error(`Unexpected path: ${path}`);
    });

    const alertSpy = jest.spyOn(Alert, "alert").mockImplementation((_title, _msg, buttons) => {
      const destructive = buttons?.find((b) => b.style === "destructive");
      destructive?.onPress?.();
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

      const removeBtn = requireNode(
        tree.root.findAllByProps({ accessibilityLabel: "Remove from closet" }),
        "Remove from closet",
      );
      await TestRenderer.act(async () => {
        (removeBtn.props.onPress as () => void)();
      });
      await flushQueries();

      expect(collectText(tree.root)).toContain("Could not remove item from server");

      const dismissBtn = requireNode(
        tree.root.findAllByProps({ accessibilityLabel: "Dismiss remove error" }),
        "Dismiss remove error",
      );
      await TestRenderer.act(async () => {
        (dismissBtn.props.onPress as () => void)();
      });
      expect(collectText(tree.root)).not.toContain("Could not remove item from server");
    } finally {
      alertSpy.mockRestore();
      await TestRenderer.act(async () => {
        tree?.unmount();
      });
      qc.clear();
    }
  });
});
