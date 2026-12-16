"use client";

import { useQuery } from "@tanstack/react-query";
import { ChevronDown, ChevronUp, X } from "lucide-react";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";

import { Button } from "@/components/shared";
import { api, unwrap } from "@/lib/api/client";
import { useAiMode } from "@/lib/ai-mode";
import { fillDraft } from "@/lib/draft";
import { DEMO_PASSWORD, usePersona } from "@/lib/persona";
import { actorFor, defaultLeave, pathFor, TOUR, useTour } from "@/lib/tour";
import { guideStepFor, modeLine, pickLeaf, type AiMode, type TourFacts } from "@/lib/tour-guide";

// The query cache can be ready before Next mounts the requested leave.
// Only offer focus and sample actions once that page has its own tab panel.
function subscribeToPanel(changed: () => void) {
  const observer = new MutationObserver(changed);
  observer.observe(document.body, {
    childList: true,
    subtree: true,
    attributes: true,
    attributeFilter: ["data-tour-leave", "hidden", "style"],
  });
  return () => observer.disconnect();
}
// Next can keep earlier routes mounted but hidden, including duplicate tab IDs.
function visiblePanel() {
  return Array.from(document.querySelectorAll<HTMLElement>("main [data-tour-leave]")).find(
    (el) => el.getClientRects().length > 0,
  );
}
function visibleLeave() {
  return visiblePanel()?.dataset.tourLeave;
}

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
export function StartTour({
  className,
  children,
  autoFocus,
}: {
  className?: string;
  children?: React.ReactNode;
  autoFocus?: boolean;
}) {
  const go = useGo();
  const [busy, setBusy] = useState(false);
  return (
    <button
      type="button"
      className={className}
      autoFocus={autoFocus}
      disabled={busy}
      onClick={() => {
        setBusy(true);
        void go(0).finally(() => setBusy(false));
      }}
    >
      {/* The free server can take most of a minute to wake, so say that something is happening. */}
      {busy ? "Opening\u2026" : (children ?? "Practice on shared data")}
    </button>
  );
}

/**
 * What the tour knows about one leave, read as the signed-in account and refreshed every few
 * seconds, so a change by another visitor shows up while the tour is open. `settled` is false
 * until each request has answered or failed; an account that may not see the leave settles with
 * no facts and the step shows an unavailable message.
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
  const [feedback, setFeedback] = useState("");
  const bar = useRef<HTMLElement>(null);
  const pathname = usePathname();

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
    setFeedback("");
    setSmall(false);
    if (bar.current) bar.current.scrollTop = 0;
    void go(to).finally(() => setBusy(false));
  };

  const current = chosen ? facts[chosen] : undefined;
  const employee = current?.leave.employee.name.split(" ")[0];
  const role = actor === "rafiq" ? "Manager" : actor === "farzana" ? "HR" : "Employee";
  const next = TOUR[n + 1];
  const previous = guide?.prerequisite;
  const review = replay && !guide.live;
  const onPage = pathname === pathFor(s, chosen ?? defaultLeave(s, pins)).split("?")[0];
  const mountedLeave = useSyncExternalStore(subscribeToPanel, visibleLeave, () => undefined);
  const mounted = Boolean(chosen && chosen === mountedLeave);
  const pending = !here || (s.stage && (!ready || !chosen) && !guide);
  // Stay on the same leave when following up on a report or reviewing a closed record.
  const blockedByReport = n === 6 && guide?.state === "waiting" && current?.leave.status === "active";
  const stage = blockedByReport ? "during" : guide?.state === "gone" ? "return" : s.stage;
  const targets = [
    "main h2",
    sample ? '#answer, [data-tour="interview"]' : ".tour-role-map",
    current?.leave.assignments.length ? "#plan-reason" : '[data-tour="propose"]',
    ".plan-approval",
    "#ask",
    sample ? "#change" : ".decision-panel",
    current?.leave.status === "active" ? '[data-tour="jump"]' : "section",
    "section",
  ];
  const target = blockedByReport ? ".decision-panel" : guide?.state === "gone" ? ".tour-history" : targets[n];
  const canFill = Boolean(
    mounted &&
    sample &&
    draftKey &&
    here &&
    (n !== 1 ||
      (current?.leave.turns.length &&
        current.leave.turns.at(-1)?.speaker !== "employee" &&
        !current.leave.interview_done)),
  );
  const locate = (insert = false) => {
    if (!stage || !onPage || !here) return;
    const panelId = "panel-" + stage;
    const active = visiblePanel();
    if (!active || active.dataset.tourLeave !== chosen) return;
    if (active.id !== panelId) active.parentElement?.querySelector<HTMLElement>("#tab-" + stage)?.click();
    requestAnimationFrame(() => {
      const panel = visiblePanel();
      if (!panel || panel.id !== panelId || panel.dataset.tourLeave !== chosen) return;
      const node = panel.querySelector<HTMLElement>(target) ?? panel;
      if (insert && draftKey && sample) {
        // Never overwrite an answer the visitor has started.
        if (node instanceof HTMLTextAreaElement && node.value && node.value !== sample) {
          setFeedback("Your draft was kept.");
        } else if (node instanceof HTMLTextAreaElement) {
          fillDraft(draftKey, sample);
          setFeedback(n === 4 ? "Sample added. Press Ask." : "Sample added. Send it when ready.");
        } else {
          setFeedback("Start the interview first, then add the sample.");
        }
      }
      if (node.tabIndex < 0 && !node.hasAttribute("tabindex")) node.tabIndex = -1;
      node.focus({ preventScroll: true });
      const top = bar.current?.getBoundingClientRect().bottom ?? 56;
      window.scrollBy({ top: node.getBoundingClientRect().top - top - 20, behavior: "instant" });
      if (!window.matchMedia("(prefers-reduced-motion: reduce)").matches)
        node.animate([{ outline: "3px solid var(--color-crimson)" }, { outline: "3px solid transparent" }], {
          duration: 1800,
        });
    });
  };
  return (
    <section
      ref={bar}
      aria-label="Guided tour"
      className="sticky top-14 z-10 max-h-[42dvh] overflow-y-auto border-b border-line-strong bg-panel px-4 py-2.5 sm:px-6"
    >
      <div className="mx-auto max-w-[1360px]">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
          <label className="relative flex items-center text-sm font-semibold text-crimson-ink focus-within:outline">
            <span>
              Shared practice · step {n + 1} of {TOUR.length}
            </span>
            <ChevronDown className="size-4" aria-hidden />
            <select
              disabled={busy}
              aria-label="Jump to a tour step"
              className="absolute inset-0 w-full cursor-pointer opacity-0"
              value={n}
              onChange={(e) => move(Number(e.target.value))}
            >
              {TOUR.map((step, i) => (
                <option key={step.title} value={i}>
                  {i + 1}. {step.title}
                </option>
              ))}
            </select>
          </label>
          <strong className="order-last w-full text-[15px] md:order-none md:w-auto" aria-live="polite">
            {s.title}
            {employee && [2, 3, 6].includes(n) ? " · " + employee : ""}
          </strong>
          <div className="ml-auto flex items-center gap-1">
            <Button
              size="sm"
              variant="ghost"
              aria-expanded={!small}
              aria-label={small ? "Show the tour text" : "Hide the tour text"}
              onClick={() => setSmall((v) => !v)}
            >
              {small ? <ChevronDown aria-hidden /> : <ChevronUp aria-hidden />}
            </Button>
            <Button size="sm" variant={last ? "primary" : "ghost"} onClick={() => set(null)}>
              <X aria-hidden />
              End tour
            </Button>
          </div>
        </div>
        {!small && (
          <>
            <div className="flex flex-col gap-2 lg:flex-row lg:items-center lg:gap-5">
              <div className="min-w-0 flex-1 text-sm leading-snug [overflow-wrap:anywhere]">
                <p className="text-[13px] text-ink-2">
                  <b>
                    {here ? "You are" : busy ? "Switching to" : "This step is for"} {who}
                  </b>{" "}
                  · {role} {SHORT_MODE[mode] && <span title={modeLine(mode)}>({SHORT_MODE[mode]})</span>}
                  {review && <span className="text-leaf"> · Completed</span>}
                </p>
                <p>
                  {!here && !busy
                    ? `Press Continue as ${who.split(" ")[0]} to carry on.`
                    : pending
                      ? "Opening this step…"
                      : (guide?.text ??
                        (s.stage
                          ? "We couldn’t load this leave. Choose a different step from the tour menu."
                          : s.notice))}
                </p>
                {canFill && (
                  <div className="mt-1 flex flex-wrap items-center gap-x-2 text-[13px]">
                    <span className="text-ink-2">“{sample}”</span>
                    <button
                      type="button"
                      disabled={!onPage}
                      className="font-bold text-crimson-ink underline underline-offset-4"
                      onClick={() => locate(true)}
                    >
                      Type it for me
                    </button>
                    <span role="status">{feedback}</span>
                  </div>
                )}
              </div>
              <div className="flex flex-wrap items-center gap-1.5">
                {n > 0 && (
                  <Button size="sm" variant="ghost" busy={busy} onClick={() => move(n - 1)}>
                    Back
                  </Button>
                )}
                {!here ? (
                  <Button size="sm" busy={busy} onClick={() => move(n)}>
                    Continue as {who.split(" ")[0]}
                  </Button>
                ) : !onPage ? (
                  <Button size="sm" busy={busy} onClick={() => move(n)}>
                    Reopen step
                  </Button>
                ) : previous !== undefined ? (
                  <Button size="sm" busy={busy} onClick={() => move(previous)}>
                    Go to step {previous + 1}
                  </Button>
                ) : (
                  s.stage &&
                  mounted &&
                  guide && (
                    <Button
                      size="sm"
                      variant={guide.state === "todo" && !last ? "primary" : "secondary"}
                      onClick={() => locate()}
                    >
                      Show me where
                    </Button>
                  )
                )}
                {here && next && (
                  <Button
                    size="sm"
                    variant={
                      previous === undefined && onPage && guide?.state !== "todo" ? "primary" : "secondary"
                    }
                    busy={busy}
                    title={next.title}
                    onClick={() => move(n + 1)}
                  >
                    Next step
                  </Button>
                )}
                {last && (
                  <Button size="sm" variant="secondary" busy={busy} onClick={() => move(0)}>
                    Back to step 1
                  </Button>
                )}
              </div>
            </div>
            <div className="mt-1 flex flex-wrap justify-between gap-x-3 text-xs text-muted-foreground">
              <details key={n} className="min-w-0 flex-1">
                <summary className="cursor-pointer">How this demo works</summary>
                <p>{modeLine(mode)}</p>
                <p>
                  Next step only navigates. Your actions affect shared examples. HR can press Reset demo data,
                  which deletes all demo leaves. The tour never resets anything.
                </p>
              </details>
              <span className="hidden sm:inline">
                {next ? "Next · " + next.title : "Back to step 1 does not reset the demo data."}
              </span>
            </div>
          </>
        )}
        <div aria-hidden className="mt-2 h-0.5 bg-line">
          <div className="h-full bg-crimson" style={{ width: ((n + 1) / TOUR.length) * 100 + "%" }} />
        </div>
      </div>
    </section>
  );
}
