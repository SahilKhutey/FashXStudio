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

  return new Promise((resolve, reject) => {
    const x = new XMLHttpRequest();
    x.open("POST", `${env.apiUrl}/api/v1/profile/${userId}/photos`);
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
      reject(new Error("Network error during upload"));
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
      throw retry.body?.error || retry.body;
    }
    await supabase.auth.signOut();
  }

  throw first.body?.error || first.body;
}
