"use client";

import { JobTitle } from "@/components/job-title";
import { ShieldCheck } from "lucide-react";
import { LeaveStatus } from "@/components/leave-status";
import { Avatar, PageHeader } from "@/components/shared";
import { ROLE_LABEL } from "@/lib/labels";
import { useWorkspace } from "@/lib/overview";
import { usePersona } from "@/lib/persona";

export default function PeoplePage() {
  const { me, people, ready } = usePersona();
  const { rows } = useWorkspace(me);

  if (!ready) return null;
  if (!me) return null;

  const team = people.filter((p) => p.organization === me.organization);
  const hours = new Map<string, number>();
  const statusBadges = new Map<string, React.ReactNode>();
  for (const { leave } of rows) {
    if (leave.status === "active" || leave.status === "returning")
      statusBadges.set(leave.employee.id, <LeaveStatus status={leave.status} />);
    for (const a of leave.assignments) {
      const d = leave.duties.find((x) => x.id === a.duty_id);
      if (a.cover_person_id && d)
        hours.set(a.cover_person_id, (hours.get(a.cover_person_id) ?? 0) + d.hours_per_week);
    }
  }

  return (
    <div className="grid gap-5 [&>*]:min-w-0">
      <PageHeader
        title="People"
        description="Compare job titles, skills and weekly cover hours. Role in Shetu shows what each person can do."
      />

      <div className="overflow-x-auto rounded-xl border bg-card">
        <table className="roster roster-people w-full min-w-[52rem] text-[13px]">
          <thead className="max-sm:sr-only">
            <tr className="border-b border-line text-left text-[13px] font-semibold text-muted-foreground">
              <th className="px-5 py-2.5 font-semibold">Name</th>
              <th className="px-3 py-2.5 font-semibold">Job title</th>
              <th className="px-3 py-2.5 font-semibold">Role in Shetu</th>
              <th className="px-3 py-2.5 font-semibold">Team</th>
              <th className="px-3 py-2.5 font-semibold">Skills</th>
              <th className="px-5 py-2.5 text-right font-semibold whitespace-nowrap">Cover hours</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {team.map((p) => (
              <tr key={p.id}>
                <td className="px-5 py-3">
                  <span className="flex items-center gap-3">
                    <Avatar name={p.name} />
                    <span>
                      <span className="block font-bold">
                        {p.name} {statusBadges.get(p.id)}
                      </span>
                    </span>
                  </span>
                </td>
                <td className="px-3 py-3">
                  <span className="roster-label sm:hidden" aria-hidden>
                    Job title
                  </span>
                  <JobTitle title={p.job_title} />
                </td>
                <td className="px-3 py-3 whitespace-nowrap text-ink-2">
                  <span className="roster-label sm:hidden" aria-hidden>
                    Role in Shetu
                  </span>
                  {ROLE_LABEL[p.role]}
                </td>
                <td className="px-3 py-3 text-ink-2">
                  <span className="roster-label sm:hidden" aria-hidden>
                    Team
                  </span>
                  {p.team}
                </td>
                <td className="px-3 py-3">
                  <span className="roster-label sm:hidden" aria-hidden>
                    Skills
                  </span>
                  {p.skills.join(" · ") || "—"}
                </td>
                <td className="px-5 py-3 text-right font-semibold">
                  <span className="roster-label sm:hidden" aria-hidden>
                    Cover hours
                  </span>
                  {hours.get(p.id) ? (
                    `${hours.get(p.id)} h/wk`
                  ) : (
                    <span className="text-muted-foreground">—</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <p className="text-xs text-muted-foreground">
        <ShieldCheck aria-hidden className="mr-2 inline size-4 text-leaf" />
        Shetu never scores or ranks people. Cover hours add up weekly assignments across all plans you can
        see, including past plans.
      </p>
    </div>
  );
}
