/** Login / role switcher (guide section 11, screen 1). Owner: P1. */
import { useState, type FormEvent } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { LogIn, ShieldCheck } from "lucide-react";
import { useAuth } from "@/auth/AuthProvider";
import { useHealth, type Role } from "@/api/platform";
import { homeFor } from "@/routes";
import { BentoGrid, Tile, TileLabel } from "@/components/Bento";
import { Button } from "@/components/Button";
import { ErrorState } from "@/components/States";
import { Scene3D } from "@/components/Scene3D";
import { PaperStackFallback } from "@/components/SceneFallbacks";
import { StatusChip } from "@/components/StatusChip";
import { Footer } from "@/components/AppShell";
import { cn } from "@/lib/cn";

const ROLES: { role: Role; label: string; hint: string }[] = [
  { role: "admin", label: "HQ", hint: "Runs the exam desk" },
  { role: "official", label: "Official", hint: "Approves, opens packets" },
  { role: "investigator", label: "Investigator", hint: "Forensics and ledger" },
  { role: "setter", label: "Setter", hint: "Writes questions" },
  { role: "moderator", label: "Moderator", hint: "Reviews questions" },
  { role: "translator", label: "Translator", hint: "Translates questions" },
  { role: "printer", label: "Printer", hint: "Prints booklets" },
  { role: "controller", label: "Controller", hint: "Moves packets" },
];

const RULES = [
  ["Cap", "Nobody sees enough of the final paper to be worth bribing."],
  ["Mark", "Every insider copy and printed booklet quietly names its holder."],
  ["Record", "Every hand-off goes into a log nobody can secretly edit."],
  ["Recover", "A leak triggers a rebuild of the paper, not a national cancellation."],
] as const;

export default function LoginPage() {
  const { login, loggingIn } = useAuth();
  const health = useHealth();
  const navigate = useNavigate();
  const location = useLocation();
  const [role, setRole] = useState<Role>("admin");
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<unknown>(null);
  const needsPassword = !!health.data?.password_required;

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const user = await login(role, code.trim().toUpperCase() || undefined, password || undefined);
      const from = (location.state as { from?: string } | null)?.from;
      navigate(from && from !== "/login" ? from : homeFor(user.role), { replace: true });
    } catch (err) {
      setError(err);
    }
  };

  return (
    <div className="min-h-dvh">
      <header className="mx-auto flex h-14 max-w-[1680px] items-center justify-between px-3 md:h-16 md:px-4 xl:px-6">
        <span className="display text-[15px] md:text-base">PaperTrail</span>
        <span className="text-xs text-umber">Datanyx 2026 · ED-03</span>
      </header>
      <main className="mx-auto max-w-[1680px] px-3 md:px-4 xl:px-6">
        <BentoGrid
          areas={{
            base: '"title" "cta" "hero" "card" "text"',
            md: '"title title title cta cta cta" "hero hero hero cta cta cta" "card card card text text text"',
            xl:
              '"title title title title hero hero hero hero hero cta cta cta" ' +
              '"title title title title hero hero hero hero hero cta cta cta" ' +
              '"card card card card hero hero hero hero hero cta cta cta" ' +
              '"text text text text hero hero hero hero hero cta cta cta" ' +
              '"text text text text hero hero hero hero hero cta cta cta"',
          }}
        >
          <Tile area="title" label="PaperTrail">
            <TileLabel>Tamper-evident exam papers</TileLabel>
            <h1 className="display text-[2.25rem] leading-[1.05] md:text-display-lg xl:text-display-xl">
              Paper
              <br />
              Trail
            </h1>
            <p className="mt-4 text-lg">Every paper leaves a trail.</p>
            <p className="mt-2 max-w-prose text-umber">
              Follow a question paper from the setter&apos;s desk to the exam hall, and when a leak
              appears, work out what leaked, which copy it came from and what to do next.
            </p>
          </Tile>

          <Tile area="hero" variant="mist" bleed label="Paper stack">
            <Scene3D
              scene="paperStack"
              label="A stack of sealed exam papers"
              fallback={<PaperStackFallback />}
            />
            <div className="absolute bottom-4 left-4 flex flex-wrap gap-2">
              <StatusChip tone="neutral" label="All data is synthetic" />
            </div>
          </Tile>

          <Tile area="card" label="Privacy notice">
            <TileLabel>Privacy notice (DPDP)</TileLabel>
            <p className="text-sm">
              Staff activity is logged to protect the exam. Dashboards show codes like T-07, not
              names. Revealing a name needs two approvals.
            </p>
            <Link
              to="/notice"
              className="mt-3 inline-flex items-center gap-1 text-sm font-medium underline underline-offset-4"
            >
              <ShieldCheck aria-hidden className="size-4" /> Read the full notice
            </Link>
          </Tile>

          <Tile area="text" label="How it works">
            <TileLabel>Four rules</TileLabel>
            <dl className="grid gap-3 sm:grid-cols-2">
              {RULES.map(([k, v]) => (
                <div key={k}>
                  <dt className="display text-sm">{k}</dt>
                  <dd className="text-sm text-umber">{v}</dd>
                </div>
              ))}
            </dl>
          </Tile>

          <Tile area="cta" label="Log in">
            <form onSubmit={submit} className="flex h-full flex-col gap-4">
              <fieldset>
                <legend className="mb-3 text-micro font-medium uppercase tracking-[0.12em] text-umber">
                  Log in as
                </legend>
                <div className="grid grid-cols-2 gap-2">
                  {ROLES.map((r) => (
                    <label
                      key={r.role}
                      className={cn(
                        "cursor-pointer rounded-xl border px-3 py-2 transition-colors",
                        role === r.role
                          ? "border-ink bg-ink text-paper"
                          : "border-ink/15 bg-paper hover:border-ink/40",
                      )}
                    >
                      <input
                        type="radio"
                        name="role"
                        value={r.role}
                        checked={role === r.role}
                        onChange={() => setRole(r.role)}
                        className="sr-only"
                      />
                      <span className="block text-sm font-medium">{r.label}</span>
                      <span
                        className={cn(
                          "block text-xs",
                          role === r.role ? "text-paper/75" : "text-umber",
                        )}
                      >
                        {r.hint}
                      </span>
                    </label>
                  ))}
                </div>
              </fieldset>
              <label className="flex flex-col gap-1 text-sm">
                <span className="font-medium">
                  Person code <span className="font-normal text-umber">(optional)</span>
                </span>
                <input
                  value={code}
                  onChange={(e) => setCode(e.target.value)}
                  placeholder="e.g. T-07"
                  autoComplete="off"
                  className="h-11 rounded-xl border border-ink/20 bg-paper px-3 font-mono uppercase placeholder:normal-case placeholder:text-umber/70"
                />
              </label>
              {needsPassword && (
                <label className="flex flex-col gap-1 text-sm">
                  <span className="font-medium">Password for this role</span>
                  <input
                    type="password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    autoComplete="current-password"
                    required
                    className="h-11 rounded-xl border border-ink/20 bg-paper px-3"
                  />
                </label>
              )}
              {error ? <ErrorState error={error} /> : null}
              <Button
                type="submit"
                size="lg"
                icon={LogIn}
                loading={loggingIn}
                full
                className="mt-auto"
              >
                Enter
              </Button>
            </form>
          </Tile>
        </BentoGrid>
      </main>
      <Footer />
    </div>
  );
}
