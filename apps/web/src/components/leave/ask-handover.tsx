"use client";

import { createContext, useContext } from "react";
import { useMutation } from "@tanstack/react-query";
import { Quote } from "lucide-react";
import { Button, ErrorNote, Panel, PanelHeader } from "@/components/shared";
import { api, type LeaveDetail, type Schemas, unwrap } from "@/lib/api/client";
import { useDraft } from "@/lib/draft";

export const SampleReply = createContext<Schemas["HandoverReply"] | null>(null);

const KIND_LABEL: Record<string, string> = {
  duty: "Role Map",
  interview: "Interview",
  job_description: "Job description",
};

/** Ask the handover: retrieval over this leave's own sources, answered with citations or refused. */
export function AskHandover({ leave }: { leave: LeaveDetail }) {
  return (
    <AskPanel
      draftKey={`ask.${leave.id}`}
      employeeName={leave.employee.name}
      sources="Role Map, interview, job description and cover plan"
      ask={(q) =>
        unwrap(
          api.POST("/api/v1/leaves/{leave_id}/ask", {
            params: { path: { leave_id: leave.id } },
            body: { question: q },
          }),
        )
      }
    />
  );
}

/** The panel itself; `ask` decides which endpoint answers (signed-in or a cover link). */
export function AskPanel({
  draftKey,
  employeeName,
  ask: askFn,
  sources = "Role Map, interview and job description",
  example = "Payroll kobe run korte hoy?",
}: {
  employeeName: string;
  sources?: string;
  example?: string;
  ask: (question: string) => Promise<Schemas["HandoverReply"]>;
  draftKey: string;
}) {
  const [question, setQuestion] = useDraft(draftKey);
  const first = employeeName.split(" ")[0];
  const ask = useMutation({ mutationFn: askFn });
  const reply = useContext(SampleReply) ?? ask.data;

  return (
    <Panel className="message-panel self-start">
      <PanelHeader
        title="Ask the handover"
        description={`Answers come only from ${first}'s ${sources}, with sources. Nothing is ever sent to ${first}.`}
      />
      <div className="grid gap-3 p-4">
        <form
          className="grid gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            if (question.trim().length >= 3) ask.mutate(question.trim());
          }}
        >
          <label htmlFor="ask" className="text-xs font-semibold text-ink-2">
            Your question
          </label>
          <textarea
            id="ask"
            rows={3}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder={`e.g. ${example}`}
            className="min-w-0 resize-y rounded-lg border border-line-strong bg-panel px-3 py-2 text-[13px] outline-none placeholder:text-muted-foreground focus:border-crimson"
          />
          <Button
            type="submit"
            busy={ask.isPending}
            disabled={question.trim().length < 3}
            why="Write your question first."
          >
            Ask
          </Button>
        </form>

        {reply && (
          <div
            className={
              reply.answered
                ? "rounded-lg border border-line bg-panel p-3"
                : "rounded-lg border border-crimson/30 bg-blush/50 p-3"
            }
            data-tour="citation"
            aria-live="polite"
          >
            <p className="text-[13px] leading-relaxed">{reply.answer}</p>
            {reply.sources.length > 0 && (
              <ul className="mt-3 grid gap-2">
                {reply.sources.map((s) => (
                  <li key={s.ref} className="grid gap-0.5 border-t border-line pt-2">
                    <span className="flex items-center gap-1.5 text-xs font-semibold text-ink-2">
                      <Quote className="size-3" aria-hidden />
                      {KIND_LABEL[s.kind] ?? s.kind} · {s.label.replace(/^[^:]+: /, "")}
                    </span>
                    <span className="text-xs leading-relaxed text-muted-foreground">{s.text}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
        <ErrorNote message={ask.error?.message} />
      </div>
    </Panel>
  );
}
