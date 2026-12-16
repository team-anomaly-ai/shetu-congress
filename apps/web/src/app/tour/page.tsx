"use client";

import { QueryClientProvider } from "@tanstack/react-query";
import { ArrowLeft, ArrowRight, RotateCcw, X } from "lucide-react";
import { Suspense, useLayoutEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import WorkspaceLayout from "@/app/(workspace)/layout";
import { LeaveView } from "@/components/leave/leave-view";
import { SampleReply } from "@/components/leave/ask-handover";
import { Button } from "@/components/shared";
import { SampleDrafts } from "@/lib/draft";
import { SimulatedPersona } from "@/lib/persona";
import { choices, story, snapshot, type Decision } from "./story";

export default function Tour() {
  return (
    <Suspense fallback={<p>Opening the guided tour…</p>}>
      <Guide />
    </Suspense>
  );
}
function Guide() {
  const [index, setIndex] = useState(0);
  const [decision, decide] = useState<Decision | null>(null);
  const steps = story(decision);
  const scene = steps[index];
  function go(i: number) {
    if (i <= 0) decide(null);
    setIndex(Math.max(0, Math.min(i, steps.length - 1)));
  }
  return (
    <Stop
      key={index}
      index={index}
      steps={steps}
      scene={scene}
      go={go}
      choose={(d) => {
        decide(d);
        go(index + 1);
      }}
    />
  );
}
type Scene = ReturnType<typeof story>[number];
function Stop({
  index,
  steps,
  scene,
  go,
  choose,
}: {
  index: number;
  steps: Scene[];
  scene: Scene;
  go: (i: number) => void;
  choose: (d: Decision) => void;
}) {
  const fromWorkspace = useSearchParams().get("from") === "workspace";
  const [cache] = useState(() => snapshot(scene));
  const viewport = useRef<HTMLDivElement>(null);
  const card = useRef<HTMLElement>(null);
  const spot = useRef<HTMLDivElement>(null);
  const { leave, person, stage } = scene;
  const samples: Record<string, string> = scene.draft
    ? { [stage === "map" ? "interview." + leave.id + "." + person.id : "ask." + leave.id]: scene.draft }
    : {};
  const next = () => go(scene.end ? 0 : index + 1);
  // Scroll the actual workspace underneath the coach. The spotlight is a tour control:
  // no event is forwarded to the underlying mutation handlers.
  useLayoutEffect(() => {
    const root = viewport.current!,
      coach = card.current!,
      ring = spot.current!;
    const target = root.querySelector<HTMLElement>(scene.target);
    coach.focus({ preventScroll: true });
    const stopKeys = (ev: KeyboardEvent) => {
      if (ev.key === "Escape") {
        ev.preventDefault();
        document.getElementById("exit-tour")?.click();
      }
      if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "b") {
        ev.preventDefault();
        ev.stopPropagation();
      }
    };
    document.addEventListener("keydown", stopKeys, true);
    function position() {
      const w = root.clientWidth,
        h = root.clientHeight;
      const cw = coach.offsetWidth,
        ch = coach.offsetHeight;
      if (!target) {
        ring.hidden = true;
        coach.style.left = (w - cw) / 2 + "px";
        coach.style.top = (h - ch) / 2 + "px";
        return;
      }
      const rect = target.getBoundingClientRect();
      const right = rect.right + 24 + cw < w - 12;
      const left = rect.left - 24 - cw > 12;
      const side = right || left;
      const safeTop = 66;
      const room = Math.max(44, h - safeTop - (side ? 20 : ch + 40));
      const desired =
        safeTop +
        (scene.decision && rect.height > room ? room - rect.height : Math.max(0, (room - rect.height) / 2));
      root.scrollTop += Math.round(rect.top - desired);
      const r = target.getBoundingClientRect();
      const y = Math.max(59, r.top - 5);
      const bottom = Math.min(h - 8, r.bottom + 5, side ? h - 8 : h - ch - 30);
      Object.assign(ring.style, {
        left: r.left - 5 + "px",
        top: y + "px",
        width: r.width + 10 + "px",
        height: Math.max(0, bottom - y) + "px",
      });
      // Mirror visible choice buttons without dispatching clicks to the live component.
      for (const hit of ring.querySelectorAll<HTMLElement>("[data-choice]")) {
        const button = target.querySelector('[data-decision="' + hit.dataset.choice + '"]');
        if (!button) continue;
        const b = button.getBoundingClientRect();
        hit.hidden = b.top < y || b.bottom > bottom;
        Object.assign(hit.style, {
          left: b.left - r.left + 2 + "px",
          top: b.top - y - 3 + "px",
          width: b.width + "px",
          height: b.height + "px",
        });
      }
      const x = right
        ? r.right + 24
        : left
          ? r.left - cw - 24
          : Math.max(12, Math.min(w - cw - 12, r.left + r.width / 2 - cw / 2));
      const top = side
        ? Math.min(h - ch - 12, Math.max(12, y + (bottom - y - ch) / 2))
        : Math.min(h - ch - 12, bottom + 18);
      Object.assign(coach.style, { left: x + "px", top: Math.max(8, top) + "px" });
      coach.dataset.side = right ? "right" : left ? "left" : "below";
    }
    position();
    const resize = new ResizeObserver(position);
    for (const el of [root, coach, target, root.querySelector("main")]) if (el) resize.observe(el);
    const frame = requestAnimationFrame(position);
    root.addEventListener("scroll", position);
    return () => {
      cancelAnimationFrame(frame);
      resize.disconnect();
      root.removeEventListener("scroll", position);
      document.removeEventListener("keydown", stopKeys, true);
    };
  }, [scene.target, scene.decision]);
  return (
    <>
      <div ref={viewport} inert className="fixed inset-0 overflow-hidden">
        <QueryClientProvider client={cache}>
          <SimulatedPersona me={person}>
            <SampleDrafts.Provider value={samples}>
              <SampleReply.Provider value={scene.reply ?? null}>
                <WorkspaceLayout>
                  <LeaveView id={leave.id} previewStage={stage} />
                  <div className="h-[65dvh]" />
                </WorkspaceLayout>
              </SampleReply.Provider>
            </SampleDrafts.Provider>
          </SimulatedPersona>
        </QueryClientProvider>
      </div>
      <div className="fixed inset-0 z-50 overflow-hidden">
        <div
          ref={spot}
          data-testid="spotlight"
          className="absolute rounded-xl border-[3px] border-crimson bg-transparent shadow-[0_0_0_3px_#fff,0_0_0_200vmax_rgba(29,21,26,0.52)]"
        >
          {scene.decision &&
            (Object.keys(choices) as Decision[]).map((d) => (
              <button
                key={d}
                type="button"
                tabIndex={-1}
                aria-hidden="true"
                hidden
                data-choice={d}
                className="absolute cursor-pointer rounded-md hover:ring-2 hover:ring-crimson"
                onClick={() => choose(d)}
              />
            ))}
          {!scene.decision && !scene.end && (
            <button
              className="absolute inset-0 cursor-pointer rounded-lg focus-visible:outline-4"
              type="button"
              aria-label={"Try highlighted action: " + scene.action}
              onClick={next}
            />
          )}
        </div>
        <section
          ref={card}
          tabIndex={-1}
          role="dialog"
          aria-modal="true"
          aria-labelledby="coach-title"
          aria-describedby="coach-text"
          className="absolute max-h-[min(65dvh,34rem)] w-[min(372px,calc(100%-24px))] overflow-y-auto rounded-xl border border-line-strong bg-white p-4 text-ink shadow-xl outline-none sm:p-5"
        >
          <div className="flex items-center justify-between gap-2 text-xs">
            <select
              aria-label="Jump to step"
              value={index}
              onChange={(e) => go(Number(e.target.value))}
              className="max-w-36 cursor-pointer rounded border border-line bg-paper px-1 py-1.5 font-semibold"
            >
              {steps.map((s, i) => (
                <option key={s.title} value={i}>
                  {i === index ? "Step " + (i + 1) + " of " + steps.length : i + 1 + ". " + s.title}
                </option>
              ))}
            </select>
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => go(0)}
                className="flex items-center gap-1 py-1 font-semibold"
              >
                <RotateCcw size={14} />
                Restart
              </button>
              <a
                href={fromWorkspace ? "/" : "/sign-in"}
                id="exit-tour"
                className="flex items-center gap-1 py-1 font-semibold"
              >
                <X size={15} />
                Exit
              </a>
            </div>
          </div>
          <div className="my-3 flex gap-1" aria-hidden>
            {steps.map((s, i) => (
              <span
                key={s.title}
                className={"h-1 flex-1 rounded-sm " + (i <= index ? "bg-crimson" : "bg-line")}
              />
            ))}
          </div>
          <h2 id="coach-title" className="text-xl leading-tight font-bold tracking-tight">
            {scene.title}
          </h2>
          <p className="mt-1 text-[13px] font-semibold text-crimson-ink">
            {person.name} ·{" "}
            {person.role === "hr"
              ? "HR"
              : person.role === "manager"
                ? "Manager"
                : person.id === "tanvir"
                  ? "Cover colleague"
                  : "Employee"}
          </p>
          <p id="coach-text" className="mt-2 text-sm leading-relaxed">
            {scene.hint}
          </p>
          {scene.decision && (
            <div className="mt-3 grid gap-1.5">
              {(Object.keys(choices) as Decision[]).map((d) => (
                <Button key={d} variant="secondary" onClick={() => choose(d)}>
                  {choices[d]}
                </Button>
              ))}
            </div>
          )}
          <div className="mt-4 flex flex-wrap items-center justify-between gap-2">
            {index > 0 && (
              <Button size="sm" variant="ghost" onClick={() => go(index - 1)}>
                <ArrowLeft aria-hidden />
                Back
              </Button>
            )}
            {!scene.decision && (
              <Button onClick={next} className="ml-auto">
                {scene.action}
                <ArrowRight aria-hidden />
              </Button>
            )}
          </div>
          <p className="mt-3 border-t pt-2 text-xs text-muted-foreground">
            Simulation · Prepared replies · No changes saved
          </p>
        </section>
      </div>
    </>
  );
}
