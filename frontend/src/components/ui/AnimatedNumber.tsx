interface AnimatedNumberProps {
  value: number | null | undefined;
  formatter: (v: number) => string;
  durationMs?: number;
  className?: string;
  fallback?: string;
}

/**
 * Financial-grade exact value reveal.
 *
 * Always displays the authoritative backend number from frame 1 (never counts up
 * through misleading intermediate financial values such as fake APRs or INR totals).
 * Uses a restrained opacity + vertical glide transition keyed to the value.
 */
export function AnimatedNumber({
  value,
  formatter,
  className = '',
  fallback = '—',
}: AnimatedNumberProps) {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return <span className={`tabular-nums ${className}`}>{fallback}</span>;
  }

  return (
    <span
      key={String(value)}
      className={`exact-value-reveal inline-block tabular-nums ${className}`}
    >
      {formatter(value)}
    </span>
  );
}
