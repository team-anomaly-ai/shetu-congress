/**
 * The Shetu mark: an arch over a deck, hangers between, a pier at the end. The same heavy lines as
 * the favicon, so it stays sharp at small sizes, such as in the collapsed sidebar.
 */
export function ArchLogo({
  className = "h-6 w-auto",
  onDark = false,
}: {
  className?: string;
  onDark?: boolean;
}) {
  const arch = onDark ? "#FFFFFF" : "#BF092F";
  const deck = onDark ? "#FCE8EB" : "#222023";
  const hanger = onDark ? "#F7B5C0" : "#F2B8C3";
  return (
    <svg viewBox="6 17 52 27" className={className} aria-hidden>
      <path d="M24 27.5V36M32 25V36M40 27.5V36" stroke={hanger} strokeWidth="2.8" />
      <path d="M13 36 Q32 6 51 36" fill="none" stroke={arch} strokeWidth="5.5" strokeLinecap="round" />
      <path d="M9 38.5H49" stroke={deck} strokeWidth="5" strokeLinecap="round" />
      <circle cx="52" cy="38.5" r="4.6" fill={arch} />
    </svg>
  );
}

/** The app badge: the favicon's bold arch on a crimson square. Reads clearly at small sizes. */
export function AppBadge({ className = "size-8" }: { className?: string }) {
  return (
    <svg viewBox="0 0 64 64" className={className} aria-hidden>
      <rect width="64" height="64" rx="14" fill="#BF092F" />
      <g transform="translate(0 -4)">
        <path d="M24 31.5V40M32 29V40M40 31.5V40" stroke="#E58C9D" strokeWidth="2.6" />
        <path d="M13 40 Q32 10 51 40" fill="none" stroke="#FFFFFF" strokeWidth="5.5" strokeLinecap="round" />
        <path d="M9 42.5H49" stroke="#F9DFE4" strokeWidth="5" strokeLinecap="round" />
        <circle cx="52" cy="42.5" r="4.6" fill="#FFFFFF" />
      </g>
    </svg>
  );
}
