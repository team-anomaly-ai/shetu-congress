"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";

import { useState } from "react";

import { Badge, Button, Empty, ErrorNote, Panel, PanelHeader, Why } from "@/components/shared";
import { Input } from "@/components/ui/input";
import { api, type ChangeRequest, type LeaveDetail, type Person, unwrap } from "@/lib/api/client";
import { useDraft } from "@/lib/draft";
import { formatDate } from "@/lib/format";
import { useLeaveAction } from "@/lib/leave";

import { AskHandover } from "./ask-handover";
import { ChangeCard } from "./change-card";
import { Choice } from "./duty-choice";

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
  const [text, setText] = useDraft(`change.${leave.id}`);
  const [about, setAbout] = useState("");
  const isManager = me.id === leave.manager.id;
  const canReport = isManager || leave.assignments.some((a) => a.cover_person_id === me.id);
  // Preparing the return does not end the leave: changes and the last day work until it closes.
  const running = leave.status === "active" || leave.status === "returning";
  const first = leave.employee.name.split(" ")[0];
  const names = new Map([...leave.team, leave.manager].map((p) => [p.id, p.name]));

  // The manager may name any planned duty; a covering colleague only one they hold.
  const pickable = leave.duties.filter((d) =>
    leave.assignments.some((a) => a.duty_id === d.id && (isManager || a.cover_person_id === me.id)),
  );

  const report = useMutation({
    mutationFn: (t: string) =>
      unwrap(
        api.POST("/api/v1/leaves/{leave_id}/changes", {
          params: { path: { leave_id: leave.id } },
          body: { text: t, duty_id: about || null },
        }),
      ),
    onSuccess: () => {
      setText("");
      setAbout("");
      void qc.invalidateQueries({ queryKey: ["changes", leave.id] });
    },
  });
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
            {sorted.map((c) => (
              <ChangeCard
                key={c.id}
                change={c}
                leave={leave}
                meId={me.id}
                names={names}
                isManager={isManager}
                running={running}
              />
            ))}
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
                <Choice
                  label="Responsibility (optional)"
                  value={about}
                  onChange={(e) => setAbout(e.target.value)}
                >
                  <option value="">Let Shetu work it out</option>
                  {pickable.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.title}
                    </option>
                  ))}
                </Choice>
                <Button
                  type="submit"
                  busy={report.isPending}
                  disabled={text.trim().length < 3}
                  why="Write a few words about the change first."
                >
                  Report a change
                </Button>
              </form>
            ) : (
              <p className="text-[13px] text-muted-foreground">
                Only the manager or a covering colleague can report a change.
              </p>
            )}
            <ErrorNote message={report.error?.message} />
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
                why="Pick a different last day first."
              >
                Change the last day
              </Button>
              {(!end || end === leave.ends_on) && (
                <Why>
                  The last day is already {formatDate(leave.ends_on)}. Pick another date to change it.
                </Why>
              )}
              <ErrorNote message={moveEnd.error?.message} />
            </form>
          </Panel>
        )}
      </div>
    </div>
  );
}
