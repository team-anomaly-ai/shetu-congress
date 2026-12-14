"use client";

import { useQuery } from "@tanstack/react-query";
import { Mail, ExternalLink } from "lucide-react";
import { useState } from "react";

import { Panel } from "@/components/shared";
import { api, type LeaveDetail, unwrap } from "@/lib/api/client";

/** The messages Shetu sends cover colleagues once a plan is approved. The demo shows, never sends. */
export function Outbox({ leave, personaId }: { leave: LeaveDetail; personaId: string }) {
  const approved = leave.assignments.some((a) => a.status === "approved" && a.cover_person_id);
  const box = useQuery({
    queryKey: ["outbox", leave.id, personaId, leave.assignments.map((a) => a.cover_person_id).join()],
    queryFn: () =>
      unwrap(api.GET("/api/v1/leaves/{leave_id}/outbox", { params: { path: { leave_id: leave.id } } })),
    enabled: approved,
  });
  const [open, setOpen] = useState<string | null>(null);
  const first = leave.employee.name.split(" ")[0];
  if (!approved || !box.data?.length) return null;

  return (
    <Panel className="message-panel p-4 sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-base font-bold text-[var(--navy)]">Messages to cover colleagues</h2>
          <p className="mt-1 text-[13px] text-ink-2">Approved assignments · Preview only</p>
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
        .map((m) => (
          <div key={m.person_id} className="mt-4 grid gap-3 border-t border-[var(--mist-line)] pt-4">
            <h3 className="font-bold">{m.subject}</h3>
            <p className="text-[13px]">
              Each colleague gets a private link to their own duties. Nothing is sent to {first}. This demo
              does not send email.
            </p>
            <pre className="rounded-lg border border-line bg-panel p-4 font-sans text-[13px] leading-relaxed wrap-anywhere whitespace-pre-wrap">
              {m.body}
            </pre>
            <a
              href={m.link}
              target="_blank"
              rel="noreferrer"
              className="flex items-center gap-1.5 text-[13px] font-semibold text-[var(--navy)] underline"
            >
              Open {m.to_name.split(" ")[0]}&rsquo;s link
              <ExternalLink className="size-3.5" aria-hidden />
            </a>
          </div>
        ))}
    </Panel>
  );
}
