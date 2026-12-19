import { useEffect, useRef, useState } from 'react';

interface AnimatedNumberProps {
  value: number | null | undefined;
  formatter: (v: number) => string;
  durationMs?: number;
  className?: string;
  fallback?: string;
}

export function AnimatedNumber({
  value,
  formatter,
  durationMs = 700,
  className = '',
  fallback = '—',
}: AnimatedNumberProps) {
  const [displayValue, setDisplayValue] = useState<number | null>(
    value === null || value === undefined || Number.isNaN(value) ? null : 0,
  );
  const prevValueRef = useRef<number>(0);

  useEffect(() => {
    if (value === null || value === undefined || Number.isNaN(value)) {
      setDisplayValue(null);
      return;
    }

    const prefersReduced =
      typeof window !== 'undefined' &&
      window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;

    if (prefersReduced) {
      setDisplayValue(value);
      prevValueRef.current = value;
      return;
    }

    const startVal = prevValueRef.current;
    const endVal = value;
    const startTime = performance.now();
    let rafId = 0;

    function tick(now: number) {
      const elapsed = now - startTime;
      const t = Math.min(1, elapsed / durationMs);
      // Smooth ease-out cubic
      const eased = 1 - Math.pow(1 - t, 3);
      const next = startVal + (endVal - startVal) * eased;
      setDisplayValue(next);
      if (t < 1) {
        rafId = requestAnimationFrame(tick);
      } else {
        prevValueRef.current = endVal;
      }
    }

    rafId = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(rafId);
  }, [value, durationMs]);

  if (displayValue === null) {
    return <span className={`tabular-nums ${className}`}>{fallback}</span>;
  }

  return <span className={`tabular-nums ${className}`}>{formatter(displayValue)}</span>;
}
