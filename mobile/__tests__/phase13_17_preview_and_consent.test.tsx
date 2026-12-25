import React from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import TryOnCaptureRoute from "../app/tryon/capture";
import Consent from "../app/onboarding/consent";
import { UploadError, prepareAndUploadPhoto } from "../src/lib/upload";
import { api } from "../src/api/client";
import { useConfig } from "../src/api/hooks";

const mockReplace = jest.fn();
const mockPush = jest.fn();
const mockRefetchConfig = jest.fn();

jest.mock("expo-router", () => ({
  router: { replace: (...args: unknown[]) => mockReplace(...args), back: jest.fn(), canGoBack: () => false },
  useRouter: () => ({ push: mockPush, replace: mockReplace }),
  useLocalSearchParams: () => ({ garmentId: "garment-1" }),
}));

jest.mock("expo-web-browser", () => ({
  openBrowserAsync: jest.fn(async () => ({})),
}));

jest.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (k: string) => k }),
}));

jest.mock("../src/api/client", () => ({
  api: jest.fn(),
}));

jest.mock("../src/api/hooks", () => ({
  useConfig: jest.fn(),
  useMe: jest.fn(() => ({ data: { user_id: "user-123" } })),
  syncMeState: jest.fn(async () => undefined),
}));

jest.mock("../src/lib/upload", () => {
  const actual = jest.requireActual("../src/lib/upload");
  return {
    ...actual,
    prepareAndUploadPhoto: jest.fn(),
  };
});

jest.mock("../src/features/tryon/imageValidation", () => ({
  validateLocalImage: jest.fn(async () => undefined),
}));

jest.mock("../src/features/tryon/useTryOn", () => ({
  useStartTryOn: () => ({ isPending: false, mutateAsync: jest.fn() }),
}));

jest.mock("../src/features/tryon/components/GalleryPicker", () => ({
  GalleryPicker: ({ onSelected }: { onSelected: (uri: string) => void }) => {
    // eslint-disable-next-line @typescript-eslint/no-require-imports
    const RN = require("react-native");
    return (
      <RN.Pressable
        accessibilityRole="button"
        accessibilityLabel="Pick gallery photo"
        onPress={() => onSelected("file:///portrait.jpg")}
      />
    );
  },
}));

jest.mock("../src/features/tryon/CameraCapture", () => ({
  CameraCapture: () => null,
}));

type TestNode = {
  props: Record<string, unknown>;
  findByProps: (props: Record<string, unknown>) => TestNode;
  findAllByProps: (props: Record<string, unknown>) => TestNode[];
};

// eslint-disable-next-line @typescript-eslint/no-require-imports
const TestRenderer = require("react-test-renderer") as {
  create: (element: React.ReactElement) => {
    root: TestNode;
    toJSON: () => unknown;
    unmount: () => void;
  };
  act: (callback: () => void | Promise<void>) => Promise<void>;
};

describe("Phase 13.17 PhotoPreview error display & Consent resilience", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    (useConfig as jest.Mock).mockReturnValue({
      data: { consent_version: "v1", legal: { privacy_url: "https://example.com/privacy" } },
      isError: false,
      refetch: mockRefetchConfig,
    });
  });

  it("renders UploadError inside PhotoPreview instead of failing silently", async () => {
    (prepareAndUploadPhoto as jest.Mock).mockRejectedValue(
      new UploadError("Upload timed out. Please try again.", 0, { code: "upload_timeout" }),
    );
    const qc = new QueryClient({
      defaultOptions: {
        queries: { retry: false, gcTime: 0 },
        mutations: { retry: false, gcTime: 0 },
      },
    });

    let renderer!: { root: TestNode; toJSON: () => unknown; unmount: () => void };
    await TestRenderer.act(async () => {
      renderer = TestRenderer.create(
        <QueryClientProvider client={qc}>
          <TryOnCaptureRoute />
        </QueryClientProvider>,
      );
    });

    await TestRenderer.act(async () => {
      const pick = renderer.root.findByProps({ accessibilityLabel: "Pick gallery photo" });
      (pick.props.onPress as () => void)();
    });

    await TestRenderer.act(async () => {
      const buttons = renderer.root
        .findAllByProps({ accessibilityRole: "button" })
        .filter((b) => typeof b.props.onPress === "function");
      const confirm = buttons[buttons.length - 1];
      if (!confirm) throw new Error("Confirm button not found");
      (confirm.props.onPress as () => void)();
      await new Promise((resolve) => setTimeout(resolve, 0));
    });

    const json = JSON.stringify(renderer.toJSON());
    expect(json).toContain("Upload timed out. Please check your connection and try again.");

    await TestRenderer.act(async () => {
      renderer.unmount();
    });
    qc.clear();
  });

  it("shows config retry button and readable message on consent failure", async () => {
    (useConfig as jest.Mock).mockReturnValue({
      data: undefined,
      isError: true,
      refetch: mockRefetchConfig,
    });
    const qc = new QueryClient({
      defaultOptions: {
        queries: { retry: false, gcTime: 0 },
        mutations: { retry: false, gcTime: 0 },
      },
    });

    let renderer!: { root: TestNode; toJSON: () => unknown; unmount: () => void };
    await TestRenderer.act(async () => {
      renderer = TestRenderer.create(
        <QueryClientProvider client={qc}>
          <Consent />
        </QueryClientProvider>,
      );
    });

    expect(JSON.stringify(renderer.toJSON())).toContain("common.retry");
    await TestRenderer.act(async () => {
      const retryBtn = renderer.root
        .findAllByProps({ accessibilityRole: "button" })
        .find((n) => n.props.accessibilityState === undefined);
      (retryBtn!.props.onPress as () => void)();
    });
    expect(mockRefetchConfig).toHaveBeenCalledTimes(1);

    await TestRenderer.act(async () => {
      renderer.unmount();
    });

    // Now simulate consent submit API error (must NOT render "errors.[object Object]")
    (useConfig as jest.Mock).mockReturnValue({
      data: { consent_version: "v1" },
      isError: false,
      refetch: mockRefetchConfig,
    });
    (api as jest.Mock).mockRejectedValue({ code: "network_error" });

    await TestRenderer.act(async () => {
      renderer = TestRenderer.create(
        <QueryClientProvider client={qc}>
          <Consent />
        </QueryClientProvider>,
      );
    });

    await TestRenderer.act(async () => {
      const switches = renderer.root.findAllByProps({ accessibilityLabel: "consent.acceptTerms" });
      if (!switches[0]) throw new Error("Terms switch not found");
      (switches[0].props.onValueChange as (v: boolean) => void)(true);
      (renderer.root.findByProps({ accessibilityLabel: "consent.acceptBodyPhoto" }).props.onValueChange as (v: boolean) => void)(true);
      (renderer.root.findByProps({ accessibilityLabel: "consent.adult" }).props.onValueChange as (v: boolean) => void)(true);
    });

    await TestRenderer.act(async () => {
      const buttons = renderer.root
        .findAllByProps({ accessibilityRole: "button" })
        .filter((b) => typeof b.props.onPress === "function");
      const btn = buttons[0];
      if (!btn) throw new Error("Continue button not found");
      (btn.props.onPress as () => void)();
      await new Promise((resolve) => setTimeout(resolve, 0));
    });

    try {
      const errJson = JSON.stringify(renderer.toJSON());
      expect(errJson).not.toContain("[object Object]");
      expect(errJson).toContain("Unable to connect to the server");
    } finally {
      await TestRenderer.act(async () => {
        renderer.unmount();
      });
      qc.clear();
    }
  });
});
