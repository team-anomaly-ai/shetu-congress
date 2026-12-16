"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";

import { CalendarX, CircleCheck, Clock3, Plus } from "lucide-react";
import { JobTitle } from "@/components/job-title";
import { Avatar, Empty, ErrorNote, PageHeader, Panel } from "@/components/shared";
import { buttonVariants } from "@/components/ui/button";
import { api, unwrap } from "@/lib/api/client";
import { formatDate } from "@/lib/format";
import { usePersona } from "@/lib/persona";

const STATUS = {
  scheduled: { label: "Scheduled", icon: CircleCheck, text: "text-leaf", wash: "bg-leaf-soft" },
  short: { label: "Too short", icon: Clock3, text: "text-gold-ink", wash: "bg-[#ffedc2]" },
  missing: { label: "Not scheduled", icon: CalendarX, text: "text-crimson-deep", wash: "bg-[#f7d6df]" },
};
const PLAN = { none: "No cover plan", proposed: "Plan proposed", approved: "Plan approved" } as const;

/**
 * Mandatory annual leave. One unbroken block a year; the number of days is a setting of the
 * organization. It counts days and never knows or asks why anyone is away.
 */
export default function CompliancePage() {
  const { me, ready } = usePersona();
  const allowed = me?.role === "manager" || me?.role === "hr";
  const report = useQuery({
    queryKey: ["mandatory-leave", me?.id],
    enabled: allowed,
    queryFn: () => unwrap(api.GET("/api/v1/compliance/mandatory-leave")),
  });

  if (!ready || !me) return null;
  if (!allowed) {
    return (
      <Panel>
        <Empty title="Managers and HR only">This view is for the manager or HR of the organization.</Empty>
      </Panel>
    );
  }
  const data = report.data;

  return (
    <div className="grid gap-5 [&>*]:min-w-0">
      <PageHeader
        title="Mandatory leave"
        description={
          data
            ? `${data.year}: one unbroken block of ${data.required_days} days. The number of days is this organization's setting. Shetu counts days and never asks why anyone is away.`
            : "One unbroken block of leave a year."
        }
      />
      <ErrorNote message={report.error?.message} />
      {data && (
        <>
          <dl className="grid overflow-hidden rounded-xl border bg-white sm:grid-cols-3">
            {(["scheduled", "short", "missing"] as const).map((key) => {
              const { icon: Icon, label, wash, text } = STATUS[key];
              return (
                <div
                  key={key}
                  className={`flex items-center justify-between gap-2 px-5 py-3 font-semibold ${wash} ${text}`}
                >
                  <dt className="flex items-center gap-2">
                    <Icon aria-hidden className="size-4" />
                    {label}
                  </dt>
                  <dd className="text-2xl font-bold">{data[key]}</dd>
                </div>
              );
            })}
          </dl>
          <Panel>
            <div className="overflow-x-auto rounded-xl">
              <table className="roster roster-compliance w-full min-w-[44rem] text-[13px]">
                <thead className="max-sm:sr-only">
                  <tr className="border-b border-line text-left text-[13px] font-semibold text-muted-foreground">
                    <th className="px-5 py-2.5 font-semibold">Employee</th>
                    <th className="px-3 py-2.5 font-semibold">{data.year} requirement</th>
                    <th className="px-3 py-2.5 font-semibold">Leave dates</th>
                    <th className="px-3 py-2.5 font-semibold">Cover plan</th>
                    {me.role === "manager" && (
                      <th scope="col" className="px-5 py-2.5 text-right font-semibold">
                        Action
                      </th>
                    )}
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {data.rows.map((r) => {
                    const Icon = STATUS[r.status].icon;
                    return (
                      <tr key={r.person.id}>
                        <td className="px-5 py-3">
                          <span className="flex items-center gap-3">
                            <Avatar name={r.person.name} />
                            <span>
                              <span className="block font-bold">{r.person.name}</span>
                              <JobTitle title={r.person.job_title} />
                            </span>
                          </span>
                        </td>
                        <td className="px-3 py-3">
                          <span className="roster-label sm:hidden" aria-hidden>
                            {data.year} requirement
                          </span>
                          <span className={`flex items-center gap-1 font-semibold ${STATUS[r.status].text}`}>
                            <Icon aria-hidden className="size-4" />
                            {STATUS[r.status].label}
                          </span>
                        </td>
                        <td className="px-3 py-3 text-ink-2">
                          <span className="roster-label sm:hidden" aria-hidden>
                            Leave dates
                          </span>
                          {r.leave_id && r.starts_on && r.ends_on ? (
                            <Link href={`/leaves/${r.leave_id}`} className="grid gap-1">
                              {formatDate(r.starts_on)} to {formatDate(r.ends_on)}
                              <span className="font-semibold text-crimson-ink underline underline-offset-4">
                                Open leave
                              </span>
                              <span className="text-xs text-muted-foreground">
                                {r.days} days in {data.year}
                              </span>
                            </Link>
                          ) : (
                            <span className="text-muted-foreground">None this year</span>
                          )}
                        </td>
                        <td className="px-3 py-3 text-ink-2">
                          <span className="roster-label sm:hidden" aria-hidden>
                            Cover plan
                          </span>
                          {r.leave_id ? PLAN[r.plan] : "-"}
                        </td>
                        {me.role === "manager" && (
                          <td className="px-5 py-3 text-right">
                            {r.status !== "scheduled" && (
                              <Link
                                href={`/leaves/new?employee=${r.person.id}&days=${data.required_days}`}
                                className={buttonVariants({ size: "sm", variant: "outline" })}
                              >
                                <Plus aria-hidden />
                                New leave
                              </Link>
                            )}
                          </td>
                        )}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </Panel>
        </>
      )}
    </div>
  );
}
