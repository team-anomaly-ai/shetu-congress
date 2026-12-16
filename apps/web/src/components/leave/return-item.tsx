"use client";

import { useMutation } from "@tanstack/react-query";
import clsx from "clsx";
import { useState } from "react";

import { PersonSelect } from "@/components/person-select";
import { Avatar, Badge, Button, ErrorNote, type Tone } from "@/components/shared";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { api, type LeaveDetail, type ReturnItem, type Schemas, unwrap } from "@/lib/api/client";
import { formatDate } from "@/lib/format";

type Outcome = Schemas["ReturnProposalIn"]["outcome"];

const LABEL: Record<ReturnItem["outcome"], { label: string; tone: Tone }> = {
  returns: { label: "Returns to employee", tone: "leaf" },
  changed: { label: "Changed while away", tone: "gold" },
  stays_with_cover: { label: "Stays with cover", tone: "neutral" },
};

const CHOICES: { value: Outcome; label: string }[] = [
  { value: "returns", label: "Returns unchanged" },
  { value: "changed", label: "Returns, done differently" },
  { value: "extended", label: "Comes back later" },
  { value: "stays_with_cover", label: "Stays with a colleague" },
];

/** One duty at the return: what the manager proposes and what the employee answers. The API checks
 * both, and refuses an answer to a proposal that changed in the meantime (revision). */
export function ReturnItemRow({
  item,
  leave,
  isManager,
  isEmployee,
  onDone,
  guard = false,
}: {
  item: ReturnItem;
  leave: LeaveDetail;
  isManager: boolean;
  isEmployee: boolean;
  onDone: () => void;
  /** Shown inside the Return Guard: then, now and who holds it, then the decision. */
  guard?: boolean;
}) {
  const first = leave.employee.name.split(" ")[0];
  const names = new Map(leave.team.map((p) => [p.id, p.name]));
  const [form, setForm] = useState<"propose" | "dispute" | null>(null);
  const [outcome, setOutcome] = useState<Outcome>("changed");
  const [holder, setHolder] = useState<string | null>(null);
  const [until, setUntil] = useState("");
  const [note, setNote] = useState("");

  const params = { params: { path: { item_id: item.id } } };
  const done = () => {
    setForm(null);
    setNote("");
    onDone();
  };
  const decide = useMutation({
    mutationFn: (decision: "agree" | "return" | "dispute") =>
      unwrap(
        api.POST("/api/v1/return-items/{item_id}/decision", {
          ...params,
          body: { decision, note: decision === "dispute" ? note : "", revision: item.revision },
        }),
      ),
    onSuccess: done,
    onError: onDone, // a stale answer: show what the duty says now
  });
  const propose = useMutation({
    mutationFn: () =>
      unwrap(
        api.POST("/api/v1/return-items/{item_id}/proposal", {
          ...params,
          body: {
            outcome,
            note: outcome === "returns" ? "" : note,
            holder_id: keeps ? holder : null,
            until: outcome === "extended" ? until || null : null,
            revision: item.revision,
          },
        }),
      ),
    onSuccess: done,
    onError: onDone,
  });

  const open = leave.status === "returning";
  const differs = item.outcome !== "returns" || Boolean(item.phase_until);
  const waiting = differs && item.employee_agreed === null;
  const disputed = differs && item.employee_agreed === false;
  const keeps = outcome === "extended" || outcome === "stays_with_cover";
  const tag = LABEL[item.outcome];
  const held = item.covered_by.map((p) => names.get(p) ?? p).join(", then ");

  const startProposal = () => {
    setHolder(item.holder_id ?? item.covered_by.at(-1) ?? null);
    setForm("propose");
  };

  const decision =
    item.outcome === "stays_with_cover"
      ? `Agree that it stays with ${names.get(item.holder_id ?? "") ?? "the colleague"}, or take it back.`
      : item.phase_until
        ? `Agree to the later date, or take it back from day one.`
        : `Agree to the change, or say what is wrong.`;

  return (
    <li className={clsx("grid gap-2 px-5 py-4", !guard && (waiting || disputed) && "bg-blush/60")}>
      {guard ? (
        <>
          <h3 className="text-[15px] font-bold">{item.duty_title}</h3>
          <dl className="grid gap-x-6 gap-y-3 sm:grid-cols-3">
            <div>
              <dt className="text-xs font-semibold text-muted-foreground">Then</dt>
              <dd className="mt-0.5 text-[13px] leading-snug">
                {first} did this before the leave.
                {held && ` Covered meanwhile by ${held}, ${item.hours_per_week} h/wk.`}
              </dd>
            </div>
            <div>
              <dt className="text-xs font-semibold text-muted-foreground">Now</dt>
              <dd className="mt-0.5 text-[13px] leading-snug font-semibold">
                {item.phase_until
                  ? `Comes back to ${first} on ${formatDate(item.phase_until)}.`
                  : item.outcome === "stays_with_cover"
                    ? "Stays with a colleague after the leave."
                    : tag.label + "."}{" "}
                <span className="font-normal">{item.note}</span>
              </dd>
            </div>
            <div>
              <dt className="text-xs font-semibold text-muted-foreground">Held by</dt>
              <dd className="mt-0.5 flex items-center gap-1.5 text-[13px] font-semibold">
                {item.holder_id ? (
                  <>
                    <Avatar name={names.get(item.holder_id) ?? "?"} size="sm" />
                    {names.get(item.holder_id)}
                  </>
                ) : (
                  `${first}, from the first day back`
                )}
              </dd>
            </div>
          </dl>
          <p className="text-[13px] font-bold text-crimson-ink">
            {disputed
              ? `${first} disputes this: ${item.employee_note}`
              : item.outcome === "stays_with_cover"
                ? `${first} has not agreed. Decision needed: ${decision}`
                : `${first} has not answered. Decision needed: ${decision}`}
          </p>
        </>
      ) : (
        <>
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="min-w-0 basis-full text-[14px] font-bold sm:flex-1">{item.duty_title}</h3>
            {item.holder_id && (
              <span className="flex items-center gap-1.5 text-xs text-muted-foreground">
                <Avatar name={names.get(item.holder_id) ?? "?"} size="sm" />
                {names.get(item.holder_id)}
              </span>
            )}
            <Badge tone={item.phase_until ? "gold" : tag.tone}>
              {item.phase_until ? `Back on ${formatDate(item.phase_until)}` : tag.label}
            </Badge>
          </div>
          <p className="text-xs text-muted-foreground">
            {item.note}
            {held && ` Covered by ${held}, ${item.hours_per_week} h/wk.`}
          </p>
          {waiting && (
            <p className="text-xs font-bold text-crimson-ink">
              {item.outcome === "stays_with_cover"
                ? `R8: moved for good without ${first}’s agreement. The leave cannot close until ${first} decides.`
                : `Waiting for ${first}’s answer. The leave cannot close until ${first} decides.`}
            </p>
          )}
          {disputed && (
            <p className="text-xs font-bold text-crimson-ink">
              {first} disputes this: {item.employee_note}
            </p>
          )}
          {differs && item.employee_agreed && <p className="text-xs font-semibold">{first} agreed.</p>}
        </>
      )}

      {open && form === null && (
        <div className="flex flex-wrap gap-2">
          {isEmployee && differs && !item.employee_agreed && (
            <>
              {(item.outcome !== "changed" || item.phase_until) && (
                <Button
                  data-decision="return"
                  size="sm"
                  onClick={() => decide.mutate("return")}
                  busy={decide.isPending}
                >
                  Return it to me
                </Button>
              )}
              <Button
                size="sm"
                variant="secondary"
                data-decision="agree"
                onClick={() => decide.mutate("agree")}
                busy={decide.isPending}
              >
                {item.outcome === "stays_with_cover"
                  ? "I agree it stays"
                  : item.phase_until
                    ? "I agree to the later date"
                    : "I agree to the change"}
              </Button>
              {!disputed && (
                <Button size="sm" variant="ghost" data-decision="dispute" onClick={() => setForm("dispute")}>
                  Something is wrong
                </Button>
              )}
            </>
          )}
          {isManager && (
            <Button size="sm" variant={disputed ? "primary" : "ghost"} onClick={startProposal}>
              {differs ? "Change the proposal" : "Propose something else"}
            </Button>
          )}
        </div>
      )}

      {open && form === "dispute" && (
        <form
          className="grid gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            decide.mutate("dispute");
          }}
        >
          <label className="grid gap-1.5">
            <span className="text-xs font-semibold text-ink-2">What is wrong?</span>
            <Textarea value={note} onChange={(e) => setNote(e.target.value)} maxLength={1000} required />
          </label>
          <div className="flex gap-2">
            <Button size="sm" type="submit" busy={decide.isPending} disabled={!note.trim()}>
              Send to {leave.manager.name}
            </Button>
            <Button size="sm" type="button" variant="ghost" onClick={() => setForm(null)}>
              Cancel
            </Button>
          </div>
        </form>
      )}

      {open && form === "propose" && (
        <form
          className="grid gap-3"
          onSubmit={(e) => {
            e.preventDefault();
            propose.mutate();
          }}
        >
          <fieldset className="grid gap-1.5">
            <legend className="mb-1.5 text-xs font-semibold text-ink-2">After the leave, this duty</legend>
            {CHOICES.map((c) => (
              <label key={c.value} className="flex items-center gap-2 text-[13px]">
                <input
                  type="radio"
                  name={`outcome-${item.id}`}
                  checked={outcome === c.value}
                  onChange={() => setOutcome(c.value)}
                  className="size-4 accent-[var(--color-crimson)]"
                />
                {c.label}
              </label>
            ))}
          </fieldset>
          {keeps && (
            <div className="grid max-w-xs gap-1.5">
              <span className="text-xs font-semibold text-ink-2">Who keeps it</span>
              <PersonSelect
                label={`Who keeps ${item.duty_title}`}
                people={leave.team}
                value={holder}
                onChange={setHolder}
              />
            </div>
          )}
          {outcome === "extended" && (
            <label className="grid max-w-xs gap-1.5">
              <span className="text-xs font-semibold text-ink-2">Comes back on</span>
              <Input type="date" value={until} onChange={(e) => setUntil(e.target.value)} required />
            </label>
          )}
          {outcome !== "returns" && (
            <label className="grid gap-1.5">
              <span className="text-xs font-semibold text-ink-2">Why, so {first} can decide</span>
              <Textarea value={note} onChange={(e) => setNote(e.target.value)} maxLength={1000} required />
            </label>
          )}
          <div className="flex gap-2">
            <Button size="sm" type="submit" busy={propose.isPending}>
              {outcome === "returns" ? "Return it unchanged" : `Send to ${first}`}
            </Button>
            <Button size="sm" type="button" variant="ghost" onClick={() => setForm(null)}>
              Cancel
            </Button>
          </div>
        </form>
      )}
      <ErrorNote message={(decide.error ?? propose.error)?.message} />
    </li>
  );
}
