import { expect, test } from "@playwright/test";

import type { LeaveDetail, ReturnView } from "../src/lib/api/client";
import { coverHoursOn } from "../src/lib/cover-hours";

// Only the fields the count reads.
function leave(status: string, ends_on: string, assignment: object): LeaveDetail {
  return {
    status,
    ends_on,
    duties: [{ id: "d", hours_per_week: 3 }],
    assignments: [{ duty_id: "d", cover_person_id: "karim", status: "approved", ...assignment }],
  } as unknown as LeaveDetail;
}

const running = { starts_on: "2026-10-01", ends_on: "2027-03-31" };

test("cover hours count approved cover that is running today, on its first and last day too", () => {
  const rows = [
    { leave: leave("active", "2027-03-31", running) },
    { leave: leave("active", "2026-12-16", { starts_on: "2026-12-16", ends_on: "2026-12-16" }) },
  ];
  expect(coverHoursOn(rows, "2026-12-16").get("karim")).toBe(6);
});

test("cover hours leave out finished, future, proposed and still-planning cover", () => {
  const rows = [
    { leave: leave("closed", "2026-12-15", { starts_on: "2026-06-01", ends_on: "2026-12-15" }) },
    { leave: leave("active", "2027-06-30", { starts_on: "2026-12-17", ends_on: "2027-06-30" }) },
    { leave: leave("active", "2027-03-31", { ...running, status: "proposed" }) },
    { leave: leave("planning", "2027-03-31", running) },
  ];
  expect(coverHoursOn(rows, "2026-12-16").size).toBe(0);
});

test("cover hours keep duties a colleague still holds during a phased return", () => {
  const over = leave("returning", "2026-11-30", { starts_on: "2026-06-01", ends_on: "2026-11-30" });
  const ret = (phase_until: string, phase_approved: boolean) =>
    ({ phase_approved, items: [{ holder_id: "karim", hours_per_week: 2, phase_until }] }) as ReturnView;
  const on = (r: ReturnView) => coverHoursOn([{ leave: over, ret: r }], "2026-12-16").get("karim");
  expect(on(ret("2026-12-17", true))).toBe(2);
  expect(on(ret("2026-12-16", true))).toBeUndefined();
  expect(on(ret("2026-12-17", false))).toBeUndefined();
});
