"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { FastForward, Languages } from "lucide-react";

import { Button, Empty, ErrorNote, Panel, PanelHeader } from "@/components/shared";
import { api, type LeaveDetail, type Person, type ReturnView, unwrap } from "@/lib/api/client";
import { formatDate } from "@/lib/format";
import { useLeaveAction } from "@/lib/leave";
import { needsAnswer } from "@/lib/return-guard";

import { ReturnFit } from "./return-fit";
import { ReturnItemRow } from "./return-item";
import { ReturnGuard } from "./return-guard";
import { RulesInspector } from "./rules-inspector";
import { WhileAway } from "./while-away";

export function ReturnStage({ leave, me, view }: { leave: LeaveDetail; me: Person; view?: ReturnView }) {
  const qc = useQueryClient();
  const isManager = me.id === leave.manager.id;
  const isEmployee = me.id === leave.employee.id;
  const first = leave.employee.name.split(" ")[0];
  const path = { params: { path: { leave_id: leave.id } } };
  const refresh = () => {
    void qc.invalidateQueries({ queryKey: ["return", leave.id] });
    void qc.invalidateQueries({ queryKey: ["leave", leave.id] });
    void qc.invalidateQueries({ queryKey: ["overview"] });
  };

  const forward = useMutation({
    mutationFn: () => unwrap(api.POST("/api/v1/leaves/{leave_id}/demo/fast-forward", path)),
    onSuccess: refresh,
  });
  const open = useMutation({
    mutationFn: () => unwrap(api.POST("/api/v1/leaves/{leave_id}/return/open", path)),
    onSuccess: refresh,
  });
  const explain = useMutation({
    mutationFn: () => unwrap(api.POST("/api/v1/leaves/{leave_id}/return/explain", path)),
  });
  const close = useLeaveAction(leave.id, me.id, () =>
    unwrap(api.POST("/api/v1/leaves/{leave_id}/close", path)),
  );

  const items = view?.items ?? [];
  // A duty waiting for the employee is shown in the Return Guard above, so it is not listed twice.
  const listed = items.filter((i) => !needsAnswer(i));
  const canOpen = Boolean(view && !view.open_problem);
  const jump = (
    <Button data-tour="jump" variant="secondary" onClick={() => forward.mutate()} busy={forward.isPending}>
      <FastForward className="size-3.5" aria-hidden />
      Jump to the return day (demo)
    </Button>
  );

  return (
    <div className="grid gap-5 lg:grid-cols-[minmax(0,1.95fr)_minmax(18rem,1fr)] [&>*]:min-w-0">
      <div className="grid content-start gap-5">
        {view && (
          <ReturnGuard
            leave={leave}
            view={view}
            isManager={isManager}
            isEmployee={isEmployee}
            onDone={refresh}
          />
        )}

        <WhileAway leave={leave} me={me} />

        <Panel>
          <PanelHeader
            title="Return check"
            description={`${first}'s job then and now. Nothing moves to a colleague for good without ${first}'s agreement.`}
          />
          {items.length === 0 ? (
            <Empty title={canOpen ? "Ready to open" : "Not open yet"}>
              {leave.status === "planning"
                ? "Approve a cover plan first."
                : canOpen && !isManager
                  ? `${leave.manager.name} opens the return check. You then answer for every duty that differs.`
                  : canOpen
                    ? `Shetu compares ${first}'s job with what was recorded during the leave. Duties that did not change return to ${first}.`
                    : view?.open_problem}
              {isManager && leave.status === "active" && view && (
                <div className="mt-4 flex flex-wrap justify-center gap-2">
                  {canOpen && (
                    <Button onClick={() => open.mutate()} busy={open.isPending}>
                      Open the return check
                    </Button>
                  )}
                  {jump}
                </div>
              )}
            </Empty>
          ) : listed.length === 0 ? (
            <p className="px-5 py-4 text-[13px] text-muted-foreground">
              Every duty is waiting in the Return Guard above.
            </p>
          ) : (
            <ul className="divide-y divide-line">
              {listed.map((i) => (
                <ReturnItemRow
                  key={i.id}
                  item={i}
                  leave={leave}
                  isManager={isManager}
                  isEmployee={isEmployee}
                  onDone={refresh}
                />
              ))}
            </ul>
          )}
          {leave.status === "returning" && !leave.ended && (
            <div className="grid gap-2 border-t border-line px-5 py-4 text-[13px]">
              <p>
                {first} is away until {formatDate(leave.ends_on)}. Cover, reported changes and the last day
                can still be changed.
              </p>
              {view && view.cover_open.length > 0 && (
                <p className="font-semibold text-crimson-ink">
                  Without approved cover for all days: {view.cover_open.join(", ")}. Settle this in the cover
                  plan.
                </p>
              )}
              {isManager && <div>{jump}</div>}
            </div>
          )}
          <div className="px-5 pb-1">
            <ErrorNote message={(open.error ?? forward.error ?? close.error)?.message} />
          </div>
        </Panel>

        {view && items.length > 0 && (
          <ReturnFit leave={leave} view={view} isEmployee={isEmployee} isManager={isManager} />
        )}

        {isEmployee && items.length > 0 && (
          <Panel>
            <PanelHeader
              title="Your return, explained"
              description="Written by Shetu from the comparison above, in Bangla and English."
              actions={
                !explain.data && (
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => explain.mutate()}
                    busy={explain.isPending}
                  >
                    <Languages className="size-3.5" aria-hidden />
                    Explain
                  </Button>
                )
              }
            />
            {explain.data ? (
              <div className="grid gap-4 p-5 md:grid-cols-2">
                <p className="text-[13px] leading-relaxed">{explain.data.summary_en}</p>
                <p className="font-bangla text-[15px] leading-relaxed">{explain.data.summary_bn}</p>
              </div>
            ) : (
              <p className="px-5 py-4 text-[13px] text-muted-foreground">
                Ask Shetu to explain what changed, in plain words.
              </p>
            )}
            <div className="px-5 pb-1">
              <ErrorNote message={explain.error?.message} />
            </div>
          </Panel>
        )}
      </div>

      {view && items.length > 0 && (
        <RulesInspector
          findings={[view.finding, view.fit]}
          footer={
            isManager ? (
              <div className="grid gap-2">
                <Button
                  className="w-full"
                  disabled={!view.can_close || leave.status === "closed"}
                  busy={close.isPending}
                  onClick={() => close.mutate(undefined)}
                >
                  {leave.status === "closed" ? "Leave closed" : "Close the leave"}
                </Button>
                <p className="text-center text-2xs text-muted-foreground">
                  {leave.status === "closed"
                    ? "Every temporary assignment has ended."
                    : view.can_close
                      ? "Every duty is settled."
                      : !view.finding.ok
                        ? `Waiting for ${first}'s decision.`
                        : !view.fit.ok
                          ? `The return does not fit ${first}'s needs yet.`
                          : view.close_problem}
                </p>
              </div>
            ) : (
              <p className="text-xs text-muted-foreground">Only {leave.manager.name} can close the leave.</p>
            )
          }
        />
      )}
    </div>
  );
}
