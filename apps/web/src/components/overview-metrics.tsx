import clsx from "clsx";
import { ArrowRight, ChevronRight } from "lucide-react";
import Link from "next/link";

import { Illustration } from "@/components/illustration";
import { Avatar } from "@/components/shared";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { formatDate } from "@/lib/format";
import { STATUS_LABEL } from "@/lib/labels";
import { hasPendingPlan, type LeaveRow } from "@/lib/overview";

function leaveItem({ leave }: LeaveRow) {
  return {
    id: leave.id,
    href: `/leaves/${leave.id}`,
    title: leave.employee.name,
    avatar: leave.employee.name,
    detail: leave.employee.job_title,
    dates: `${formatDate(leave.starts_on)} – ${formatDate(leave.ends_on)}`,
  };
}

export function OverviewMetrics({ rows, loading }: { rows: LeaveRow[]; loading: boolean }) {
  // Compare calendar days in the same local time zone as the leave calendar.
  const now = new Date();
  const soon = new Date(Date.UTC(now.getFullYear(), now.getMonth(), now.getDate()));
  const todayIso = soon.toISOString().slice(0, 10);
  soon.setUTCDate(soon.getUTCDate() + 60);
  const soonIso = soon.toISOString().slice(0, 10);
  const active = rows.filter(({ leave }) => leave.status === "active");
  const stats = [
    {
      color: "bg-[#eac6d0]",
      art: "away",
      label: STATUS_LABEL.active,
      description: "Select an employee to open their leave.",
      action: "Open leave",
      items: active.map(leaveItem),
      empty: "There are no active leaves.",
    },
    {
      color: "bg-[#d8cbea]",
      art: "calendar",
      label: "Starting within 60 days",
      description: `Planned leaves through ${formatDate(soonIso)}, earliest first.`,
      action: "Open leave",
      items: rows
        .filter(
          ({ leave }) =>
            leave.status === "planning" && leave.starts_on >= todayIso && leave.starts_on <= soonIso,
        )
        .sort((a, b) => a.leave.starts_on.localeCompare(b.leave.starts_on))
        .map(leaveItem),
      empty: "No leave starts in the next 60 days.",
    },
    {
      color: "bg-[#f3d6a6]",
      art: "waiting",
      label: "Plans awaiting approval",
      description: "Select an employee to review their cover plan.",
      action: "Open cover plan",
      items: rows
        .filter(({ leave }) => hasPendingPlan(leave))
        .map((row) => {
          const cover = row.stages.find((stage) => stage.id === "cover");
          return {
            ...leaveItem(row),
            href: `/leaves/${row.leave.id}?stage=cover`,
            detail: (
              <span
                className={clsx(
                  "font-semibold",
                  cover?.state === "blocked" && "text-crimson-ink",
                  row.leave.can_approve && "text-leaf",
                )}
              >
                {cover?.note}
              </span>
            ),
          };
        }),
      empty: "No cover plans are awaiting approval.",
    },
    {
      color: "bg-[#a4c8b8]",
      art: "coverFolder",
      label: "Cover assignments",
      description:
        "Proposed and approved assignments for active leaves. Select a duty to open its cover plan.",
      action: "Open cover plan",
      items: active.flatMap(({ leave }) =>
        leave.assignments
          .filter((a) => a.cover_person_id)
          .map((a) => {
            const person = leave.team.find((p) => p.id === a.cover_person_id);
            return {
              id: a.id,
              avatar: null,
              href: `/leaves/${leave.id}?stage=cover`,
              title: leave.duties.find((d) => d.id === a.duty_id)?.title ?? "Cover duty",
              detail: `${person?.name ?? "Cover colleague"} for ${leave.employee.name} · ${a.status === "proposed" ? "Proposed" : "Approved"}`,
              dates: `${formatDate(a.starts_on)} – ${formatDate(a.ends_on)}`,
            };
          }),
      ),
      empty: "No duties have a cover colleague on active leaves.",
    },
  ] as const;

  return (
    <div className="grid grid-cols-2 gap-3">
      {stats.map(({ label, items, color, art, action, description, empty }) => (
        <Dialog key={label}>
          <DialogTrigger
            disabled={loading}
            className={clsx(
              "group flex min-w-0 flex-col justify-between gap-3 rounded-xl border border-transparent p-3 text-left text-ink transition-colors enabled:hover:border-current/50 sm:p-4",
              color,
            )}
          >
            <span className="flex w-full items-start justify-between gap-1 text-[13px] font-semibold group-hover:underline group-hover:underline-offset-4">
              {label}
              <ChevronRight aria-hidden className="mt-0.5 size-4 shrink-0" />
            </span>
            <span className="flex w-full items-center justify-between gap-1">
              {loading ? (
                <span className="h-7 w-8 animate-pulse rounded-md bg-muted" />
              ) : (
                <span className="text-3xl font-extrabold tracking-[-0.02em]">{items.length}</span>
              )}
              <Illustration name={art} className="size-8 shrink-0 sm:size-9" />
            </span>
          </DialogTrigger>
          <DialogContent className="max-h-[85dvh] grid-rows-[auto_minmax(0,1fr)] gap-0 overflow-hidden p-0 sm:max-w-lg">
            <DialogHeader className={clsx("gap-1 py-4 pr-12 pl-5 text-ink", color)}>
              <DialogTitle className="text-lg font-bold tracking-tight">
                {label} ({items.length})
              </DialogTitle>
              <DialogDescription className="text-[13px] text-ink">
                {items.length ? description : empty}
              </DialogDescription>
            </DialogHeader>
            {items.length > 0 && (
              <ul className="divide-y overflow-y-auto overscroll-contain bg-white">
                {items.map((item) => (
                  <li key={item.id}>
                    <DialogClose asChild>
                      <Link
                        href={item.href}
                        className="group flex items-center gap-3 px-4 py-3 hover:bg-muted focus-visible:-outline-offset-2 sm:px-5"
                      >
                        {item.avatar && <Avatar name={item.avatar} />}
                        <span className="grid min-w-0 flex-1 gap-0.5 text-[13px]">
                          <span className="text-sm font-bold text-ink group-hover:underline">
                            {item.title}
                          </span>
                          <span>{item.detail}</span>
                          <span className="text-muted-foreground">{item.dates}</span>
                        </span>
                        <span className="flex shrink-0 items-center gap-1 text-[13px] font-semibold text-crimson-ink">
                          <span className="sr-only sm:not-sr-only">{action}</span>
                          <ArrowRight className="size-4" aria-hidden />
                        </span>
                      </Link>
                    </DialogClose>
                  </li>
                ))}
              </ul>
            )}
          </DialogContent>
        </Dialog>
      ))}
    </div>
  );
}
