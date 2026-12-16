"use client";
import { useQueries } from "@tanstack/react-query";
import {
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  ClipboardList,
  CircleCheck,
  CircleX,
  Clock3,
  History,
  MessageSquareText,
  RotateCcw,
  type LucideIcon,
} from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { JobTitle } from "@/components/job-title";
import { Avatar, Button, Empty, ErrorNote, PageHeader, Panel } from "@/components/shared";
import { Dialog, DialogContent, DialogTitle, DialogDescription, DialogTrigger } from "@/components/ui/dialog";
import { api, unwrap, type Person, type Schemas } from "@/lib/api/client";
import { formatDate } from "@/lib/format";
import { useWorkspace } from "@/lib/overview";
import { usePersona } from "@/lib/persona";
import styles from "./audit.module.css";

type Event = Schemas["AuditOut"] & { actor: string; leaveId: string; start: string };
type Activity = { employee: Person; days: Map<number, Event[]> };
const actions: Record<string, [string, LucideIcon, string]> = {
  leave_created: ["Leave created", CalendarDays, "blue"],
  "cover.proposed": ["Plan proposed", ClipboardList, "blue"],
  "cover.approved": ["Plan approved", CircleCheck, "green"],
  "availability.answered": ["Spare hours recorded", Clock3, "blue"],
  "assignment.changed": ["Assignment changed", History, "amber"],
  "change.reported": ["Change reported", MessageSquareText, "amber"],
  "change.corrected": ["Change corrected", ClipboardList, "amber"],
  "change.approved": ["Change approved", CircleCheck, "green"],
  "change.rejected": ["Change rejected", CircleX, "rose"],
  "return.opened": ["Return check opened", RotateCcw, "blue"],
  "return.proposed": ["Return proposal", ClipboardList, "blue"],
  // Agreeing can be to a changed duty that comes back, so the heading does not say it stays.
  "return.agree": ["Employee agreed", CircleCheck, "green"],
  "return.dispute": ["Employee disputed", CircleX, "rose"],
  "return.return": ["Duty taken back", RotateCcw, "green"],
  "return.needs_set": ["Return needs set", ClipboardList, "blue"],
  "return.phasing_accepted": ["Phasing accepted", CircleCheck, "green"],
  "return.phasing_approved": ["Phasing approved", CircleCheck, "green"],
  "leave.end_changed": ["Last day moved", CalendarDays, "amber"],
  "demo.jumped": ["Demo date jump", CalendarDays, "amber"],
  "leave.closed": ["Leave closed", CircleCheck, "rose"],
  "duty.confirmed": ["Duty confirmed", CircleCheck, "green"],
  "duty.edited": ["Duty edited", ClipboardList, "blue"],
  "duty.removed": ["Duty removed", CircleX, "rose"],
  "duty.signing_set": ["Signing limit changed", ClipboardList, "amber"],
  handover_question_answered: ["Question answered", MessageSquareText, "blue"],
  handover_question_escalated: ["Question escalated", MessageSquareText, "amber"],
};
const dateFmt = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric" });
const timeFmt = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit" });
function actionFor(event: Event): [string, LucideIcon, string] {
  // Never the internal name. A test keeps this list complete (test_audit.py).
  return actions[event.action] ?? ["Activity", History, "blue"];
}

export default function AuditPage() {
  const { me, people, ready } = usePersona();
  const { rows, loading } = useWorkspace(me);
  const readable = rows.filter(({ leave }) => me && (leave.manager.id === me.id || me.role === "hr"));
  const logs = useQueries({
    queries: readable.map(({ leave }) => ({
      queryKey: ["audit", leave.id, me?.id],
      queryFn: () =>
        unwrap(api.GET("/api/v1/leaves/{leave_id}/audit", { params: { path: { leave_id: leave.id } } })),
    })),
  });

  if (!ready) return null;
  if (!me) return null;

  const names = new Map(people.map((p) => [p.id, p.name]));

  // Group by employee ID, even across multiple leaves. Keep the leave link on each event.
  const employees = new Map<string, Activity>();
  const dates = new Set<number>();
  let count = 0;
  for (const [i, { leave }] of readable.entries()) {
    const { employee } = leave;
    const days = employees.get(employee.id)?.days ?? new Map<number, Event[]>();
    employees.set(employee.id, { employee, days });
    for (const entry of logs[i].data ?? []) {
      const day = new Date(entry.at).setHours(0, 0, 0, 0);
      dates.add(day);
      const group = days.get(day) ?? [];
      group.push({
        ...entry,
        actor: names.get(entry.actor_id) ?? "Unknown actor",
        leaveId: leave.id,
        start: leave.starts_on,
      });
      days.set(day, group);
      count++;
    }
  }
  const failed = logs.some((log) => log.isError);
  return (
    <div className="grid gap-5 [&>*]:min-w-0">
      <PageHeader
        title="Audit log"
        description="Who made each change, when it happened and whose leave it affected."
      />
      {failed && <ErrorNote message="Some events could not be loaded. Refresh to try again." />}
      {loading || logs.some((log) => log.isLoading) ? (
        <Panel>
          <Empty title="Loading activity…" />
        </Panel>
      ) : readable.length === 0 ? (
        <Panel>
          <Empty title="Only managers and HR can read the log">Switch to Rafiq Ahmed or Farzana Haque.</Empty>
        </Panel>
      ) : count === 0 ? (
        <Panel>
          <Empty title={failed ? "No events available" : "Nothing logged yet"}>
            Activity appears here when a leave is created.
          </Empty>
        </Panel>
      ) : (
        <AuditBoard rows={[...employees.values()]} days={[...dates].sort((a, b) => a - b)} count={count} />
      )}
    </div>
  );
}

function AuditBoard({ rows, days, count }: { rows: Activity[]; days: number[]; count: number }) {
  const viewport = useRef<HTMLDivElement>(null);
  const [edges, setEdges] = useState({ start: true, end: true });
  useEffect(() => {
    const el = viewport.current!;
    function update() {
      setEdges({ start: el.scrollLeft <= 1, end: el.scrollLeft + el.clientWidth >= el.scrollWidth - 1 });
    }
    // Keep full dates visible beside the pinned column, allowing for the vertical scrollbar.
    function fitDates() {
      const available = el.clientWidth - el.querySelector("th")!.offsetWidth;
      const columns = Math.max(1, Math.floor(available / 180));
      el.style.setProperty("--day-width", `${Math.max(120, available / columns)}px`);
      update();
    }
    fitDates();
    el.scrollLeft = el.scrollWidth;
    update();
    const observer = new ResizeObserver(fitDates);
    observer.observe(el);
    el.addEventListener("scroll", update);
    return () => {
      observer.disconnect();
      el.removeEventListener("scroll", update);
    };
  }, [days.length]);
  function move(direction: number) {
    const el = viewport.current!;
    const employeeWidth = el.querySelector("th")!.offsetWidth;
    el.scrollBy({ left: direction * (el.clientWidth - employeeWidth) });
  }
  return (
    <section className="overflow-hidden rounded-xl border border-[var(--petal-line)] bg-white">
      <header className="flex flex-wrap items-center gap-3 bg-[#eac6d0] p-4 text-ink">
        <h2 className="mr-auto flex items-center gap-2 text-lg font-bold tracking-tight">
          <CalendarDays aria-hidden className="size-5" />
          Activity by employee
        </h2>
        <p className="text-[13px]">
          {rows.length} {rows.length === 1 ? "employee" : "employees"} · {count}{" "}
          {count === 1 ? "event" : "events"}
        </p>
        <div className="flex gap-1 text-ink">
          <Button variant="secondary" size="sm" disabled={edges.start} onClick={() => move(-1)}>
            <ChevronLeft aria-hidden />
            Earlier
          </Button>
          <Button size="sm" variant="secondary" disabled={edges.end} onClick={() => move(1)}>
            Later
            <ChevronRight aria-hidden />
          </Button>
        </div>
      </header>
      <div
        className={styles.viewport}
        role="region"
        aria-label="Audit activity by date"
        tabIndex={0}
        ref={viewport}
      >
        <table className={styles.grid}>
          <caption className="sr-only">Leave activity by employee and date</caption>
          <thead>
            <tr>
              <th scope="col">Employee</th>
              {days.map((day) => (
                <th key={day} scope="col">
                  {dateFmt.format(day)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map(({ employee, days: groups }) => (
              <tr key={employee.id}>
                <th scope="row">
                  <div className="flex items-center gap-2">
                    <span className="hidden sm:inline-flex">
                      <Avatar name={employee.name} size="sm" />
                    </span>
                    <div>
                      {employee.name}
                      <JobTitle title={employee.job_title} />
                    </div>
                  </div>
                </th>
                {days.map((day) => {
                  const events = groups.get(day);
                  return (
                    <td key={day}>{events && <DayEvents employee={employee} day={day} events={events} />}</td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="border-t px-4 py-3 text-xs text-muted-foreground">
        Select an event to see the details and open the leave. Times are local.
      </p>
    </section>
  );
}
function DayEvents({ employee, day, events }: { employee: Person; day: number; events: Event[] }) {
  const ordered = [...events].sort((a, b) => Date.parse(a.at) - Date.parse(b.at));
  const first = ordered[0];
  const many = ordered.length > 1;
  const [title, Icon, tone] = actionFor(first);
  const label = many ? `${ordered.length} events` : title;
  const time = timeFmt.format(new Date(first.at));
  return (
    <Dialog>
      <DialogTrigger asChild>
        <button className={styles.event} data-tone={many ? "rose" : tone}>
          <span className="flex items-center justify-between gap-1">
            {many ? <History aria-hidden className="size-4" /> : <Icon aria-hidden className="size-4" />}
            {many ? "View all" : time}
          </span>
          <strong>{label}</strong>
          <span>{many ? time + " – " + timeFmt.format(new Date(ordered.at(-1)!.at)) : first.actor}</span>
          <span className="sr-only">
            {" "}
            for {employee.name} on {dateFmt.format(day)}
          </span>
        </button>
      </DialogTrigger>
      <DialogContent className="max-h-[85dvh] overflow-y-auto">
        <DialogTitle>
          {employee.name} · {dateFmt.format(day)}
        </DialogTitle>
        <DialogDescription>{label} · Synthetic demo data</DialogDescription>
        <ol className="divide-y">
          {ordered.map((e, i) => (
            <li className="grid gap-1 py-3 text-sm wrap-anywhere" key={i}>
              <div className="flex items-baseline gap-3">
                <time className="text-crimson-ink" dateTime={e.at}>
                  {timeFmt.format(new Date(e.at))}
                </time>
                <strong>{actionFor(e)[0]}</strong>
              </div>
              <p className="font-semibold">{e.actor}</p>
              <p>{e.summary}</p>
              <div className="mt-2 flex flex-wrap justify-between gap-2 text-[13px]">
                <span>Leave from {formatDate(e.start)}</span>
                <Link
                  href={`/leaves/${e.leaveId}`}
                  className="font-bold text-crimson-ink underline underline-offset-4"
                >
                  Open leave
                </Link>
              </div>
            </li>
          ))}
        </ol>
      </DialogContent>
    </Dialog>
  );
}
