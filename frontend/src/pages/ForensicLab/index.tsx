/**
 * ForensicLab. Owner: P3. PLACEHOLDER: replace with the real screen.
 * Keep the bento shape from docs/DESIGN.md section 8 and use the shared components.
 */
import { PlaceholderPage } from "@/components/PlaceholderPage";

export default function ForensicLabPage() {
  return (
    <PlaceholderPage
      template="hub"
      contract="PLAN.md 4.7 (POST /leaks, GET /leaks/{id}, /attribution)"
      attribution
      tiles={{
        title: "Verdict for the selected leak",
        hero: "Helix scene: a paper sheet with a helix of variant positions; matched positions light up",
        card: "Ranked leads with per-layer contributions, always with the notice below",
        text: "Decoded booklet chain: booklet, envelope, centre, handlers",
        media: "Leak preview",
        body: "OCR text",
        cta: "Upload a leak, send to Phoenix, export evidence",
      }}
    />
  );
}
