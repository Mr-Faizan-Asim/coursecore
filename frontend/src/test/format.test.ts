import { describe, expect, it } from "vitest";

import { dueLabel, formatMinutes, initials, pluralize, timeAgo } from "../lib/format";

const NOW = new Date("2026-06-01T12:00:00Z");

describe("format helpers", () => {
  it("formats minutes as minutes or hours", () => {
    expect(formatMinutes(45)).toBe("45 min");
    expect(formatMinutes(120)).toBe("2 h");
    expect(formatMinutes(150)).toBe("2.5 h");
  });

  it("builds initials", () => {
    expect(initials("Maya Chen")).toBe("MC");
    expect(initials("ada")).toBe("A");
    expect(initials("  ")).toBe("?");
  });

  it("pluralizes", () => {
    expect(pluralize(1, "lesson")).toBe("1 lesson");
    expect(pluralize(3, "lesson")).toBe("3 lessons");
  });

  it("describes relative time", () => {
    expect(timeAgo("2026-06-01T11:59:50Z", NOW)).toBe("just now");
    expect(timeAgo("2026-05-30T12:00:00Z", NOW)).toMatch(/2 days ago/);
    expect(timeAgo(null, NOW)).toBe("—");
  });

  it("labels due dates by urgency", () => {
    expect(dueLabel(null, NOW).tone).toBe("normal");
    expect(dueLabel("2026-05-31T12:00:00Z", NOW).tone).toBe("overdue");
    expect(dueLabel("2026-06-02T09:00:00Z", NOW).tone).toBe("soon");
    expect(dueLabel("2026-07-01T09:00:00Z", NOW).tone).toBe("normal");
  });
});
