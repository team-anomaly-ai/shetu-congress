import type { CSSProperties } from "react";

/**
 * The sign-in panel's bridge: the sidebar's sunset scene drawn large, with one pier for each stage
 * of a leave. Decorative, so the stage names below it are the only part read aloud.
 *
 * AI NOTE: the four piers sit at 1/8, 3/8, 5/8 and 7/8 of the width, which is where the four equal
 * label columns are centred. Move one and you must move the other.
 */
const STAGES = ["Before leave", "Cover plan", "During leave", "At return"];
const PIERS = [90, 270, 450, 630];
const DECK = 196;
const RISE = 132;

const archY = (x: number) => {
  const t = (x - PIERS[0]) / (PIERS[3] - PIERS[0]);
  return DECK - 4 * RISE * t * (1 - t);
};

const HANGERS = Array.from({ length: 29 }, (_, i) => PIERS[0] + 18 * (i + 1));

export function SignInScene() {
  return (
    // Narrower on short screens so the scene never runs into the words above it.
    <div className="scene-root mx-auto w-full max-w-[min(100%,88dvh)]">
      <svg aria-hidden viewBox="0 0 720 248" className="block w-full overflow-visible" fill="none">
        <defs>
          <radialGradient id="sun-glow">
            <stop offset="0.3" stopColor="#ff9a72" stopOpacity="0.55" />
            <stop offset="0.6" stopColor="#ff7a5c" stopOpacity="0.18" />
            <stop offset="1" stopColor="#ff7a5c" stopOpacity="0" />
          </radialGradient>
          <linearGradient id="sun-face" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#ffab7d" />
            <stop offset="1" stopColor="#f0644f" />
          </linearGradient>
        </defs>
        {/* Clipped at the deck, so the sun comes up from behind the horizon. */}
        <clipPath id="sky">
          <rect x="-400" y="-80" width="1520" height={DECK + 80} />
        </clipPath>
        <g clipPath="url(#sky)">
          <g className="scene-sun">
            <circle cx="500" cy="112" r="160" fill="url(#sun-glow)" />
            <circle cx="500" cy="112" r="56" fill="url(#sun-face)" />
          </g>
        </g>
        <path
          d="M40 196V166h22v-20h26v34h20v-52h18v-14h10v14h8v52h26v-30h34v18h22v-40h30v52h28v-24h18v-34h24v58h34v-44h16v-22h8v22h16v44h30v-28h38v28h24v-56h28v56h26v-36h30v20h22v-30h24v46h36v26V196Z"
          fill="#5c0416"
          opacity="0.42"
        />
        <path
          d="M10 196v-16h40v-14h24v22h38v-30h30v30h44v-18h20v18h52v-34h22v34h60v-20h34v20h48v-40h18v40h56v-16h36v16h50v-30h26v30h40v-18h30v18h52v26V196Z"
          fill="#5c0416"
          opacity="0.5"
        />
        <path
          d="M566 62q7-8 14 0 7-8 14 0M606 86q5-6 10 0 5-6 10 0"
          stroke="#ffd1bd"
          strokeWidth="2"
          strokeLinecap="round"
        />
        {HANGERS.filter((x) => x < PIERS[3]).map((x) => (
          <line
            key={x}
            className="scene-hanger"
            style={{ "--at": (x - PIERS[0]) / (PIERS[3] - PIERS[0]) } as CSSProperties}
            x1={x}
            x2={x}
            y1={archY(x)}
            y2={DECK}
            stroke="#fcabb0"
            strokeWidth="1.5"
            opacity="0.7"
          />
        ))}
        <path
          className="scene-arch"
          pathLength={1}
          d={`M${PIERS[0]} ${DECK}Q360 ${DECK - 2 * RISE} ${PIERS[3]} ${DECK}`}
          stroke="#fff"
          strokeWidth="5"
          strokeLinecap="round"
        />
        {/* The deck and the water run past the drawing to the edges of the panel. */}
        <path d={`M-400 ${DECK}H1120`} stroke="#ffd1bd" strokeWidth="4" />
        <path
          d="M-60 232h70m40 0h24M150 244h96m26 0h18M330 228h44m30 0h70M520 242h38m26 0h92M690 230h56"
          stroke="#f9b5b0"
          strokeWidth="2"
          strokeLinecap="round"
          opacity="0.55"
        />
        {PIERS.map((x, i) => (
          <g key={x} className="scene-stop" style={{ "--stop": i } as CSSProperties}>
            <line x1={x} x2={x} y1={DECK} y2={DECK + 30} stroke="#ffd1bd" strokeWidth="5" />
            <circle cx={x} cy={DECK} r="7" fill="#fff" stroke="#8c0622" strokeWidth="3" />
          </g>
        ))}
      </svg>
      <ol className="grid grid-cols-4 text-center text-xs font-semibold text-white/90">
        {STAGES.map((s, i) => (
          <li key={s} className="scene-stop" style={{ "--stop": i } as CSSProperties}>
            {s}
          </li>
        ))}
      </ol>
    </div>
  );
}
