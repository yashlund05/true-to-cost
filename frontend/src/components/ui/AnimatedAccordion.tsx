import type { ReactNode } from 'react';

interface AnimatedAccordionProps {
  open: boolean;
  children: ReactNode;
  className?: string;
}

/**
 * Smooth height-animated accordion using CSS grid-template-rows (0fr -> 1fr).
 * Zero layout measurement or JS resize observers needed.
 */
export function AnimatedAccordion({ open, children, className = '' }: AnimatedAccordionProps) {
  return (
    <div className="accordion-grid" data-open={open ? 'true' : 'false'}>
      <div className="accordion-inner">
        <div
          className={`transition-opacity duration-300 ${
            open ? 'opacity-100' : 'opacity-0'
          } ${className}`}
        >
          {children}
        </div>
      </div>
    </div>
  );
}
