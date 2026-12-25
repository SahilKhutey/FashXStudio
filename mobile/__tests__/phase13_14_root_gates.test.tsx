import React from "react";
import { Linking } from "react-native";
import RootLayout from "../app/_layout";
import { fetchRemoteConfig } from "../src/lib/config";
import { supabase } from "../src/lib/supabase";
import { useAuthStore } from "../src/features/auth/authStore";

const mockReplace = jest.fn();

jest.mock("expo-router", () => ({
  Slot: () => null,
  useRouter: () => ({ replace: (...args: unknown[]) => mockReplace(...args) }),
  useSegments: () => ["(auth)", "sign-in"],
}));

jest.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (k: string) => k }),
}));

jest.mock("../src/i18n", () => ({}));

jest.mock("../src/app-shell", () => ({
  AppProviders: ({ children }: { children: React.ReactNode }) => <>{children}</>,
}));

jest.mock("../src/api/hooks", () => ({
  useMe: () => ({ data: null }),
}));

jest.mock("../src/lib/token", () => ({
  getDevToken: () => null,
}));

jest.mock("../src/api/client", () => ({
  api: jest.fn(),
}));

jest.mock("../src/lib/supabase", () => ({
  supabase: {
    auth: {
      getSession: jest.fn(),
      onAuthStateChange: jest.fn(() => ({
        data: { subscription: { unsubscribe: jest.fn() } },
      })),
    },
  },
}));

jest.mock("../src/lib/config", () => ({
  fetchRemoteConfig: jest.fn(),
  compareVersions: (a: string, b: string) => {
    const p1 = a.split(".").map(Number);
    const p2 = b.split(".").map(Number);
    for (let i = 0; i < Math.max(p1.length, p2.length); i += 1) {
      const diff = (p1[i] ?? 0) - (p2[i] ?? 0);
      if (diff !== 0) return diff;
    }
    return 0;
  },
  getAppVersion: () => "0.1.0",
}));

type TestNode = {
  props: Record<string, unknown>;
  children?: Array<TestNode | string>;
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

async function flush() {
  for (let i = 0; i < 4; i += 1) {
    await TestRenderer.act(async () => {
      await new Promise<void>((resolve) => setTimeout(resolve, 0));
    });
  }
}

describe("Phase 13.14 RootLayout boot resilience & gate controls", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    useAuthStore.setState({
      isLoading: true,
      hasSession: false,
      session: null,
      me: null,
    } as never);
  });

  it("clears loading spinner even if supabase.auth.getSession throws on cold boot", async () => {
    (fetchRemoteConfig as jest.Mock).mockResolvedValue({
      min_app_version: "0.1.0",
      maintenance: false,
      tryon_supported_categories: [],
      flags: { tryon: true },
    });
    (supabase.auth.getSession as jest.Mock).mockRejectedValue(new Error("storage corrupt"));

    let tree!: { root: TestNode; unmount: () => void };
    try {
      await TestRenderer.act(async () => {
        tree = TestRenderer.create(<RootLayout />);
      });
      await flush();
      expect(useAuthStore.getState().isLoading).toBe(false);
      expect(useAuthStore.getState().hasSession).toBe(false);
    } finally {
      await TestRenderer.act(async () => {
        tree?.unmount();
      });
    }
  });

  it("allows retrying remote config from the maintenance gate", async () => {
    (supabase.auth.getSession as jest.Mock).mockResolvedValue({
      data: { session: null },
    });
    (fetchRemoteConfig as jest.Mock)
      .mockResolvedValueOnce({
        min_app_version: "0.1.0",
        maintenance: true,
        tryon_supported_categories: [],
        flags: { tryon: false },
      })
      .mockResolvedValueOnce({
        min_app_version: "0.1.0",
        maintenance: false,
        tryon_supported_categories: [],
        flags: { tryon: true },
      });

    let tree!: { root: TestNode; unmount: () => void };
    try {
      await TestRenderer.act(async () => {
        tree = TestRenderer.create(<RootLayout />);
      });
      await flush();

      const retryBtn = tree.root.findAllByProps({ accessibilityLabel: "common.retry" })[0];
      expect(retryBtn).toBeDefined();

      await TestRenderer.act(async () => {
        (retryBtn!.props.onPress as () => void)();
      });
      await flush();

      expect(fetchRemoteConfig).toHaveBeenCalledTimes(2);
      expect(tree.root.findAllByProps({ accessibilityLabel: "common.retry" }).length).toBe(0);
    } finally {
      await TestRenderer.act(async () => {
        tree?.unmount();
      });
    }
  });

  it("opens the app store when tapping the forced-update button", async () => {
    (supabase.auth.getSession as jest.Mock).mockResolvedValue({
      data: { session: null },
    });
    (fetchRemoteConfig as jest.Mock).mockResolvedValue({
      min_app_version: "1.0.0",
      maintenance: false,
      tryon_supported_categories: [],
      flags: { tryon: true },
    });
    const openSpy = jest.spyOn(Linking, "openURL").mockResolvedValue(true as never);

    let tree!: { root: TestNode; unmount: () => void };
    try {
      await TestRenderer.act(async () => {
        tree = TestRenderer.create(<RootLayout />);
      });
      await flush();

      const updateBtn = tree.root.findAllByProps({
        accessibilityLabel: "config.updateButton",
      })[0];
      expect(updateBtn).toBeDefined();

      await TestRenderer.act(async () => {
        (updateBtn!.props.onPress as () => void)();
      });
      expect(openSpy).toHaveBeenCalledTimes(1);
    } finally {
      openSpy.mockRestore();
      await TestRenderer.act(async () => {
        tree?.unmount();
      });
    }
  });
});
