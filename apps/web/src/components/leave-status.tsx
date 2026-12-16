import clsx from "clsx";
import { CalendarClock, CalendarRange, CircleCheck, CornerUpLeft } from "lucide-react";

import { STATUS_LABEL } from "@/lib/labels";
import type { LeaveRow } from "@/lib/overview";

// These colors identify a leave stage, independently of any rule or approval warning.
export const leaveSurfaces = {
  closed: { card: "bg-[#bbd2bf]", tint: "bg-[#d4e5d9]", icon: CircleCheck },
  returning: { card: "bg-[#f1dca0]", tint: "bg-[#f8eac4]", icon: CornerUpLeft },
  active: { card: "bg-[#eac6d0]", tint: "bg-[#f4dce2]", icon: CalendarRange },
  planning: { card: "bg-[#f1c9a7]", tint: "bg-[#f8dfc9]", icon: CalendarClock },
} as const;

export function LeaveStatus({ status }: { status: LeaveRow["leave"]["status"] }) {
  const { tint, icon: Icon } = leaveSurfaces[status];
  return (
    <span
      className={clsx(
        "inline-flex min-h-6 items-center gap-1.5 rounded border border-black/10 px-2 py-1 text-xs font-semibold whitespace-nowrap text-ink",
        tint,
      )}
    >
      <Icon aria-hidden className="size-3.5" />
      {STATUS_LABEL[status]}
    </span>
  );
}
