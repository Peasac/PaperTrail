/** Phone scanner (/scan), own shell. Owner: P1. PLACEHOLDER until the SealChain backend lands. */
import { ScanLine } from "lucide-react";
import { ButtonLink } from "@/components/Button";

export default function ScannerPage() {
  return (
    <main className="mx-auto flex min-h-dvh max-w-md flex-col gap-4 p-4">
      <span className="display text-[15px]">PaperTrail · Scanner</span>
      <div className="grid flex-1 place-items-center rounded-tile border border-ink/10 bg-mist/60 p-6 text-center">
        <div>
          <ScanLine aria-hidden className="mx-auto size-10 text-umber" />
          <p className="mt-3 font-medium">Camera scanning arrives with SealChain.</p>
          <p className="mt-1 text-sm text-umber">QR, GPS, seal photo and an offline queue.</p>
        </div>
      </div>
      <ButtonLink to="/" variant="secondary" full>
        Back
      </ButtonLink>
    </main>
  );
}
