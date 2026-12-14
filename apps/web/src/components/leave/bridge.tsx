"use client";

import clsx from "clsx";
import { AlertTriangle, Check } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";

import { type Stage, type StageId, currentStageIndex } from "@/lib/stages";

// The bridge is drawn in real pixels, never stretched: circles stay round and every line keeps one
// weight. The arch springs from the first stage and lands on the last, so it never stops in mid-air,
// and each pier stands on the centre of the tab under it.
const HEIGHT = 108;
const DECK = 82;
const CROWN = 12;
const GAP = 4; // the tab grid's gap-1
const BLEED = 16; // the card's sm:px-4, so the deck runs from edge to edge

/** A quadratic arch over [x0, x1]. With the control point midway, x grows evenly with t. */
function arch(x0: number, x1: number, deck: number, crown: number) {
  const control = 2 * crown - deck;
  const point = (t: number) => ({
    x: x0 + (x1 - x0) * t,
    y: (1 - t) ** 2 * deck + 2 * (1 - t) * t * control + t ** 2 * deck,
  });
  /** The part of the arch from its foot up to t. */
  const upTo = (t: number) => {
    const end = point(t);
    const cx = x0 + ((x1 - x0) / 2) * t;
    return `M${x0} ${deck} Q${cx} ${deck + (control - deck) * t} ${end.x} ${end.y}`;
  };
  return { point, upTo };
}

/** How far along the arch the leave has come: 0 at the first stage, 1 at the last. */
function progressOf(stages: Stage[]) {
  if (stages.every((s) => s.state === "done")) return 1;
  return currentStageIndex(stages) / (stages.length - 1);
}

function useWidth() {
  const [width, setWidth] = useState(0);
  const observer = useRef<ResizeObserver | null>(null);
  const ref = useCallback((el: HTMLDivElement | null) => {
    observer.current?.disconnect();
    if (!el) return;
    observer.current = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width));
    observer.current.observe(el);
  }, []);
  return [ref, width] as const;
}

/** Eases towards the target, starting from nothing, so the arch is built when the page opens. */
function useEased(target: number, ms = 1100) {
  const [value, setValue] = useState(0);
  const last = useRef(0);
  useEffect(() => {
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const from = last.current;
    let frame = 0;
    let start: number | null = null;
    const step = (now: number) => {
      start ??= now;
      const k = still ? 1 : Math.min(1, (now - start) / ms);
      last.current = from + (target - from) * (1 - (1 - k) ** 3);
      setValue(last.current);
      if (k < 1) frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, [target, ms]);
  return value;
}

export function Bridge({
  stages,
  selected,
  onSelect,
}: {
  stages: Stage[];
  selected: StageId;
  onSelect: (id: StageId) => void;
}) {
  const tabs = useRef<(HTMLButtonElement | null)[]>([]);
  const [hover, setHover] = useState<StageId | null>(null);

  const onKey = (e: React.KeyboardEvent, i: number) => {
    const next = e.key === "ArrowRight" ? i + 1 : e.key === "ArrowLeft" ? i - 1 : null;
    if (next === null || next < 0 || next >= stages.length) return;
    e.preventDefault();
    onSelect(stages[next].id);
    tabs.current[next]?.focus();
  };

  return (
    <div className="rounded-xl border border-line bg-panel p-2 sm:px-4 sm:pt-3">
      <Span stages={stages} selected={selected} hover={hover} onHover={setHover} onSelect={onSelect} />

      <div role="tablist" aria-label="Leave stages" className="grid grid-cols-2 gap-1 sm:grid-cols-4">
        {stages.map((s, i) => {
          const isSel = s.id === selected;
          return (
            <button
              key={s.id}
              ref={(el) => {
                tabs.current[i] = el;
              }}
              role="tab"
              type="button"
              id={`tab-${s.id}`}
              aria-selected={isSel}
              aria-controls={`panel-${s.id}`}
              tabIndex={isSel ? 0 : -1}
              onClick={() => onSelect(s.id)}
              onKeyDown={(e) => onKey(e, i)}
              onPointerEnter={() => setHover(s.id)}
              onPointerLeave={() => setHover(null)}
              className={clsx(
                "group min-w-0 rounded-md px-1 pt-2 text-center transition-colors",
                isSel ? "bg-blush/80" : "hover:bg-sunk/60",
              )}
            >
              <span className="flex items-center justify-center gap-1">
                <StateIcon state={s.state} />
                <span
                  className={clsx(
                    "text-[13px] font-bold",
                    isSel
                      ? "text-crimson-deep"
                      : "text-ink underline decoration-line-strong underline-offset-4",
                  )}
                >
                  {s.label}
                </span>
              </span>
              <span
                className={clsx(
                  "mt-0.5 block text-xs",
                  s.state === "blocked" ? "font-semibold text-crimson-ink" : "text-muted-foreground",
                )}
              >
                {s.note}
              </span>
              <span
                aria-hidden
                className={clsx(
                  "mx-auto mt-2 block h-0.5 rounded-full transition-all duration-300",
                  isSel ? "w-16 bg-crimson" : "w-0 bg-transparent",
                )}
              />
            </button>
          );
        })}
      </div>
    </div>
  );
}

/** The drawing over the tabs. Decorative for screen readers: the tabs carry the same facts. */
function Span({
  stages,
  selected,
  hover,
  onHover,
  onSelect,
}: {
  stages: Stage[];
  selected: StageId;
  hover: StageId | null;
  onHover: (id: StageId | null) => void;
  onSelect: (id: StageId) => void;
}) {
  const [ref, width] = useWidth();
  const progress = useEased(progressOf(stages));
  const column = (width - 2 * BLEED - GAP * (stages.length - 1)) / stages.length;
  const piers = stages.map((_, i) => BLEED + i * (column + GAP) + column / 2);
  const x0 = piers[0];
  const x1 = piers[piers.length - 1];
  const curve = arch(x0, x1, DECK, CROWN);
  // A whole number of hangers for each span, so one always stands on every pier.
  const perSpan = Math.max(3, Math.round((x1 - x0) / (stages.length - 1) / 24));
  const hangers = perSpan * (stages.length - 1);
  const head = curve.point(progress);
  const current = currentStageIndex(stages);
  const finished = stages.every((s) => s.state === "done");

  return (
    <div ref={ref} aria-hidden className="-mx-4 hidden sm:block" style={{ height: HEIGHT }}>
      {width > 0 && (
        <svg width={width} height={HEIGHT} className="block">
          {Array.from({ length: hangers - 1 }, (_, k) => {
            const t = (k + 1) / hangers;
            const { x, y } = curve.point(t);
            return (
              <line
                key={k}
                x1={x}
                x2={x}
                y1={y}
                y2={DECK}
                strokeWidth={2}
                className={clsx(
                  "bridge-hanger transition-[stroke] duration-500",
                  t <= progress + 0.001 ? "stroke-rose" : "stroke-line",
                )}
                style={{ animationDelay: `${k * 18}ms` }}
              />
            );
          })}
          <path d={curve.upTo(1)} fill="none" className="stroke-line" strokeWidth={5} />
          {progress > 0.001 && (
            <path
              d={curve.upTo(progress)}
              fill="none"
              className="stroke-crimson"
              strokeWidth={5}
              strokeLinecap="round"
            />
          )}

          {/* Each pier carries on below the deck into its tab. */}
          {stages.map((s, i) => (
            <line
              key={s.id}
              x1={piers[i]}
              x2={piers[i]}
              y1={DECK}
              y2={HEIGHT}
              strokeWidth={s.id === selected ? 3 : 2}
              className={clsx("transition-[stroke]", s.id === selected ? "stroke-crimson" : "stroke-line")}
            />
          ))}
          <line x1={0} x2={width} y1={DECK} y2={DECK} className="stroke-ink" strokeWidth={3} />

          {/* You are here: a post from the end of the built arch down to the current pier. */}
          {!finished && progress > 0.001 && (
            <>
              <line
                x1={head.x}
                x2={head.x}
                y1={head.y}
                y2={DECK}
                className="stroke-crimson"
                strokeWidth={2}
              />
              <circle cx={head.x} cy={head.y} r={5.5} className="fill-crimson stroke-panel" strokeWidth={2} />
            </>
          )}

          {stages.map((s, i) => {
            const raised = s.id === hover || s.id === selected;
            const filled = s.state === "done" || s.state === "blocked";
            const live = !finished && i === current;
            return (
              <g
                key={s.id}
                className="cursor-pointer"
                onClick={() => onSelect(s.id)}
                onPointerEnter={() => onHover(s.id)}
                onPointerLeave={() => onHover(null)}
              >
                <circle cx={piers[i]} cy={DECK} r={18} fill="transparent" />
                {live && (
                  <>
                    <circle
                      cx={piers[i]}
                      cy={DECK}
                      r={14}
                      className="fill-none stroke-rose"
                      strokeWidth={2}
                    />
                    <circle
                      cx={piers[i]}
                      cy={DECK}
                      r={14}
                      strokeWidth={2.5}
                      className="bridge-ping fill-none stroke-crimson"
                    />
                  </>
                )}
                <circle
                  cx={piers[i]}
                  cy={DECK}
                  r={8}
                  strokeWidth={3}
                  className={clsx(
                    "bridge-pier",
                    raised && "scale-125",
                    filled && "fill-crimson stroke-panel",
                    s.state === "active" && "fill-panel stroke-crimson",
                    s.state === "waiting" && "fill-panel stroke-line-strong",
                  )}
                />
              </g>
            );
          })}
        </svg>
      )}
    </div>
  );
}

function StateIcon({ state }: { state: Stage["state"] }) {
  if (state === "done")
    return (
      <span className="inline-flex size-4 items-center justify-center rounded-full border border-current text-ink">
        <Check className="size-3" strokeWidth={3} aria-label="Done" />
      </span>
    );
  if (state === "blocked")
    return <AlertTriangle className="size-4 text-crimson" aria-label="Blocked" strokeWidth={2.25} />;
  if (state === "active")
    return <span className="size-3 rounded-full border-[2.5px] border-crimson" aria-label="In progress" />;
  return <span className="size-3 rounded-full border-2 border-line-strong" aria-label="Not started" />;
}

/** The same bridge at list size: a fixed drawing that scales evenly and does not move. */
export function MiniBridge({ stages }: { stages: Stage[] }) {
  const piers = stages.map((_, i) => 20 + i * 44);
  const deck = 30;
  const curve = arch(piers[0], piers[piers.length - 1], deck, 5);
  const progress = progressOf(stages);
  const hangers = 3 * (stages.length - 1);
  return (
    <svg viewBox="0 0 172 40" className="h-full w-full" aria-hidden>
      {Array.from({ length: hangers - 1 }, (_, k) => {
        const t = (k + 1) / hangers;
        const { x, y } = curve.point(t);
        return (
          <line
            key={k}
            x1={x}
            x2={x}
            y1={y}
            y2={deck}
            strokeWidth={1.5}
            className={t <= progress + 0.001 ? "stroke-rose" : "stroke-line"}
          />
        );
      })}
      <path d={curve.upTo(1)} fill="none" className="stroke-line" strokeWidth={3} />
      {progress > 0 && (
        <path
          d={curve.upTo(progress)}
          fill="none"
          className="stroke-crimson"
          strokeWidth={3}
          strokeLinecap="round"
        />
      )}
      <line
        x1={4}
        x2={168}
        y1={deck}
        y2={deck}
        className="stroke-ink"
        strokeWidth={2.5}
        strokeLinecap="round"
      />
      {stages.map((s, i) => (
        <circle
          key={s.id}
          cx={piers[i]}
          cy={deck}
          r={5}
          strokeWidth={2.5}
          className={clsx(
            (s.state === "done" || s.state === "blocked") && "fill-crimson stroke-panel",
            s.state === "active" && "fill-panel stroke-crimson",
            s.state === "waiting" && "fill-panel stroke-line-strong",
          )}
        />
      ))}
    </svg>
  );
}
