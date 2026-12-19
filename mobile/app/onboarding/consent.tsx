import { useState } from "react";
import { View, Text, Switch, Pressable, ScrollView, StyleSheet } from "react-native";
import { useTranslation } from "react-i18next";
import * as WebBrowser from "expo-web-browser";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "expo-router";
import { api } from "../../src/api/client";
import { useConfig, useMe, syncMeState } from "../../src/api/hooks";
import { useAuthStore } from "../../src/features/auth/authStore";
import { getErrorMessage } from "../../src/lib/errors";

export default function Consent() {
  const router = useRouter();
  const { t } = useTranslation();
  const qc = useQueryClient();
  const { data: cfg, isError: isConfigError, refetch: refetchConfig } = useConfig();
  const { data: me } = useMe(true);
  const [terms, setTerms] = useState(false);
  const [photo, setPhoto] = useState(false);
  const [adult, setAdult] = useState(false);
  const [blocked, setBlocked] = useState(false);
  const [linkError, setLinkError] = useState<string | null>(null);

  const grant = useMutation({
    mutationFn: async () => {
      const userId = me?.user_id || useAuthStore.getState().me?.user_id;
      if (!userId) {
        const err = new Error("User session not found") as Error & { code?: string };
        err.code = "unauthorized";
        throw err;
      }
      if (!cfg?.consent_version) {
        const err = new Error("Consent configuration unavailable") as Error & { code?: string };
        err.code = "network_error";
        throw err;
      }
      return api(`/profile/${userId}/consent`, {
        method: "POST",
        body: JSON.stringify({
          consent_version: cfg.consent_version,
          accepts_terms: terms,
          accepts_body_photo: photo,
          is_18_or_older: adult,
        }),
      });
    },
    onSuccess: async () => {
      await syncMeState(qc);
      router.push("/onboarding/profile");
    },
    onError: (e: any) => {
      if (e?.code === "age_requirement") {
        setBlocked(true);
      } else if (e?.code === "consent_version_outdated") {
        qc.invalidateQueries({ queryKey: ["config"] });
      }
    },
  });

  if (blocked) {
    return (
      <View style={styles.blockedContainer}>
        <Text style={styles.blockedTitle} accessibilityRole="header">
          {t("consent.adultsOnlyTitle")}
        </Text>
        <Text style={styles.blockedBody}>{t("consent.adultsOnlyBody")}</Text>
      </View>
    );
  }

  const ready = terms && photo && adult && Boolean(cfg?.consent_version) && !grant.isPending;

  const row = (label: string, v: boolean, set: (b: boolean) => void) => (
    <View style={styles.row}>
      <Switch value={v} onValueChange={set} accessibilityLabel={label} />
      <Text style={styles.rowLabel}>{label}</Text>
    </View>
  );

  return (
    <ScrollView contentContainerStyle={styles.container}>
      <Text style={styles.title} accessibilityRole="header">
        {t("consent.title")}
      </Text>
      <Text style={styles.summary}>{t("consent.summary")}</Text>

      {Boolean(cfg?.legal?.privacy_url) && (
        <Pressable
          accessibilityRole="link"
          onPress={() => {
            if (!cfg?.legal?.privacy_url) return;
            setLinkError(null);
            void WebBrowser.openBrowserAsync(cfg.legal.privacy_url).catch(() => {
              setLinkError("Could not open privacy policy. Please try again.");
            });
          }}
          style={styles.linkButton}
        >
          <Text style={styles.linkText}>{t("consent.readPolicy")}</Text>
        </Pressable>
      )}

      {linkError ? (
        <Text style={styles.errorText} accessibilityRole="alert">
          {linkError}
        </Text>
      ) : null}

      {isConfigError && !cfg?.consent_version ? (
        <View style={styles.configErrorBox} accessibilityRole="alert">
          <Text style={styles.errorText}>{t("common.networkError")}</Text>
          <Pressable
            accessibilityRole="button"
            onPress={() => {
              void refetchConfig();
            }}
            style={styles.retryButton}
          >
            <Text style={styles.retryText}>{t("common.retry")}</Text>
          </Pressable>
        </View>
      ) : null}

      <View style={styles.switchGroup}>
        {row(t("consent.acceptTerms"), terms, setTerms)}
        {row(t("consent.acceptBodyPhoto"), photo, setPhoto)}
        {row(t("consent.adult"), adult, setAdult)}
      </View>

      {grant.isError && !blocked && (
        <Text style={styles.errorText} accessibilityRole="alert" accessibilityLiveRegion="polite">
          {(() => {
            const errCode =
              typeof grant.error === "object" &&
              grant.error !== null &&
              "code" in grant.error &&
              typeof (grant.error as { code?: unknown }).code === "string"
                ? (grant.error as { code: string }).code
                : "generic";
            return getErrorMessage(errCode);
          })()}
        </Text>
      )}

      <Pressable
        accessibilityRole="button"
        accessibilityState={{ disabled: !ready }}
        disabled={!ready}
        onPress={() => grant.mutate()}
        style={[styles.continueButton, !ready && styles.buttonDisabled]}
      >
        <Text style={styles.continueText}>{t("common.continue")}</Text>
      </Pressable>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: {
    padding: 24,
    backgroundColor: "#FFFFFF",
    flexGrow: 1,
    justifyContent: "center",
  },
  title: {
    fontSize: 24,
    fontWeight: "700",
    color: "#111827",
    marginBottom: 8,
  },
  summary: {
    fontSize: 15,
    color: "#4B5563",
    lineHeight: 22,
    marginBottom: 16,
  },
  linkButton: {
    marginBottom: 20,
  },
  linkText: {
    color: "#4F46E5",
    fontSize: 14,
    fontWeight: "600",
    textDecorationLine: "underline",
  },
  switchGroup: {
    marginVertical: 12,
  },
  row: {
    flexDirection: "row",
    alignItems: "center",
    paddingVertical: 12,
    borderBottomWidth: 1,
    borderBottomColor: "#F3F4F6",
  },
  rowLabel: {
    flex: 1,
    marginLeft: 12,
    fontSize: 14,
    color: "#1F2937",
    lineHeight: 20,
  },
  continueButton: {
    backgroundColor: "#4F46E5",
    paddingVertical: 14,
    borderRadius: 8,
    alignItems: "center",
    marginTop: 28,
  },
  buttonDisabled: {
    opacity: 0.5,
  },
  continueText: {
    color: "#FFFFFF",
    fontSize: 16,
    fontWeight: "600",
  },
  errorText: {
    color: "#DC2626",
    fontSize: 14,
    marginTop: 12,
  },
  configErrorBox: {
    backgroundColor: "#FEF2F2",
    borderColor: "#FCA5A5",
    borderWidth: 1,
    borderRadius: 8,
    padding: 12,
    marginBottom: 12,
    gap: 8,
  },
  retryButton: {
    alignSelf: "flex-start",
    paddingVertical: 6,
    paddingHorizontal: 12,
    borderRadius: 6,
    borderWidth: 1,
    borderColor: "#B91C1C",
  },
  retryText: {
    color: "#B91C1C",
    fontSize: 13,
    fontWeight: "600",
  },
  blockedContainer: {
    flex: 1,
    justifyContent: "center",
    alignItems: "center",
    padding: 24,
    backgroundColor: "#FEF2F2",
  },
  blockedTitle: {
    fontSize: 22,
    fontWeight: "700",
    color: "#991B1B",
    marginBottom: 12,
    textAlign: "center",
  },
  blockedBody: {
    fontSize: 15,
    color: "#7F1D1D",
    textAlign: "center",
    lineHeight: 22,
  },
});
