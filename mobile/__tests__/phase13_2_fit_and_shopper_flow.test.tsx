import React from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { uploadPhoto } from "../src/lib/upload";
import { supabase } from "../src/lib/supabase";
import { getDevToken } from "../src/lib/token";
import { FitProfileScreen } from "../src/features/fit-profile/screens/FitProfileScreen";
import { fitProfileApi } from "../src/features/fit-profile/api/fitProfileApi";
import { useFitProfileStore } from "../src/features/fit-profile/store/fitProfileStore";
import GarmentDetailScreen from "../app/garment/[id]";
import TryOnCaptureRoute from "../app/tryon/capture";
import SettingsScreen from "../app/settings/index";
import FitProfileRoute from "../app/fit-profile/index";
import { useAuthStore } from "../src/features/auth/authStore";
import { useFitStore } from "../src/features/fit/store/fitStore";
import { api } from "../src/api/client";

const mockPush = jest.fn();
const mockReplace = jest.fn();
const mockBack = jest.fn();
const mockCanGoBack = jest.fn(() => true);
let mockParams: Record<string, string> = {};

const mockStartTryOn = jest.fn();
const mockSaveWardrobe = jest.fn();
const mockBuyMutate = jest.fn();
const mockGarmentDetail = jest.fn();
const mockDerivedProfile = jest.fn();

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
  getAccessToken: jest.fn().mockResolvedValue("expired-jwt"),
  getDevToken: jest.fn().mockReturnValue(null),
}));

jest.mock("../src/lib/supabase", () => ({
  supabase: {
    auth: {
      refreshSession: jest.fn(),
      signOut: jest.fn(),
    },
  },
}));

jest.mock("../src/api/client", () => ({
  api: jest.fn(),
  apiClient: jest.fn(),
}));

jest.mock("../src/features/catalog/hooks", () => ({
  useGarmentDetail: (...args: unknown[]) => mockGarmentDetail(...args),
}));

jest.mock("../src/features/tryon/useTryOn", () => ({
  useStartTryOn: () => ({
    mutateAsync: (...args: unknown[]) => mockStartTryOn(...args),
    isPending: false,
  }),
}));

jest.mock("../src/features/wardrobe/hooks", () => ({
  useSaveToWardrobe: () => ({
    mutate: (...args: unknown[]) => mockSaveWardrobe(...args),
    isPending: false,
  }),
}));

jest.mock("../src/features/commerce/useBuy", () => ({
  useBuy: () => ({
    mutate: (...args: unknown[]) => mockBuyMutate(...args),
    isPending: false,
  }),
}));

jest.mock("../src/features/tryon/imageValidation", () => ({
  validateLocalImage: jest.fn().mockResolvedValue(undefined),
}));

jest.mock("../src/api/hooks", () => {
  const actual = jest.requireActual("../src/api/hooks");
  return {
    ...actual,
    useDerivedProfile: (...args: unknown[]) => mockDerivedProfile(...args),
    useMe: () => ({
      data: {
        user_id: "user-123",
        roles: ["user"],
        onboarding: {
          complete: true,
          missing: [],
          consent_version_required: "2026.1",
          consented_version: "2026.1",
        },
      },
    }),
  };
});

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

function pressNode(node: TestNode): void {
  const handler = node.props.onPress as (() => void) | undefined;
  handler?.();
}

describe("Phase 13.2 Fit Intelligence, Upload Refresh & Shopper Flow", () => {
  beforeEach(async () => {
    jest.clearAllMocks();
    mockParams = {};
    mockCanGoBack.mockReturnValue(true);
    await TestRenderer.act(async () => {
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
      });
      useFitProfileStore.getState().clearProfile();
      useFitStore.getState().resetFitState();
    });
  });

  it("refreshes expired Supabase token once on 401 during uploadPhoto", async () => {
    const authHeadersSeen: string[] = [];
    let attempt = 0;

    class MockXHR {
      headers: Record<string, string> = {};
      upload: { onprogress?: (e: unknown) => void } = {};
      onload?: () => void;
      onerror?: () => void;
      status = 200;
      responseText = "";

      open() {}
      setRequestHeader(name: string, value: string) {
        this.headers[name] = value;
      }
      send() {
        attempt += 1;
        authHeadersSeen.push(this.headers.Authorization ?? "");
        if (attempt === 1) {
          this.status = 401;
          this.responseText = JSON.stringify({ error: { code: "unauthorized" } });
        } else {
          this.status = 200;
          this.responseText = JSON.stringify({
            photo_id: "photo-refreshed",
            user_id: "user-123",
            photo_type: "tryon_reference",
            status: "accepted",
          });
        }
        this.onload?.();
      }
    }

    const origXhr = (globalThis as Record<string, unknown>).XMLHttpRequest;
    (globalThis as Record<string, unknown>).XMLHttpRequest = MockXHR;
    (getDevToken as jest.Mock).mockReturnValue(null);
    (supabase.auth.refreshSession as jest.Mock).mockResolvedValue({
      data: { session: { access_token: "fresh-jwt" } },
      error: null,
    });

    try {
      const res = await uploadPhoto("user-123", "file:///tmp/prepared.jpg", jest.fn());
      expect(res.photo_id).toBe("photo-refreshed");
      expect(authHeadersSeen).toEqual(["Bearer expired-jwt", "Bearer fresh-jwt"]);
      expect(supabase.auth.refreshSession).toHaveBeenCalledTimes(1);
    } finally {
      (globalThis as Record<string, unknown>).XMLHttpRequest = origXhr;
    }
  });

  it("exposes FitProfileRoute wrapper and toggles both fit consents and preferred unit", async () => {
    const mockProfile = {
      status: "PROFILE_INCOMPLETE" as const,
      profile_id: "fp-1",
      schema_version: "1.0",
      preferred_unit: "CM" as const,
      default_fit_preference: "REGULAR" as const,
      measurements: [],
      category_preferences: [],
      category_readiness: {},
      consents: {
        fit_profile_storage: false,
        fit_recommendation_processing: false,
      },
      version: 1,
    };

    const getSpy = jest.spyOn(fitProfileApi, "getProfile").mockResolvedValue(mockProfile);
    const defsSpy = jest.spyOn(fitProfileApi, "getDefinitions").mockResolvedValue([]);
    const consentSpy = jest
      .spyOn(fitProfileApi, "updateConsent")
      .mockResolvedValue({ fit_profile_storage: true, fit_recommendation_processing: true });
    const prefSpy = jest
      .spyOn(fitProfileApi, "updateDefaultPreference")
      .mockResolvedValue({ ...mockProfile, preferred_unit: "IN" });

    expect(typeof FitProfileRoute).toBe("function");

    let tree!: { root: TestNode; unmount: () => void };
    await TestRenderer.act(async () => {
      tree = TestRenderer.create(<FitProfileScreen />);
    });
    await TestRenderer.act(async () => {});

    await TestRenderer.act(async () => {
      pressNode(findButtonByText(tree.root, "Grant storage consent"));
    });
    await TestRenderer.act(async () => {});
    expect(consentSpy).toHaveBeenCalledWith("fit_profile_storage", true, true);

    await TestRenderer.act(async () => {
      pressNode(findButtonByText(tree.root, "Grant size guidance consent"));
    });
    await TestRenderer.act(async () => {});
    expect(consentSpy).toHaveBeenCalledWith("fit_recommendation_processing", true, true);

    await TestRenderer.act(async () => {
      const unitBtn = tree.root.findAllByProps({ accessibilityLabel: "Preferred unit IN" })[0];
      if (unitBtn) pressNode(unitBtn);
    });
    await TestRenderer.act(async () => {});
    expect(prefSpy).toHaveBeenCalledWith("REGULAR", "IN");

    await TestRenderer.act(async () => {
      tree.unmount();
    });
    getSpy.mockRestore();
    defsSpy.mockRestore();
    consentSpy.mockRestore();
    prefSpy.mockRestore();
  });

  it("uploads standalone portrait in capture.tsx when opened without garmentId", async () => {
    class MockAcceptXHR {
      onload?: () => void;
      upload: { onprogress?: (e: unknown) => void } = {};
      status = 200;
      responseText = JSON.stringify({
        photo_id: "photo-standalone",
        user_id: "user-123",
        photo_type: "tryon_reference",
        status: "accepted",
      });
      open() {}
      setRequestHeader() {}
      send() {
        this.onload?.();
      }
    }

    const origXhr = (globalThis as Record<string, unknown>).XMLHttpRequest;
    (globalThis as Record<string, unknown>).XMLHttpRequest = MockAcceptXHR;

    const qc = new QueryClient({
      defaultOptions: { queries: { retry: false, gcTime: 0 }, mutations: { gcTime: 0 } },
    });
    const invSpy = jest.spyOn(qc, "invalidateQueries");
    let tree!: { root: TestNode; unmount: () => void };

    try {
      await TestRenderer.act(async () => {
        tree = TestRenderer.create(
          <QueryClientProvider client={qc}>
            <TryOnCaptureRoute />
          </QueryClientProvider>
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

      expect(mockStartTryOn).not.toHaveBeenCalled();
      expect(invSpy).toHaveBeenCalledWith({ queryKey: ["derivedProfile", "user-123"] });
      expect(invSpy).toHaveBeenCalledWith({ queryKey: ["me", "user-123"] });
      expect(mockBack).toHaveBeenCalled();
      await TestRenderer.act(async () => {
        tree.unmount();
      });
    } finally {
      qc.clear();
      (globalThis as unknown as { XMLHttpRequest: unknown }).XMLHttpRequest = origXhr;
    }
  });

  it("renders FitRecommendationCard, Save confirmation, and portrait recovery on GarmentDetailScreen", async () => {
    mockParams = { id: "garment-fit-1" };
    mockGarmentDetail.mockReturnValue({
      data: {
        id: "garment-fit-1",
        brand_name: "Studio Brand",
        title: "Linen Shirt",
        category: "shirts",
        gender: "unisex",
        price_minor: 199900,
        images: ["https://cdn.example.com/shirt.jpg"],
        sizes_in_stock: ["S", "M", "L"],
        tryon_supported: true,
        offers: [{ id: "offer-1", price_minor: 199900, currency: "INR", in_stock: true }],
      },
      isLoading: false,
      isError: false,
      refetch: jest.fn(),
    });

    (api as jest.Mock).mockResolvedValue({
      recommendation_id: "rec-fit-1",
      status: "INSUFFICIENT_INFORMATION",
      recommended_size: null,
      alternative_sizes: [],
      confidence: { score: "0.0", type: "INTERNAL_EVIDENCE_SCORE", display_to_shopper: false },
      reason_codes: ["MISSING_REQUIRED_MEASUREMENT"],
      missing_information: ["SHOPPER_MEASUREMENT_MISSING"],
      explanations: ["Add your chest measurement for shirts guidance."],
      explanation: "Add required measurements in your fit profile to compute a size recommendation.",
      evidence: { product_id: "garment-fit-1", evidence_items: [] },
      is_valid: true,
      fit_guaranteed: false,
      disclaimer_code: "SIZE_GUIDANCE_NOT_FIT_GUARANTEE",
      disclaimer: "Size guidance does not guarantee physical fit.",
      next_actions: ["Add chest measurement"],
      created_at: new Date().toISOString(),
    });

    mockSaveWardrobe.mockImplementation((_vars: unknown, opts?: { onSuccess?: () => void }) => {
      opts?.onSuccess?.();
    });
    mockStartTryOn.mockRejectedValue(
      new Error("User does not have an active portrait photo uploaded.")
    );

    const qc = new QueryClient({
      defaultOptions: { queries: { retry: false, gcTime: 0 }, mutations: { gcTime: 0 } },
    });
    let tree!: { root: TestNode; unmount: () => void };

    try {
      await TestRenderer.act(async () => {
        tree = TestRenderer.create(
          <QueryClientProvider client={qc}>
            <GarmentDetailScreen />
          </QueryClientProvider>
        );
      });
      await TestRenderer.act(async () => {});

      expect(api).toHaveBeenCalledWith(
        "/fit/recommendations",
        expect.objectContaining({
          method: "POST",
          body: JSON.stringify({
            product_id: "garment-fit-1",
            merchant_offer_id: "offer-1",
            category: "shirts",
          }),
        })
      );

      await TestRenderer.act(async () => {
        pressNode(findButtonByText(tree.root, "Complete Fit Profile"));
      });
      expect(mockPush).toHaveBeenCalledWith("/fit-profile");

      await TestRenderer.act(async () => {
        pressNode(findButtonByText(tree.root, "Save"));
      });
      expect(findButtonByText(tree.root, "Saved")).toBeTruthy();

      await TestRenderer.act(async () => {
        pressNode(findButtonByText(tree.root, "garment.tryonButton"));
      });
      await TestRenderer.act(async () => {});

      await TestRenderer.act(async () => {
        pressNode(findButtonByText(tree.root, "Capture Portrait"));
      });
      expect(mockPush).toHaveBeenCalledWith("/tryon/capture?garmentId=garment-fit-1");

      await TestRenderer.act(async () => {
        tree.unmount();
      });
    } finally {
      qc.clear();
    }
  });

  it("routes SettingsScreen portrait retake to /tryon/capture and exposes /fit-profile", async () => {
    mockDerivedProfile.mockReturnValue({
      data: {
        user_id: "user-123",
        consents: { body_photo: true, terms_and_privacy: true, measurements: true },
        photos: [{ id: "p-1", photo_type: "tryon_reference", status: "accepted", storage_key: "k" }],
      },
      isLoading: false,
    });
    jest.spyOn(fitProfileApi, "getProfile").mockResolvedValue({
      status: "PROFILE_READY",
      profile_id: "fp-1",
      schema_version: "1.0",
      preferred_unit: "CM",
      default_fit_preference: "REGULAR",
      measurements: [],
      category_preferences: [],
      category_readiness: {},
      consents: { fit_profile_storage: true, fit_recommendation_processing: true },
      version: 1,
    });

    const qc = new QueryClient({
      defaultOptions: { queries: { retry: false, gcTime: 0 }, mutations: { gcTime: 0 } },
    });
    let tree!: { root: TestNode; unmount: () => void };

    try {
      await TestRenderer.act(async () => {
        tree = TestRenderer.create(
          <QueryClientProvider client={qc}>
            <SettingsScreen />
          </QueryClientProvider>
        );
      });
      await TestRenderer.act(async () => {});

      await TestRenderer.act(async () => {
        pressNode(findButtonByText(tree.root, "Retake Portrait"));
      });
      expect(mockPush).toHaveBeenCalledWith("/tryon/capture");

      await TestRenderer.act(async () => {
        pressNode(findButtonByText(tree.root, "Manage Fit Profile"));
      });
      expect(mockPush).toHaveBeenCalledWith("/fit-profile");

      await TestRenderer.act(async () => {
        tree.unmount();
      });
    } finally {
      qc.clear();
    }
  });
});
