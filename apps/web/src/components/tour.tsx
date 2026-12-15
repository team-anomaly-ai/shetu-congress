"use client";

import { useQuery } from "@tanstack/react-query";
import { ChevronDown, ChevronUp, X } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { Button } from "@/components/shared";
import { api, unwrap } from "@/lib/api/client";
import { useAiMode } from "@/lib/ai-mode";
import { fillDraft } from "@/lib/draft";
import { DEMO_PASSWORD, usePersona } from "@/lib/persona";
import { actorFor, defaultLeave, pathFor, TOUR, useTour } from "@/lib/tour";
import { guideStepFor, modeLine, pickLeaf, type AiMode, type TourFacts } from "@/lib/tour-guide";

/** Moves the tour to a step: signs in as that step's demo account if needed, then opens its page. */
function useGo() {
  const { me, choose } = usePersona();
  const router = useRouter();
  const { set } = useTour();
  return (n: number) => {
    const step = TOUR[n];
    const kept = set(n);
    const leave = defaultLeave(step, kept);
    const who = actorFor(step, leave);
    const path = pathFor(step, leave);
    if (me?.id === who) {
      router.push(path);
      return Promise.resolve();
    }
    // The shared demo password is refused where demo sign-in is off, and the form takes over.
    return choose(who, DEMO_PASSWORD)
      .then(() => router.push(path))
      .catch(() => choose(null).then(() => router.push(`/sign-in?user=${who}`)));
  };
}

/** Starts the tour from the first step. For the sign-in page and the sidebar. */
export function StartTour({ className, children }: { className?: string; children?: React.ReactNode }) {
  const go = useGo();
  return (
    <button type="button" className={className} onClick={() => void go(0)}>
      {children ?? "Take the quick guided tour"}
    </button>
  );
}

/**
 * What the tour knows about one leave, read as the signed-in account and refreshed every few
 * seconds, so a change by another visitor shows up while the tour is open. `settled` is false
 * until each request has answered or failed; an account that may not see the leave settles with
 * no facts and the step falls back to its plain words.
 */
function useFacts(id: string | undefined): { facts?: TourFacts; settled: boolean } {
  const { me } = usePersona();
  const pid = me?.id;
  const on = Boolean(id && pid);
  const poll = { refetchInterval: 6000, retry: false } as const;
  const leave = useQuery({
    queryKey: ["leave", id, pid],
    queryFn: () => unwrap(api.GET("/api/v1/leaves/{leave_id}", { params: { path: { leave_id: id ?? "" } } })),
    enabled: on,
    ...poll,
  });
  const changes = useQuery({
    queryKey: ["changes", id, pid],
    queryFn: () =>
      unwrap(api.GET("/api/v1/leaves/{leave_id}/changes", { params: { path: { leave_id: id ?? "" } } })),
    enabled: on && leave.isSuccess,
    ...poll,
  });
  const returning = leave.data?.status === "returning";
  const ret = useQuery({
    queryKey: ["return", id, pid],
    queryFn: () =>
      unwrap(api.GET("/api/v1/leaves/{leave_id}/return", { params: { path: { leave_id: id ?? "" } } })),
    enabled: on && returning,
    ...poll,
  });
  const done = (q: { isSuccess: boolean; isError: boolean }) => q.isSuccess || q.isError;
  if (!on) return { settled: Boolean(pid) || !id };
  if (leave.isError) return { settled: true };
  if (!leave.isSuccess || !done(changes) || (returning && !done(ret))) return { settled: false };
  return { facts: { leave: leave.data, changes: changes.data, ret: ret.data }, settled: true };
}

const SHORT_MODE: Record<AiMode, string> = {
  prepared: "Prepared replies, not live AI",
  live: "Live AI",
  unknown: "",
};

/**
 * The bar under the header while the tour runs. The tour opens real screens and says what to look
 * at; the person does the pressing, and every rule and approval is the app's own. It can be hidden
 * to one line, ended at any step, and started again.
 */
export function TourBar() {
  const { step } = useTour();
  if (step === null) return null;
  return <TourBody n={step} />;
}

function TourBody({ n }: { n: number }) {
  const { pins, set, pin } = useTour();
  const { me, people } = usePersona();
  const router = useRouter();
  const go = useGo();
  const mode = useAiMode();
  const [small, setSmall] = useState(false);
  const [busy, setBusy] = useState(false);
  const [typed, setTyped] = useState<number | null>(null);

  const s = TOUR[n];
  const first = useFacts(s.leaves[0]);
  const second = useFacts(s.leaves[1]);
  const facts: Record<string, TourFacts | undefined> = {};
  if (s.leaves[0]) facts[s.leaves[0]] = first.facts;
  if (s.leaves[1]) facts[s.leaves[1]] = second.facts;
  const ready = first.settled && second.settled && mode !== "unknown";

  // A step shared by two leaves chooses once, when the leaves have been read, and then stays on
  // that leave. It does not hop to another leave when the visitor's own action finishes the first.
  const chosen = s.group ? pins[s.group] : s.leaves[0];
  useEffect(() => {
    if (!s.group || chosen || !ready) return;
    const best = pickLeaf(n, s.leaves, facts, mode);
    if (best) pin(s.group, best);
    // facts is rebuilt each render; the data it holds is what matters
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [n, s.group, chosen, ready, mode, first.facts, second.facts]);

  // Arriving at the default leaf and then choosing another: open the one chosen.
  useEffect(() => {
    if (!s.stage || !s.group || !chosen) return;
    if (!window.location.pathname.endsWith(`/${chosen}`)) router.replace(pathFor(s, chosen));
    // only when the choice is first made for this step
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [n, chosen]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") set(null);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [set]);

  const guide = chosen ? guideStepFor(n, facts[chosen], mode) : undefined;
  const last = n === TOUR.length - 1;
  const actor = actorFor(s, chosen ?? defaultLeave(s, pins));
  const who = people.find((p) => p.id === actor)?.name ?? actor;
  const here = me?.id === actor;
  const draftKey = chosen && s.draft ? s.draft(chosen) : undefined;
  const sample = guide?.type;
  const replay = guide && (guide.state === "done" || guide.state === "gone");
  const move = (to: number) => {
    setBusy(true);
    setTyped(null);
    void go(to).finally(() => setBusy(false));
  };

  return (
    <section
      aria-label="Guided tour"
      className="sticky top-14 z-10 border-b border-gold/40 bg-gold-soft px-4 py-2.5 text-gold-ink sm:px-6"
    >
      <div className="mx-auto flex max-w-[1360px] flex-wrap items-center gap-x-5 gap-y-2">
        <div className="min-w-0 flex-1 basis-80">
          <p className="text-[13px] font-bold">
            Guided tour, step {n + 1} of {TOUR.length}: {s.title}
            {SHORT_MODE[mode] && <span className="font-semibold"> ({SHORT_MODE[mode]})</span>}
          </p>
          {!small && (
            <>
              <p className="mt-0.5 text-[13px] leading-snug">
                <span className="font-semibold">{here ? "You are" : "Next you will be"}</span> {who}.{" "}
                {guide?.text ?? s.notice}
              </p>
              {sample && draftKey && (
                <p className="mt-1.5 flex flex-wrap items-center gap-2 text-[13px]">
                  <span className="min-w-0 rounded border border-gold/40 bg-white/70 px-2 py-0.5 font-mono text-xs break-words">
                    {sample}
                  </span>
                  <button
                    type="button"
                    className="font-semibold underline underline-offset-4"
                    onClick={() => {
                      fillDraft(draftKey, sample);
                      setTyped(n);
                    }}
                  >
                    {typed === n ? "Typed in the box" : "Type it for me"}
                  </button>
                </p>
              )}
              <p className="mt-1 text-xs leading-snug">{modeLine(mode)}</p>
              {replay && (
                <p className="mt-1 text-xs leading-snug">
                  The demo is shared, so earlier visitors leave their changes behind. To replay this story
                  from the start, HR can press Reset demo data on the Leaves page. That deletes every leave,
                  so ask the team first. The tour never resets anything.
                </p>
              )}
              {last && (
                <p className="mt-1 text-xs leading-snug">
                  Going back to step 1 only moves you in the tour. It does not reset the demo data; the steps
                  describe whatever is already done.
                </p>
              )}
            </>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {n > 0 && (
            <Button size="sm" variant="secondary" busy={busy} onClick={() => move(n - 1)}>
              Back
            </Button>
          )}
          {!here && (
            <Button size="sm" busy={busy} onClick={() => move(n)}>
              Continue as {who.split(" ")[0]}
            </Button>
          )}
          {here && !last && (
            <Button size="sm" busy={busy} onClick={() => move(n + 1)}>
              Next step
            </Button>
          )}
          {last && (
            <Button size="sm" variant="secondary" busy={busy} onClick={() => move(0)}>
              Back to step 1
            </Button>
          )}
          <Button
            size="sm"
            variant="ghost"
            aria-expanded={!small}
            aria-label={small ? "Show the tour text" : "Hide the tour text"}
            onClick={() => setSmall((v) => !v)}
          >
            {small ? <ChevronDown aria-hidden /> : <ChevronUp aria-hidden />}
          </Button>
          <Button size="sm" variant="ghost" onClick={() => set(null)}>
            <X aria-hidden />
            End tour
          </Button>
        </div>
      </div>
    </section>
  );
}
