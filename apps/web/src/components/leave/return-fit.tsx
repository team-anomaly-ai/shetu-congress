"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { Button, ErrorNote, Panel, PanelHeader } from "@/components/shared";
import { Input } from "@/components/ui/input";
import { api, type LeaveDetail, type ReturnView, unwrap } from "@/lib/api/client";
import { formatDate } from "@/lib/format";

const WEEKS = [2, 4, 6, 8];

/** Return fit (R11): a lighter start if the employee wants one. Never asks why. */
export function ReturnFit({
  leave,
  view,
  isEmployee,
  isManager,
}: {
  leave: LeaveDetail;
  view: ReturnView;
  isEmployee: boolean;
  isManager: boolean;
}) {
  const qc = useQueryClient();
  const first = leave.employee.name.split(" ")[0];
  const names = new Map(leave.team.map((p) => [p.id, p.name.split(" ")[0]]));
  const path = { params: { path: { leave_id: leave.id } } };
  const [editing, setEditing] = useState(false);
  const [weeks, setWeeks] = useState(view.needs?.phase_weeks || 4);
  const [hours, setHours] = useState(view.needs?.hours_per_week?.toString() ?? "");
  const [noTravel, setNoTravel] = useState(view.needs?.no_travel ?? false);
  const done = () => {
    setEditing(false);
    void qc.invalidateQueries({ queryKey: ["return", leave.id] });
  };

  const save = useMutation({
    mutationFn: (phaseWeeks: number) =>
      unwrap(
        api.PUT("/api/v1/leaves/{leave_id}/return/needs", {
          ...path,
          body: {
            phase_weeks: phaseWeeks,
            hours_per_week: phaseWeeks && hours !== "" ? Number(hours) : null,
            no_travel: phaseWeeks > 0 && noTravel,
          },
        }),
      ),
    onSuccess: done,
  });
  const accept = useMutation({
    mutationFn: () => unwrap(api.POST("/api/v1/leaves/{leave_id}/return/phase", path)),
    onSuccess: done,
  });
  const approve = useMutation({
    mutationFn: () => unwrap(api.POST("/api/v1/leaves/{leave_id}/return/phase/approve", path)),
    onSuccess: done,
  });

  const open = leave.status === "returning";
  const phased = view.items.filter((i) => i.phase_until);
  const needs = view.needs;

  return (
    <Panel>
      <PanelHeader
        title="Phased return"
        description={`${first} can choose how much comes back at first. Duties can stay with the colleague who covered them a few weeks longer. Shetu never asks why.`}
        actions={
          isEmployee &&
          open &&
          !editing && (
            <Button size="sm" variant="secondary" onClick={() => setEditing(true)}>
              {needs ? "Change" : "Set my return needs"}
            </Button>
          )
        }
      />
      <div className="grid gap-4 p-5">
        {editing ? (
          <form
            className="grid gap-4"
            onSubmit={(e) => {
              e.preventDefault();
              save.mutate(weeks);
            }}
          >
            <fieldset className="grid gap-1.5">
              <legend className="mb-1.5 text-xs font-semibold text-ink-2">For the first</legend>
              <div className="flex flex-wrap gap-2">
                {WEEKS.map((w) => (
                  <button
                    key={w}
                    type="button"
                    aria-pressed={weeks === w}
                    onClick={() => setWeeks(w)}
                    className={
                      weeks === w
                        ? "rounded-md border border-crimson bg-blush/60 px-3 py-1.5 text-[13px] font-semibold"
                        : "rounded-md border border-line-strong px-3 py-1.5 text-[13px] hover:border-ink-2"
                    }
                  >
                    {w} weeks
                  </button>
                ))}
              </div>
            </fieldset>
            <label className="grid max-w-xs gap-1.5">
              <span className="text-xs font-semibold text-ink-2">
                Hours a week I can take on from my duties
              </span>
              <Input
                inputMode="decimal"
                value={hours}
                onChange={(e) => setHours(e.target.value.replace(/[^\d.]/g, ""))}
                placeholder={`All ${view.first_weeks_hours} is fine`}
              />
            </label>
            <label className="flex items-center gap-2 text-[13px]">
              <input
                type="checkbox"
                checked={noTravel}
                onChange={(e) => setNoTravel(e.target.checked)}
                className="size-4 accent-[var(--color-crimson)]"
              />
              No travel or field visits in these weeks
            </label>
            <div className="flex flex-wrap items-center gap-2">
              <Button type="submit" busy={save.isPending}>
                Save
              </Button>
              {needs && (
                <Button type="button" variant="ghost" onClick={() => save.mutate(0)}>
                  I don&rsquo;t need a lighter start
                </Button>
              )}
              <Button type="button" variant="ghost" onClick={() => setEditing(false)}>
                Cancel
              </Button>
            </div>
          </form>
        ) : !needs ? (
          <p className="text-[13px] text-muted-foreground">
            {isEmployee
              ? `Everything that returns comes back on day one (${view.first_weeks_hours} h/wk). If that is too much at first, set your return needs.`
              : `${first} has not asked for a lighter start. Everything that returns comes back on day one.`}
          </p>
        ) : (
          <p className="text-[13px]">
            For the first {needs.phase_weeks} weeks:{" "}
            {needs.hours_per_week != null ? `up to ${needs.hours_per_week} h/wk` : "no hour limit"}
            {needs.no_travel ? ", no travel" : ""}. Coming back on day one:{" "}
            <span className={view.fit.ok ? "font-semibold" : "font-semibold text-crimson-ink"}>
              {view.first_weeks_hours} h/wk
            </span>
            .
          </p>
        )}

        {!editing && view.suggestions.length > 0 && (
          <div className="grid gap-2 rounded-lg border border-line p-4">
            <p className="text-[13px] font-semibold">
              Shetu suggests keeping these with cover a little longer
            </p>
            <ul className="grid gap-1.5">
              {view.suggestions.map((s) => (
                <li key={s.item_id} className="text-[13px]">
                  <span className="font-medium">{s.duty_title}</span>
                  <span className="text-muted-foreground">
                    {" "}
                    stays with {names.get(s.holder_id) ?? s.holder_id} · {s.reason}
                  </span>
                </li>
              ))}
            </ul>
            {isEmployee ? (
              <div>
                <Button size="sm" onClick={() => accept.mutate()} busy={accept.isPending}>
                  Use this plan
                </Button>
              </div>
            ) : (
              <p className="text-xs text-muted-foreground">Waiting for {first} to accept it.</p>
            )}
          </div>
        )}

        {!editing && phased.length > 0 && (
          <div className="grid gap-2 rounded-lg border border-line p-4">
            <p className="text-[13px] font-semibold">
              Phased return{view.phase_approved ? `, approved by ${leave.manager.name}` : ""}
            </p>
            <ul className="grid gap-1.5">
              {phased.map((i) => (
                <li key={i.id} className="text-[13px]">
                  <span className="font-medium">{i.duty_title}</span>
                  <span className="text-muted-foreground">
                    {" "}
                    stays with {names.get(i.holder_id ?? "") ?? "cover"} and comes back on{" "}
                    {formatDate(i.phase_until!)}
                  </span>
                </li>
              ))}
            </ul>
            {!view.phase_approved &&
              (isManager ? (
                <div>
                  <Button size="sm" onClick={() => approve.mutate()} busy={approve.isPending}>
                    Approve the phased return
                  </Button>
                </div>
              ) : (
                <p className="text-xs text-muted-foreground">Waiting for {leave.manager.name} to approve.</p>
              ))}
          </div>
        )}
        <ErrorNote message={(save.error ?? accept.error ?? approve.error)?.message} />
      </div>
    </Panel>
  );
}
