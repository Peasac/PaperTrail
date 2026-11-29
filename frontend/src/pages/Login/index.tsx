/**
 * Landing and login (guide section 11, screen 1). Owner: P1.
 * Top: the stepped hero (navigation, title, subtitle, action; the custody world sits in
 * the notch the steps leave). Below: an interlocking bento of the four rules, each with
 * its isometric scene, and the login form as the last tile.
 */
import { useRef, useState, type FormEvent } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { motion, useReducedMotion } from "framer-motion";
import { useAuth } from "@/auth/AuthProvider";
import { useHealth, type Role } from "@/api/platform";
import { homeFor } from "@/routes";
import { Button } from "@/components/Button";
import { ErrorState } from "@/components/States";
import { Scene3D } from "@/components/Scene3D";
import { Illustration, PaperStackFallback } from "@/components/SceneFallbacks";
import { Footer } from "@/components/AppShell";
import { cn } from "@/lib/cn";

const ROLES: { role: Role; label: string; hint: string }[] = [
  { role: "admin", label: "HQ", hint: "Runs the exam desk" },
  { role: "official", label: "Official", hint: "Approves the paper (O-01, O-02), opens packets" },
  { role: "investigator", label: "Investigator", hint: "Forensics and ledger" },
  { role: "setter", label: "Setter", hint: "Writes questions" },
  { role: "translator", label: "Translator", hint: "Translates questions" },
  { role: "printer", label: "Printer", hint: "Prints and packs booklets" },
  { role: "controller", label: "Driver", hint: "Moves sealed crates" },
];

const EASE = [0.23, 1, 0.32, 1] as const;

/** The stepped ground of the hero: five steps down to a notch in the middle. */
function Steps() {
  // each side is one polygon; percentages of the hero box
  const left =
    "polygon(0 34%, 12% 34%, 12% 46%, 22% 46%, 22% 57%, 34% 57%, 34% 69%, 45% 69%, 45% 78%, 50% 78%, 50% 100%, 0 100%)";
  const right =
    "polygon(100% 34%, 88% 34%, 88% 46%, 78% 46%, 78% 57%, 66% 57%, 66% 69%, 55% 69%, 55% 78%, 50% 78%, 50% 100%, 100% 100%)";
  return (
    <div aria-hidden className="pointer-events-none absolute inset-0">
      <div className="absolute inset-0 bg-mist" style={{ clipPath: left }} />
      <div className="absolute inset-0 bg-mist" style={{ clipPath: right }} />
      {/* fine ruled lines on the steps, like ledger paper */}
      <div
        className="absolute inset-0 opacity-[0.35]"
        style={{
          clipPath: `${left}`,
          backgroundImage:
            "repeating-linear-gradient(0deg, rgba(87,71,58,0.18) 0 1px, transparent 1px 14px)",
        }}
      />
      <div
        className="absolute inset-0 opacity-[0.35]"
        style={{
          clipPath: `${right}`,
          backgroundImage:
            "repeating-linear-gradient(0deg, rgba(87,71,58,0.18) 0 1px, transparent 1px 14px)",
        }}
      />
    </div>
  );
}

const RULES: {
  k: string;
  title: string;
  body: string;
  img: "towers" | "handoff" | "chain" | "rebuild";
}[] = [
  {
    k: "Cap",
    title: "Nobody sees enough to sell",
    body: "Each insider sees a capped share of the bank, and the paper is picked so the most any one person has seen stays small.",
    img: "towers",
  },
  {
    k: "Mark",
    title: "Every copy names its holder",
    body: "Insider copies differ in wording and option order; booklets carry a signed code and a typography pattern.",
    img: "handoff",
  },
  {
    k: "Record",
    title: "Every handover is on the record",
    body: "Receipts, packed booklets, seal scans and van trips go into a hash-chained log an outside witness holds.",
    img: "chain",
  },
  {
    k: "Recover",
    title: "A leak means a rebuild",
    body: "Leaked questions and their families leave the paper and fair ones replace them, instead of a cancellation.",
    img: "rebuild",
  },
];

export default function LoginPage() {
  const { login, loggingIn } = useAuth();
  const health = useHealth();
  const navigate = useNavigate();
  const location = useLocation();
  const reduce = useReducedMotion();
  const [role, setRole] = useState<Role>("admin");
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<unknown>(null);
  const formRef = useRef<HTMLFormElement>(null);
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
  const toForm = () => {
    formRef.current?.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "center" });
    formRef.current
      ?.querySelector<HTMLInputElement>("input[type=radio]:checked")
      ?.focus({ preventScroll: true });
  };
  const rise = (i: number) => ({
    initial: reduce ? { opacity: 0 } : { opacity: 0, y: 12, filter: "blur(4px)" },
    animate: { opacity: 1, y: 0, filter: "blur(0px)" },
    transition: { duration: 0.5, ease: EASE, delay: 0.05 + [0, 0.07, 0.15, 0.2][i]! },
  });

  return (
    <div className="min-h-dvh">
      <main className="mx-auto max-w-[1680px] px-3 pt-3 md:px-4 md:pt-4 xl:px-6">
        {/* ------------------------------------------------ stepped hero (template 2) */}
        <section
          aria-label="PaperTrail"
          className="relative isolate overflow-hidden rounded-[28px] border border-ink/10 bg-paper-50 shadow-tile"
        >
          <nav className="relative z-20 flex items-center gap-3 border-b border-ink/10 bg-paper-50/80 px-4 py-3 backdrop-blur md:px-6">
            <span className="brand text-[14px] md:text-[15px]">PaperTrail</span>
            <div className="ml-auto hidden items-center gap-1 text-sm md:flex">
              <a
                href="#rules"
                className="pressable rounded-full px-3 py-2 text-umber hover:bg-mist/70 hover:text-ink"
              >
                How it works
              </a>
              <Link
                to="/notice"
                className="pressable rounded-full px-3 py-2 text-umber hover:bg-mist/70 hover:text-ink"
              >
                Privacy notice
              </Link>
              <Link
                to="/tip"
                className="pressable rounded-full px-3 py-2 text-umber hover:bg-mist/70 hover:text-ink"
              >
                Report a leak
              </Link>
            </div>
            <Button size="sm" className="ml-auto md:ml-2" onClick={toForm}>
              Log in
            </Button>
          </nav>

          <div className="relative min-h-[740px] md:min-h-[720px] xl:min-h-[78vh]">
            <div aria-hidden className="absolute inset-x-0 bottom-0 h-[38%] bg-mist md:hidden" />
            <div className="hidden md:block">
              <Steps />
            </div>
            <div className="relative z-10 mx-auto flex max-w-3xl flex-col items-center px-5 pt-12 text-center md:pt-16 xl:pt-20">
              <motion.p {...rise(0)} className="text-micro font-semibold uppercase text-umber">
                Tamper-evident exam papers
              </motion.p>
              <motion.h1 {...rise(1)} className="display mt-4 text-display-xl">
                Every paper leaves a <em>trail</em>.
              </motion.h1>
              <motion.p {...rise(2)} className="mt-5 max-w-[46ch] text-lg text-umber">
                Follow a question paper from the setter&apos;s desk to the exam hall. When a leak
                appears, see what leaked, which copy it came from, and what to do next.
              </motion.p>
              <motion.div {...rise(3)} className="mt-7 flex flex-wrap justify-center gap-2">
                <Button size="lg" onClick={toForm}>
                  Log in to the desk
                </Button>
                <a
                  href="#rules"
                  className="pressable inline-flex h-12 items-center rounded-full border border-ink/25 bg-paper-50 px-5 font-medium hover:border-ink/60"
                >
                  See the four rules
                </a>
              </motion.div>
            </div>
            {/* the custody world sits in the notch */}
            <motion.div
              initial={reduce ? { opacity: 0 } : { opacity: 0, y: 24 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.7, ease: EASE, delay: 0.25 }}
              className="absolute inset-x-0 bottom-0 z-0 mx-auto h-[40%] max-w-[1100px] md:h-[52%]"
            >
              <Scene3D
                scene="world"
                props={{ tags: false }}
                label="The custody world: a press, a warehouse and three exam centres joined by roads, with vans carrying sealed crates"
                fallback={<PaperStackFallback />}
              />
            </motion.div>
          </div>
        </section>

        {/* ------------------------------------------------ interlocking bento (template 1) */}
        <section
          id="rules"
          aria-label="How it works"
          className="mt-3 grid scroll-mt-4 gap-3 md:mt-4 md:grid-cols-12 md:gap-4"
        >
          {/* title tile */}
          <div className="rounded-tile border border-ink/10 bg-paper-50 p-5 shadow-tile md:col-span-5 md:p-7">
            <p className="text-micro font-semibold uppercase text-umber">How it works</p>
            <h2 className="display mt-3 text-display-lg">
              Four rules, <em>one trail</em>
            </h2>
            <div className="mt-6 flex gap-4">
              <div className="grid size-24 shrink-0 place-items-center rounded-2xl bg-mist p-1.5">
                <Illustration name="press" />
              </div>
              <p className="text-[15px] leading-relaxed text-umber">
                Ten setters write one Physics paper, four translators add Hindi, two approvers sign
                it by numbers alone. Every step after that is scanned, signed and kept.
              </p>
            </div>
            <div className="mt-6 flex flex-wrap gap-2">
              <Button onClick={toForm}>Log in</Button>
              <Link
                to="/notice"
                className="pressable inline-flex h-11 items-center rounded-full border border-ink/25 bg-paper-50 px-4 text-[15px] font-medium hover:border-ink/60"
              >
                Privacy notice
              </Link>
            </div>
          </div>

          {/* big image tile with a cut corner */}
          <div
            className="cut-bl relative min-h-[420px] overflow-hidden rounded-tile bg-steel/35 md:col-span-7 md:min-h-[330px]"
            aria-label="Rule one: cap"
          >
            <div className="absolute inset-x-3 bottom-3 top-44 md:inset-x-auto md:bottom-3 md:right-4 md:top-28 md:w-[64%] xl:top-12 xl:w-[68%]">
              <Illustration name={RULES[0]!.img} />
            </div>
            <RuleText rule={RULES[0]!} n={1} className="absolute left-5 top-5 max-w-[22rem]" />
          </div>

          {/* three rule tiles and the form */}
          <div className="grid gap-3 md:col-span-12 md:grid-cols-3 md:gap-4 xl:col-span-8">
            {RULES.slice(1).map((r, i) => (
              <div
                key={r.k}
                className={cn(
                  "lift pressable flex flex-col overflow-hidden rounded-tile border border-ink/10 shadow-tile",
                  i === 1 ? "bg-ink text-paper" : "bg-paper-50",
                )}
              >
                <div
                  className={cn("relative h-52 p-2 md:h-56", i === 1 ? "bg-umber/40" : "bg-mist")}
                >
                  <Illustration name={r.img} />
                </div>
                <RuleText rule={r} n={i + 2} dark={i === 1} className="p-5" />
              </div>
            ))}
          </div>

          <form
            ref={formRef}
            onSubmit={submit}
            aria-label="Log in"
            className="cut-tl flex flex-col gap-4 rounded-tile bg-moss/25 p-5 md:col-span-12 md:p-6 md:pt-9 xl:col-span-4"
          >
            <fieldset>
              <legend className="mb-3 text-micro font-semibold uppercase text-umber">
                Log in as
              </legend>
              <div className="grid grid-cols-2 gap-2">
                {ROLES.map((r) => (
                  <label
                    key={r.role}
                    className={cn(
                      "pressable cursor-pointer rounded-xl border px-3 py-2",
                      role === r.role
                        ? "border-ink bg-ink text-paper"
                        : "border-ink/15 bg-paper-50 hover:border-ink/40",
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
                    <span className="block text-sm font-semibold">{r.label}</span>
                    <span
                      className={cn(
                        "block text-xs leading-snug",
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
                className="h-11 rounded-xl border border-ink/20 bg-paper-50 px-3 font-mono uppercase placeholder:normal-case placeholder:text-umber/70"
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
                  className="h-11 rounded-xl border border-ink/20 bg-paper-50 px-3"
                />
              </label>
            )}
            {error ? <ErrorState error={error} /> : null}
            <Button type="submit" size="lg" loading={loggingIn} full className="mt-auto">
              Enter
            </Button>
            <p className="text-xs text-umber">
              Staff activity is logged to protect the exam. Screens show codes like T-07, not names.
            </p>
          </form>
        </section>
      </main>
      <Footer />
    </div>
  );
}

function RuleText({
  rule,
  n,
  dark,
  className,
}: {
  rule: (typeof RULES)[number];
  n: number;
  dark?: boolean;
  className?: string;
}) {
  return (
    <div className={className}>
      <p
        className={cn(
          "flex items-center gap-2 text-micro font-semibold uppercase",
          dark ? "text-mist" : "text-umber",
        )}
      >
        <span className="font-mono">0{n}</span>
        <span>{rule.k}</span>
      </p>
      <h3 className="display mt-2 text-[1.75rem] leading-[1.05]">{rule.title}</h3>
      <p className={cn("mt-2 text-[15px] leading-relaxed", dark ? "text-paper/80" : "text-umber")}>
        {rule.body}
      </p>
    </div>
  );
}
