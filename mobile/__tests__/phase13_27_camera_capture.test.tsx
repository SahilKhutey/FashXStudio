import React from "react";
import { Linking } from "react-native";
import { CameraCapture } from "../src/features/tryon/CameraCapture";

const mockTakePictureAsync = jest.fn();
const mockRequestPermission = jest.fn();
let mockPermissionState: { granted: boolean; canAskAgain: boolean } | null = {
  granted: true,
  canAskAgain: true,
};

jest.mock("../src/services/camera.service", () => {
  // eslint-disable-next-line @typescript-eslint/no-require-imports
  const ReactMod = require("react");
  // eslint-disable-next-line @typescript-eslint/no-require-imports
  const RN = require("react-native");
  return {
    CameraView: ReactMod.forwardRef(function MockCameraView(
      props: Record<string, unknown>,
      ref: React.Ref<{ takePictureAsync: typeof mockTakePictureAsync }>,
    ) {
      ReactMod.useImperativeHandle(ref, () => ({
        takePictureAsync: mockTakePictureAsync,
      }));
      return <RN.View {...props} />;
    }),
    useCameraPermissions: () => [mockPermissionState, mockRequestPermission],
    toPermissionState: (perm: { granted: boolean; canAskAgain: boolean } | null) => {
      if (!perm) return "UNKNOWN";
      if (perm.granted) return "GRANTED";
      return perm.canAskAgain ? "DENIED" : "BLOCKED";
    },
  };
});

type TestNode = {
  props: Record<string, unknown>;
  findAll: (predicate: (node: TestNode) => boolean) => TestNode[];
};

function findPrimaryPressHandler(root: TestNode, label: string): () => void {
  const matches = root.findAll((node) => typeof node.props.onPress === "function");
  const first = matches[0];
  if (!first) {
    throw new Error(`${label} missing`);
  }
  return first.props.onPress as () => void;
}

// eslint-disable-next-line @typescript-eslint/no-require-imports
const TestRenderer = require("react-test-renderer") as {
  create: (element: React.ReactElement) => {
    root: TestNode;
    toJSON: () => unknown;
    unmount: () => void;
  };
  act: (callback: () => void | Promise<void>) => Promise<void>;
};

describe("Phase 13.27 CameraCapture error feedback", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockPermissionState = { granted: true, canAskAgain: true };
  });

  it("shows an error when takePictureAsync resolves without a photo uri", async () => {
    mockTakePictureAsync.mockResolvedValue({});
    const onCapture = jest.fn();

    let renderer!: { root: TestNode; toJSON: () => unknown; unmount: () => void };
    await TestRenderer.act(async () => {
      renderer = TestRenderer.create(<CameraCapture onCapture={onCapture} />);
    });

    try {
      const onPress = findPrimaryPressHandler(renderer.root, "Capture button");

      await TestRenderer.act(async () => {
        onPress();
        await new Promise((resolve) => setTimeout(resolve, 0));
      });

      expect(onCapture).not.toHaveBeenCalled();
      expect(JSON.stringify(renderer.toJSON())).toContain(
        "Unable to capture photo. Please try again.",
      );
    } finally {
      await TestRenderer.act(async () => {
        renderer.unmount();
      });
    }
  });

  it("shows an error when Linking.openSettings fails in BLOCKED state", async () => {
    mockPermissionState = { granted: false, canAskAgain: false };
    const openSpy = jest
      .spyOn(Linking, "openSettings")
      .mockRejectedValue(new Error("settings unavailable"));

    let renderer!: { root: TestNode; toJSON: () => unknown; unmount: () => void };
    await TestRenderer.act(async () => {
      renderer = TestRenderer.create(<CameraCapture onCapture={jest.fn()} />);
    });

    try {
      const onPress = findPrimaryPressHandler(renderer.root, "Open settings button");

      await TestRenderer.act(async () => {
        onPress();
        await new Promise((resolve) => setTimeout(resolve, 0));
      });

      expect(openSpy).toHaveBeenCalledTimes(1);
      expect(JSON.stringify(renderer.toJSON())).toContain(
        "Unable to open system settings. Please enable camera access manually.",
      );
    } finally {
      openSpy.mockRestore();
      await TestRenderer.act(async () => {
        renderer.unmount();
      });
    }
  });

  it("shows an error when requestPermission fails in DENIED state", async () => {
    mockPermissionState = { granted: false, canAskAgain: true };
    mockRequestPermission.mockRejectedValue(new Error("prompt failed"));

    let renderer!: { root: TestNode; toJSON: () => unknown; unmount: () => void };
    await TestRenderer.act(async () => {
      renderer = TestRenderer.create(<CameraCapture onCapture={jest.fn()} />);
    });

    try {
      const onPress = findPrimaryPressHandler(renderer.root, "Allow camera button");

      await TestRenderer.act(async () => {
        onPress();
        await new Promise((resolve) => setTimeout(resolve, 0));
      });

      expect(mockRequestPermission).toHaveBeenCalledTimes(1);
      expect(JSON.stringify(renderer.toJSON())).toContain(
        "Unable to request camera permission. Please try again.",
      );
    } finally {
      await TestRenderer.act(async () => {
        renderer.unmount();
      });
    }
  });
});
