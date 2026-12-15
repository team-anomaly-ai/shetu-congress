"use client";

import { ChevronDown, ChevronUp, X } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { Button } from "@/components/shared";
import { fillDraft } from "@/lib/draft";
import { DEMO_PASSWORD, usePersona } from "@/lib/persona";
import { TOUR, useTour } from "@/lib/tour";

/** Moves the tour to a step: signs in as that step's demo account if needed, then opens its page. */
function useGo() {
  const { me, choose } = usePersona();
  const router = useRouter();
  const { set } = useTour();
  return (n: number) => {
    const step = TOUR[n];
    set(n);
    if (me?.id === step.who) {
      router.push(step.path);
      return Promise.resolve();
    }
    // The shared demo password is refused where demo sign-in is off, and the form takes over.
    return choose(step.who, DEMO_PASSWORD)
      .then(() => router.push(step.path))
      .catch(() => choose(null).then(() => router.push(`/sign-in?user=${step.who}`)));
  };
}

/** Starts the tour from the first step. For the sign-in page and the sidebar. */
export function StartTour({ className, children }: { className?: string; children?: React.ReactNode }) {
  const go = useGo();
  return (
    <button type="button" className={className} onClick={() => void go(0)}>
      {children ?? "Take the 90-second tour"}
    </button>
  );
}

/**
 * The bar under the header while the tour runs. The tour opens real screens and says what to look
 * at; the person does the pressing, and every rule and approval is the app's own. It can be hidden
 * to one line, ended at any step, and started again.
 */
export function TourBar() {
  const { step, set } = useTour();
  const { me, people } = usePersona();
  const go = useGo();
  const [small, setSmall] = useState(false);
  const [busy, setBusy] = useState(false);
  const [typed, setTyped] = useState<number | null>(null);

  useEffect(() => {
    if (step === null) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") set(null);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [step, set]);

  if (step === null) return null;
  const s = TOUR[step];
  const last = step === TOUR.length - 1;
  const who = people.find((p) => p.id === s.who)?.name ?? s.who;
  const here = me?.id === s.who;
  const move = (n: number) => {
    setBusy(true);
    setTyped(null);
    void go(n).finally(() => setBusy(false));
  };

  return (
    <section
      aria-label="Guided tour"
      className="sticky top-14 z-10 border-b border-gold/40 bg-gold-soft px-4 py-2.5 text-gold-ink sm:px-6"
    >
      <div className="mx-auto flex max-w-[1360px] flex-wrap items-center gap-x-5 gap-y-2">
        <div className="min-w-0 flex-1 basis-80">
          <p className="text-[13px] font-bold">
            Guided tour, step {step + 1} of {TOUR.length}: {s.title}
          </p>
          {!small && (
            <>
              <p className="mt-0.5 text-[13px] leading-snug">
                <span className="font-semibold">{here ? "You are" : "Next you will be"}</span> {who}.{" "}
                {s.notice}
              </p>
              {s.type && (
                <p className="mt-1.5 flex flex-wrap items-center gap-2 text-[13px]">
                  <span className="min-w-0 rounded border border-gold/40 bg-white/70 px-2 py-0.5 font-mono text-xs break-words">
                    {s.type.text}
                  </span>
                  <button
                    type="button"
                    className="font-semibold underline underline-offset-4"
                    onClick={() => {
                      if (!s.type) return;
                      fillDraft(s.type.key, s.type.text);
                      setTyped(step);
                    }}
                  >
                    {typed === step ? "Typed in the box" : "Type it for me"}
                  </button>
                </p>
              )}
            </>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {step > 0 && (
            <Button size="sm" variant="secondary" busy={busy} onClick={() => move(step - 1)}>
              Back
            </Button>
          )}
          {!here && (
            <Button size="sm" busy={busy} onClick={() => move(step)}>
              Continue as {who.split(" ")[0]}
            </Button>
          )}
          {here && !last && (
            <Button size="sm" busy={busy} onClick={() => move(step + 1)}>
              Next step
            </Button>
          )}
          {last && (
            <Button size="sm" variant="secondary" busy={busy} onClick={() => move(0)}>
              Start again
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
