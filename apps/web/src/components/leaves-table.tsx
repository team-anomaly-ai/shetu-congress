import {
  CalendarDays,
  CalendarClock,
  CalendarRange,
  ChevronRight,
  CircleCheck,
  Clock3,
  CornerUpLeft,
  MessageSquareText,
  TriangleAlert,
} from "lucide-react";
import Link from "next/link";
import { formatDate, weeksBetween } from "@/lib/format";
import { STATUS_LABEL } from "@/lib/labels";
import type { LeaveRow } from "@/lib/overview";
import { currentStageIndex } from "@/lib/stages";
import { JobTitle } from "./job-title";
import { Avatar, Badge } from "./shared";
import { StageDots } from "./stage-dots";

const statusStyle = {
  planning: ["gold", CalendarClock],
  active: ["crimson", CalendarRange],
  returning: ["neutral", CornerUpLeft],
  closed: ["leaf", CircleCheck],
} as const;

export function LeaveStatus({ status }: { status: LeaveRow["leave"]["status"] }) {
  const [tone, Icon] = statusStyle[status];
  return (
    <Badge tone={tone}>
      <Icon aria-hidden className="size-3.5" />
      {STATUS_LABEL[status]}
    </Badge>
  );
}
export function LeaveCards({ rows }: { rows: LeaveRow[] }) {
  return (
    <ul className="grid gap-4 min-[1130px]:grid-cols-2">
      {rows.map(({ leave: l, stages }) => {
        const now = stages[currentStageIndex(stages)];
        const Icon =
          now.state === "done"
            ? CircleCheck
            : now.state === "blocked"
              ? TriangleAlert
              : now.id === "map"
                ? MessageSquareText
                : Clock3;
        return (
          <li
            key={l.id}
            className="group relative grid min-w-0 content-between gap-4 rounded-xl border bg-white p-4 focus-within:border-crimson hover:border-rose sm:p-5"
          >
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div className="flex min-w-0 flex-1 basis-44 items-center gap-3">
                <Avatar size="lg" name={l.employee.name} />
                <div className="min-w-0">
                  <h3 className="mb-1 text-base font-bold">{l.employee.name}</h3>
                  <JobTitle title={l.employee.job_title} />
                </div>
              </div>
              <LeaveStatus status={l.status} />
            </div>
            <div className="flex flex-wrap items-center gap-2 text-[13px]">
              <CalendarDays className="size-4 text-ink-2" aria-hidden />
              <span className="font-medium">
                {formatDate(l.starts_on)} – {formatDate(l.ends_on)}
              </span>
              <span className="border-l border-line-strong pl-2">
                {weeksBetween(l.starts_on, l.ends_on)} weeks
              </span>
            </div>
            <div className="flex items-center justify-between gap-3 rounded-lg bg-[#faf7f1] px-3 py-2.5">
              <div>
                <b>{now.label}</b>
                <p
                  className={
                    now.state === "done"
                      ? "text-leaf"
                      : now.state === "blocked" || now.id === "cover"
                        ? "text-gold-ink"
                        : "text-ink-2"
                  }
                >
                  <span className="mt-1 flex items-center gap-1.5 text-xs font-medium">
                    <Icon className="size-3.5 shrink-0" aria-hidden />
                    {now.note}
                  </span>
                </p>
              </div>
              <StageDots stages={stages} />
            </div>
            <div className="flex flex-wrap justify-between gap-2 text-[13px]">
              <span>
                <span className="mr-1 text-muted-foreground">Manager</span> {l.manager.name}
              </span>
              <Link
                aria-label={`Open leave for ${l.employee.name}, ${formatDate(l.starts_on)}`}
                href={`/leaves/${l.id}`}
                className="flex items-center gap-1 font-bold text-crimson-ink underline underline-offset-4 after:absolute after:inset-0 after:rounded-xl"
              >
                Open leave
                <ChevronRight
                  aria-hidden
                  className="size-4 transition-transform group-hover:translate-x-0.5"
                />
              </Link>
            </div>
          </li>
        );
      })}
    </ul>
  );
}
