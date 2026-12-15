"use client";

import { useQuery } from "@tanstack/react-query";
import { useParams } from "next/navigation";
import { Suspense } from "react";

import { ArchLogo } from "@/components/arch-logo";
import { CoverReport } from "@/components/cover-report";
import { AskPanel } from "@/components/leave/ask-handover";
import { AiSource } from "@/components/server-status";
import { Button, Panel, PanelHeader } from "@/components/shared";
import { Skeleton } from "@/components/ui/skeleton";
import { api, unwrap } from "@/lib/api/client";
import { formatDate, formatTaka } from "@/lib/format";

/** A cover colleague's page, opened from the link in their message. No account, no sign-in. */
export default function CoverPage() {
  return (
    <Suspense>
      <CoverView />
    </Suspense>
  );
}

function CoverView() {
  const { token } = useParams<{ token: string }>();
  const brief = useQuery({
    queryKey: ["cover", token],
    queryFn: async () => {
      const { data, response } = await api.GET("/api/v1/cover/{token}", { params: { path: { token } } });
      // Only the cover endpoint's 404 confirms that the link is inactive.
      if (response.status === 404) return null;
      if (!response.ok || !data) throw new Error("Could not load the cover plan.");
      return data;
    },
    // A paused offline query would otherwise leave the loading skeleton on screen.
    networkMode: "always",
    retry: false,
  });
  const b = brief.isError ? undefined : brief.data;
  const employee = b?.employee_name.split(" ")[0] ?? "";

  return (
    <div className="min-h-dvh bg-background">
      <header className="border-b border-line bg-panel">
        <div className="mx-auto flex max-w-3xl items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <span className="flex items-center gap-2.5">
            <ArchLogo className="h-6 w-auto" />
            <span className="font-semibold">Shetu</span>
          </span>
          <span className="truncate text-xs text-muted-foreground">
            {b ? b.organization : "Synthetic demo data"}
          </span>
        </div>
      </header>

      <main className="mx-auto grid max-w-3xl gap-5 px-4 py-6 sm:px-6 sm:py-8 [&>*]:min-w-0">
        {brief.isPending ? (
          <div className="grid gap-3">
            <Skeleton className="h-8 w-2/3" />
            <Skeleton className="h-40" />
          </div>
        ) : brief.isError ? (
          <Panel>
            <div className="px-5 py-10 text-center">
              <h1 className="font-medium">Could not load the cover plan</h1>
              <p className="mx-auto mt-1 mb-4 max-w-sm text-[13px] text-muted-foreground">
                Check your connection or try again in a moment.
              </p>
              <Button onClick={() => void brief.refetch()} busy={brief.isFetching}>
                Try again
              </Button>
            </div>
          </Panel>
        ) : !b ? (
          <Panel>
            <div className="px-5 py-10 text-center">
              <h1 className="font-medium">This link is no longer active</h1>
              <p className="mx-auto mt-1 max-w-sm text-[13px] text-muted-foreground">
                The cover may have ended or the plan changed. Your manager can send you the current link.
              </p>
            </div>
          </Panel>
        ) : (
          <>
            <div>
              <h1 className="text-[22px] leading-tight font-semibold tracking-[-0.02em] text-balance">
                {b.person_name.split(" ")[0]}, you are covering for {employee}
              </h1>
              <p className="mt-1.5 text-[13px] text-muted-foreground">
                {formatDate(b.starts_on)} to {formatDate(b.ends_on)} · about {b.hours_per_week} hours a week ·
                approved by {b.approved_by_name ?? b.manager_name}
              </p>
            </div>

            <Panel>
              <PanelHeader
                title={`Your ${b.duties.length === 1 ? "duty" : `${b.duties.length} duties`}`}
                description={`Temporary. Each one ends by ${formatDate(b.ends_on)}; hand anything back by ${formatDate(b.hand_back_by)}.`}
              />
              <ul className="divide-y divide-line">
                {b.duties.map((d) => (
                  <li key={d.title} className="grid gap-1.5 px-5 py-4">
                    <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
                      <p className="text-[15px] font-semibold">{d.title}</p>
                      <span className="text-xs text-muted-foreground">
                        {d.frequency.replace("_", " ")} · about {d.hours_per_week} h/wk
                      </span>
                    </div>
                    {d.detail && <p className="text-[13px] leading-relaxed text-ink-2">{d.detail}</p>}
                    {d.signing_needed ? (
                      <p className="text-[13px] text-ink-2">
                        You may sign up to {formatTaka(d.signing_needed)} for this duty.
                      </p>
                    ) : null}
                    {d.quote && (
                      <blockquote className="border-l-2 border-crimson/40 pl-3 text-[13px] leading-relaxed text-ink-2 italic">
                        &ldquo;{d.quote}&rdquo;
                        <span className="mt-0.5 block text-xs text-muted-foreground not-italic">
                          {employee}, in the handover interview
                        </span>
                      </blockquote>
                    )}
                  </li>
                ))}
              </ul>
            </Panel>

            <AiSource />

            <AskPanel
              draftKey={`ask.cover.${token.split(".").slice(0, 2).join(".")}`}
              employeeName={b.employee_name}
              sources="handover for your duties"
              example={`${b.duties[0]?.title} kobe korte hoy?`}
              ask={(question) =>
                unwrap(
                  api.POST("/api/v1/cover/{token}/ask", {
                    params: { path: { token } },
                    body: { question },
                  }),
                )
              }
            />

            <CoverReport token={token} managerName={b.manager_name} duties={b.duties} />

            <p className="text-xs leading-relaxed text-muted-foreground">
              Please do not contact {employee} about work while they are away. Questions the handover cannot
              answer are recorded for {b.manager_name}. This page always shows the current plan. Synthetic
              demo data.
            </p>
          </>
        )}
      </main>
    </div>
  );
}
