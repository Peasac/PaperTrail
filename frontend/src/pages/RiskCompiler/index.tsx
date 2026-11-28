/**
 * RiskCompiler. Owner: P2. PLACEHOLDER: replace with the real screen.
 * Keep the bento shape from docs/DESIGN.md section 8 and use the shared components.
 */
import { PlaceholderPage } from "@/components/PlaceholderPage";

export default function RiskCompilerPage() {
  return (
    <PlaceholderPage
      template="hub"
      contract="PLAN.md 4.5 (POST /papers/compile, approve)"
      tiles={{
        title: "Worst insider exposure for the current draft",
        hero: "Towers scene: one tower per insider, dropping below the cap plane after Compile",
        card: "Approvals (n of 2), approve and reject buttons for officials",
        text: "Blueprint check: subject counts, difficulty band, families",
        media: "Exposure bar chart: ours vs random vs normal assembly",
        cta: "Compile paper",
      }}
    />
  );
}
