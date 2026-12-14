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
      <path fill="#fff7f8" d="M16 47q-2-7 6-12l55-21q6-2 4 5L60 60q-3 6-8 1L40 48l-8 7-2-11z" />
      <path d="M31 45l47-28-38 31m-8 7 8-7M8 60q3-9 14-8" strokeDasharray="3 3" />
    </>
  ),
  calendar: (
    <>
      <g transform="rotate(8 56 40)">
        <rect x="23" y="12" width="54" height="47" rx="6" fill="#fffbf0" />
        <path d="M23 25H77M36 7v11M64 7v11M34 35H39M47 35H52M60 35H65M34 46H39M47 46H52" strokeWidth="3" />
      </g>
      <path d="M58 51H90M80 41l10 10-10 10" strokeWidth="3" />
    </>
  ),
  waiting: (
    <>
      <path fill="#fff7df" d="M23 6h48v9q0 11-16 19 16 9 16 21v8H23v-8q0-12 16-21-16-8-16-19Z" />
      <path d="M20 6H74M20 63H74" strokeWidth="4" />
      <path fill="#dfa443" stroke="none" d="M29 18h36q-4 8-18 15-14-7-18-15M29 58h36L47 47Z" />
      <path d="M47 35v6" strokeDasharray="2 3" />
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
export function Illustration({ name, className }: { name: keyof typeof drawings; className?: string }) {
  return (
    <svg
      aria-hidden
      viewBox={name === "bridge" ? "0 0 250 174" : name === "attention" ? "0 0 106 60" : "0 0 100 70"}
      className={className}
      fill="none"
      stroke="currentColor"
      strokeWidth="1.9"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {drawings[name]}
    </svg>
  );
}
