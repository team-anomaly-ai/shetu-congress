"use client";

import { useMutation } from "@tanstack/react-query";
import { useState } from "react";

import { Choice } from "@/components/leave/duty-choice";
import { Button, ErrorNote, Panel, PanelHeader } from "@/components/shared";
import { api, unwrap } from "@/lib/api/client";
import { useDraft } from "@/lib/draft";

/** A cover colleague tells the manager something changed. No account: the signed link is enough. */
export function CoverReport({
  token,
  managerName,
  duties,
}: {
  token: string;
  managerName: string;
  duties: { duty_id: string; title: string }[];
}) {
  const [text, setText] = useDraft(`change.cover.${token.split(".").slice(0, 2).join(".")}`);
  const [about, setAbout] = useState("");
  const report = useMutation({
    mutationFn: (t: string) =>
      unwrap(
        api.POST("/api/v1/cover/{token}/changes", {
          params: { path: { token } },
          body: { text: t, duty_id: about || null },
        }),
      ),
    onSuccess: () => {
      setText("");
      setAbout("");
    },
  });

  return (
    <Panel>
      <PanelHeader
        title="Report a change"
        description={`If a duty of yours has changed, or you cannot cover it any more, say so in one sentence in Bangla, English or Banglish. ${managerName} decides; nothing changes until then.`}
      />
      <form
        className="grid gap-2 p-4"
        onSubmit={(e) => {
          e.preventDefault();
          if (text.trim().length >= 3) report.mutate(text.trim());
        }}
      >
        <label htmlFor="cover-change" className="text-xs font-semibold text-ink-2">
          What changed?
        </label>
        <textarea
          id="cover-change"
          rows={3}
          maxLength={1000}
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="e.g. Ami next week theke eta korte parbo na"
          className="resize-none rounded-lg border border-line-strong bg-panel px-3 py-2 text-[13px] outline-none placeholder:text-muted-foreground focus:border-crimson"
        />
        {duties.length > 1 && (
          <Choice
            label="Which of your duties (optional)"
            value={about}
            onChange={(e) => setAbout(e.target.value)}
          >
            <option value="">Not sure, or about something else</option>
            {duties.map((d) => (
              <option key={d.duty_id} value={d.duty_id}>
                {d.title}
              </option>
            ))}
          </Choice>
        )}
        <Button
          type="submit"
          busy={report.isPending}
          disabled={text.trim().length < 3}
          why="Write a few words about the change first."
        >
          Report change
        </Button>
        {report.data && (
          <p role="status" className="text-[13px] leading-relaxed text-ink-2">
            Recorded for {report.data.decided_by} to decide.{" "}
            {report.data.read
              ? `Shetu read it as: ${report.data.summary}`
              : "Shetu could not read it just now, so it is kept as you wrote it."}{" "}
            {report.data.duty_title
              ? `Duty: ${report.data.duty_title}.`
              : `${report.data.decided_by} will choose which duty it is about, if any.`}
          </p>
        )}
        <ErrorNote message={report.error?.message} />
      </form>
    </Panel>
  );
}
