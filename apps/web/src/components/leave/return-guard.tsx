"use client";

import { ShieldCheck, ShieldAlert } from "lucide-react";

import { Panel } from "@/components/shared";
import type { LeaveDetail, ReturnItem as Item, ReturnView } from "@/lib/api/client";

import { ReturnItemRow } from "./return-item";

/** A duty that differs from what the employee had and has not been agreed by them (rule R8). */
export const needsAnswer = (i: Item) =>
  (i.outcome !== "returns" || Boolean(i.phase_until)) && i.employee_agreed !== true;

/**
 * The Return Guard as the main thing on the screen when it stops the leave closing: for each duty
 * that moved or changed without the employee's agreement, what it was, what it is now, who holds
 * it, and the decision that clears it. When nothing is waiting it says so.
 */
export function ReturnGuard({
  leave,
  view,
  isManager,
  isEmployee,
  onDone,
}: {
  leave: LeaveDetail;
  view: ReturnView;
  isManager: boolean;
  isEmployee: boolean;
  onDone: () => void;
}) {
  const first = leave.employee.name.split(" ")[0];
  const waiting = view.items.filter(needsAnswer);
  if (view.items.length === 0) return null;

  if (waiting.length === 0) {
    return (
      <Panel className="border-leaf/30 bg-leaf-soft/60">
        <div className="flex items-start gap-3 px-5 py-4">
          <ShieldCheck className="mt-0.5 size-5 shrink-0 text-leaf" aria-hidden />
          <div>
            <h2 className="text-[15px] font-bold text-leaf">Return Guard: nothing is waiting</h2>
            <p className="mt-0.5 text-[13px] text-ink-2">
              Every duty that differs was answered by {first}. Nothing has moved for good without {first}
              &rsquo;s agreement.
            </p>
          </div>
        </div>
      </Panel>
    );
  }

  return (
    <Panel className="border-crimson/40">
      <header className="flex items-start gap-3 border-b border-rose/60 bg-blush px-5 py-4 text-crimson-ink">
        <ShieldAlert className="mt-0.5 size-5 shrink-0" aria-hidden />
        <div>
          <h2 className="text-[17px] font-bold tracking-tight">
            Return Guard: {waiting.length} {waiting.length === 1 ? "duty is" : "duties are"} waiting for{" "}
            {first}
          </h2>
          <p className="mt-0.5 text-[13px]">
            Rule R8. Nothing moves to a colleague for good without {first}&rsquo;s agreement, so the leave
            cannot close until {isEmployee ? "you decide" : `${first} decides`}.
          </p>
        </div>
      </header>
      <ul className="divide-y divide-line">
        {waiting.map((i) => (
          <ReturnItemRow
            key={i.id}
            item={i}
            leave={leave}
            isManager={isManager}
            isEmployee={isEmployee}
            onDone={onDone}
            guard
          />
        ))}
      </ul>
    </Panel>
  );
}
