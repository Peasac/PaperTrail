/**
 * One mapping from API status codes to chip tones (DESIGN.md section 3).
 * The words always come from the API's *_label fields where they exist.
 */
export type Tone = "ok" | "info" | "neutral" | "amber" | "red" | "lead";

export const packetTone: Record<string, Tone> = {
  at_press: "neutral",
  in_transit: "info",
  at_centre: "ok",
  opened: "ok",
  alert: "red",
};

export const paperTone: Record<string, Tone> = {
  draft: "neutral",
  signed: "ok",
  revoked: "neutral",
};

export const severityTone: Record<string, Tone> = { amber: "amber", red: "red" };

/** A "real" verdict is about the paper leaking, so it is urgent; never about a person. */
export const verdictTone: Record<string, Tone> = {
  real: "red",
  not_our_paper: "ok",
  inconclusive: "neutral",
};

export const attributionTone: Record<string, Tone> = { lead: "lead", inconclusive: "neutral" };

export const ROLE_LABELS: Record<string, string> = {
  setter: "Setter",
  moderator: "Moderator",
  translator: "Translator",
  printer: "Printer",
  controller: "Controller",
  official: "Official",
  investigator: "Investigator",
  admin: "HQ",
};
