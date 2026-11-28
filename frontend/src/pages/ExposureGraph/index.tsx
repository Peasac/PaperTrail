/**
 * ExposureGraph. Owner: P2. PLACEHOLDER: replace with the real screen.
 * Keep the bento shape from docs/DESIGN.md section 8 and use the shared components.
 */
import { PlaceholderPage } from "@/components/PlaceholderPage";

export default function ExposureGraphPage() {
  return (
    <PlaceholderPage
      template="atlas"
      contract="PLAN.md 4.4 (GET /exposure/graph)"
      tiles={{
        title: "Selected person and how much of the paper they have seen",
        hero: "Cytoscape graph of person, question, session, device and room. Click a person to highlight what they have seen.",
        card: "Questions at risk for the selected person",
        text: "Legend: node shapes and what each colour means, in words",
        cta: "Clear selection",
      }}
    />
  );
}
