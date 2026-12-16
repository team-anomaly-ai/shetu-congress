import { MiniBridge } from "./leave/bridge";

import type { Stage } from "@/lib/stages";

/** A compact version of the bridge: four piers on a deck, for tables and lists. */
export function StageDots({ stages, compact = false }: { stages: Stage[]; compact?: boolean }) {
  return (
    <span
      role="img"
      className={
        compact
          ? "h-5 w-20 shrink-0 @min-[64rem]:h-6 @min-[64rem]:w-24"
          : "h-8 w-[35%] max-w-44 shrink-0 sm:h-11"
      }
      aria-label={stages.map((s) => `${s.label}: ${s.state}`).join(", ")}
    >
      <MiniBridge stages={stages} />
    </span>
  );
}
