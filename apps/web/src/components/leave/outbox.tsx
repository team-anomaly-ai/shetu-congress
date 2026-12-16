"use client";

import { useQuery } from "@tanstack/react-query";
import { Copy, ExternalLink, Mail, Send } from "lucide-react";
import { useState } from "react";

import { Button, Panel } from "@/components/shared";
import { Button as UIButton } from "@/components/ui/button";
import { api, type LeaveDetail, unwrap } from "@/lib/api/client";

/**
 * The messages for cover colleagues once a plan is approved. Shetu emails nothing: the manager copies
 * the link, or opens the message in their own mail app and sends it themselves.
 */
export function Outbox({ leave, personaId }: { leave: LeaveDetail; personaId: string }) {
  const approved = leave.assignments.some((a) => a.status === "approved" && a.cover_person_id);
  const box = useQuery({
    queryKey: ["outbox", leave.id, personaId, leave.assignments.map((a) => a.cover_person_id).join()],
    queryFn: () =>
      unwrap(api.GET("/api/v1/leaves/{leave_id}/outbox", { params: { path: { leave_id: leave.id } } })),
    enabled: approved,
  });
  const [open, setOpen] = useState<string | null>(null);
  // Who the last copy was for and whether the browser allowed it.
  const [copied, setCopied] = useState<{ person: string; ok: boolean } | null>(null);
  const first = leave.employee.name.split(" ")[0];
  if (!approved || !box.data?.length) return null;

  async function copy(person: string, url: string) {
    try {
      // navigator.clipboard is missing on plain http (the offline demonstration on another device).
      await navigator.clipboard.writeText(url);
      setCopied({ person, ok: true });
    } catch {
      setCopied({ person, ok: false });
    }
  }

  return (
    <Panel className="message-panel p-4 sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-base font-bold text-[var(--navy)]">Messages to cover colleagues</h2>
          <p className="mt-1 text-[13px] text-ink-2">
            Approved assignments · You send them, Shetu emails nothing
          </p>
        </div>
        <ul className="flex flex-wrap gap-2">
          {box.data.map((m) => (
            <li key={m.person_id}>
              <button
                type="button"
                aria-expanded={open === m.person_id}
                onClick={() => setOpen(open === m.person_id ? null : m.person_id)}
                className="flex items-center gap-2 rounded-md border border-[#8cb2d8] bg-[#c7e0fa] px-3 py-2 text-[13px] text-[#193f65] hover:bg-[#aed1f5]"
              >
                <Mail aria-hidden className="size-4" />
                <b>{m.to_name}</b>
                <span className="font-semibold underline underline-offset-4">
                  {open === m.person_id ? "Hide" : "Preview"}
                </span>
              </button>
            </li>
          ))}
        </ul>
      </div>
      {box.data
        .filter((m) => m.person_id === open)
        .map((m) => {
          const name = m.to_name.split(" ")[0];
          // The API gives a path; the colleague needs the whole address. The panel opens only after a
          // click, so this never runs while the page is rendered on the server.
          const url = `${window.location.origin}${m.link}`;
          const text = `${m.body}\n\nYour private link: ${url}`;
          // RFC 6068: line breaks in a mailto body are CRLF. No address: the manager adds it.
          const mailto = `mailto:?subject=${encodeURIComponent(m.subject)}&body=${encodeURIComponent(text.replace(/\n/g, "\r\n"))}`;
          return (
            <div key={m.person_id} className="mt-4 grid gap-3 border-t border-[var(--mist-line)] pt-4">
              <h3 className="font-bold">{m.subject}</h3>
              <p className="text-[13px]">
                Each colleague gets a private link to their own duties. Nothing is sent to {first}. Shetu does
                not send email: you send this yourself.
              </p>
              <pre className="rounded-lg border border-line bg-panel p-4 font-sans text-[13px] leading-relaxed wrap-anywhere whitespace-pre-wrap">
                {text}
              </pre>
              <div className="flex flex-wrap items-center gap-2">
                <Button variant="secondary" onClick={() => void copy(m.person_id, url)}>
                  <Copy className="size-4" aria-hidden />
                  Copy link
                </Button>
                <UIButton asChild size="lg">
                  <a href={mailto}>
                    <Send className="size-4" aria-hidden />
                    Open in email
                  </a>
                </UIButton>
                <a
                  href={m.link}
                  target="_blank"
                  rel="noreferrer"
                  className="flex items-center gap-1.5 text-[13px] font-semibold text-[var(--navy)] underline"
                >
                  Open {name}&rsquo;s link
                  <ExternalLink className="size-3.5" aria-hidden />
                </a>
              </div>
              <p role="status" className="text-[13px] font-semibold empty:hidden">
                {copied?.person === m.person_id &&
                  (copied.ok ? "Link copied." : "Could not copy. Select the link in the message above.")}
              </p>
              <p className="text-[13px] text-ink-2">
                Anyone with this link can open it. Send it only to {name}.
              </p>
            </div>
          );
        })}
    </Panel>
  );
}
