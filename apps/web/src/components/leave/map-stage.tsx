"use client";

import clsx from "clsx";
import { FileText, Maximize2, MessageSquareQuote, Minimize2, SendHorizontal, Sparkles } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { Illustration } from "@/components/illustration";
import { Badge, Button, Empty, ErrorNote, Panel, PanelHeader, type Tone } from "@/components/shared";
import { Dialog, DialogClose, DialogContent, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { api, type Duty, type LeaveDetail, type Person, unwrap } from "@/lib/api/client";
import { useDraft } from "@/lib/draft";
import { formatTaka } from "@/lib/format";
import { useLeaveAction } from "@/lib/leave";

export function MapStage({ leave, me }: { leave: LeaveDetail; me: Person }) {
  return (
    <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)] [&>*]:min-w-0">
      <Interview leave={leave} me={me} />
      <RoleMap leave={leave} me={me} />
    </div>
  );
}

type Language = LeaveDetail["interview_language"];

const LANGUAGES: { id: Language; label: string; hint: string }[] = [
  { id: "auto", label: "Match me", hint: "Shetu answers in whatever you write" },
  { id: "english", label: "English", hint: "English only" },
  { id: "bangla", label: "বাংলা", hint: "Bangla script only" },
  { id: "banglish", label: "Banglish", hint: "Bangla in English letters" },
];

/** The language Shetu asks in. Switching re-asks an unanswered question in the new language. */
function LanguageSwitch({
  value,
  onChange,
  busy,
  asking,
}: {
  value: Language;
  onChange: (l: Language) => void;
  busy: boolean;
  /** A question is waiting for an answer, so switching asks it again. */
  asking: boolean;
}) {
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-2 border-b border-line px-4 py-2.5">
      <span id="ask-in" className="text-xs font-semibold text-ink-2">
        Shetu asks in
      </span>
      <div
        role="radiogroup"
        aria-labelledby="ask-in"
        className="inline-flex overflow-hidden rounded-lg border border-line-strong"
      >
        {LANGUAGES.map((l) => {
          const on = l.id === value;
          return (
            <label
              key={l.id}
              title={l.hint}
              className={clsx(
                "border-r border-line-strong px-1.5 py-2 text-xs last:border-r-0 has-focus-visible:outline-2 has-focus-visible:-outline-offset-2 has-focus-visible:outline-crimson sm:px-2.5",
                busy ? "cursor-wait" : "cursor-pointer",
                l.id === "bangla" && "font-bangla",
                on
                  ? "bg-[#b4d5f5] font-semibold text-[#173e62]"
                  : "bg-panel text-muted-foreground hover:text-ink",
              )}
            >
              <input
                type="radio"
                name="interview-language"
                className="sr-only"
                value={l.id}
                checked={on}
                aria-disabled={busy}
                onChange={() => !busy && onChange(l.id)}
              />
              {l.label}
            </label>
          );
        })}
      </div>
      {busy && <span className="text-xs text-muted-foreground">{asking ? "Asking again…" : "Saving…"}</span>}
    </div>
  );
}

function Interview({ leave, me }: { leave: LeaveDetail; me: Person }) {
  const isEmployee = me.id === leave.employee.id;
  const [text, setText] = useDraft(`interview.${leave.id}.${me.id}`);
  const [max, setMax] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);
  const answerRef = useRef<HTMLTextAreaElement>(null);
  const path = { params: { path: { leave_id: leave.id } } };
  const first = leave.employee.name.split(" ")[0];

  const start = useLeaveAction(leave.id, me.id, () =>
    unwrap(api.POST("/api/v1/leaves/{leave_id}/interview/start", path)),
  );
  const reply = useLeaveAction(leave.id, me.id, (body: string) =>
    unwrap(api.POST("/api/v1/leaves/{leave_id}/interview/reply", { ...path, body: { text: body } })),
  );

  const language = useLeaveAction(leave.id, me.id, (l: Language) =>
    unwrap(api.PUT("/api/v1/leaves/{leave_id}/interview/language", { ...path, body: { language: l } })),
  );

  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "nearest" });
  }, [leave.turns.length, reply.isPending, max]);

  const FullScreenControl = max ? DialogClose : DialogTrigger;

  const send = () => {
    const t = text.trim();
    if (t) reply.mutate(t, { onSuccess: () => setText("") });
  };
  const asked = leave.turns.filter((t) => t.speaker === "shetu").length;

  const panel = (
    <Panel
      className={clsx(
        "message-panel flex flex-col",
        max
          ? "mx-auto h-full w-full max-w-4xl"
          : leave.turns.length > 0 && "h-[clamp(28rem,calc(100dvh-13rem),46rem)]",
      )}
    >
      <PanelHeader
        title="Interview"
        description={
          isEmployee
            ? "Describe your job in Bangla, English or Banglish. Shetu never asks why you are going on leave."
            : `${first} describes the job; you see the transcript.`
        }
        actions={
          <>
            {leave.turns.length > 0 && <Badge>{Math.min(asked, 12)} of about 12 questions</Badge>}
            <FullScreenControl asChild>
              <Button
                variant="ghost"
                size="sm"
                aria-label={max ? "Close the full-screen chat" : "Open the chat full screen"}
                title={max ? "Close full screen (Esc)" : "Full screen"}
              >
                {max ? (
                  <Minimize2 className="size-4" aria-hidden />
                ) : (
                  <Maximize2 className="size-4" aria-hidden />
                )}
              </Button>
            </FullScreenControl>
          </>
        }
      />
      {isEmployee && !leave.interview_done && (
        <LanguageSwitch
          // Show the choice at once; it falls back to the saved one if the request fails.
          value={language.isPending ? language.variables : leave.interview_language}
          onChange={(l) => language.mutate(l)}
          busy={language.isPending}
          asking={leave.turns.at(-1)?.speaker === "shetu"}
        />
      )}
      <div
        role="region"
        aria-label="Interview transcript"
        tabIndex={0}
        className="flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto overscroll-contain px-3 py-1 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-crimson"
      >
        {leave.turns.length === 0 && (
          <div>
            <Illustration name="chat" className="mx-auto mt-5 w-20" />
            <Empty title={isEmployee ? "Ready when you are" : "Not started yet"}>
              {isEmployee
                ? "About 15 minutes. Answer in your own words; Shetu asks follow-up questions to find work that is not written down."
                : `${first} has not started the interview.`}
            </Empty>
          </div>
        )}
        {leave.turns.map((t, i) => (
          <div
            key={i}
            className={clsx(
              "max-w-[86%] rounded-2xl px-3.5 py-2.5 text-[13px] leading-relaxed wrap-anywhere whitespace-pre-wrap",
              t.speaker === "shetu"
                ? "self-start rounded-tl-sm border border-line bg-[#f1f6fb] text-ink"
                : "self-end rounded-tr-sm bg-[#fae7eb] text-ink",
            )}
          >
            {t.text}
          </div>
        ))}
        {reply.isPending && (
          <div className="self-start rounded-2xl rounded-tl-sm border border-line bg-panel px-3.5 py-2.5 text-[13px] text-muted-foreground">
            Reading your answer and updating the Role Map…
          </div>
        )}
        <div ref={endRef} />
      </div>
      {isEmployee && (
        <div className="border-t border-line p-3">
          {leave.turns.length === 0 ? (
            <Button
              data-tour="interview"
              onClick={() => start.mutate(undefined)}
              busy={start.isPending}
              className="w-full"
            >
              Start the interview
            </Button>
          ) : leave.interview_done ? (
            <p className="px-1 text-[13px] font-semibold text-leaf">
              Interview complete. Review your Role Map and confirm it.
            </p>
          ) : leave.turns.at(-1)?.speaker === "employee" ? (
            <Button
              data-tour="interview"
              onClick={() => start.mutate(undefined)}
              busy={start.isPending}
              className="w-full"
            >
              Continue the interview
            </Button>
          ) : (
            <form
              className="flex items-end gap-2"
              onSubmit={(e) => {
                e.preventDefault();
                send();
              }}
            >
              <label htmlFor="answer" className="sr-only">
                Your answer
              </label>
              <textarea
                ref={answerRef}
                id="answer"
                value={text}
                onChange={(e) => setText(e.target.value)}
                onKeyDown={(e) => {
                  // Some IMEs end composition just before the confirming Enter (key code 229).
                  if (e.nativeEvent.isComposing || e.nativeEvent.keyCode === 229) return;
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    send();
                  }
                }}
                rows={2}
                placeholder="Type your answer. Enter sends, Shift+Enter adds a line."
                className="min-w-0 flex-1 resize-none rounded-lg border border-line-strong bg-panel px-3 py-2 text-[13px] outline-none placeholder:text-muted-foreground focus:border-crimson"
              />
              <Button type="submit" busy={reply.isPending} disabled={!text.trim()} aria-label="Send answer">
                <SendHorizontal className="size-4" aria-hidden />
              </Button>
            </form>
          )}
        </div>
      )}
      <div className="px-3">
        <ErrorNote message={(start.error ?? reply.error ?? language.error)?.message} />
      </div>
    </Panel>
  );

  return (
    <Dialog open={max} onOpenChange={setMax}>
      {max ? (
        <>
          {/* Preserve the grid column without duplicating the form or its IDs. */}
          <div className="h-[clamp(28rem,calc(100dvh-13rem),46rem)] rounded-xl border border-dashed border-line" />
          <DialogContent
            showCloseButton={false}
            aria-describedby={undefined}
            className="flex h-[calc(100dvh-1.5rem)] max-w-[calc(100%-1.5rem)] bg-transparent p-0 ring-0 sm:h-[calc(100dvh-3rem)] sm:max-w-[min(56rem,100%-3rem)]"
            onOpenAutoFocus={(event) => {
              if (answerRef.current) {
                event.preventDefault();
                answerRef.current.focus();
              }
            }}
          >
            <DialogTitle className="sr-only">Interview</DialogTitle>
            {panel}
          </DialogContent>
        </>
      ) : (
        panel
      )}
    </Dialog>
  );
}

const EVIDENCE: Record<Duty["evidence"], { label: string; tone: Tone; icon: typeof FileText }> = {
  said: { label: "Said", tone: "leaf", icon: MessageSquareQuote },
  documented: { label: "Documented", tone: "gold", icon: FileText },
  suggested: { label: "Suggested", tone: "crimson", icon: Sparkles },
};

function RoleMap({ leave, me }: { leave: LeaveDetail; me: Person }) {
  const isEmployee = me.id === leave.employee.id;
  const patch = useLeaveAction(leave.id, me.id, (v: { id: string; confirmed: boolean }) =>
    unwrap(
      api.PATCH("/api/v1/duties/{duty_id}", {
        params: { path: { duty_id: v.id } },
        body: { confirmed: v.confirmed },
      }),
    ),
  );
  const remove = useLeaveAction(leave.id, me.id, (dutyId: string) =>
    unwrap(api.DELETE("/api/v1/duties/{duty_id}", { params: { path: { duty_id: dutyId } } })),
  );

  const hours = leave.duties.reduce((s, d) => s + d.hours_per_week, 0);
  // A suggestion counts as found only after the employee says that it is their work.
  const hidden = leave.duties.filter(
    (d) => d.source === "interview" && (d.evidence !== "suggested" || d.confirmed),
  ).length;
  const pending = leave.duties.filter((d) => d.evidence === "suggested" && !d.confirmed).length;

  return (
    <Panel className="decision-panel tour-role-map">
      <PanelHeader
        title="Role Map"
        description={`Every duty carries its evidence: ${isEmployee ? "your" : `${leave.employee.name.split(" ")[0]}'s`} exact words, the job description, or a suggestion ${isEmployee ? "you" : "they"} must confirm.`}
      />
      {leave.duties.length > 0 && (
        <dl className="grid grid-cols-3 border-b border-line text-center">
          {[
            ["Duties", leave.duties.length],
            ["Not in job description", hidden],
            ["Hours a week", hours.toFixed(1)],
          ].map(([k, v]) => (
            <div key={k} className="border-r border-line px-3 py-3 last:border-r-0">
              <dd className="text-lg font-extrabold">{v}</dd>
              <dt className="text-2xs font-semibold text-muted-foreground">{k}</dt>
            </div>
          ))}
        </dl>
      )}
      {pending > 0 && (
        <p className="border-b border-line bg-blush/60 px-5 py-2 text-xs font-semibold text-crimson-ink">
          {pending} suggested {pending === 1 ? "duty needs" : "duties need"}{" "}
          {isEmployee ? "your" : `${leave.employee.name.split(" ")[0]}'s`} answer before the cover plan can
          include {pending === 1 ? "it" : "them"} (R2).
        </p>
      )}
      {leave.duties.length === 0 ? (
        <div>
          <Illustration name="folder" className="mx-auto mt-5 w-20" />
          <Empty title="No duties yet">Duties appear here while the interview runs.</Empty>
        </div>
      ) : (
        <ul className="divide-y divide-line">
          {leave.duties.map((d) => {
            const ev = EVIDENCE[d.evidence];
            const Icon = ev.icon;
            return (
              <li data-duty={d.id} key={d.id} className="grid gap-1.5 px-5 py-3.5">
                <div className="flex flex-wrap items-center gap-2">
                  <p className="min-w-0 basis-full text-[13px] font-bold sm:flex-1 sm:basis-0">
                    {d.title}
                    {d.signing_needed ? (
                      <span className="block text-xs font-normal text-ink-2">
                        Signs up to {formatTaka(d.signing_needed)}
                      </span>
                    ) : null}
                  </p>
                  <Badge tone={ev.tone}>
                    <Icon className="size-3" aria-hidden />
                    {ev.label}
                  </Badge>
                  {d.confirmed && <Badge tone="leaf">Confirmed</Badge>}
                  <span className="ml-auto text-xs text-muted-foreground sm:ml-0 sm:w-28 sm:text-right">
                    {d.frequency.replace("_", " ")} · {d.confirmed ? "" : "about "}
                    {d.hours_per_week} h/wk
                  </span>
                </div>
                {d.quote ? (
                  <blockquote className="rounded-md bg-sunk px-3 py-2 text-xs leading-relaxed text-ink-2">
                    {d.evidence === "documented" && "Job description: "}&ldquo;{d.quote}&rdquo;
                  </blockquote>
                ) : (
                  d.detail && <p className="text-xs text-muted-foreground">{d.detail}</p>
                )}
                {d.flag && <p className="text-xs font-semibold text-crimson-ink">{d.flag}</p>}
                {isEmployee && !d.confirmed && (
                  <div className="flex gap-2 pt-0.5">
                    <Button size="sm" onClick={() => patch.mutate({ id: d.id, confirmed: true })}>
                      {d.evidence === "suggested" ? "Yes, I do this" : "Confirm"}
                    </Button>
                    <Button size="sm" variant="secondary" onClick={() => remove.mutate(d.id)}>
                      {d.evidence === "suggested" ? "No, I don't" : "Remove"}
                    </Button>
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      )}
      <div className="px-5 pb-1">
        <ErrorNote message={(patch.error ?? remove.error)?.message} />
      </div>
    </Panel>
  );
}
