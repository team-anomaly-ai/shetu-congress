"use client";

import { useState } from "react";

import { Avatar, Badge, Button, ErrorNote } from "@/components/shared";
import { Input } from "@/components/ui/input";
import { api, type ChangeRequest, type LeaveDetail, unwrap } from "@/lib/api/client";
import { formatDate } from "@/lib/format";
import { useLeaveAction } from "@/lib/leave";

import { Choice } from "./duty-choice";

type Kind = "cover_unavailable" | "duty_changed" | "new_duty" | "date_change" | "other";

const KIND: Record<Kind, string> = {
  cover_unavailable: "Cover unavailable",
  duty_changed: "Duty changed",
  new_duty: "New duty",
  date_change: "Date change",
  other: "General note",
};

const APPROVE = {
  plan: "Approve and update the plan",
  return: "Approve for the return check",
  record: "Approve as a record",
};

type Parsed = {
  kind?: Kind;
  summary?: string;
  duty_id?: string | null;
  duty_title?: string | null;
  person_id?: string | null;
  effective_from?: string | null;
  match?: "reporter" | "manager" | "model" | "title" | "only_duty" | null;
  revision?: number;
};

const timeFmt = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "short",
  hour: "2-digit",
  minute: "2-digit",
});

/** What approving will do. The API decides it (changes.py); this says it in words. */
function effectText(change: ChangeRequest, names: Map<string, string>, employee: string): string {
  const p = change.parsed as Parsed;
  if (change.effect === "return") {
    return `Approving adds this to the return check, and ${employee} is asked to agree.`;
  }
  if (change.effect === "record") {
    if (p.kind === "date_change") return "Approving only records this. Change the last day below.";
    if (p.kind === "new_duty") {
      return "Approving only records this. It does not add a duty or give it cover.";
    }
    return "Approving only records this. Nothing in the plan changes.";
  }
  const who = p.person_id ? (names.get(p.person_id) ?? "that colleague") : "whoever holds it";
  const from = p.effective_from ? formatDate(p.effective_from) : "today";
  return `Approving takes this duty off ${who} from ${from}.`;
}

function matchText(match: Parsed["match"], reporter: string, manager: string): string | null {
  if (match === "reporter") return `Picked by ${reporter}.`;
  if (match === "manager") return `Chosen by ${manager}.`;
  if (match === "only_duty") return "The only responsibility on their cover link.";
  // Older reports did not record how they were linked.
  return match ? "Matched by Shetu from the words." : null;
}

export function ChangeCard({
  change,
  leave,
  meId,
  names,
  isManager,
  running,
}: {
  change: ChangeRequest;
  leave: LeaveDetail;
  meId: string;
  names: Map<string, string>;
  isManager: boolean;
  running: boolean;
}) {
  const p = change.parsed as Parsed;
  const open = change.status === "proposed";
  const reporter = names.get(change.created_by_id) ?? "Someone";
  const [editing, setEditing] = useState(false);
  const decide = useLeaveAction(leave.id, meId, (approve: boolean) =>
    unwrap(
      api.POST("/api/v1/changes/{change_id}/decision", {
        params: { path: { change_id: change.id } },
        body: { approve, revision: p.revision ?? 0 },
      }),
    ),
  );
  const correcting = isManager && open && running && (editing || !!change.blocker);
  const needsDuty = p.kind === "cover_unavailable" || p.kind === "duty_changed";

  return (
    <li className="grid gap-3 p-5 wrap-anywhere">
      <div className="flex flex-wrap items-center gap-2">
        <Avatar name={reporter} size="sm" />
        <span className="text-[13px] font-semibold">{reporter}</span>
        <span className="ml-auto text-xs text-muted-foreground">
          {timeFmt.format(new Date(change.created_at))}
        </span>
        <span className="flex basis-full flex-wrap gap-2 py-2">
          <Badge tone="neutral">{KIND[p.kind ?? "other"] ?? p.kind}</Badge>
          <Badge tone={open ? "gold" : change.status === "approved" ? "leaf" : "neutral"}>
            {open ? "Waiting for decision" : change.status === "approved" ? "Approved" : "Rejected"}
          </Badge>
        </span>
      </div>
      {p.duty_title ? (
        <div>
          <h3 className="font-bold">{p.duty_title}</h3>
          <p className="text-xs text-muted-foreground">{matchText(p.match, reporter, leave.manager.name)}</p>
        </div>
      ) : (
        needsDuty && <h3 className="font-bold text-crimson-ink">No responsibility linked</h3>
      )}
      {p.summary && <p>{p.summary}</p>}
      <p className="text-[13px] text-muted-foreground italic">&ldquo;{change.raw_text}&rdquo;</p>
      {isManager && open && change.blocker && running && (
        <p className="rounded-lg bg-gold-soft px-3 py-2.5 text-[13px] text-gold-ink">{change.blocker}</p>
      )}
      {isManager && open && running && !change.blocker && (
        <p className="text-[13px] text-muted-foreground">{effectText(change, names, leave.employee.name)}</p>
      )}
      {correcting && (
        <Correction
          key={`${change.id}-${p.revision ?? 0}`}
          change={change}
          leave={leave}
          meId={meId}
          names={names}
          onDone={() => setEditing(false)}
        />
      )}
      {isManager && open && (
        <div className="flex flex-wrap gap-2">
          {running && (
            <Button
              size="sm"
              busy={decide.isPending}
              disabled={!!change.blocker}
              why={change.blocker ?? undefined}
              onClick={() => decide.mutate(true)}
            >
              {APPROVE[change.effect]}
            </Button>
          )}
          <Button size="sm" variant="secondary" onClick={() => decide.mutate(false)}>
            Reject
          </Button>
          {running && !change.blocker && (
            <Button size="sm" variant="ghost" onClick={() => setEditing((v) => !v)}>
              {editing ? "Keep as it is" : "Correct"}
            </Button>
          )}
        </div>
      )}
      <ErrorNote message={decide.error?.message} />
    </li>
  );
}

/** The manager says what the report is really about. The reported words are never changed. */
function Correction({
  change,
  leave,
  meId,
  names,
  onDone,
}: {
  change: ChangeRequest;
  leave: LeaveDetail;
  meId: string;
  names: Map<string, string>;
  onDone: () => void;
}) {
  const p = change.parsed as Parsed;
  const [kind, setKind] = useState<Kind>(p.kind ?? "other");
  const [dutyId, setDutyId] = useState(p.duty_id ?? "");
  const [personId, setPersonId] = useState(p.person_id ?? "");
  const [from, setFrom] = useState(p.effective_from ?? "");
  const [summary, setSummary] = useState(p.summary ?? "");
  const planned = leave.duties.filter((d) => leave.assignments.some((a) => a.duty_id === d.id));
  const holders = [
    ...new Set(
      leave.assignments.flatMap((a) =>
        a.duty_id === dutyId && a.cover_person_id ? [a.cover_person_id] : [],
      ),
    ),
  ];
  const lost = kind === "cover_unavailable";

  const save = useLeaveAction(leave.id, meId, () =>
    unwrap(
      api.PATCH("/api/v1/changes/{change_id}", {
        params: { path: { change_id: change.id } },
        body: {
          kind,
          duty_id: dutyId || null,
          person_id: lost ? personId || null : null,
          effective_from: lost ? from || null : null,
          summary: summary.trim(),
          revision: p.revision ?? 0,
        },
      }),
    ),
  );

  return (
    <form
      className="grid gap-3 rounded-lg border border-line bg-secondary/40 p-3"
      aria-label="Correct this report"
      onSubmit={(e) => {
        e.preventDefault();
        save.mutate(undefined, { onSuccess: onDone });
      }}
    >
      <Choice label="What kind of change" value={kind} onChange={(e) => setKind(e.target.value as Kind)}>
        {Object.entries(KIND).map(([value, label]) => (
          <option key={value} value={value}>
            {label}
          </option>
        ))}
      </Choice>
      <Choice label="Responsibility" value={dutyId} onChange={(e) => setDutyId(e.target.value)}>
        <option value="">Not about one responsibility</option>
        {planned.map((d) => (
          <option key={d.id} value={d.id}>
            {d.title}
          </option>
        ))}
      </Choice>
      {lost && (
        <div className="grid gap-3 sm:grid-cols-2">
          <Choice
            label="Who can no longer hold it"
            value={personId}
            onChange={(e) => setPersonId(e.target.value)}
          >
            <option value="">Choose a colleague</option>
            {holders.map((id) => (
              <option key={id} value={id}>
                {names.get(id) ?? id}
              </option>
            ))}
          </Choice>
          <label className="grid gap-1.5">
            <span className="text-xs font-semibold text-ink-2">From (empty means today)</span>
            <Input type="date" value={from} onChange={(e) => setFrom(e.target.value)} />
          </label>
        </div>
      )}
      <label className="grid gap-1.5">
        <span className="text-xs font-semibold text-ink-2">In one sentence</span>
        <Input value={summary} maxLength={500} onChange={(e) => setSummary(e.target.value)} />
      </label>
      <div>
        <Button
          type="submit"
          size="sm"
          variant="secondary"
          busy={save.isPending}
          disabled={summary.trim().length < 3}
        >
          Save correction
        </Button>
      </div>
      <ErrorNote message={save.error?.message} />
    </form>
  );
}
