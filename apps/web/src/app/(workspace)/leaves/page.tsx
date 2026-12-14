"use client";

import { Plus } from "lucide-react";
import clsx from "clsx";
import Link from "next/link";
import { useState } from "react";

import { LeaveCards } from "@/components/leaves-table";
import { ResetDemo } from "@/components/reset-demo";
import { Empty, PageHeader } from "@/components/shared";
import { buttonVariants } from "@/components/ui/button";
import { STATUS_LABEL } from "@/lib/labels";
import { useWorkspace } from "@/lib/overview";
import { usePersona } from "@/lib/persona";

const FILTERS = ["all", "planning", "active", "returning", "closed"] as const;

export default function LeavesPage() {
  const { me, ready } = usePersona();
  const { rows, loading } = useWorkspace(me);
  const [filter, setFilter] = useState<(typeof FILTERS)[number]>("all");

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

      <div
        role="tablist"
        aria-label="Filter by status"
        className="flex gap-1 overflow-x-auto border-b border-line pt-1"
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
                "flex items-center gap-1.5 rounded-t-lg border-b-2 px-3 pt-2.5 pb-2.5 text-[13px] font-semibold whitespace-nowrap",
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
      {shown.length ? (
        <LeaveCards rows={shown} />
      ) : (
        <Empty title={loading ? "Loading…" : "No leaves here"}>{!loading && "Try another filter."}</Empty>
      )}
    </div>
  );
}
