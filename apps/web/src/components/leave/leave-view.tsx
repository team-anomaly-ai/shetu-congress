"use client";

import { ChevronRight } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useState } from "react";

import { Avatar, Empty, Panel } from "@/components/shared";
import { formatDate, weeksBetween } from "@/lib/format";
import { LeaveStatus } from "@/components/leave-status";
import { JobTitle } from "@/components/job-title";
import { useChanges, useLeave, useReturn } from "@/lib/leave";
import { usePersona } from "@/lib/persona";
import { type StageId, STAGE_ORDER, computeStages, currentStageIndex } from "@/lib/stages";

import { Bridge } from "./bridge";
import { CoverStage } from "./cover-stage";
import { DuringStage } from "./during-stage";
import { MapStage } from "./map-stage";
import { ReturnStage } from "./return-stage";

export function LeaveView({ id, previewStage }: { id: string; previewStage?: StageId }) {
  const { me, ready } = usePersona();
  const leave = useLeave(id, me?.id);
  const changes = useChanges(id, me?.id);
  const ret = useReturn(id, me?.id);
  // A task can concern a later stage while a previous one still needs attention.
  const requested = useSearchParams().get("stage");
  const initialStage = STAGE_ORDER.find((stage) => stage === requested);
  const [picked, setPicked] = useState<StageId | null>(null);

  if (ready && !me) {
    return (
      <Panel>
        <Empty title="Choose a persona to open this leave">
          Use the menu in the top bar. Rafiq Ahmed is the manager for Nusrat&rsquo;s leave.
        </Empty>
      </Panel>
    );
  }
  if (leave.isError) {
    return (
      <Panel>
        <Empty title={leave.error.message}>
          <Link href="/leaves" className="font-semibold text-crimson underline">
            Back to leaves
          </Link>
        </Empty>
      </Panel>
    );
  }
  if (!leave.data || !me) return <LoadingState />;

  const l = leave.data;
  const stages = computeStages(l, changes.data, ret.data);
  const selected = previewStage ?? picked ?? initialStage ?? STAGE_ORDER[currentStageIndex(stages)];

  return (
    <div className="grid gap-5 [&>*]:min-w-0">
      <nav aria-label="Breadcrumb" className="flex items-center gap-1.5 text-xs text-muted-foreground">
        <Link href="/leaves" className="font-semibold underline underline-offset-4 hover:text-ink">
          Leaves
        </Link>
        <ChevronRight className="size-3.5" aria-hidden />
        <span className="text-ink-2">{l.employee.name}</span>
      </nav>

      <header className="flex flex-wrap items-center gap-4">
        <Avatar size="lg" name={l.employee.name} />
        <div className="min-w-0 flex-1 basis-52">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-2xl leading-tight font-extrabold tracking-[-0.02em]">{l.employee.name}</h1>
            <LeaveStatus status={l.status} />
          </div>
          <JobTitle title={l.employee.job_title} />
        </div>
        <dl className="grid basis-full grid-cols-[1.6fr_1fr_1fr] gap-x-2 text-xs sm:gap-x-5 sm:text-[13px] lg:basis-auto">
          <div>
            <dt className="text-2xs font-semibold text-muted-foreground">Leave</dt>
            <dd className="font-semibold">
              {formatDate(l.starts_on)} – {formatDate(l.ends_on)}
            </dd>
          </div>
          <div>
            <dt className="text-2xs font-semibold text-muted-foreground">Length</dt>
            <dd className="font-semibold">{weeksBetween(l.starts_on, l.ends_on)} weeks</dd>
          </div>
          <div>
            <dt className="text-2xs font-semibold text-muted-foreground">Manager</dt>
            <dd className="font-semibold">{l.manager.name}</dd>
          </div>
        </dl>
      </header>

      {l.demo_today && (
        <p className="rounded-lg border border-gold/40 bg-gold-soft px-4 py-3 text-[13px] text-gold-ink">
          <b>Demo date.</b> This leave is shown as if today were {formatDate(l.demo_today)}. Cover hours and
          absence on every other leave still use the real date.
        </p>
      )}

      <Bridge stages={stages} selected={selected} onSelect={setPicked} />

      {/* The first interview answer can complete the Role Map, which would otherwise swap this
          panel for the cover plan while the employee is still talking. */}
      <div
        role="tabpanel"
        data-tour-leave={l.id}
        id={`panel-${selected}`}
        aria-labelledby={`tab-${selected}`}
        onPointerDownCapture={() => setPicked(selected)}
        onFocusCapture={() => setPicked(selected)}
      >
        {selected === "map" && <MapStage leave={l} me={me} />}
        {selected === "cover" && (
          <CoverStage
            leave={l}
            me={me}
            changes={changes.data ?? []}
            onReview={() => {
              setPicked("during");
              document.getElementById("tab-during")?.focus();
            }}
          />
        )}
        {selected === "during" && <DuringStage leave={l} me={me} changes={changes.data ?? []} />}
        {selected === "return" && <ReturnStage leave={l} me={me} view={ret.data} />}
      </div>
    </div>
  );
}

function LoadingState() {
  return (
    <div className="grid animate-pulse gap-5" aria-busy="true" aria-label="Loading the leave">
      <div className="h-4 w-40 rounded bg-sunk" />
      <div className="h-12 w-2/3 rounded-lg bg-sunk" />
      <div className="h-44 rounded-xl bg-sunk" />
      <div className="h-72 rounded-xl bg-sunk" />
    </div>
  );
}
