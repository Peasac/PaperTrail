/** Authenticated files (leak images, artifacts, PDFs) as object URLs. Owner: P3. */
import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { API_BASE, apiFetch } from "./client";

function strip(path: string) {
  return path.startsWith(API_BASE) ? path.slice(API_BASE.length) : path;
}

/** Object URL for an authenticated file; revoked when the path changes. */
export function useBlobUrl(path: string | null | undefined) {
  const q = useQuery({
    queryKey: ["blob", path],
    queryFn: () => apiFetch<Blob>(strip(path!)),
    enabled: !!path,
    staleTime: Infinity,
  });
  const [url, setUrl] = useState<string | null>(null);
  useEffect(() => {
    if (!q.data) {
      setUrl(null);
      return;
    }
    const u = URL.createObjectURL(q.data);
    setUrl(u);
    return () => URL.revokeObjectURL(u);
  }, [q.data]);
  return { url, isLoading: q.isLoading, error: q.error };
}

/** Fetch an authenticated PDF and open it in a new tab. */
export async function openPdf(path: string) {
  const win = window.open("", "_blank");
  let blob: Blob;
  try {
    blob = await apiFetch<Blob>(strip(path));
  } catch (err) {
    win?.close();
    throw err;
  }
  const url = URL.createObjectURL(blob);
  if (win) win.location.href = url;
  else window.location.href = url;
  window.setTimeout(() => URL.revokeObjectURL(url), 60_000);
}
