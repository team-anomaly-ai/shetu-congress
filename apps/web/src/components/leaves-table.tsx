import {
  CalendarDays,
  ChevronRight,
  CircleCheck,
  Clock3,
  MessageSquareText,
  TriangleAlert,
} from "lucide-react";
import Link from "next/link";
import clsx from "clsx";
import { formatDate, weeksBetween } from "@/lib/format";
import type { LeaveRow } from "@/lib/overview";
import { currentStageIndex } from "@/lib/stages";
import { JobTitle } from "./job-title";
import { LeaveStatus, leaveSurfaces } from "./leave-status";
import { Avatar } from "./shared";
import { StageDots } from "./stage-dots";

export function LeaveList({ rows }: { rows: LeaveRow[] }) {
  return (
    <div className="@container overflow-hidden rounded-xl border border-line bg-white">
      <table aria-label="Leaves" className="w-full text-left text-[13px] text-ink @max-[39rem]:block">
        <thead className="bg-[#f4e3e6] text-[var(--wine)] @max-[39rem]:sr-only">
          <tr className="divide-x divide-black/10 border-b border-black/10">
            {["Employee", "Status", "Leave dates", "Current stage", "Manager"].map((label) => (
              <th
                key={label}
                scope="col"
                className="px-2 py-1.5 font-semibold whitespace-nowrap first:pl-3 @min-[52rem]:px-3"
              >
                {label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-line @max-[39rem]:block">
          {rows.map(({ leave, stages }) => {
            const now = stages[currentStageIndex(stages)];
            const start = formatDate(leave.starts_on);
            const end = formatDate(leave.ends_on);
            return (
              <tr
                key={leave.id}
                className="group relative transition-colors focus-within:bg-blush/50 focus-within:outline-2 focus-within:-outline-offset-2 focus-within:outline-crimson hover:bg-blush/50 @max-[39rem]:grid @max-[39rem]:grid-cols-[1fr_auto] @max-[39rem]:items-center @max-[39rem]:gap-x-2 @max-[39rem]:gap-y-1 @max-[39rem]:px-3 @max-[39rem]:py-1.5 @min-[39rem]:[&>*]:px-2 @min-[39rem]:[&>*]:py-1.5 @min-[52rem]:[&>*]:px-3"
              >
                <th scope="row" className="min-w-0 font-normal @min-[39rem]:max-w-[16rem] @min-[39rem]:pl-3!">
                  <div className="flex items-center gap-2">
                    <span className="hidden @min-[52rem]:inline-flex">
                      <Avatar name={leave.employee.name} />
                    </span>
                    <div className="min-w-0 [overflow-wrap:anywhere]">
                      <Link
                        href={`/leaves/${leave.id}`}
                        aria-label={`Open leave for ${leave.employee.name}, ${start}`}
                        className="font-bold underline-offset-4 group-hover:text-crimson-ink group-hover:underline after:absolute after:inset-0 focus-visible:outline-none"
                      >
                        {leave.employee.name}
                      </Link>
                      <JobTitle title={leave.employee.job_title} />
                    </div>
                  </div>
                </th>
                <td className="@max-[39rem]:self-start">
                  <LeaveStatus status={leave.status} />
                </td>
                <td className="text-xs tabular-nums @max-[39rem]:col-span-full @min-[39rem]:@max-[46rem]:w-[7rem] @min-[52rem]:text-[13px]">
                  <span className="whitespace-nowrap">{start}</span> –{" "}
                  <span className="whitespace-nowrap">{end}</span>
                  <span className="text-xs text-muted-foreground @min-[39rem]:block">
                    <span aria-hidden className="@min-[39rem]:hidden">
                      {" "}
                      ·{" "}
                    </span>
                    {weeksBetween(leave.starts_on, leave.ends_on)} weeks
                  </span>
                </td>
                <td className="@max-[39rem]:col-span-full @min-[39rem]:min-w-[8.5rem]">
                  <div className="flex items-center justify-between gap-2 @min-[39rem]:@max-[56rem]:flex-col @min-[39rem]:@max-[56rem]:items-start @min-[39rem]:@max-[56rem]:gap-0">
                    <div>
                      <div className="font-semibold">{now.label}</div>
                      <div
                        className={clsx(
                          "flex items-center gap-1 text-xs",
                          now.state === "blocked"
                            ? "font-semibold text-crimson-ink"
                            : "text-muted-foreground",
                        )}
                      >
                        {now.state === "blocked" && (
                          <TriangleAlert className="size-3.5 shrink-0" aria-hidden />
                        )}
                        {now.note}
                      </div>
                    </div>
                    <StageDots stages={stages} compact />
                  </div>
                </td>
                <td className="@max-[39rem]:col-span-full">
                  <div className="flex items-center justify-between gap-2">
                    <span className="[overflow-wrap:anywhere] @max-[52rem]:text-xs">
                      <span className="text-muted-foreground @min-[39rem]:hidden">Manager · </span>
                      {leave.manager.name}
                    </span>
                    <ChevronRight
                      aria-hidden
                      className="size-4 shrink-0 text-crimson-ink transition-transform group-hover:translate-x-0.5"
                    />
                  </div>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export function LeaveCards({ rows }: { rows: LeaveRow[] }) {
  return (
    <ul className="grid gap-4 min-[1130px]:grid-cols-2">
      {rows.map(({ leave: l, stages }) => {
        const surface = leaveSurfaces[l.status];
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
            className={clsx(
              "leave-card group relative grid min-w-0 content-between gap-4 rounded-xl border border-black/10 p-4 text-ink focus-within:border-ink hover:border-crimson-deep sm:p-5",
              surface.card,
            )}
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
              <CalendarDays className="size-4" aria-hidden />
              <span className="font-medium">
                {formatDate(l.starts_on)} – {formatDate(l.ends_on)}
              </span>
              <span className="border-l border-ink/30 pl-2">
                {weeksBetween(l.starts_on, l.ends_on)} weeks
              </span>
            </div>
            <div
              className={clsx(
                "flex items-center justify-between gap-3 rounded-lg px-3 py-2.5 text-ink",
                surface.tint,
              )}
            >
              <div>
                <b>{now.label}</b>
                <p className="mt-1 flex items-center gap-1.5 text-xs font-medium">
                  <Icon className="size-3.5 shrink-0" aria-hidden />
                  {now.note}
                </p>
              </div>
              <StageDots stages={stages} />
            </div>
            <div className="flex flex-wrap justify-between gap-2 text-[13px]">
              <span>
                <span className="mr-1">Manager</span> {l.manager.name}
              </span>
              <Link
                aria-label={`Open leave for ${l.employee.name}, ${formatDate(l.starts_on)}`}
                href={`/leaves/${l.id}`}
                className="flex items-center gap-1 font-bold text-inherit underline underline-offset-4 after:absolute after:inset-0 after:rounded-xl"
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
