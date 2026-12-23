/** Twiggy wordmark: a sprig of curry leaves. */
export default function Brand({ className = "" }: { className?: string }) {
  return (
    <span className={`inline-flex items-center gap-2 font-display font-bold tracking-tight ${className}`}>
      <svg viewBox="0 0 24 24" className="size-[1.25em] shrink-0" fill="none" aria-hidden="true">
        <path d="M12 23V7" stroke="var(--brand)" strokeWidth="2" strokeLinecap="round" />
        <path d="M12 8c-3-2-3-5 0-7 3 2 3 5 0 7ZM11 15c-4 .5-7-1.500-7.500-5.500C7.500 9 10.500 11 11 15ZM13 19c0-4 3-6.500 7.500-6C20.500 17 17.500 19.500 13 19Z" fill="var(--brand)" />
      </svg>
      Twiggy Genie
    </span>
  );
}
