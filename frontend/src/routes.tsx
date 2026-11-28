/**
 * Every screen in one list: path, nav group, allowed roles and owner (PLAN.md section 1).
 * The nav, the role guard and the home redirect are all built from this list.
 * Owners replace their placeholder page in src/pages/<Screen>/index.tsx.
 */
import { lazy, type ComponentType, type LazyExoticComponent } from "react";
import type { Role } from "@/api/platform";

export type NavGroup = "Home" | "Setting" | "Assembly" | "Custody" | "Forensics" | "Ledger";

export interface Screen {
  path: string;
  label: string;
  group: NavGroup;
  roles: Role[];
  owner: "P1" | "P2" | "P3";
  summary: string;
  Page: LazyExoticComponent<ComponentType>;
  /** own full-screen shell instead of AppShell (the phone scanner) */
  bare?: boolean;
}

const INSIDERS: Role[] = ["setter", "moderator", "translator", "printer"];
const HQ: Role[] = ["official", "investigator", "admin"];
const DESK: Role[] = ["investigator", "admin"];

export const SCREENS: Screen[] = [
  {
    path: "/command",
    label: "Command Centre",
    group: "Home",
    roles: HQ,
    owner: "P1",
    summary: "Live alerts, the Leak Clock and the state of every packet.",
    Page: lazy(() => import("@/pages/CommandCentre")),
  },
  {
    path: "/workspace",
    label: "Question Workspace",
    group: "Setting",
    roles: [...INSIDERS, "admin"],
    owner: "P2",
    summary: "Your assigned block, with its overlay and rough-sheet panel. HQ compares two copies.",
    Page: lazy(() => import("@/pages/QuestionWorkspace")),
  },
  {
    path: "/handoffs",
    label: "Handoff receipts",
    group: "Setting",
    roles: ["setter", "translator", "official", ...DESK],
    owner: "P1",
    summary: "Setter to translator to approver: each side confirms the same hash in the ledger.",
    Page: lazy(() => import("@/pages/Handoffs")),
  },
  {
    path: "/exposure",
    label: "Exposure Graph",
    group: "Setting",
    roles: DESK,
    owner: "P2",
    summary: "Who has seen which question, and what is at risk after a breach.",
    Page: lazy(() => import("@/pages/ExposureGraph")),
  },
  {
    path: "/compiler",
    label: "Risk Compiler",
    group: "Assembly",
    roles: ["official", "admin"],
    owner: "P2",
    summary: "Build the paper so no insider has seen much of it.",
    Page: lazy(() => import("@/pages/RiskCompiler")),
  },
  {
    path: "/phoenix",
    label: "Phoenix",
    group: "Assembly",
    roles: [...DESK, "official"],
    owner: "P2",
    summary: "Quarantine leaked questions and rebuild instead of cancelling.",
    Page: lazy(() => import("@/pages/Phoenix")),
  },
  {
    path: "/press",
    label: "Press packing",
    group: "Custody",
    roles: ["printer", ...DESK],
    owner: "P1",
    summary: "Scan every booklet into its envelope; seal only when it is complete.",
    Page: lazy(() => import("@/pages/Press")),
  },
  {
    path: "/sealchain",
    label: "SealChain map",
    group: "Custody",
    roles: HQ,
    owner: "P1",
    summary: "Every sealed packet on its route, with live alerts.",
    Page: lazy(() => import("@/pages/SealChainMap")),
  },
  {
    path: "/scan",
    label: "Scanner",
    group: "Custody",
    roles: ["official", "controller", "printer"],
    owner: "P1",
    summary: "Scan a seal with the phone camera and GPS.",
    Page: lazy(() => import("@/pages/Scanner")),
    bare: true,
  },
  {
    path: "/leakwatch",
    label: "LeakWatch",
    group: "Forensics",
    roles: DESK,
    owner: "P3",
    summary: "Items from our test channel, the simulated feed and the tipline.",
    Page: lazy(() => import("@/pages/LeakWatch")),
  },
  {
    path: "/forensics",
    label: "Forensic Lab",
    group: "Forensics",
    roles: DESK,
    owner: "P3",
    summary: "Read a leak, match it to our paper and rank leads.",
    Page: lazy(() => import("@/pages/ForensicLab")),
  },
  {
    path: "/redteam",
    label: "Red Team Lab",
    group: "Forensics",
    roles: DESK,
    owner: "P3",
    summary: "Attack our own system and measure what survives.",
    Page: lazy(() => import("@/pages/RedTeamLab")),
  },
  {
    path: "/results",
    label: "Results",
    group: "Forensics",
    roles: [...DESK, "official"],
    owner: "P3",
    summary:
      "Every measure we report, from our own runs: exposure, attribution, verdicts, rebuilds, seals, ledger.",
    Page: lazy(() => import("@/pages/Results")),
  },
  {
    path: "/ledger",
    label: "Ledger Explorer",
    group: "Ledger",
    roles: DESK,
    owner: "P1",
    summary: "Every event, hash-chained and checked by an outside witness.",
    Page: lazy(() => import("@/pages/LedgerExplorer")),
  },
];

export const NAV_GROUPS: NavGroup[] = ["Setting", "Assembly", "Custody", "Forensics", "Ledger"];

export function screensFor(role: Role | undefined): Screen[] {
  return role ? SCREENS.filter((s) => s.roles.includes(role)) : [];
}

/** Where each role lands after login. */
export function homeFor(role: Role): string {
  if (HQ.includes(role)) return "/command";
  if (role === "controller") return "/scan";
  return "/workspace";
}
