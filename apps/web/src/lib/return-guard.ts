import type { ReturnItem } from "@/lib/api/client";

/** A duty that differs from what the employee had and has not been agreed by them (rule R8). */
export const needsAnswer = (i: ReturnItem) =>
  (i.outcome !== "returns" || Boolean(i.phase_until)) && i.employee_agreed !== true;
