/**
 * QuestionWorkspace. Owner: P2. PLACEHOLDER: replace with the real screen.
 * Keep the bento shape from docs/DESIGN.md section 8 and use the shared components.
 */
import { PlaceholderPage } from "@/components/PlaceholderPage";

export default function QuestionWorkspacePage() {
  return (
    <PlaceholderPage
      template="ledger"
      contract="PLAN.md 4.4 + 4.6 (GET /copies/{user_code}, rough sheets)"
      tiles={{
        title: "Assigned block, subject and time window",
        hero: "The insider's own copy: their block of questions with the faint overlay (name, time, session). No 3D: the questions are the information.",
        card: "Rough sheets issued and returned, with a mismatch warning",
        text: "Overlay notice: this copy is traceable to you",
        cta: "Request a rough sheet",
      }}
    />
  );
}
