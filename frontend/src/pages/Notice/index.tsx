/** DPDP notice shown at login (guide section 5, Evidence Desk privacy). Owner: P1. */
import { Link } from "react-router-dom";
import { ArrowLeft } from "lucide-react";

const POINTS = [
  [
    "What we record",
    "Who opened which question, when, from which device and room; every packet scan with time and GPS; every approval. All of it goes into a tamper-evident log.",
  ],
  [
    "Why",
    "To protect the exam: to limit how much any one person sees, to notice unusual access, and to trace a leaked copy back to its source.",
  ],
  [
    "Who sees it",
    "Dashboards show codes (T-07), not names. Revealing a name needs two approvals, and is itself logged.",
  ],
  [
    "What it never does",
    "It never decides that a person is responsible. It produces leads that need a second, independent piece of evidence.",
  ],
  [
    "This demo",
    "Everything here is synthetic: no real people, phone numbers, ID numbers or exam questions.",
  ],
] as const;

export default function NoticePage() {
  return (
    <main className="mx-auto max-w-3xl px-4 py-8 md:py-12">
      <Link to="/" className="inline-flex items-center gap-2 text-sm text-umber hover:text-ink">
        <ArrowLeft aria-hidden className="size-4" /> Back
      </Link>
      <h1 className="display mt-6 text-[1.75rem] md:text-display-lg">Privacy notice</h1>
      <p className="mt-3 text-umber">
        Under the Digital Personal Data Protection Act, staff monitoring must be necessary and
        proportionate. This is how PaperTrail handles personal data.
      </p>
      <dl className="mt-8 flex flex-col gap-5">
        {POINTS.map(([k, v]) => (
          <div key={k} className="rounded-tile border border-ink/10 bg-paper-50 p-5">
            <dt className="font-medium">{k}</dt>
            <dd className="mt-1 text-umber">{v}</dd>
          </div>
        ))}
      </dl>
      <p className="mt-8 text-xs text-umber">
        This is a template for the prototype, not legal advice.
      </p>
    </main>
  );
}
