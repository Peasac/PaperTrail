import { useEngines, type Engines } from "@/api/redteam";

/** "Matching: local text model · OCR: Tesseract (English + Hindi)", with details on hover. */
export function EngineLine({ engines }: { engines?: Engines | null }) {
  const live = useEngines();
  const e = engines ?? live.data;
  if (!e) return null;
  return (
    <p className="text-xs text-umber">
      <span title={e.matching.detail}>{e.matching.label}</span> ·{" "}
      <span title={e.ocr.detail}>{e.ocr.label}</span>
    </p>
  );
}
