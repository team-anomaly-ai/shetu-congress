import { BridgeArt } from "./leave/bridge";

import type { Stage } from "@/lib/stages";

/** A compact version of the bridge: four piers on a deck, for tables and lists. */
export function StageDots({ stages }: { stages: Stage[] }) {
  return (
    <span
      role="img"
      className="h-8 w-[35%] max-w-44 shrink-0 sm:h-11"
      aria-label={stages.map((s) => `${s.label}: ${s.state}`).join(", ")}
    >
      <BridgeArt compact stages={stages} />
    </span>
  );
}
