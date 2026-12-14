import clsx from "clsx";
import { Check, X, ShieldCheck, ShieldAlert } from "lucide-react";
import type { ReactNode } from "react";

import { Panel } from "@/components/shared";
import type { Finding } from "@/lib/api/client";
import { RULE_NAME } from "@/lib/labels";

export function RulesInspector({
  title = "Rules check",
  findings,
  footer,
  wide = false,
}: {
  title?: string;
  findings: Finding[];
  footer?: ReactNode;
  wide?: boolean;
}) {
  const failing = findings.filter((f) => !f.ok).length;
  return (
    <Panel
      className={clsx("self-start", findings.length > 0 && (failing ? "decision-panel" : "rules-panel"))}
    >
      <header className="flex flex-wrap items-center justify-between gap-2 border-b px-5 py-4">
        <h2 className="text-base font-bold">{title}</h2>
        <span
          className={clsx(
            "flex items-center gap-1 text-[13px] font-semibold",
            failing ? "text-crimson-ink" : "text-leaf",
          )}
        >
          {findings.length > 0 &&
            (failing ? (
              <ShieldAlert aria-hidden className="size-4" />
            ) : (
              <ShieldCheck aria-hidden className="size-4" />
            ))}
          {findings.length === 0 ? "Nothing to check yet" : failing ? `${failing} failing` : "All passing"}
        </span>
      </header>
      <ul
        className={
          wide ? "grid gap-x-6 px-4 md:grid-cols-2 [&>li]:border-b [&>li]:px-0" : "divide-y divide-line"
        }
        aria-label={title}
      >
        {findings.map((f) => (
          <li key={f.rule} className="flex gap-3 px-4 py-3">
            <span
              className={clsx(
                "mt-0.5 inline-flex size-5 shrink-0 items-center justify-center",
                f.ok ? "text-leaf" : "text-crimson",
              )}
            >
              {f.ok ? (
                <Check className="size-4" strokeWidth={3} aria-label="Passes" />
              ) : (
                <X className="size-4" strokeWidth={3} aria-label="Fails" />
              )}
            </span>
            <div className="min-w-0">
              <p className="text-[13px] font-semibold text-ink">
                {RULE_NAME[f.rule] ?? f.rule}{" "}
                <span className="font-normal text-muted-foreground">· {f.rule}</span>
              </p>
              <p
                className={clsx(
                  "mt-0.5 text-xs leading-relaxed",
                  f.ok ? "text-muted-foreground" : "text-crimson-ink",
                )}
              >
                {f.message}
              </p>
            </div>
          </li>
        ))}
      </ul>
      {footer && <div className="border-t border-line p-4">{footer}</div>}
    </Panel>
  );
}
