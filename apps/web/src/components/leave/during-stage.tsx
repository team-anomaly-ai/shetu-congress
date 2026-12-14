"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";

import { useState } from "react";

import { Avatar, Badge, Button, Empty, ErrorNote, Panel, PanelHeader } from "@/components/shared";
import { Input } from "@/components/ui/input";
import { api, type ChangeRequest, type LeaveDetail, type Person, unwrap } from "@/lib/api/client";
import { formatDate } from "@/lib/format";
import { useLeaveAction } from "@/lib/leave";

import { AskHandover } from "./ask-handover";

const KIND: Record<string, string> = {
  cover_unavailable: "Cover unavailable",
  duty_changed: "Duty changed",
  new_duty: "New duty",
  date_change: "Date change",
  other: "Other",
};

const timeFmt = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "short",
  hour: "2-digit",
  minute: "2-digit",
});

/** What the API will do on approval (decide_change): only a lost cover moves work in the plan. */
function effect(change: ChangeRequest, names: Map<string, string>): string {
  const p = change.parsed as {
    kind?: string;
    duty_id?: string | null;
    person_id?: string | null;
    effective_from?: string | null;
  };
  if (p.kind === "duty_changed" && p.duty_id) {
    return "Approving records this. The employee sees it at their return and answers it then.";
  }
  if (p.kind !== "cover_unavailable" || !p.duty_id) {
    return "Approving records this. It does not move any duty in the plan.";
  }
  const who = p.person_id ? (names.get(p.person_id) ?? "that colleague") : "everyone holding it";
  return p.effective_from
    ? `Approving takes this duty off ${who} from ${formatDate(p.effective_from)}.`
    : `No start date was read, so approving takes this duty off ${who} from today.`;
}

export function DuringStage({
  leave,
  me,
  changes,
}: {
  leave: LeaveDetail;
  me: Person;
  changes: ChangeRequest[];
}) {
  const qc = useQueryClient();
  const [text, setText] = useState("");
  const isManager = me.id === leave.manager.id;
  const canReport = isManager || leave.assignments.some((a) => a.cover_person_id === me.id);
  // Preparing the return does not end the leave: changes and the last day work until it closes.
  const running = leave.status === "active" || leave.status === "returning";
  const first = leave.employee.name.split(" ")[0];
  const names = new Map([...leave.team, leave.manager].map((p) => [p.id, p.name]));

  const report = useMutation({
    mutationFn: (t: string) =>
      unwrap(
        api.POST("/api/v1/leaves/{leave_id}/changes", {
          params: { path: { leave_id: leave.id } },
          body: { text: t },
        }),
      ),
    onSuccess: () => {
      setText("");
      void qc.invalidateQueries({ queryKey: ["changes", leave.id] });
    },
  });
  const decide = useLeaveAction(leave.id, me.id, (v: { id: string; approve: boolean }) =>
    unwrap(
      api.POST("/api/v1/changes/{change_id}/decision", {
        params: { path: { change_id: v.id } },
        body: { approve: v.approve },
      }),
    ),
  );

  const [end, setEnd] = useState(leave.ends_on);
  const moveEnd = useLeaveAction(leave.id, me.id, (ends_on: string) =>
    unwrap(
      api.PUT("/api/v1/leaves/{leave_id}/end", {
        params: { path: { leave_id: leave.id } },
        body: { ends_on },
      }),
    ),
  );

  const sorted = [...changes].sort(
    (a, b) => Number(b.status === "proposed") - Number(a.status === "proposed"),
  );

  return (
    <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1.45fr)_minmax(19rem,1fr)] [&>*]:min-w-0">
      <Panel className="decision-panel">
        <PanelHeader
          title="Changes during leave"
          description={`Changes stay open until ${leave.manager.name} decides. Nothing is ever sent to ${first} during the leave.`}
          actions={
            changes.some((c) => c.status === "proposed") && (
              <Badge tone="gold">{changes.filter((c) => c.status === "proposed").length} open</Badge>
            )
          }
        />
        {sorted.length === 0 ? (
          <Empty title="No changes reported">
            When a covering colleague can no longer hold a duty, or a duty changes, it appears here.
          </Empty>
        ) : (
          <ul className="divide-y divide-line">
            {sorted.map((c) => {
              const p = c.parsed as { kind?: string; summary?: string; duty_title?: string | null };
              const open = c.status === "proposed";
              return (
                <li key={c.id} className="grid gap-3 p-5 wrap-anywhere">
                  <div className="flex flex-wrap items-center gap-2">
                    <Avatar name={names.get(c.created_by_id) ?? "?"} size="sm" />
                    <span className="text-[13px] font-semibold">
                      {names.get(c.created_by_id) ?? "Someone"}
                    </span>
                    <span className="ml-auto text-xs text-muted-foreground">
                      {timeFmt.format(new Date(c.created_at))}
                    </span>
                    <span className="flex basis-full flex-wrap gap-2 py-2">
                      <Badge tone="neutral">{KIND[p.kind ?? "other"] ?? p.kind}</Badge>
                      <Badge tone={open ? "gold" : c.status === "approved" ? "leaf" : "neutral"}>
                        {open ? "Waiting for decision" : c.status === "approved" ? "Approved" : "Rejected"}
                      </Badge>
                    </span>
                  </div>
                  {p.duty_title && <h3 className="font-bold">{p.duty_title}</h3>}
                  {p.summary && <p>{p.summary}</p>}
                  <p className="text-[13px] text-muted-foreground italic">&ldquo;{c.raw_text}&rdquo;</p>
                  {isManager && open && running && (
                    <p className="text-[13px] text-muted-foreground">{effect(c, names)}</p>
                  )}
                  {isManager && open && (
                    <div className="flex flex-wrap gap-2">
                      {running && (
                        <Button
                          size="sm"
                          busy={decide.isPending}
                          onClick={() => decide.mutate({ id: c.id, approve: true })}
                        >
                          Approve change and re-check plan
                        </Button>
                      )}
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => decide.mutate({ id: c.id, approve: false })}
                      >
                        Reject
                      </Button>
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
        )}
      </Panel>

      <div className="grid content-start gap-5">
        <Panel className="message-panel">
          <PanelHeader
            title="Report a change"
            description="Describe the change in Bangla, English or Banglish."
          />
          <div className="p-4">
            {leave.status === "planning" ? (
              <p className="text-[13px] text-muted-foreground">
                Changes open once the cover plan is approved.
              </p>
            ) : !running ? (
              <p className="text-[13px] text-muted-foreground">This leave is closed.</p>
            ) : canReport ? (
              <form
                className="grid gap-2"
                onSubmit={(e) => {
                  e.preventDefault();
                  if (text.trim().length >= 3) report.mutate(text.trim());
                }}
              >
                <label htmlFor="change" className="text-xs font-semibold text-ink-2">
                  What changed?
                </label>
                <textarea
                  id="change"
                  rows={3}
                  value={text}
                  onChange={(e) => setText(e.target.value)}
                  placeholder="e.g. The deadline for settling staff advances moved to Friday."
                  className="min-w-0 resize-y rounded-lg border border-line-strong bg-panel px-3 py-2 text-[13px] outline-none placeholder:text-muted-foreground focus:border-crimson"
                />
                <Button type="submit" busy={report.isPending} disabled={text.trim().length < 3}>
                  Report a change
                </Button>
              </form>
            ) : (
              <p className="text-[13px] text-muted-foreground">
                Only the manager or a covering colleague can report a change.
              </p>
            )}
            <ErrorNote message={(report.error ?? decide.error)?.message} />
          </div>
        </Panel>
        {leave.status !== "planning" && <AskHandover leave={leave} />}
        {isManager && running && (
          <Panel>
            <PanelHeader
              title="Last day of the leave"
              description={`If the leave gets longer, the added days need an approved cover plan. If ${first} returns early, set the last day away. Shetu never asks why.`}
            />
            <form
              className="flex flex-wrap items-end gap-2 p-4"
              onSubmit={(e) => {
                e.preventDefault();
                moveEnd.mutate(end);
              }}
            >
              <label className="grid gap-1.5">
                <span className="text-xs font-semibold text-ink-2">Last day</span>
                <Input type="date" value={end} onChange={(e) => setEnd(e.target.value)} required />
              </label>
              <Button
                type="submit"
                variant="secondary"
                busy={moveEnd.isPending}
                disabled={!end || end === leave.ends_on}
              >
                Change the last day
              </Button>
              <ErrorNote message={moveEnd.error?.message} />
            </form>
          </Panel>
        )}
      </div>
    </div>
  );
}
