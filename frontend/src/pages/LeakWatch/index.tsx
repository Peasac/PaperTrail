/**
 * LeakWatch. Owner: P3. PLACEHOLDER: replace with the real screen.
 * Keep the bento shape from docs/DESIGN.md section 8 and use the shared components.
 */
import { PlaceholderPage } from "@/components/PlaceholderPage";

export default function LeakWatchPage() {
  return (
    <PlaceholderPage
      template="ledger"
      contract="PLAN.md 4.8 (GET /watch/feed, POST /watch/run)"
      tiles={{
        title: "Items found today",
        hero: "The feed itself: no 3D. Newest items with source, time and verdict chip.",
        card: "Latest verdicts",
        text: "Source status: our test Telegram channel, the simulated feed, the tipline",
        media: "Latest image received",
        cta: "Run all sources now",
      }}
    />
  );
}
