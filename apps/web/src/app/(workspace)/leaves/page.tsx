"use client";

import { LayoutGrid, List, Plus } from "lucide-react";
import clsx from "clsx";
import Link from "next/link";
import { useState } from "react";

import { LeaveCards, LeaveList } from "@/components/leaves-table";
import { ResetDemo } from "@/components/reset-demo";
import { Empty, PageHeader } from "@/components/shared";
import { buttonVariants } from "@/components/ui/button";
import { STATUS_LABEL } from "@/lib/labels";
import { useWorkspace } from "@/lib/overview";
import { usePersona } from "@/lib/persona";

const FILTERS = ["all", "planning", "active", "returning", "closed"] as const;
const VIEWS = [
  { label: "List", icon: List },
  { label: "Cards", icon: LayoutGrid },
] as const;

export default function LeavesPage() {
  const { me, ready } = usePersona();
  const { rows, loading } = useWorkspace(me);
  const [filter, setFilter] = useState<(typeof FILTERS)[number]>("all");
  const [view, setView] = useState<(typeof VIEWS)[number]["label"]>("List");

  if (!ready) return null;
  if (!me) return null;

  const shown = rows.filter((r) => filter === "all" || r.leave.status === filter);
  return (
    <div className="grid gap-5 [&>*]:min-w-0">
      <PageHeader
        title="Leaves"
        description="Filter by leave status. Open a leave to see its current stage."
        actions={
          me.role === "manager" ? (
            <Link href="/leaves/new" className={buttonVariants({ size: "lg" })}>
              <Plus aria-hidden />
              New leave
            </Link>
          ) : me.role === "hr" ? (
            <ResetDemo />
          ) : undefined
        }
      />

      <div className="@container">
        <div className="flex flex-col gap-3 @min-[38rem]:flex-row @min-[38rem]:items-end @min-[38rem]:justify-between @min-[38rem]:border-b @min-[38rem]:border-line">
          <div
            role="tablist"
            aria-label="Filter by status"
            className="flex min-w-0 gap-1 overflow-x-auto border-b border-line pt-1 @min-[38rem]:border-0"
          >
            {FILTERS.map((f) => {
              const count = f === "all" ? rows.length : rows.filter((r) => r.leave.status === f).length;
              return (
                <button
                  key={f}
                  type="button"
                  role="tab"
                  aria-selected={filter === f}
                  onClick={() => setFilter(f)}
                  className={clsx(
                    "flex items-center gap-1.5 rounded-t-lg border-b-2 px-2 py-2.5 text-[13px] font-semibold whitespace-nowrap @min-[44rem]:px-3",
                    filter === f
                      ? "border-crimson bg-white text-crimson-ink"
                      : "border-transparent text-muted-foreground hover:text-ink",
                  )}
                >
                  {f === "all" ? "All" : STATUS_LABEL[f]}
                  <span className="font-medium">{count}</span>
                </button>
              );
            })}
          </div>
          <div
            role="group"
            aria-label="Leave view"
            className="flex shrink-0 gap-1 self-start rounded-lg border border-line-strong bg-white p-1 max-sm:w-full @min-[38rem]:mb-1"
          >
            {VIEWS.map(({ label, icon: Icon }) => (
              <button
                key={label}
                type="button"
                aria-pressed={view === label}
                onClick={() => setView(label)}
                className={clsx(
                  "inline-flex min-h-9 flex-1 items-center justify-center gap-2 rounded-md px-3 text-[13px] font-semibold",
                  view === label ? "bg-crimson-deep text-white" : "text-ink-2 hover:bg-sunk",
                )}
              >
                <Icon className="size-4" aria-hidden />
                {label}
              </button>
            ))}
          </div>
        </div>
      </div>
      {shown.length ? (
        view === "List" ? (
          <LeaveList rows={shown} />
        ) : (
          <LeaveCards rows={shown} />
        )
      ) : (
        <Empty title={loading ? "Loading…" : "No leaves here"}>{!loading && "Try another filter."}</Empty>
      )}
    </div>
  );
}
