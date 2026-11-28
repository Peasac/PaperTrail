/** SealChain HQ map. Owner: P1. PLACEHOLDER until the SealChain backend lands. */
import { PlaceholderPage } from "@/components/PlaceholderPage";

export default function SealChainMapPage() {
  return (
    <PlaceholderPage
      contract="PLAN.md 4.3 (GET /packets/status, GET /alerts, POST /demo/clock)"
      tiles={{
        title: "Packets in transit and opened",
        hero: "Leaflet map with every packet: shape plus text label per status, route lines, alert pins.",
        card: "Alert feed (polls every 1-2 s)",
        text: "Selected packet: route checkpoints and windows",
        body: "Handlers of the selected packet",
        cta: "Demo-clock slider",
      }}
    />
  );
}
