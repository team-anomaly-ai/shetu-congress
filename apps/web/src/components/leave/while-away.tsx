"use client";

import { useQuery } from "@tanstack/react-query";

import { Badge, ErrorNote, Panel, PanelHeader, type Tone } from "@/components/shared";
import { api, type LeaveDetail, type Person, unwrap } from "@/lib/api/client";
import { formatDate } from "@/lib/format";

const STATUS: Record<string, { label: string; tone: Tone }> = {
  approved: { label: "Approved", tone: "leaf" },
  rejected: { label: "Rejected", tone: "neutral" },
  proposed: { label: "Waiting for decision", tone: "gold" },
};

/**
 * What happened during the leave, for the employee on the way back. The list is built by the API
 * from the records, with no model involved. Nothing is sent while the employee is away (rule R5);
 * it appears here when they return.
 */
export function WhileAway({ leave, me }: { leave: LeaveDetail; me: Person }) {
  const isEmployee = me.id === leave.employee.id;
  // SECURITY: the API makes the same check; this only avoids a request that would be refused.
  const allowed = isEmployee || me.id === leave.manager.id || me.role === "hr";
  const back = leave.status === "returning" || leave.status === "closed";
  const away = useQuery({
    queryKey: ["away", leave.id, me.id],
    queryFn: () =>
      unwrap(api.GET("/api/v1/leaves/{leave_id}/away", { params: { path: { leave_id: leave.id } } })),
    enabled: allowed && back,
  });
  if (!allowed || !back) return null;
  const items = away.data ?? [];

  return (
    <Panel className="tour-history">
      <PanelHeader
        title={isEmployee ? "While you were away" : `While ${leave.employee.name.split(" ")[0]} was away`}
        description="Changes reported during the leave, and questions the handover could not answer. Taken from the records, not written by AI."
      />
      {away.data && items.length === 0 ? (
        <p className="px-5 py-4 text-[13px] text-muted-foreground">
          No changes or unanswered questions were recorded.
        </p>
      ) : (
        <ul className="divide-y divide-line">
          {items.map((i) => {
            const s = i.status ? STATUS[i.status] : null;
            return (
              <li key={`${i.kind}-${i.at}`} className="grid gap-1.5 px-5 py-3.5">
                <div className="flex flex-wrap items-center gap-2">
                  <p className="text-xs text-muted-foreground">
                    {formatDate(i.at.slice(0, 10))}
                    {i.kind === "change" ? ` · reported by ${i.by ?? "someone"}` : " · asked, not answered"}
                  </p>
                  {s && (
                    <span className="ml-auto">
                      <Badge tone={s.tone}>{s.label}</Badge>
                    </span>
                  )}
                </div>
                <p className="text-[13px] leading-relaxed">{i.text}</p>
              </li>
            );
          })}
        </ul>
      )}
      <div className="px-5 pb-1">
        <ErrorNote message={away.error?.message} />
      </div>
    </Panel>
  );
}
