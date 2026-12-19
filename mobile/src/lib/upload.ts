import { manipulateAsync, SaveFormat } from "expo-image-manipulator";
import { cleanupFiles } from "./fileCleanup";
import { supabase } from "./supabase";
import { getAccessToken, getDevToken } from "./token";
import { env } from "./env";

const FIELD = "file";

export interface UploadPhotoResult {
  photo_id: string;
  user_id: string;
  photo_type: string;
  status: "accepted" | "rejected";
  storage_key?: string | null;
  reject_reason?: string | null;
  reason_code?: string | null;
  skin_tone?: Record<string, any> | null;
}

export async function prepareAndUploadPhoto(
  userId: string,
  rawUri: string,
  onProgress: (p: number) => void = () => {}
): Promise<UploadPhotoResult> {
  let preparedUri: string | null = null;
  try {
    const manip = await manipulateAsync(
      rawUri,
      [{ resize: { width: 2048 } }],
      { compress: 0.9, format: SaveFormat.JPEG }
    );
    preparedUri = manip.uri;
    return await uploadPhoto(userId, preparedUri, onProgress);
  } finally {
    await cleanupFiles([rawUri, preparedUri]);
  }
}

export class UploadError extends Error {
  status: number;
  code?: string;
  reject_reason?: string;
  reason?: string;

  constructor(
    message: string,
    status: number,
    meta?: { code?: string; reject_reason?: string; reason?: string },
  ) {
    super(message);
    this.name = "UploadError";
    this.status = status;
    this.code = meta?.code;
    this.reject_reason = meta?.reject_reason;
    this.reason = meta?.reason;
  }
}

function toUploadError(status: number, body: unknown): UploadError {
  const errObj =
    typeof body === "object" && body !== null
      ? ((body as { error?: unknown }).error ?? body)
      : undefined;
  const rec =
    typeof errObj === "object" && errObj !== null
      ? (errObj as Record<string, unknown>)
      : {};
  const msg =
    typeof rec.message === "string" && rec.message.trim()
      ? rec.message
      : typeof rec.detail === "string" && rec.detail.trim()
        ? rec.detail
        : `Photo upload failed (HTTP ${status}).`;
  return new UploadError(msg, status, {
    code: typeof rec.code === "string" ? rec.code : undefined,
    reject_reason: typeof rec.reject_reason === "string" ? rec.reject_reason : undefined,
    reason: typeof rec.reason === "string" ? rec.reason : undefined,
  });
}

function sendUploadOnce(
  userId: string,
  uri: string,
  token: string | null | undefined,
  onProgress: (p: number) => void
): Promise<{ status: number; body: any }> {
  const form = new FormData();
  form.append(FIELD, {
    uri,
    name: "photo.jpg",
    type: "image/jpeg",
  } as any);

  const base = env.apiUrl.replace(/\/+$/, "");

  return new Promise((resolve, reject) => {
    const x = new XMLHttpRequest();
    x.timeout = 45_000;
    x.open("POST", `${base}/api/v1/profile/${encodeURIComponent(userId)}/photos`);
    if (token) {
      x.setRequestHeader("Authorization", `Bearer ${token}`);
    }
    x.upload.onprogress = (e) => {
      if (e.lengthComputable) {
        onProgress(e.loaded / e.total);
      }
    };
    x.onload = () => {
      let body: any = {};
      try {
        body = JSON.parse(x.responseText);
      } catch {
        body = {};
      }
      resolve({ status: x.status, body });
    };
    x.onerror = () => {
      reject(new UploadError("Network error during upload", 0, { code: "network_error" }));
    };
    x.ontimeout = () => {
      reject(new UploadError("Upload timed out. Please try again.", 0, { code: "upload_timeout" }));
    };
    x.onabort = () => {
      reject(new UploadError("Upload was cancelled.", 0, { code: "upload_aborted" }));
    };
    x.send(form);
  });
}

export async function uploadPhoto(
  userId: string,
  uri: string,
  onProgress: (p: number) => void
): Promise<UploadPhotoResult> {
  const token = await getAccessToken();
  const first = await sendUploadOnce(userId, uri, token, onProgress);

  if (first.status >= 200 && first.status < 300) {
    return first.body as UploadPhotoResult;
  }

  const devToken = typeof getDevToken === "function" ? getDevToken() : null;
  if (first.status === 401 && !devToken) {
    const { data, error: refreshError } = await supabase.auth.refreshSession();
    if (!refreshError && data.session?.access_token) {
      const retry = await sendUploadOnce(
        userId,
        uri,
        data.session.access_token,
        onProgress
      );
      if (retry.status >= 200 && retry.status < 300) {
        return retry.body as UploadPhotoResult;
      }
      throw toUploadError(retry.status, retry.body);
    }
    await supabase.auth.signOut();
  }

  throw toUploadError(first.status, first.body);
}
