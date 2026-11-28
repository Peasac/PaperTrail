/**
 * Offline queue for the phone scanner (CLAUDE.md: localStorage queue, late syncs flagged).
 * Scans made without a connection wait here and are sent with queued_offline=true.
 */
import type { ScanInput } from "@/api/seals";

const KEY = "pt.scanQueue";
const DEVICE_KEY = "pt.device";
const MAX_PHOTO_CHARS = 1_500_000; // ~1.1 MB as a data URL; bigger photos are dropped from the queue

export interface QueuedScan extends Omit<ScanInput, "photo"> {
  photoDataUrl?: string;
  photoDropped?: boolean;
  queuedAt: string;
}

export function deviceId(): string {
  try {
    let id = localStorage.getItem(DEVICE_KEY);
    if (!id) {
      id = `phone-${Math.random().toString(36).slice(2, 8)}`;
      localStorage.setItem(DEVICE_KEY, id);
    }
    return id;
  } catch {
    return "phone-unknown";
  }
}

export function readQueue(): QueuedScan[] {
  try {
    return JSON.parse(localStorage.getItem(KEY) ?? "[]") as QueuedScan[];
  } catch {
    return [];
  }
}

function writeQueue(q: QueuedScan[]): void {
  try {
    localStorage.setItem(KEY, JSON.stringify(q));
  } catch {
    /* storage full or blocked: keep what we can */
  }
}

async function toDataUrl(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => resolve(String(r.result));
    r.onerror = () => reject(r.error);
    r.readAsDataURL(blob);
  });
}

export async function enqueue(scan: ScanInput): Promise<QueuedScan> {
  const { photo, ...rest } = scan;
  const item: QueuedScan = { ...rest, queued_offline: true, queuedAt: new Date().toISOString() };
  if (photo) {
    const url = await toDataUrl(photo);
    if (url.length <= MAX_PHOTO_CHARS) item.photoDataUrl = url;
    else item.photoDropped = true;
  }
  writeQueue([...readQueue(), item]);
  return item;
}

export function dequeue(index: number): void {
  const q = readQueue();
  q.splice(index, 1);
  writeQueue(q);
}

export async function queuedToInput(q: QueuedScan): Promise<ScanInput> {
  const { photoDataUrl, ...rest } = q;
  let photo: Blob | null = null;
  if (photoDataUrl) photo = dataUrlToBlob(photoDataUrl);
  return { ...rest, queued_offline: true, photo };
}

function dataUrlToBlob(url: string): Blob {
  const [head, data] = url.split(",");
  const mime = /data:(.*?);/.exec(head ?? "")?.[1] ?? "image/jpeg";
  const bin = atob(data ?? "");
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return new Blob([bytes], { type: mime });
}
