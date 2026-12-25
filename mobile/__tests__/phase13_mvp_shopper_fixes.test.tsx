import React from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { ProductSearchResponseSchema } from "../src/features/catalog/catalog.schema";
import { prepareAndUploadPhoto } from "../src/lib/upload";
import { cleanupFiles } from "../src/lib/fileCleanup";
import { syncMeState } from "../src/api/hooks";
import { api } from "../src/api/client";
import { useAuthStore, UserMe } from "../src/features/auth/authStore";
import TryOnCaptureRoute from "../app/tryon/capture";
import VerifyScreen from "../app/(auth)/verify";
import { supabase } from "../src/lib/supabase";

const mockReplace = jest.fn();
const mockMutateAsync = jest.fn();
let mockSearchParams: Record<string, string> = {};

jest.mock("expo-router", () => ({
  router: { replace: (...args: unknown[]) => mockReplace(...args), push: jest.fn() },
  useRouter: () => ({ replace: (...args: unknown[]) => mockReplace(...args), push: jest.fn() }),
  useLocalSearchParams: () => mockSearchParams,
}));

jest.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (k: string) => k }),
}));

jest.mock("expo-image-manipulator", () => ({
  SaveFormat: { JPEG: "jpeg" },
  manipulateAsync: jest.fn(async () => ({ uri: "file:///tmp/prepared.jpg" })),
}));

jest.mock("expo-image-picker", () => ({
  launchImageLibraryAsync: jest.fn(async () => ({
    canceled: false,
    assets: [{ uri: "file:///tmp/picked.jpg" }],
  })),
}));

jest.mock("expo-camera", () => ({
  CameraView: "CameraView",
  useCameraPermissions: () => [{ granted: true }, jest.fn()],
}));

jest.mock("../src/lib/fileCleanup", () => ({
  cleanupFiles: jest.fn().mockResolvedValue(undefined),
  cleanupFile: jest.fn().mockResolvedValue(true),
}));

jest.mock("../src/lib/token", () => ({
  getAccessToken: jest.fn().mockResolvedValue("jwt-tok"),
  getDevToken: jest.fn().mockReturnValue(null),
}));

jest.mock("../src/api/client", () => ({
  api: jest.fn(),
  apiClient: jest.fn(),
}));

jest.mock("../src/features/tryon/useTryOn", () => ({
  useStartTryOn: () => ({
    mutateAsync: (...args: unknown[]) => mockMutateAsync(...args),
    isPending: false,
  }),
}));

jest.mock("../src/features/tryon/imageValidation", () => ({
  validateLocalImage: jest.fn().mockResolvedValue(undefined),
}));

jest.mock("../src/lib/supabase", () => ({
  supabase: {
    auth: {
      verifyOtp: jest.fn(),
      resend: jest.fn(),
      signInWithOtp: jest.fn(),
    },
  },
}));

type TestNode = {
  props: Record<string, unknown>;
  children?: Array<TestNode | string>;
  findAll: (predicate: (node: TestNode) => boolean) => TestNode[];
  findByProps: (props: Record<string, unknown>) => TestNode;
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

function hasTextDescendant(node: TestNode, label: string): boolean {
  for (const child of node.children ?? []) {
    if (typeof child === "string") {
      if (child.includes(label)) return true;
    } else if (hasTextDescendant(child, label)) {
      return true;
    }
  }
  return false;
}

function findButtonByText(root: TestNode, label: string): TestNode {
  const buttons = root.findAllByProps({ accessibilityRole: "button" });
  const match = buttons.find((btn) => hasTextDescendant(btn, label));
  if (!match) {
    throw new Error(`Button containing '${label}' not found`);
  }
  return match;
}

describe("Phase 13.1 mobile shopper journey fixes", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockSearchParams = {};
  });

  it("preserves and defaults tryon_supported in ProductSearchResponseSchema", () => {
    const parsed = ProductSearchResponseSchema.parse({
      search_id: "srch-1",
      query: "shirt",
      items: [
        {
          product_id: "g-1",
          merchant_product_id: "mp-1",
          title: "Eligible Shirt",
          brand: { id: null, name: "FashX" },
          price: { amount: 1499, currency: "INR" },
          availability: "IN_STOCK",
          matched_attributes: [],
          primary_image_url: null,
          tryon_supported: true,
        },
        {
          product_id: "g-2",
          merchant_product_id: "mp-2",
          title: "Default Shirt",
          brand: { id: null, name: "FashX" },
          price: { amount: 999, currency: "INR" },
          availability: "IN_STOCK",
          matched_attributes: [],
          primary_image_url: null,
        },
      ],
    });
    expect(parsed.items[0]?.tryon_supported).toBe(true);
    expect(parsed.items[1]?.tryon_supported).toBe(false);
  });

  it("syncMeState updates authStore and React Query cache", async () => {
    const mePayload: UserMe = {
      user_id: "usr-sync-1",
      roles: ["user"],
      onboarding: {
        complete: false,
        missing: ["style_quiz"],
        consent_version_required: "2026-01",
        consented_version: "2026-01",
      },
    };
    (api as jest.Mock).mockResolvedValueOnce(mePayload);
    const qc = new QueryClient({
      defaultOptions: { queries: { retry: false, gcTime: 0 } },
    });
    const invalidateSpy = jest.spyOn(qc, "invalidateQueries");

    await syncMeState(qc);

    expect(api).toHaveBeenCalledWith("/me");
    expect(qc.getQueryData(["me"])).toEqual(mePayload);
    expect(useAuthStore.getState().me).toEqual(mePayload);
    expect(invalidateSpy).toHaveBeenCalledWith({ queryKey: ["me"] });
    qc.clear();
  });

  it("TryOnCaptureRoute uploads selected photo and passes photoId to startTryOn", async () => {
    mockSearchParams = { garmentId: "g-tryon-1" };
    const mePayload: UserMe = {
      user_id: "usr-cap-1",
      roles: ["user"],
      onboarding: {
        complete: true,
        missing: [],
        consent_version_required: "2026-01",
        consented_version: "2026-01",
      },
    };
    useAuthStore.getState().setHasSession(true);
    useAuthStore.getState().setMe(mePayload);
    (api as jest.Mock).mockResolvedValue(mePayload);

    const fakeXhr = {
      open: jest.fn(),
      setRequestHeader: jest.fn(),
      send: jest.fn(function (this: { status: number; responseText: string; onload?: () => void }) {
        this.status = 200;
        this.responseText = JSON.stringify({
          photo_id: "photo-uploaded-1",
          user_id: "usr-cap-1",
          photo_type: "tryon_reference",
          status: "accepted",
        });
        this.onload?.();
      }),
      upload: {} as { onprogress?: (e: unknown) => void },
    };
    const origXhr = globalThis.XMLHttpRequest;
    (globalThis as unknown as { XMLHttpRequest: unknown }).XMLHttpRequest = jest.fn(() => fakeXhr);

    mockMutateAsync.mockResolvedValueOnce({ job_id: "job-777" });

    const qc = new QueryClient({
      defaultOptions: { queries: { retry: false, gcTime: 0 } },
    });
    try {
      let tree!: ReturnType<typeof TestRenderer.create>;
      await TestRenderer.act(async () => {
        tree = TestRenderer.create(
          <QueryClientProvider client={qc}>
            <TryOnCaptureRoute />
          </QueryClientProvider>,
        );
      });

      const galleryBtn = findButtonByText(tree.root, "Choose from gallery");
      await TestRenderer.act(async () => {
        await (galleryBtn.props.onPress as () => Promise<void>)();
      });

      const confirmBtn = findButtonByText(tree.root, "Confirm & start try-on");
      await TestRenderer.act(async () => {
        await (confirmBtn.props.onPress as () => Promise<void>)();
      });

      expect(fakeXhr.open).toHaveBeenCalledWith(
        "POST",
        expect.stringContaining("/api/v1/profile/usr-cap-1/photos"),
      );
      expect(mockMutateAsync).toHaveBeenCalledWith({
        garmentId: "g-tryon-1",
        photoId: "photo-uploaded-1",
      });
      expect(mockReplace).toHaveBeenCalledWith("/tryon/job-777");
      expect(cleanupFiles).toHaveBeenCalledWith(["file:///tmp/picked.jpg", "file:///tmp/prepared.jpg"]);
      await TestRenderer.act(async () => {
        tree.unmount();
      });
    } finally {
      qc.clear();
      (globalThis as unknown as { XMLHttpRequest: unknown }).XMLHttpRequest = origXhr;
    }

    // Verify cleanupFiles also runs on upload failure
    const origXhr2 = globalThis.XMLHttpRequest;
    (globalThis as unknown as { XMLHttpRequest: unknown }).XMLHttpRequest = jest.fn(() => ({
      open: jest.fn(),
      setRequestHeader: jest.fn(),
      send: jest.fn(function (this: { onerror?: () => void }) {
        this.onerror?.();
      }),
      upload: {},
    }));
    await expect(prepareAndUploadPhoto("usr-cap-1", "file:///tmp/raw.jpg")).rejects.toThrow();
    expect(cleanupFiles).toHaveBeenCalledWith(["file:///tmp/raw.jpg", "file:///tmp/prepared.jpg"]);
    (globalThis as unknown as { XMLHttpRequest: unknown }).XMLHttpRequest = origXhr2;
  });

  it("VerifyScreen uses signup verification when mode=signup and email OTP otherwise", async () => {
    mockSearchParams = { email: "newuser@example.com", mode: "signup" };
    (supabase.auth.verifyOtp as jest.Mock).mockResolvedValueOnce({
      data: { session: { access_token: "tok" } },
      error: null,
    });

    let tree!: ReturnType<typeof TestRenderer.create>;
    await TestRenderer.act(async () => {
      tree = TestRenderer.create(<VerifyScreen />);
    });

    const input = tree.root.findByProps({ accessibilityLabel: "auth.codeLabel" });
    await TestRenderer.act(async () => {
      (input.props.onChangeText as (v: string) => void)("123456");
    });

    const verifyBtn = tree.root.findByProps({ accessibilityLabel: "auth.verifyButton" });
    await TestRenderer.act(async () => {
      await (verifyBtn.props.onPress as () => Promise<void>)();
    });

    expect(supabase.auth.verifyOtp).toHaveBeenCalledWith({
      email: "newuser@example.com",
      token: "123456",
      type: "signup",
    });
    await TestRenderer.act(async () => {
      tree.unmount();
    });

    mockSearchParams = { email: "otp@example.com" };
    (supabase.auth.verifyOtp as jest.Mock).mockResolvedValueOnce({
      data: { session: { access_token: "tok-2" } },
      error: null,
    });
    let otpTree!: ReturnType<typeof TestRenderer.create>;
    await TestRenderer.act(async () => {
      otpTree = TestRenderer.create(<VerifyScreen />);
    });
    const otpInput = otpTree.root.findByProps({ accessibilityLabel: "auth.codeLabel" });
    await TestRenderer.act(async () => {
      (otpInput.props.onChangeText as (v: string) => void)("654321");
    });
    const otpBtn = otpTree.root.findByProps({ accessibilityLabel: "auth.verifyButton" });
    await TestRenderer.act(async () => {
      await (otpBtn.props.onPress as () => Promise<void>)();
    });

    expect(supabase.auth.verifyOtp).toHaveBeenLastCalledWith({
      email: "otp@example.com",
      token: "654321",
      type: "email",
    });
    await TestRenderer.act(async () => {
      otpTree.unmount();
    });
  });
});
