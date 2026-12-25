import React, { useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useLocalSearchParams, router } from "expo-router";
import { useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { useMe } from "../../src/api/hooks";
import { queryKeys } from "../../src/app-shell/queryKeys";
import { useAuthStore } from "../../src/features/auth/authStore";
import { rejectKey } from "../../src/lib/qualityReasons";
import { UploadError, prepareAndUploadPhoto } from "../../src/lib/upload";
import { PhotoInstructions } from "../../src/features/tryon/components/PhotoInstructions";
import { GalleryPicker } from "../../src/features/tryon/components/GalleryPicker";
import { PhotoPreview } from "../../src/features/tryon/components/PhotoPreview";
import { CameraCapture } from "../../src/features/tryon/CameraCapture";
import { validateLocalImage } from "../../src/features/tryon/imageValidation";
import { mapTryOnErrorCode } from "../../src/features/tryon/errors";
import { useStartTryOn } from "../../src/features/tryon/useTryOn";

export default function TryOnCaptureRoute() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const { garmentId } = useLocalSearchParams<{ garmentId?: string }>();
  const { data: me } = useMe(true);
  const startTryOn = useStartTryOn();

  const [mode, setMode] = useState<"instructions" | "camera" | "preview">(
    "instructions",
  );
  const [selectedUri, setSelectedUri] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handlePhotoSelected(uri: string) {
    setError(null);
    try {
      await validateLocalImage(uri);
      setSelectedUri(uri);
      setMode("preview");
    } catch (err) {
      const code = err instanceof Error ? err.message : undefined;
      setError(mapTryOnErrorCode(code));
      setMode("instructions");
    }
  }

  async function handleConfirm() {
    if (!selectedUri || uploading || startTryOn.isPending) return;
    const userId = me?.user_id || useAuthStore.getState().me?.user_id;
    if (!userId) {
      setError("Session expired. Please sign in again.");
      return;
    }

    setError(null);
    setUploading(true);
    try {
      const uploadRes = await prepareAndUploadPhoto(userId, selectedUri);
      if (uploadRes.status !== "accepted") {
        const rawReason = uploadRes.reason_code ?? uploadRes.reject_reason;
        setError(t(rejectKey(rawReason)));
        setSelectedUri(null);
        setMode("instructions");
        return;
      }

      await qc.invalidateQueries({ queryKey: queryKeys.derivedProfile(userId) });
      await qc.invalidateQueries({ queryKey: queryKeys.me(userId) });

      if (garmentId) {
        const job = await startTryOn.mutateAsync({
          garmentId,
          photoId: uploadRes.photo_id,
        });
        router.replace(`/tryon/${job.job_id}`);
      } else if (router.canGoBack()) {
        router.back();
      } else {
        router.replace("/settings");
      }
    } catch (err) {
      if (err instanceof UploadError) {
        setError(
          err.code ? mapTryOnErrorCode(err.code, err.message) : err.message,
        );
      } else {
        const code =
          typeof err === "object" && err !== null && "code" in err
            ? String((err as { code?: unknown }).code ?? "")
            : undefined;
        setError(mapTryOnErrorCode(code));
      }
    } finally {
      setUploading(false);
    }
  }

  if (mode === "camera") {
    return (
      <CameraCapture
        onCapture={(uri) => {
          void handlePhotoSelected(uri);
        }}
        onCancel={() => setMode("instructions")}
      />
    );
  }

  if (mode === "preview" && selectedUri) {
    return (
      <PhotoPreview
        uri={selectedUri}
        submitting={uploading || startTryOn.isPending}
        error={error}
        onRetake={() => {
          setError(null);
          setSelectedUri(null);
          setMode("instructions");
        }}
        onConfirm={() => {
          void handleConfirm();
        }}
      />
    );
  }

  return (
    <ScrollView contentContainerStyle={styles.container}>
      <PhotoInstructions />
      {error ? (
        <Text accessibilityRole="alert" style={styles.error}>
          {error}
        </Text>
      ) : null}
      <View style={styles.actions}>
        <Pressable
          onPress={() => setMode("camera")}
          accessibilityRole="button"
          style={styles.primaryButton}
        >
          <Text style={styles.primaryText}>Take a photo</Text>
        </Pressable>
        <GalleryPicker
          onSelected={(uri) => {
            void handlePhotoSelected(uri);
          }}
        />
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { paddingBottom: 32 },
  actions: { paddingHorizontal: 20, gap: 12 },
  error: { color: "#B42318", paddingHorizontal: 20, paddingBottom: 8 },
  primaryButton: {
    backgroundColor: "#111827",
    padding: 16,
    borderRadius: 12,
    alignItems: "center",
  },
  primaryText: { color: "#FFFFFF", fontWeight: "600" },
});
