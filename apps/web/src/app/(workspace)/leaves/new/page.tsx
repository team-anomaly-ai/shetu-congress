"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import { PersonSelect } from "@/components/person-select";
import { Button, Empty, ErrorNote, PageHeader, Panel, Why } from "@/components/shared";
import { Input } from "@/components/ui/input";
import { api, unwrap } from "@/lib/api/client";
import { usePersona } from "@/lib/persona";

function isoIn(days: number) {
  const d = new Date();
  d.setDate(d.getDate() + days);
  return d.toISOString().slice(0, 10);
}

function weeksBetween(start: string, end: string) {
  const ms = new Date(end).getTime() - new Date(start).getTime();
  return Math.round((ms / 86_400_000 + 1) / 7);
}

/** A manager starts a leave. Only who, when, and the job description: never why. */
function NewLeave() {
  const { me, people, ready } = usePersona();
  const router = useRouter();
  // /leaves/new?employee=<id>&days=<n> pre-fills the form, for example from the mandatory
  // leave page. Never a reason: only who and how long.
  const params = useSearchParams();
  const prefillDays = Number(params.get("days"));
  const qc = useQueryClient();
  const [employee, setEmployee] = useState<string | null>(params.get("employee"));
  const [start, setStart] = useState(isoIn(28));
  const [end, setEnd] = useState(
    isoIn(28 + (prefillDays >= 7 && prefillDays <= 730 ? prefillDays : 7 * 12) - 1),
  );
  const [jd, setJd] = useState("");

  const create = useMutation({
    mutationFn: () =>
      unwrap(
        api.POST("/api/v1/leaves", {
          body: { employee_id: employee ?? "", starts_on: start, ends_on: end, job_description: jd },
        }),
      ),
    onSuccess: (leave) => {
      void qc.invalidateQueries({ queryKey: ["overview"] });
      router.push(`/leaves/${leave.id}`);
    },
  });

  if (!ready || !me) return null;
  if (me.role !== "manager") {
    return (
      <Panel>
        <Empty title="Only a manager can start a leave">
          <Link href="/leaves" className="text-crimson hover:underline">
            Back to all leaves
          </Link>
        </Empty>
      </Panel>
    );
  }

  const team = people.filter(
    (p) =>
      p.organization === me.organization && p.id !== me.id && (p.role === "employee" || p.role === "cover"),
  );
  const chosen = team.find((p) => p.id === employee);
  const weeks = start && end && end >= start ? weeksBetween(start, end) : 0;
  const datesOk = start >= isoIn(0) && weeks >= 1 && weeks <= 104;
  const first = chosen?.name.split(" ")[0] ?? "the employee";

  return (
    <div className="grid max-w-3xl gap-5 [&>*]:min-w-0">
      <PageHeader
        title="New leave"
        description="Choose the employee and the dates. Shetu never asks why someone is away."
      />
      <Panel>
        <form
          className="grid gap-5 p-5 [&_button[role=combobox]]:h-10 [&_button[role=combobox]]:w-full [&_input]:h-10"
          onSubmit={(e) => {
            e.preventDefault();
            if (employee && datesOk) create.mutate();
          }}
        >
          <div className="grid gap-1.5">
            <span className="text-[13px] font-semibold text-ink-2">Who is going on leave</span>
            <PersonSelect
              value={employee}
              people={team}
              onChange={setEmployee}
              label="Who is going on leave"
              emptyLabel="Choose a person"
              searchable
            />
            {chosen && (
              <span className="text-xs text-muted-foreground">
                {chosen.job_title} · {chosen.team}
              </span>
            )}
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <label className="grid gap-1.5">
              <span className="text-[13px] font-semibold text-ink-2">First day away</span>
              <Input type="date" value={start} min={isoIn(0)} onChange={(e) => setStart(e.target.value)} />
            </label>
            <label className="grid gap-1.5">
              <span className="text-[13px] font-semibold text-ink-2">Last day away</span>
              <Input type="date" value={end} min={start} onChange={(e) => setEnd(e.target.value)} />
            </label>
          </div>
          <p className={datesOk ? "text-xs text-muted-foreground" : "text-xs text-crimson-ink"}>
            {datesOk
              ? `About ${weeks} week${weeks === 1 ? "" : "s"}. Cover ends on the last day; the return check starts the day after.`
              : "Choose dates from today onward, between 1 week and 2 years apart."}
          </p>

          <label className="grid gap-1.5">
            <span className="text-[13px] font-semibold text-ink-2">Job description (optional)</span>
            <textarea
              rows={4}
              value={jd}
              maxLength={4000}
              onChange={(e) => setJd(e.target.value)}
              placeholder={
                "Accounts Officer\n- Reconcile bank accounts every month.\n- Process vendor payments."
              }
              className="resize-y rounded-lg border border-line-strong bg-panel px-3 py-2 text-[13px] outline-none placeholder:text-muted-foreground focus:border-crimson"
            />
            <span className="text-xs text-muted-foreground">
              Shetu compares it with what {first} says in the interview, to find duties the paper misses.
            </span>
          </label>

          <div className="flex flex-wrap items-center gap-3 border-t border-line pt-4">
            <Button
              type="submit"
              busy={create.isPending}
              disabled={!employee || !datesOk}
              why={!employee ? "Choose who is going on leave." : "Check the dates."}
            >
              Create leave
            </Button>
            {(!employee || !datesOk) && (
              <Why>{!employee ? "Choose who is going on leave first." : "Fix the dates above first."}</Why>
            )}
            <Link
              href="/leaves"
              className="text-[13px] font-semibold text-crimson-ink underline underline-offset-4"
            >
              Cancel
            </Link>
            <span className="text-xs text-muted-foreground">
              Next, {first} gets a short interview to map the job.
            </span>
          </div>
          <ErrorNote message={create.error?.message} />
        </form>
      </Panel>
    </div>
  );
}

export default function NewLeavePage() {
  return (
    <Suspense>
      <NewLeave />
    </Suspense>
  );
}
