import { render, screen } from "@testing-library/react";

import { StatusChip } from "@/components/StatusChip";
import { ATTRIBUTION_NOTICE, NoticeBanner } from "@/components/NoticeBanner";
import { StatTile } from "@/components/StatTile";
import { DataTable } from "@/components/DataTable";
import { AlertCard } from "@/components/Alerts";
import { HashText } from "@/components/Codes";
import { SCREENS, homeFor, screensFor } from "@/routes";
import { formatIST, shortHash } from "@/lib/format";

describe("StatusChip", () => {
  it("always carries words, not just colour (rule 8)", () => {
    render(<StatusChip tone="red" label="Red: urgent" />);
    const chip = screen.getByText("Red: urgent").parentElement!;
    expect(chip).toHaveAttribute("data-tone", "red");
    expect(chip.querySelector(".mark-red")).not.toBeNull(); // and a shape mark, not colour alone
  });
});

describe("NoticeBanner", () => {
  it("shows the exact attribution notice (rule 2)", () => {
    render(<NoticeBanner />);
    expect(screen.getByRole("note")).toHaveTextContent(
      "Lead only. Acting on a person needs a second, independent piece of evidence.",
    );
    expect(ATTRIBUTION_NOTICE).toMatch(/^Lead only\./);
  });
});

describe("StatTile", () => {
  it("labels illustrative numbers (rule 7)", () => {
    render(<StatTile label="Leak Clock" value={9} unit="days" illustrative />);
    expect(screen.getByText("illustrative")).toBeInTheDocument();
  });
});

describe("AlertCard", () => {
  it("shows severity text, kind and packet code", () => {
    render(
      <AlertCard
        alert={{
          id: "1",
          kind: "opened_early",
          severity: "red",
          severity_label: "Red: urgent",
          packet_id: "E-4471",
          message: "E-4471 opened 50 min early by one official",
          created_at: "2026-12-05T07:10:00Z",
        }}
      />,
    );
    expect(screen.getByText("Red: urgent")).toBeInTheDocument();
    expect(screen.getByText("Opened early")).toBeInTheDocument();
    expect(screen.getByText("E-4471")).toBeInTheDocument();
  });
});

describe("DataTable", () => {
  it("renders both the phone cards and the table", () => {
    render(
      <DataTable
        caption="Events"
        rows={[{ seq: 1, type: "auth.login" }]}
        rowKey={(r) => r.seq}
        columns={[
          { key: "seq", header: "Seq", render: (r) => `#${r.seq}` },
          { key: "type", header: "Event", render: (r) => r.type },
        ]}
      />,
    );
    expect(screen.getAllByText("#1")).toHaveLength(2);
    expect(screen.getByRole("table")).toBeInTheDocument();
  });

  it("shows the empty state", () => {
    render(<DataTable caption="x" rows={[]} rowKey={() => 1} columns={[]} empty={<p>none</p>} />);
    expect(screen.getByText("none")).toBeInTheDocument();
  });
});

describe("HashText", () => {
  it("shortens but keeps the full value in the title", () => {
    const h = "3fe03103c49b8f642bdaa0af98484551fd2a02c7";
    render(<HashText value={h} />);
    expect(screen.getByTitle(h)).toHaveTextContent("3fe0…02c7");
  });
});

describe("routes", () => {
  it("send each role to a home it can open", () => {
    for (const role of [
      "setter",
      "moderator",
      "translator",
      "printer",
      "controller",
      "official",
      "investigator",
      "admin",
    ] as const) {
      const home = homeFor(role);
      expect(screensFor(role).map((s) => s.path)).toContain(home);
    }
  });

  it("keeps the ledger and forensics away from insiders", () => {
    const paths = screensFor("translator").map((s) => s.path);
    expect(paths).not.toContain("/ledger");
    expect(paths).not.toContain("/forensics");
  });

  it("gives every screen an owner from PLAN.md", () => {
    expect(SCREENS.every((s) => ["P1", "P2", "P3"].includes(s.owner))).toBe(true);
  });
});

describe("format", () => {
  it("shows UTC times in IST", () => {
    expect(formatIST("2026-12-05T06:30:00Z")).toBe("12:00 IST");
  });
  it("shortens hashes", () => {
    expect(shortHash("abcdef0123456789")).toBe("abcd…6789");
  });
});
