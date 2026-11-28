/**
 * Polling intervals (CLAUDE.md: polling, never WebSockets). Owner: P1.
 * - live: HQ map and alert feed, 2 s (1 s in DEMO_MODE). Use `useLiveInterval()`.
 * - feed: LeakWatch feed and Command Centre counts, 5 s.
 * Polling pauses when the tab is hidden (refetchIntervalInBackground: false, set globally).
 */
export const FEED_MS = 5_000;

export function liveInterval(demoMode: boolean | undefined): number {
  return demoMode ? 1_000 : 2_000;
}
