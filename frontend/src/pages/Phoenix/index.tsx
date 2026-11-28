/**
 * Phoenix. Owner: P2. PLACEHOLDER: replace with the real screen.
 * Keep the bento shape from docs/DESIGN.md section 8 and use the shared components.
 */
import { PlaceholderPage } from "@/components/PlaceholderPage";

export default function PhoenixPage() {
  return (
    <PlaceholderPage
      template="ledger"
      contract="PLAN.md 4.5 (quarantine, rebuild)"
      tiles={{
        title: "Quarantined questions count",
        hero: "Rebuild scene: question tiles lift out and new ones settle in",
        card: "Cancellation advisor recommendation with its five scores",
        text: "Blueprint check for the rebuilt paper",
        body: "Approvals for the new version",
        cta: "Rebuild paper",
      }}
    />
  );
}
