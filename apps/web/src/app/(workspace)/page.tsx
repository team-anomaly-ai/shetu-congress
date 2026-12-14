"use client";

import { Illustration } from "@/components/illustration";
import clsx from "clsx";
import { AlertTriangle, ArrowRight, MessageSquareText, Plus } from "lucide-react";
import Link from "next/link";

import { LeaveCalendar } from "@/components/leave-calendar";
import { LeaveCards } from "@/components/leaves-table";
import { Empty, PageHeader, Panel, PanelHeader } from "@/components/shared";
import { buttonVariants } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { ROLE_LABEL } from "@/lib/labels";
import { tasksFor, useWorkspace } from "@/lib/overview";
import { usePersona } from "@/lib/persona";

const metricArt = ["away", "calendar", "waiting", "folder"] as const;
function greeting() {
  const h = new Date().getHours();
  return h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening";
}

export default function Overview() {
  const { me } = usePersona();
  const { rows, loading } = useWorkspace(me);
  if (!me) return null;

  const tasks = tasksFor(me, rows);
  const soon = new Date();
  soon.setDate(soon.getDate() + 60);
  const soonIso = soon.toISOString().slice(0, 10);
  const stats = [
    { label: "On leave now", value: rows.filter((r) => r.leave.status === "active").length },
    {
      label: "Starting in 60 days",
      value: rows.filter((r) => r.leave.status === "planning" && r.leave.starts_on <= soonIso).length,
    },
    {
      label: "Plans awaiting approval",
      value: rows.filter((r) => r.leave.assignments.some((a) => a.status === "proposed")).length,
    },
    {
      label: "Duties held by cover",
      value: rows
        .filter((r) => r.leave.status === "active")
        .reduce((n, r) => n + r.leave.assignments.filter((a) => a.cover_person_id).length, 0),
    },
  ];
  const held = rows.flatMap(({ leave }) =>
    leave.assignments
      .filter((a) => a.cover_person_id === me.id && leave.status !== "closed")
      .map((a) => ({ leave, duty: leave.duties.find((d) => d.id === a.duty_id) })),
  );
  const isOperator = me.role === "manager" || me.role === "hr";

  return (
    <div className="grid gap-6 [&>*]:min-w-0">
      <PageHeader
        title="Overview"
        description={`${greeting()}, ${me.name.replace(/^Dr\.\s*/, "").split(" ")[0]} · ${ROLE_LABEL[me.role]} · ${me.job_title}`}
        actions={
          me.role === "manager" ? (
            <Link href="/leaves/new" className={buttonVariants({ size: "lg" })}>
              <Plus aria-hidden /> New leave
            </Link>
          ) : undefined
        }
      />

      <div className={clsx("grid gap-5 [&>*]:min-w-0", isOperator && "lg:grid-cols-[1.18fr_1fr]")}>
        <Panel className="overflow-hidden border-[#edd09b] bg-[#fffdf8]">
          <header className="flex items-center justify-between bg-[#ffebb7] px-5 text-[#492b06]">
            <h2 className="text-lg font-bold tracking-tight">Needs your attention</h2>
            <Illustration name="attention" className="w-24" />
          </header>
          {loading && !tasks.length ? (
            <div className="grid gap-3 p-5">
              <Skeleton className="h-10" />
              <Skeleton className="h-10" />
            </div>
          ) : tasks.length === 0 ? (
            <Empty title="You're up to date">
              New tasks appear here when a plan, change or return needs you.
            </Empty>
          ) : (
            <ul className="divide-y divide-[#eedfc3] xl:[&>li:only-child>a]:min-h-[132px]">
              {tasks.map((t) => (
                <li key={t.id}>
                  <Link
                    href={`/leaves/${t.leaveId}?stage=${t.stage}`}
                    className="group flex flex-wrap items-center gap-3 px-5 py-5 hover:bg-gold-soft/50"
                  >
                    {t.tone === "crimson" ? (
                      <AlertTriangle className="mt-0.5 size-4 shrink-0 text-crimson" aria-hidden />
                    ) : (
                      <MessageSquareText className="mt-0.5 size-5 shrink-0 text-gold-ink" aria-hidden />
                    )}
                    <span className="min-w-0 flex-1 basis-52">
                      <span
                        className={clsx(
                          "block text-base font-bold",
                          t.tone === "crimson" && "text-crimson-ink",
                        )}
                      >
                        {t.title}
                      </span>
                      <span className="mt-1 block text-[13px] text-muted-foreground">{t.detail}</span>
                    </span>
                    <span className="ml-auto flex items-center gap-1 text-[13px] font-semibold text-crimson-ink underline underline-offset-4">
                      Open leave
                      <ArrowRight
                        className="mt-0.5 size-4 shrink-0 text-crimson-ink transition-transform group-hover:translate-x-0.5"
                        aria-hidden
                      />
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Panel>
        {isOperator && (
          <dl className="grid grid-cols-2 gap-3">
            {stats.map((s, i) => (
              <div
                key={s.label}
                className={clsx(
                  "relative flex flex-col justify-between gap-3 rounded-xl border p-3 sm:p-4",
                  [
                    "border-transparent bg-[#f9e1e4] text-[var(--wine)]",
                    "bg-[#fffdfa] text-[#524239]",
                    "border-transparent bg-[#ffedc6] text-[#63430c]",
                    "border-transparent bg-[#ede5d7] text-[#453c32]",
                  ][i],
                )}
              >
                <dt className="text-[13px] font-semibold">{s.label}</dt>
                <dd className="text-3xl font-extrabold tracking-[-0.02em]">
                  {loading ? <Skeleton className="h-7 w-8" /> : s.value}
                </dd>
                <Illustration name={metricArt[i]} className="absolute right-3 bottom-3 w-12 opacity-80" />
              </div>
            ))}
          </dl>
        )}
      </div>
      <section
        className={
          isOperator ? "rounded-xl border bg-white" : "grid gap-3 [&>header]:border-0 [&>header]:p-0"
        }
      >
        <PanelHeader
          title={isOperator ? "Leave calendar" : "Your leave"}
          description={isOperator ? "Select a name or date bar to open the leave." : undefined}
          actions={
            <Link
              href="/leaves"
              className="text-[13px] font-semibold text-crimson-ink underline underline-offset-4"
            >
              View all leaves
            </Link>
          }
        />
        {loading && !rows.length ? (
          <div className="grid gap-3 p-5">
            {[0, 1, 2].map((i) => (
              <Skeleton key={i} className="h-8" />
            ))}
          </div>
        ) : rows.length ? (
          isOperator ? (
            <LeaveCalendar rows={rows} />
          ) : (
            <LeaveCards rows={rows} />
          )
        ) : (
          <Empty title="No leaves yet">Leaves you manage, take or cover appear here.</Empty>
        )}
      </section>

      {isOperator && rows.length > 0 && (
        <section>
          <h2 className="text-lg font-bold">Leaves</h2>
          <p className="mb-4 text-[13px] text-muted-foreground">Open a leave to see its current stage.</p>
          <LeaveCards rows={rows} />
        </section>
      )}

      {held.length > 0 && (
        <Panel>
          <PanelHeader
            title="Duties you are holding"
            description="Temporary. Each one ends by the return date."
          />
          <ul className="divide-y">
            {held.map(({ leave, duty }) => (
              <li
                key={`${leave.id}-${duty?.id}`}
                className="flex items-center justify-between gap-3 px-5 py-3"
              >
                <span className="text-[13px] font-medium">{duty?.title}</span>
                <span className="text-xs text-muted-foreground">
                  for {leave.employee.name} · {duty?.hours_per_week} h/wk
                </span>
              </li>
            ))}
          </ul>
        </Panel>
      )}
    </div>
  );
}
