import {
  Children,
  isValidElement,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from 'react';
import { MOTION_CLASSES, staggerStyle } from '../../lib/motion';

function prefersReducedMotion(): boolean {
  if (typeof window === 'undefined') return false;
  return window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;
}

interface BaseMotionProps {
  children: ReactNode;
  className?: string;
  delayMs?: number;
}

/**
 * Wraps each route/page view with a consistent 400ms fade-up entrance (Y: 14px -> 0).
 */
export function PageReveal({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <div className={`${MOTION_CLASSES.pageEnter} ${className}`}>{children}</div>;
}

/**
 * Subtle opacity-only entrance for secondary chrome, labels, or images.
 */
export function FadeIn({ children, className = '', delayMs = 0 }: BaseMotionProps) {
  return (
    <div
      className={`fade-in-enter ${className}`}
      style={delayMs > 0 ? { animationDelay: `${delayMs}ms` } : undefined}
    >
      {children}
    </div>
  );
}

/**
 * Smooth vertical fade-up reveal for headings, cards, and summary blocks.
 */
export function FadeUp({ children, className = '', delayMs = 0 }: BaseMotionProps) {
  return (
    <div
      className={`reveal-item ${className}`}
      style={delayMs > 0 ? { animationDelay: `${delayMs}ms` } : undefined}
    >
      {children}
    </div>
  );
}

/**
 * Subtle horizontal slide-fade reveal for side panels or tab switches.
 */
export function SlideIn({ children, className = '', delayMs = 0 }: BaseMotionProps) {
  return (
    <div
      className={`slide-in-x-enter ${className}`}
      style={delayMs > 0 ? { animationDelay: `${delayMs}ms` } : undefined}
    >
      {children}
    </div>
  );
}

/**
 * Smooth entrance for tab panels, expanded evidence blocks, and conditional UI.
 */
export function ContentReveal({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <div className={`${MOTION_CLASSES.tabPanelEnter} ${className}`}>{children}</div>;
}

/**
 * Individual staggered item inside a StaggerContainer.
 */
export function StaggerItem({
  children,
  index = 0,
  stepMs = 110,
  className = '',
}: {
  children: ReactNode;
  index?: number;
  stepMs?: number;
  className?: string;
}) {
  return (
    <div className={`reveal-item ${className}`} style={staggerStyle(index, stepMs, 660)}>
      {children}
    </div>
  );
}

/**
 * Container that staggers direct children sequentially (default 110ms step).
 */
export function StaggerContainer({
  children,
  stepMs = 110,
  className = '',
}: {
  children: ReactNode;
  stepMs?: number;
  className?: string;
}) {
  const items = Children.toArray(children);
  return (
    <div className={className}>
      {items.map((child, idx) => {
        if (!isValidElement(child)) return child;
        return (
          <div
            key={child.key ?? idx}
            className="reveal-item"
            style={staggerStyle(idx, stepMs, 660)}
          >
            {child}
          </div>
        );
      })}
    </div>
  );
}

/**
 * Once-only IntersectionObserver scroll reveal (threshold: 0.12, Y: 18px -> 0, 450ms).
 * Safely defaults to visible if IntersectionObserver is unavailable or reduced-motion is on.
 */
export function ScrollReveal({
  children,
  delayMs = 0,
  className = '',
  threshold = 0.12,
}: BaseMotionProps & { threshold?: number }) {
  const ref = useRef<HTMLDivElement | null>(null);
  const [visible, setVisible] = useState(() => {
    if (typeof window === 'undefined') return true;
    if (!('IntersectionObserver' in window)) return true;
    return prefersReducedMotion();
  });

  useEffect(() => {
    if (visible) return;
    const node = ref.current;
    if (!node) return;

    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) {
          setVisible(true);
          observer.disconnect();
        }
      },
      { threshold, rootMargin: '0px 0px -20px 0px' },
    );

    observer.observe(node);
    return () => observer.disconnect();
  }, [visible, threshold]);

  return (
    <div
      ref={ref}
      style={{ transitionDelay: visible && delayMs > 0 ? `${delayMs}ms` : '0ms' }}
      className={`scroll-reveal-base ${
        visible ? 'scroll-reveal-visible' : 'scroll-reveal-hidden'
      } ${className}`}
    >
      {children}
    </div>
  );
}
