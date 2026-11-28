/**
 * Layout shell: top navigation (DESIGN.md section 5), page container and footer. Owner: P1.
 * The nav shows only the screens the logged-in role can open (from src/routes.tsx).
 */
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link, NavLink, useLocation } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import { ChevronDown, LogOut, Menu, ShieldCheck, X } from "lucide-react";
import { useAuth } from "@/auth/AuthProvider";
import { NAV_GROUPS, screensFor, homeFor, type Screen } from "@/routes";
import { cn } from "@/lib/cn";
import { DemoClock, RoleBadge } from "./TopBar";

function Wordmark() {
  return (
    <span className="flex items-baseline gap-3">
      <span className="display text-[15px] md:text-base">PaperTrail</span>
      <span className="hidden text-xs text-umber 2xl:inline">Every paper leaves a trail.</span>
    </span>
  );
}

function groupScreens(screens: Screen[]) {
  return NAV_GROUPS.map((g) => ({ group: g, items: screens.filter((s) => s.group === g) })).filter(
    (g) => g.items.length > 0,
  );
}

function DesktopGroup({ group, items }: { group: string; items: Screen[] }) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const location = useLocation();
  const active = items.some((s) => location.pathname.startsWith(s.path));
  useEffect(() => setOpen(false), [location.pathname]);
  useEffect(() => {
    if (!open) return;
    const onDoc = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", onDoc);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDoc);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  if (items.length === 1) {
    const s = items[0]!;
    return (
      <NavLink
        to={s.path}
        className={({ isActive }) =>
          cn(
            "rounded-full px-3 py-2 text-sm hover:bg-mist/70",
            isActive && "bg-ink text-paper hover:bg-ink",
          )
        }
      >
        {group === "Ledger" ? s.label : group}
      </NavLink>
    );
  }
  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        aria-expanded={open}
        aria-haspopup="true"
        onClick={() => setOpen((o) => !o)}
        className={cn(
          "flex items-center gap-1 rounded-full px-3 py-2 text-sm hover:bg-mist/70",
          active && "bg-ink text-paper hover:bg-ink",
        )}
      >
        {group}
        <ChevronDown
          aria-hidden
          className={cn("size-4 transition-transform", open && "rotate-180")}
        />
      </button>
      <AnimatePresence>
        {open && (
          <motion.div
            initial={{ opacity: 0, y: -4 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -4 }}
            transition={{ duration: 0.15 }}
            className="absolute left-0 top-full z-40 mt-2 w-72 rounded-2xl border border-ink/10 bg-paper-50 p-2 shadow-lift"
          >
            {items.map((s) => (
              <NavLink
                key={s.path}
                to={s.path}
                className={({ isActive }) =>
                  cn("block rounded-xl px-3 py-2 hover:bg-mist/60", isActive && "bg-mist")
                }
              >
                <div className="text-sm font-medium">{s.label}</div>
                <div className="text-xs text-umber">{s.summary}</div>
              </NavLink>
            ))}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

function MobileSheet({ onClose, screens }: { onClose: () => void; screens: Screen[] }) {
  const { user, logout } = useAuth();
  const groups = groupScreens(screens);
  const home = screens.find((s) => s.group === "Home");
  return (
    <motion.div
      role="dialog"
      aria-modal="true"
      aria-label="Navigation"
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 overflow-y-auto bg-paper p-4 lg:hidden"
    >
      <div className="flex items-center justify-between">
        <Wordmark />
        <button
          type="button"
          onClick={onClose}
          aria-label="Close menu"
          className="grid size-11 place-items-center rounded-full hover:bg-mist"
        >
          <X aria-hidden className="size-5" />
        </button>
      </div>
      {user && <RoleBadge user={user} className="mt-4" />}
      <nav className="mt-6 flex flex-col gap-5" aria-label="Main">
        {home && (
          <NavLink to={home.path} onClick={onClose} className="display text-lg">
            {home.label}
          </NavLink>
        )}
        {groups.map(({ group, items }) => (
          <div key={group}>
            <div className="mb-2 text-micro uppercase tracking-[0.12em] text-umber">{group}</div>
            <div className="flex flex-col gap-1">
              {items.map((s) => (
                <NavLink
                  key={s.path}
                  to={s.path}
                  onClick={onClose}
                  className={({ isActive }) =>
                    cn(
                      "rounded-xl px-3 py-3 text-base",
                      isActive ? "bg-ink text-paper" : "bg-paper-50",
                    )
                  }
                >
                  {s.label}
                </NavLink>
              ))}
            </div>
          </div>
        ))}
      </nav>
      <div className="mt-8 flex flex-col gap-2 border-t border-ink/10 pt-4">
        <Link to="/notice" onClick={onClose} className="py-2 text-sm">
          Privacy notice (DPDP)
        </Link>
        <button
          type="button"
          onClick={logout}
          className="flex items-center gap-2 py-2 text-left text-sm"
        >
          <LogOut aria-hidden className="size-4" /> Log out
        </button>
      </div>
    </motion.div>
  );
}

export function TopNav() {
  const { user, logout } = useAuth();
  const [menuOpen, setMenuOpen] = useState(false);
  const location = useLocation();
  useEffect(() => setMenuOpen(false), [location.pathname]);
  const screens = screensFor(user?.role);
  const groups = groupScreens(screens);
  const home = screens.find((s) => s.group === "Home");

  return (
    <header className="sticky top-0 z-40 border-b border-ink/10 bg-paper/85 backdrop-blur">
      <div className="mx-auto flex h-14 max-w-[1680px] items-center gap-3 px-3 md:h-16 md:px-4 xl:px-6">
        <Link
          to={user ? homeFor(user.role) : "/"}
          aria-label="PaperTrail home"
          className="shrink-0"
        >
          <Wordmark />
        </Link>
        <nav className="ml-4 hidden items-center gap-1 lg:flex" aria-label="Main">
          {home && (
            <NavLink
              to={home.path}
              className={({ isActive }) =>
                cn(
                  "rounded-full px-3 py-2 text-sm hover:bg-mist/70",
                  isActive && "bg-ink text-paper hover:bg-ink",
                )
              }
            >
              {home.label}
            </NavLink>
          )}
          {groups.map((g) => (
            <DesktopGroup key={g.group} group={g.group} items={g.items} />
          ))}
        </nav>
        <div className="ml-auto flex items-center gap-2 md:gap-3">
          <DemoClock className="max-sm:text-xs" />
          {user && <RoleBadge user={user} className="hidden md:inline-flex" />}
          <Link
            to="/notice"
            className="hidden items-center gap-1 rounded-full px-2 py-2 text-xs text-umber hover:bg-mist/70 xl:flex"
          >
            <ShieldCheck aria-hidden className="size-4" /> DPDP notice
          </Link>
          <button
            type="button"
            onClick={logout}
            className="hidden rounded-full p-2 text-umber hover:bg-mist/70 hover:text-ink lg:block"
            aria-label="Log out"
            title="Log out"
          >
            <LogOut aria-hidden className="size-4" />
          </button>
          <button
            type="button"
            onClick={() => setMenuOpen(true)}
            aria-label="Open menu"
            className="grid size-11 place-items-center rounded-full hover:bg-mist lg:hidden"
          >
            <Menu aria-hidden className="size-5" />
          </button>
        </div>
      </div>
      <AnimatePresence>
        {menuOpen && <MobileSheet onClose={() => setMenuOpen(false)} screens={screens} />}
      </AnimatePresence>
    </header>
  );
}

export function Footer() {
  return (
    <footer className="mx-auto max-w-[1680px] px-3 pb-28 pt-6 text-xs text-umber md:px-4 md:pb-8 xl:px-6">
      All data is synthetic. PaperTrail outputs leads, never verdicts about people.
    </footer>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  return (
    <div className="min-h-dvh">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-full focus:bg-ink focus:px-4 focus:py-2 focus:text-paper"
      >
        Skip to content
      </a>
      <TopNav />
      <main id="main" className="mx-auto max-w-[1680px] px-3 pt-3 md:px-4 md:pt-4 xl:px-6">
        {children}
      </main>
      <Footer />
    </div>
  );
}
