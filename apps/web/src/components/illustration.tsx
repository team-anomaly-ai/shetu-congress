// Original artwork from the approved Shetu prototype. Decorative only.
const drawings = {
  bridge: (
    <>
      <circle cx="175" cy="50" r="33" fill="#ee6f5c" stroke="none" />
      <path
        d="M0 100L35 100V85h10V59h7V49h3V58h8V67h9v10h5V61h13V48h7V34h3v14h8v37h7V72h16v14h12V67h15v28h26V66h14V52h5V70h13V49h6V43h10v48h18v40H0"
        fill="#cc2745"
        stroke="none"
      />
      <path d="M-28 118Q127 -35 275 118" stroke="#fcabb0" strokeWidth="3" />
      {Array.from({ length: 18 }, (_, i) => (
        <path
          key={i}
          stroke="#f7a2ac"
          strokeWidth="1.15"
          d={`M${i * 15} ${42 + 0.00337 * (i * 15 - 124) ** 2}V119`}
        />
      ))}
      <path d="M0 119H250M37 120v17m55-17v17m59-17v17m56-17v17" stroke="#ffd1bd" strokeWidth="4" />
      <path
        d="M0 137h250M46 144h61m46 1h32m-58 7h37m-95 6h24m-72-7h13M127 20q4-3 8 3 3-6 8-6m-76 9q4 0 7 5 3-6 9-7M189 36q3 0 7 3 3-5 8-5"
        stroke="#f9b5b0"
        strokeWidth="1.4"
      />
    </>
  ),
  attention: (
    <>
      <circle cx="62" cy="50" r="43" fill="#ffd779" stroke="none" />
      <g transform="translate(20 9) rotate(-13 31 32)" stroke="#9a5b19">
        <rect x="5" y="6" width="46" height="64" rx="5" fill="#e9a540" />
        <rect x="12" y="12" width="45" height="60" rx="4" fill="#fffaf0" />
        <rect x="22" y="5" width="23" height="11" rx="3" fill="#932142" stroke="#71203a" />
        <path d="M20 26l2 2 4-5m-6 15l2 2 4-5m4-9h18M30 38h14M20 51h24" />
      </g>
      <path d="M61 57l6-14 24-23 8 8-25 24z" stroke="#68213a" fill="#e47772" />
      <path d="M67 43l7 9-13 5z" fill="#fff0d5" stroke="#68213a" />
      <path d="M8 36H2m13-7-5-6M81 11l4-7" stroke="#af6c11" />
    </>
  ),
  chat: (
    <>
      <path
        fill="#ffe0a7"
        stroke="#915f1d"
        d="M38 19H84Q93 19 93 29V47Q93 56 84 56H81L83 65 67 56H38Q29 56 29 47V29Q29 19 38 19Z"
      />
      <path
        fill="#fff"
        stroke="#7f1231"
        d="M15 6H58Q68 6 68 15V35Q68 44 58 44H30L14 54 16 44Q6 44 6 35V15Q6 6 15 6Z"
      />
      <path stroke="#b00d36" strokeWidth="3" d="M17 32Q37 9 57 32M14 33H60" />
    </>
  ),
  away: (
    <>
      <path fill="#fff7f8" d="M23 34 77 8q3-1 2 3L61 62q-1 3-4 1L42 49l-9 8-2-15-8-3q-5-2 0-5Z" />
      <path fill="#efb4bb" d="M33 57l-2-15L77 10 41 48Z" />
      <path d="M16 60q2-11 12-10" strokeDasharray="3 4" />
    </>
  ),
  calendar: (
    <>
      <g transform="rotate(8 48 35)">
        <rect x="21" y="11" width="49" height="49" rx="6" fill="#fffbf0" />
        <path d="M21 25H70M33 6v11M58 6v11M31 35H35M43 35H47M55 35H59M31 46H35M43 46H47" strokeWidth="3" />
      </g>
      <path d="M55 51H79M70 42l9 9-9 9" strokeWidth="3" />
    </>
  ),
  waiting: (
    <>
      <path fill="#fff7df" d="M30 7h40v8q0 11-15 20 15 9 15 20v8H30v-8q0-11 15-20-15-9-15-20Z" />
      <path d="M27 7H73M27 63H73" strokeWidth="4" />
      <path fill="#dfa443" stroke="none" d="M34 18h32q-4 8-16 15-12-7-16-15M34 59h32L50 47Z" />
      <path d="M50 35v6" strokeDasharray="2 3" />
    </>
  ),
  coverFolder: (
    <>
      <path fill="#acdaba" d="M19 58V16q0-6 6-6h15l7 8h25v40Z" />
      <rect x="26" y="23" width="41" height="32" rx="2" fill="white" />
      <path fill="#eafaf1" d="M19 60l9-30h53l-9 30Z" />
      <path d="M41 45l6 6 12-13" strokeWidth="3.5" />
    </>
  ),
  folder: (
    <>
      <path fill="#acdaba" d="M10 47V21Q10 14 16 14H34L42 21H77V56H10Z" />
      <rect x="20" y="27" width="52" height="27" rx="2" fill="white" />
      <path fill="#eafaf1" d="M10 58L21 33H88L77 58Z" />
      <path d="M42 45l5 5 10-10" strokeWidth="3" />
    </>
  ),
};
const wideViewBoxes: Partial<Record<keyof typeof drawings, string>> = {
  bridge: "0 0 250 174",
  attention: "0 0 106 60",
  chat: "0 0 100 70",
  folder: "0 0 100 70",
};

export function Illustration({ name, className }: { name: keyof typeof drawings; className?: string }) {
  const wide = wideViewBoxes[name];
  return (
    <svg
      aria-hidden
      viewBox={wide ?? "15 0 70 70"}
      className={className}
      fill="none"
      stroke="currentColor"
      strokeWidth={wide ? 1.9 : 2.5}
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {drawings[name]}
    </svg>
  );
}
