import React from "react";
import VerifyScreen from "../app/(auth)/verify";
import { supabase } from "../src/lib/supabase";

const mockReplace = jest.fn();
let mockParams: { email?: string; mode?: string } = {};

jest.mock("expo-router", () => ({
  useRouter: () => ({ replace: mockReplace }),
  useLocalSearchParams: () => mockParams,
}));

jest.mock("react-i18next", () => ({
  useTranslation: () => ({
    t: (key: string, opts?: Record<string, unknown>) =>
      opts?.email
        ? `${key}:${String(opts.email)}`
        : opts?.seconds !== undefined
          ? `${key}:${String(opts.seconds)}`
          : key,
  }),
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

describe("Phase 13.16 VerifyScreen missing-email recovery", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockParams = {};
  });

  it("shows recovery screen and navigates back to sign-in when email param is missing", async () => {
    let renderer!: { root: TestNode; toJSON: () => unknown; unmount: () => void };
    await TestRenderer.act(async () => {
      renderer = TestRenderer.create(<VerifyScreen />);
    });

    const json = JSON.stringify(renderer.toJSON());
    expect(json).toContain("We could not find your email address");

    const backButton = renderer.root.findByProps({ accessibilityLabel: "dev.backToSignIn" });
    await TestRenderer.act(async () => {
      (backButton.props.onPress as () => void)();
    });

    expect(mockReplace).toHaveBeenCalledWith("/(auth)/sign-in");
    expect(supabase.auth.verifyOtp).not.toHaveBeenCalled();
    expect(supabase.auth.resend).not.toHaveBeenCalled();
    await TestRenderer.act(async () => {
      renderer.unmount();
    });
  });

  it("normalizes email casing/whitespace and provides Back to Sign In link", async () => {
    mockParams = { email: "  Shopper@Example.COM  " };
    (supabase.auth.verifyOtp as jest.Mock).mockResolvedValue({
      data: { session: { access_token: "tok" } },
      error: null,
    });

    let renderer!: { root: TestNode; toJSON: () => unknown; unmount: () => void };
    await TestRenderer.act(async () => {
      renderer = TestRenderer.create(<VerifyScreen />);
    });

    expect(JSON.stringify(renderer.toJSON())).toContain("shopper@example.com");

    const input = renderer.root.findByProps({ accessibilityLabel: "auth.codeLabel" });
    const verifyButton = renderer.root.findByProps({ accessibilityLabel: "auth.verifyButton" });
    await TestRenderer.act(async () => {
      (input.props.onChangeText as (v: string) => void)("123456");
    });
    await TestRenderer.act(async () => {
      (verifyButton.props.onPress as () => Promise<void>)();
    });

    expect(supabase.auth.verifyOtp).toHaveBeenCalledWith({
      email: "shopper@example.com",
      token: "123456",
      type: "email",
    });

    const backButton = renderer.root.findByProps({ accessibilityLabel: "dev.backToSignIn" });
    await TestRenderer.act(async () => {
      (backButton.props.onPress as () => void)();
    });
    expect(mockReplace).toHaveBeenCalledWith("/(auth)/sign-in");
    await TestRenderer.act(async () => {
      renderer.unmount();
    });
  });
});
