import type { LeaveDetail, ReturnView } from "@/lib/api/client";

/**
 * Weekly hours of cover each person holds on `today` (YYYY-MM-DD): approved assignments that are
 * running, and after a leave the duties they keep while the employee returns in phases.
 * A plan still waiting for approval is nobody's commitment, and finished cover is history.
 */
export function coverHoursOn(
  rows: { leave: LeaveDetail; ret?: ReturnView }[],
  today: string,
): Map<string, number> {
  const hours = new Map<string, number>();
  const add = (person: string, h: number) => hours.set(person, (hours.get(person) ?? 0) + h);
  for (const { leave, ret } of rows) {
    if (leave.status === "planning") continue;
    for (const a of leave.assignments) {
      if (a.status !== "approved" || !a.cover_person_id) continue;
      if (a.starts_on > today || a.ends_on < today) continue;
      const duty = leave.duties.find((d) => d.id === a.duty_id);
      if (duty) add(a.cover_person_id, duty.hours_per_week);
    }
    if (!ret?.phase_approved || leave.ends_on >= today) continue;
    for (const item of ret.items) {
      if (item.holder_id && item.phase_until && item.phase_until > today)
        add(item.holder_id, item.hours_per_week);
    }
  }
  return hours;
}
