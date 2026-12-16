"use client";

import clsx from "clsx";
import {
  ChevronDown,
  RefreshCw,
  Wand2,
  LockKeyhole,
  Check,
  MessageSquareText,
  ShieldCheck,
  Clock3,
} from "lucide-react";
import { useState } from "react";

import { Avatar, Button, Empty, ErrorNote, Panel } from "@/components/shared";
import { api, type LeaveDetail, type Person, type ChangeRequest, unwrap } from "@/lib/api/client";
import { formatDate, formatTaka, weeksBetween } from "@/lib/format";
import { useLeaveAction } from "@/lib/leave";

import { jobCategory, JobTitle } from "@/components/job-title";
import { PersonSelect } from "@/components/person-select";

import { Outbox } from "./outbox";
import { RulesInspector } from "./rules-inspector";

const HOURS = [0, 2, 4, 6, 8, 12];
const COVER_RULES = ["R2", "R3", "R4", "R5", "R6", "R7", "R10", "R12"];

export function CoverStage({
  leave,
  me,
  changes,
  onReview,
}: {
  leave: LeaveDetail;
  me: Person;
  changes: ChangeRequest[];
  onReview: () => void;
}) {
  const isManager = me.id === leave.manager.id;
  // R9 and R12: the manager or HR approves, never the person who prepared the plan.
  const canApprove = isManager || me.role === "hr";
  const isMaker = leave.plan_maker?.id === me.id;
  const [approvedAt, setApprovedAt] = useState<string | null>(null);
  const path = { params: { path: { leave_id: leave.id } } };

  const propose = useLeaveAction(leave.id, me.id, () =>
    unwrap(api.POST("/api/v1/leaves/{leave_id}/cover/propose", path)),
  );
  const approve = useLeaveAction(leave.id, me.id, () =>
    unwrap(
      api.POST("/api/v1/leaves/{leave_id}/cover/approve", {
        ...path,
        body: { plan_version: leave.plan_version }, // the plan on this screen, not a newer one
      }),
    ),
  );
  const reassign = useLeaveAction(leave.id, me.id, (v: { id: string; person: string | null }) =>
    unwrap(
      api.PATCH("/api/v1/assignments/{assignment_id}", {
        params: { path: { assignment_id: v.id } },
        body: { cover_person_id: v.person },
      }),
    ),
  );
  const answer = useLeaveAction(leave.id, me.id, (v: { person: string; hours: number }) =>
    unwrap(
      api.PUT("/api/v1/leaves/{leave_id}/availability/{person_id}", {
        params: { path: { leave_id: leave.id, person_id: v.person } },
        body: { hours_per_week: v.hours },
      }),
    ),
  );

  const setSigning = useLeaveAction(leave.id, me.id, (v: { duty: string; amount: number }) =>
    unwrap(
      api.PATCH("/api/v1/duties/{duty_id}", {
        params: { path: { duty_id: v.duty } },
        body: { signing_needed: v.amount },
      }),
    ),
  );
  const [why, setWhy] = useState<string | null>(null);
  const fit = new Map(leave.fit.map((f) => [f.duty_id, f]));

  const people = new Map(leave.team.map((p) => [p.id, p]));
  const capacity = new Map(leave.capacity.map((c) => [c.person_id, c]));
  const [updating, setUpdating] = useState<string | null>(null);
  const duties = new Map(leave.duties.map((d) => [d.id, d]));
  const hoursMap = new Map(
    leave.capacity.map((c) => [c.person_id, { used: c.here + c.elsewhere, cap: c.total ?? undefined }]),
  );
  const coverPeople = [
    ...new Set(leave.assignments.map((a) => a.cover_person_id).filter(Boolean)),
  ] as string[];
  // An old answer is asked again only while that person's cover still waits for approval (R7).
  const waitingFor = new Set(
    leave.assignments.filter((a) => a.status === "proposed").map((a) => a.cover_person_id),
  );
  const toAsk = coverPeople.filter(
    (p) => p === updating || (waitingFor.has(p) && capacity.get(p)?.ask_again),
  );
  const weeks = weeksBetween(leave.starts_on, leave.ends_on);
  const pending = leave.assignments.some((a) => a.status === "proposed");
  const findings = leave.findings.filter((f) => COVER_RULES.includes(f.rule));
  const hasPlan = leave.assignments.length > 0;
  const approved = hasPlan && !pending;
  const locked = !leave.can_approve || !pending || isMaker;
  const open = changes.filter((c) => c.status === "proposed");
  const assigned = leave.assignments.filter((a) => a.cover_person_id);
  const groups = [...coverPeople, ...(assigned.length < leave.assignments.length ? [null] : [])];
  const reason = approved
    ? approvedAt
      ? `Approved at ${approvedAt} and written to the audit log.`
      : `Every assignment ends by the return date plus ${leave.handback_days} days.`
    : !hasPlan
      ? !leave.duties.length
        ? "The employee needs to map a duty before cover can be proposed."
        : "Propose cover before approval."
      : isMaker
        ? "You prepared this plan, so someone else approves it (R12). Ask HR."
        : !canApprove
          ? `Only ${leave.manager.name} or HR can approve this plan, and never the person who prepared it.`
          : !leave.can_approve
            ? (findings.find((f) => !f.ok)?.message ?? "Approval unlocks when every rule passes.")
            : "Every rule passes.";

  return (
    <div className="cover-layout grid gap-4">
      <section className="rounded-xl border border-[var(--petal-line)] bg-[var(--petal)] p-4 text-[var(--wine)] sm:px-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="grid gap-2">
            <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
              <h2 className="text-xl font-extrabold tracking-tight">Cover plan</h2>
              {hasPlan && (
                <span className="flex items-center gap-1 text-[13px] font-semibold">
                  {approved ? (
                    <Check className="size-4" aria-hidden />
                  ) : (
                    <Clock3 className="size-4" aria-hidden />
                  )}
                  {approved
                    ? "Approved"
                    : leave.can_approve
                      ? isMaker
                        ? "Awaiting HR approval"
                        : "Awaiting approval"
                      : "Needs attention"}
                </span>
              )}
            </div>
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[13px]">
              <b>
                {new Set(assigned.map((a) => a.duty_id)).size} of {leave.duties.length} duties covered
              </b>
              <span className="border-l border-current/30 pl-3">
                {coverPeople.length} {coverPeople.length === 1 ? "colleague" : "colleagues"}
              </span>
              <span className="border-l border-current/30 pl-3">
                {leave.capacity.reduce((sum, c) => sum + c.here, 0)} h/wk
              </span>
              <span className="border-l border-current/30 pl-3">{weeks} weeks</span>
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            {isManager && leave.status === "planning" && (
              <Button
                data-tour="propose"
                variant={hasPlan ? "secondary" : "primary"}
                onClick={() => propose.mutate(undefined)}
                busy={propose.isPending}
                disabled={!leave.duties.length}
                why="The employee needs to map a duty first."
                aria-describedby="plan-reason"
              >
                {hasPlan ? (
                  <RefreshCw className="size-3.5" aria-hidden />
                ) : !leave.duties.length ? (
                  <LockKeyhole aria-hidden />
                ) : (
                  <Wand2 className="size-3.5" aria-hidden />
                )}
                {hasPlan ? "Propose again" : "Propose cover"}
              </Button>
            )}
            {canApprove && (
              <Button
                className="plan-approval"
                aria-describedby="plan-reason"
                disabled={locked}
                why={reason}
                busy={approve.isPending}
                onClick={() =>
                  approve.mutate(undefined, {
                    onSuccess: () =>
                      setApprovedAt(
                        new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
                      ),
                  })
                }
              >
                {approved ? <Check aria-hidden /> : locked ? <LockKeyhole aria-hidden /> : null}
                {approved ? "Plan approved" : `Approve plan as ${me.name.split(" ")[0]}`}
              </Button>
            )}
          </div>
        </div>
        <p
          id="plan-reason"
          className={clsx(
            "mt-3 flex flex-wrap items-center gap-x-2 gap-y-1 text-[13px]",
            pending && "border-t border-[var(--petal-line)] pt-3",
          )}
        >
          {pending && leave.plan_maker && (
            <strong className="inline-flex items-center gap-1">
              <ShieldCheck className="size-4" aria-hidden />
              Prepared by {leave.plan_maker.name}
            </strong>
          )}
          {reason}
        </p>
        <ErrorNote
          message={
            (propose.error ?? approve.error ?? reassign.error ?? answer.error ?? setSigning.error)?.message
          }
        />
      </section>
      {open.length > 0 && (
        <div className="flex flex-wrap items-center gap-2 rounded-lg border border-gold/40 bg-gold-soft px-4 py-3 text-[13px] text-gold-ink">
          <MessageSquareText className="size-4" aria-hidden />
          <b>{open.length === 1 ? "1 change waiting" : `${open.length} changes waiting`}</b>
          {open.length === 1 && <span>{(open[0].parsed as { duty_title?: string }).duty_title}</span>}
          <button
            type="button"
            onClick={onReview}
            className="ml-auto font-bold text-crimson-ink underline underline-offset-4"
          >
            {open.length === 1 ? "Review change" : "Review changes"}
          </button>
        </div>
      )}
      {isManager && toAsk.length > 0 && (
        <Panel className="border-gold/60">
          <header className="border-b border-line bg-gold-soft/60 px-4 py-3">
            <h2 className="text-[13px] font-bold text-gold-ink">
              {toAsk.length === 1 ? "One question" : `${toAsk.length} questions`}
              {pending && " before approval"}
            </h2>
          </header>
          <div className="grid gap-4 p-4 md:grid-cols-2">
            {toAsk.map((pid) => (
              <fieldset key={pid}>
                <legend className="text-[13px] font-semibold">
                  How many extra hours a week can {people.get(pid)?.name} take on in total?
                </legend>
                <p className="mt-1 text-[13px] text-ink-2">
                  Count all cover together, for every leave.{" "}
                  {capacity
                    .get(pid)
                    ?.commitments.map(
                      (c) =>
                        `${c.hours_per_week} h already go to ${c.employee_name}'s leave until ${formatDate(c.ends_on)}.`,
                    )
                    .join(" ")}
                </p>
                <div className="mt-2 grid grid-cols-3 gap-1.5 sm:grid-cols-6">
                  {HOURS.map((h) => (
                    <Button
                      key={h}
                      size="sm"
                      variant="secondary"
                      disabled={answer.isPending}
                      onClick={() =>
                        answer.mutate({ person: pid, hours: h }, { onSuccess: () => setUpdating(null) })
                      }
                    >
                      {h} h
                    </Button>
                  ))}
                </div>
              </fieldset>
            ))}
          </div>
        </Panel>
      )}

      {!leave.duties.length ? (
        <Empty title="Waiting for the Role Map">
          {leave.employee.name.split(" ")[0]} maps the job first. Then Shetu can propose cover.
        </Empty>
      ) : !hasPlan ? (
        <Empty title="No plan yet">
          {isManager
            ? "Propose cover and Shetu suggests a colleague for each duty, with a reason. You stay in control of every assignment."
            : `${leave.manager.name} has not proposed a plan yet.`}
        </Empty>
      ) : (
        <div className="cover-groups">
          {groups.map((pid) => {
            const person = pid ? people.get(pid) : undefined;
            const name = person?.name ?? pid ?? "No owner";
            const c = pid ? capacity.get(pid) : undefined;
            const used = c ? c.here + c.elsewhere : 0;
            const cap = c?.total ?? undefined;
            const over = cap !== undefined && used > cap;
            const units = Math.max(cap ?? 0, used, 1);
            return (
              <section
                data-cover={pid}
                aria-label={name}
                key={pid ?? "unassigned"}
                data-job={pid ? jobCategory(person?.job_title ?? "").tone : "rose"}
                className="cover-group"
              >
                <header>
                  <div className="flex items-center gap-3">
                    {pid && <Avatar name={name} size="lg" />}
                    <div>
                      <h3 className="text-lg font-bold tracking-tight">{name}</h3>
                      {person && <JobTitle title={person.job_title} />}
                    </div>
                  </div>
                  {pid && (
                    <>
                      <p className="mt-4 flex flex-wrap items-baseline justify-between gap-1 text-[13px] font-semibold">
                        <span>
                          <b className="text-base">{used}</b> / {cap ?? "?"} h per week
                        </span>
                        <span className={over ? "text-crimson-deep" : "text-ink-2"}>
                          {cap === undefined
                            ? "Availability needed"
                            : over
                              ? `${used - cap} h over`
                              : cap === used
                                ? "Fully allocated"
                                : `${cap - used} h left`}
                        </span>
                      </p>
                      <div aria-hidden className="mt-2 flex gap-1">
                        {Array.from({ length: Math.min(units, 20) }, (_, i) => (
                          <span key={i} className="h-2 flex-1 overflow-hidden rounded-xs bg-black/10">
                            <span
                              className={clsx(
                                "block h-full",
                                over
                                  ? "bg-crimson"
                                  : cap === undefined || cap === used
                                    ? "bg-ink-2"
                                    : "bg-leaf",
                                c && i < c.elsewhere && "opacity-50",
                              )}
                              style={{
                                width: `${100 * Math.min(1, Math.max(0, (used / units) * Math.min(units, 20) - i))}%`,
                              }}
                            />
                          </span>
                        ))}
                      </div>
                      {c && (
                        <dl className="mt-2.5 grid gap-1 text-[13px]">
                          <div className="flex justify-between gap-2">
                            <dt>This plan</dt>
                            <dd className="font-semibold tabular-nums">{c.here} h</dd>
                          </div>
                          {c.commitments.map((x) => (
                            <div
                              key={`${x.employee_name}-${x.starts_on}-${x.ends_on}`}
                              className="flex justify-between gap-2"
                            >
                              <dt>
                                Already covering {x.employee_name}, until {formatDate(x.ends_on)}
                              </dt>
                              <dd className="shrink-0 font-semibold tabular-nums">{x.hours_per_week} h</dd>
                            </div>
                          ))}
                        </dl>
                      )}
                      {isManager &&
                        cap !== undefined &&
                        leave.status !== "closed" &&
                        !toAsk.includes(pid) && (
                          <button
                            type="button"
                            onClick={() => setUpdating(pid)}
                            className="mt-2 text-[13px] font-semibold text-crimson-ink underline underline-offset-4"
                          >
                            Update their hours
                          </button>
                        )}
                    </>
                  )}
                </header>
                <ul className="divide-y divide-line">
                  {leave.assignments
                    .filter((a) => a.cover_person_id === pid)
                    .map((a) => {
                      const duty = duties.get(a.duty_id);
                      const f = fit.get(a.duty_id);
                      const cannotSign = f?.signing_needed != null && f.signing_limit < f.signing_needed;
                      const waiting = open.some(
                        (c) => duty && (c.parsed as { duty_title?: string }).duty_title === duty.title,
                      );
                      return (
                        <li
                          data-assignment={a.duty_id}
                          key={a.id}
                          className="grid min-w-0 gap-2 p-4 text-[13px] sm:p-5"
                        >
                          <div>
                            <h4 className="text-[15px] font-bold">{duty?.title ?? "Duty"}</h4>
                            <p className="mt-1 text-ink-2 first-letter:uppercase">
                              {duty?.frequency} · {duty?.hours_per_week} h/wk
                            </p>
                            {/* An extension is a second row for the same duty; the dates tell the rows apart. */}
                            <p className="mt-1 text-ink-2">
                              {formatDate(a.starts_on)} to {formatDate(a.ends_on)}
                            </p>
                            {duty && (
                              <SigningAmount
                                amount={duty.signing_needed}
                                editable={isManager && leave.status === "planning"}
                                busy={setSigning.isPending}
                                onSave={(amount) => setSigning.mutate({ duty: duty.id, amount })}
                              />
                            )}
                          </div>
                          {cannotSign && <b className="text-crimson-ink">Signing limit exceeded</b>}
                          {waiting && (
                            <button
                              type="button"
                              className="justify-self-start font-semibold text-gold-ink underline"
                              onClick={onReview}
                            >
                              Change waiting
                            </button>
                          )}
                          {a.rationale && <p className="text-ink-2">{a.rationale}</p>}
                          <div className="flex flex-wrap items-center justify-between gap-1 font-semibold">
                            {f && (
                              <button
                                type="button"
                                aria-expanded={why === a.id}
                                onClick={() => setWhy(why === a.id ? null : a.id)}
                                className="flex items-center gap-1 font-semibold text-crimson underline underline-offset-4"
                              >
                                Why this person
                                <ChevronDown
                                  className={clsx(
                                    "size-3 transition-transform",
                                    why === a.id && "rotate-180",
                                  )}
                                  aria-hidden
                                />
                              </button>
                            )}
                            {isManager && (
                              <PersonSelect
                                compact
                                label={`Cover for ${duty?.title}`}
                                value={a.cover_person_id}
                                people={leave.team}
                                invalid={!a.cover_person_id || over || cannotSign}
                                hours={hoursMap}
                                onChange={(person) => reassign.mutate({ id: a.id, person })}
                              />
                            )}
                          </div>
                          {f && why === a.id && (
                            <FitEvidence fit={f} name={people.get(f.person_id)?.name ?? f.person_id} />
                          )}
                        </li>
                      );
                    })}
                </ul>
              </section>
            );
          })}
        </div>
      )}
      {canApprove && <Outbox leave={leave} personaId={me.id} />}
      <RulesInspector wide findings={hasPlan ? findings : findings.filter((f) => f.rule === "R2")} />
    </div>
  );
}

type Fit = LeaveDetail["fit"][number];

/** The facts behind one cover choice. Facts only: Shetu never scores or ranks people. */
function FitEvidence({ fit, name }: { fit: Fit; name: string }) {
  const first = name.replace(/^Dr\.\s*/, "").split(" ")[0];
  const total = fit.hours_this_leave + fit.hours_elsewhere;
  const over = fit.spare_hours != null && total > fit.spare_hours;
  const elsewhere = fit.hours_elsewhere ? `, with ${fit.hours_elsewhere} h for other leave` : "";
  const cannotSign = fit.signing_needed != null && fit.signing_limit < fit.signing_needed;
  const rows: { label: string; value: string; bad?: boolean }[] = [
    {
      label: "Skills",
      value: fit.skills_matched.length ? fit.skills_matched.join(", ") : "No listed skill matches this duty",
    },
    {
      label: "Load",
      value:
        fit.spare_hours == null
          ? `${total} h/wk${elsewhere}; spare hours not asked yet`
          : `${total} of ${fit.spare_hours} spare h/wk${elsewhere}`,
      bad: over,
    },
    {
      label: "Covered before",
      value: fit.covered_before.length ? fit.covered_before.join("; ") : "Nothing similar on record",
    },
  ];
  if (fit.signing_needed != null) {
    rows.splice(2, 0, {
      label: "Signing",
      value: fit.signing_limit
        ? `${first} can sign up to ${formatTaka(fit.signing_limit)}; this needs ${formatTaka(fit.signing_needed)}`
        : `${first} cannot sign; this needs ${formatTaka(fit.signing_needed)}`,
      bad: cannotSign,
    });
  }
  return (
    <dl className="mt-2 grid gap-1.5 border-l-2 border-line pl-3">
      {rows.map((r) => (
        <div key={r.label} className="grid gap-0.5">
          <dt className="font-semibold text-ink-2">{r.label}</dt>
          <dd className={clsx(r.bad && "font-medium text-crimson-ink")}>{r.value}</dd>
        </div>
      ))}
    </dl>
  );
}

/** How much a duty needs signed. The manager can set it while planning; 0 clears it. */
function SigningAmount({
  amount,
  editable,
  busy,
  onSave,
}: {
  amount: number | null;
  editable: boolean;
  busy: boolean;
  onSave: (amount: number) => void;
}) {
  const [editing, setEditing] = useState(false);
  const [value, setValue] = useState(amount ? String(amount) : "");
  if (editing) {
    return (
      <form
        className="mt-1.5 flex flex-wrap items-center gap-1.5"
        onSubmit={(e) => {
          e.preventDefault();
          onSave(Number(value) || 0);
          setEditing(false);
        }}
      >
        <label className="sr-only" htmlFor="signing">
          Signing amount in taka
        </label>
        <span className="text-xs text-muted-foreground">Tk</span>
        <input
          id="signing"
          inputMode="numeric"
          value={value}
          onChange={(e) => setValue(e.target.value.replace(/\D/g, ""))}
          placeholder="0 = none"
          className="h-7 w-28 rounded-md border border-line-strong bg-panel px-2 text-xs outline-none focus:border-crimson"
        />
        <Button size="sm" type="submit" busy={busy}>
          Save
        </Button>
        <Button size="sm" variant="ghost" type="button" onClick={() => setEditing(false)}>
          Cancel
        </Button>
      </form>
    );
  }
  if (!amount && !editable) return null;
  return (
    <span className="mt-0.5 block text-xs text-ink-2">
      {amount ? `Signs up to ${formatTaka(amount)}` : null}
      {editable && (
        <button
          type="button"
          onClick={() => setEditing(true)}
          className={clsx("font-semibold text-crimson-ink underline underline-offset-2", amount && "ml-2")}
        >
          {amount ? "Change signing limit" : "Needs a signature?"}
        </button>
      )}
    </span>
  );
}
