import type { ReactNode, SelectHTMLAttributes } from "react";

/** A labelled native list. Native, so a phone opens its own picker and Bangla titles wrap there. */
export function Choice({
  label,
  children,
  ...rest
}: { label: string; children: ReactNode } & SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <label className="grid min-w-0 gap-1.5">
      <span className="text-xs font-semibold text-ink-2">{label}</span>
      <select
        {...rest}
        className="h-9 w-full min-w-0 rounded-lg border border-line-strong bg-panel px-2.5 text-[13px] outline-none focus:border-crimson"
      >
        {children}
      </select>
    </label>
  );
}
