"use client";

import { QueryClientProvider } from "@tanstack/react-query";
import { ArrowLeft, ArrowRight, ChevronDown, ChevronUp, RotateCcw, X } from "lucide-react";
import { Suspense, useLayoutEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import WorkspaceLayout from "@/app/(workspace)/layout";
import { LeaveView } from "@/components/leave/leave-view";
import { SampleReply } from "@/components/leave/ask-handover";
import { Button } from "@/components/shared";
import { Button as UIButton } from "@/components/ui/button";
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
  // Kept here so a guide that was put away stays away on the next step.
  const [collapsed, setCollapsed] = useState(false);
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
      collapsed={collapsed}
      setCollapsed={setCollapsed}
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
  collapsed,
  setCollapsed,
}: {
  index: number;
  steps: Scene[];
  scene: Scene;
  go: (i: number) => void;
  choose: (d: Decision) => void;
  collapsed: boolean;
  setCollapsed: (value: boolean) => void;
}) {
  const fromWorkspace = useSearchParams().get("from") === "workspace";
  const [cache] = useState(() => snapshot(scene));
  const scroller = useRef<HTMLDivElement>(null);
  const layer = useRef<HTMLDivElement>(null);
  const spacer = useRef<HTMLDivElement>(null);
  const card = useRef<HTMLElement>(null);
  const spot = useRef<HTMLDivElement>(null);
  const tap = useRef<HTMLButtonElement>(null);
  const { leave, person, stage } = scene;
  const samples: Record<string, string> = scene.draft
    ? { [stage === "map" ? "interview." + leave.id + "." + person.id : "ask." + leave.id]: scene.draft }
    : {};
  const next = () => go(scene.end ? 0 : index + 1);
  // AI NOTE: everything a finger can touch over the workspace (the shield, the highlight and its
  // buttons) lives inside the scrolling element. A swipe therefore scrolls natively, while the inert
  // workspace underneath never receives an event.
  useLayoutEffect(() => {
    const root = scroller.current!,
      shield = layer.current!,
      room = spacer.current!,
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
    // Once the visitor scrolls, layout changes must not pull the page back.
    let moved = false;
    let width = root.clientWidth;
    const byHand = () => {
      moved = true;
    };
    const header = () => root.querySelector<HTMLElement>("header.sticky")?.offsetHeight ?? 56;
    // The top bar stays clear of the dimming: it carries the prepared-replies and demo-data labels.
    const clip = () => {
      shield.style.clipPath = "inset(" + (root.scrollTop + header()) + "px 0 0 0)";
    };
    function position() {
      const w = root.clientWidth,
        h = root.clientHeight,
        top = header();
      if (!target) {
        ring.hidden = true;
        coach.dataset.layout = "sheet";
        coach.style.left = (w - coach.offsetWidth) / 2 + "px";
        coach.style.top = h - coach.offsetHeight + "px";
        return;
      }
      // A sample answer must be readable in full: nobody can scroll inside a switched-off box.
      for (const box of target.querySelectorAll("textarea")) {
        box.style.height = "auto";
        box.style.height = box.scrollHeight + box.offsetHeight - box.clientHeight + "px";
      }
      let rect = target.getBoundingClientRect();
      // Beside the highlight when there is room for it, otherwise docked at the bottom.
      const beside = w >= 768 && h >= 600 && (rect.right + 396 < w - 12 || rect.left - 396 > 12);
      coach.dataset.layout = beside ? "side" : "sheet";
      const cw = coach.offsetWidth,
        ch = coach.offsetHeight;
      // Space below the page, so that its last line can be scrolled above the guide.
      room.style.height = (beside ? Math.round(h * 0.45) : ch + 24) + "px";
      const free = Math.max(44, h - top - 20 - (beside ? 0 : ch));
      if (!moved) {
        rect = target.getBoundingClientRect();
        const gap =
          rect.height > free ? (scene.decision && beside ? free - rect.height : 0) : (free - rect.height) / 2;
        root.scrollTop += Math.round(rect.top - top - 10 - gap);
      }
      rect = target.getBoundingClientRect();
      const base = shield.getBoundingClientRect();
      Object.assign(ring.style, {
        left: rect.left - base.left - 5 + "px",
        top: rect.top - base.top - 5 + "px",
        width: rect.width + 10 + "px",
        height: rect.height + 10 + "px",
      });
      // A highlight taller than the screen is there to be read, so a tap on it does nothing.
      if (tap.current) tap.current.hidden = rect.height > free;
      // Mirror visible choice buttons without dispatching clicks to the live component.
      for (const hit of ring.querySelectorAll<HTMLElement>("[data-choice]")) {
        const button = target.querySelector('[data-decision="' + hit.dataset.choice + '"]');
        if (!button) continue;
        const b = button.getBoundingClientRect();
        hit.hidden = false;
        Object.assign(hit.style, {
          left: b.left - rect.left + 2 + "px",
          top: b.top - rect.top + 2 + "px",
          width: b.width + "px",
          height: b.height + "px",
        });
      }
      let x = (w - cw) / 2,
        y = h - ch - (w < 640 ? 0 : 12);
      if (beside) {
        x = rect.right + 24 + cw < w - 12 ? rect.right + 24 : rect.left - cw - 24;
        const middle = (Math.max(top, rect.top) + Math.min(h, rect.bottom)) / 2;
        y = Math.max(top + 8, Math.min(h - ch - 12, middle - ch / 2));
      }
      Object.assign(coach.style, { left: x + "px", top: y + "px" });
      clip();
    }
    position();
    const resize = new ResizeObserver(() => {
      if (root.clientWidth !== width) {
        width = root.clientWidth;
        moved = false;
      }
      position();
    });
    for (const el of [root, coach, target, root.querySelector("main")]) if (el) resize.observe(el);
    const frame = requestAnimationFrame(position);
    const inputs = ["wheel", "touchstart", "pointerdown", "keydown"] as const;
    for (const type of inputs) root.addEventListener(type, byHand, { passive: true });
    root.addEventListener("scroll", clip, { passive: true });
    return () => {
      cancelAnimationFrame(frame);
      resize.disconnect();
      for (const type of inputs) root.removeEventListener(type, byHand);
      root.removeEventListener("scroll", clip);
      document.removeEventListener("keydown", stopKeys, true);
    };
  }, [scene.target, scene.decision]);
  const live = fromWorkspace ? "/" : "/sign-in?from=tour";
  return (
    <>
      <div
        ref={scroller}
        data-testid="tour-scroller"
        data-tour-scroller
        role="region"
        aria-label="Workspace preview. Scroll to read it; its controls are switched off."
        tabIndex={0}
        className="fixed inset-0 overflow-x-hidden overflow-y-auto overscroll-contain"
      >
        <div className="relative">
          <div inert>
            <QueryClientProvider client={cache}>
              <SimulatedPersona me={person}>
                <SampleDrafts.Provider value={samples}>
                  <SampleReply.Provider value={scene.reply ?? null}>
                    <WorkspaceLayout>
                      <LeaveView id={leave.id} previewStage={stage} />
                      <div ref={spacer} />
                    </WorkspaceLayout>
                  </SampleReply.Provider>
                </SampleDrafts.Provider>
              </SimulatedPersona>
            </QueryClientProvider>
          </div>
          <div ref={layer} className="absolute inset-0 z-40 overflow-hidden">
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
                  ref={tap}
                  className="absolute inset-0 cursor-pointer rounded-lg focus-visible:outline-4"
                  type="button"
                  aria-label={"Try highlighted action: " + scene.action}
                  onClick={next}
                />
              )}
            </div>
          </div>
        </div>
      </div>
      <section
        ref={card}
        tabIndex={-1}
        role="dialog"
        aria-labelledby="coach-title"
        aria-describedby="coach-text"
        className="group/coach fixed z-50 flex max-h-[min(85dvh,36rem)] w-[min(372px,calc(100%-24px))] flex-col rounded-xl border border-line-strong bg-white p-4 text-ink shadow-xl outline-none data-[layout=sheet]:max-h-[60dvh] data-[layout=sheet]:w-full data-[layout=sheet]:rounded-b-none data-[layout=sheet]:p-3 sm:data-[layout=sheet]:w-[min(560px,calc(100%-24px))] sm:data-[layout=sheet]:rounded-b-xl sm:data-[layout=sheet]:p-4"
      >
        <div className="flex shrink-0 items-center justify-between gap-2 text-xs">
          <select
            aria-label="Jump to step"
            value={index}
            onChange={(e) => go(Number(e.target.value))}
            className="max-w-28 min-w-0 cursor-pointer rounded border border-line bg-paper px-1 py-1.5 font-semibold sm:max-w-36"
          >
            {steps.map((s, i) => (
              <option key={s.title} value={i}>
                {i === index ? "Step " + (i + 1) + " of " + steps.length : i + 1 + ". " + s.title}
              </option>
            ))}
          </select>
          <div className="flex shrink-0 items-center gap-3">
            <button
              type="button"
              aria-expanded={!collapsed}
              aria-controls="coach-body"
              aria-label={collapsed ? "Show text" : "Hide text"}
              onClick={() => setCollapsed(!collapsed)}
              className="hidden items-center gap-1 py-1 font-semibold group-data-[layout=sheet]/coach:flex"
            >
              {collapsed ? <ChevronUp size={15} aria-hidden /> : <ChevronDown size={15} aria-hidden />}
              {collapsed ? "Show" : "Hide"}
            </button>
            <button
              type="button"
              onClick={() => go(0)}
              className="flex items-center gap-1 py-1 font-semibold"
            >
              <RotateCcw size={14} aria-hidden />
              <span className="max-[359px]:sr-only">Restart</span>
            </button>
            <a
              href={fromWorkspace ? "/" : "/sign-in"}
              id="exit-tour"
              className="flex items-center gap-1 py-1 font-semibold"
            >
              <X size={15} aria-hidden />
              Exit
            </a>
          </div>
        </div>
        <div className="my-2 flex shrink-0 gap-1" aria-hidden>
          {steps.map((s, i) => (
            <span
              key={s.title}
              className={"h-1 flex-1 rounded-sm " + (i <= index ? "bg-crimson" : "bg-line")}
            />
          ))}
        </div>
        <h2 id="coach-title" className="shrink-0 text-lg leading-tight font-bold tracking-tight sm:text-xl">
          {scene.title}
        </h2>
        <div
          id="coach-body"
          className={"min-h-0 overflow-y-auto" + (collapsed ? " group-data-[layout=sheet]/coach:hidden" : "")}
        >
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
          <p
            id="coach-text"
            className="mt-1.5 text-sm leading-relaxed max-[359px]:text-[13px] max-[359px]:leading-snug"
          >
            {scene.hint}
          </p>
          {scene.end && !fromWorkspace && (
            <p className="mt-2 text-[13px] leading-snug text-ink-2">
              The live app supports live AI. You choose it on the sign-in page.
            </p>
          )}
        </div>
        <div className="shrink-0">
          <div className="mt-3 flex flex-wrap items-center justify-between gap-1.5">
            {index > 0 && (
              <Button size="sm" variant="ghost" onClick={() => go(index - 1)}>
                <ArrowLeft aria-hidden />
                Back
              </Button>
            )}
            {scene.decision ? (
              <div className="order-first grid w-full grid-cols-3 gap-1.5">
                {(Object.keys(choices) as Decision[]).map((d) => (
                  <Button
                    key={d}
                    size="sm"
                    variant="secondary"
                    className="h-auto min-h-10 px-1.5 py-1 leading-tight whitespace-normal"
                    onClick={() => choose(d)}
                  >
                    {choices[d]}
                  </Button>
                ))}
              </div>
            ) : scene.end ? (
              <div className="ml-auto flex flex-wrap justify-end gap-2">
                <Button size="sm" variant="secondary" onClick={next}>
                  {scene.action}
                </Button>
                <UIButton asChild size="sm">
                  <a href={live}>
                    {fromWorkspace ? "Back to the live app" : "Try the live app"}
                    <ArrowRight aria-hidden />
                  </a>
                </UIButton>
              </div>
            ) : (
              <Button data-testid="tour-next" onClick={next} className="ml-auto">
                {scene.action}
                <ArrowRight aria-hidden />
              </Button>
            )}
          </div>
          <p className="mt-2 border-t pt-1.5 text-xs text-muted-foreground">
            Simulation · Prepared replies · No changes saved
          </p>
        </div>
      </section>
    </>
  );
}
