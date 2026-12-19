import { useEffect, useRef, useState, type MouseEvent, type ReactNode } from 'react';

function isMotionRestricted(): boolean {
  if (typeof window === 'undefined') return false;
  if (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return true;
  if (window.matchMedia?.('(pointer: coarse)').matches) return true;
  return false;
}

interface Tilt3DCardProps {
  children: ReactNode;
  maxTilt?: number;
  perspective?: number;
  glowColor?: string;
  className?: string;
}

/**
 * Restrained fintech 3D tilt card with dynamic cursor specular lighting and soft shadow depth.
 * Automatically inert on touch devices and prefers-reduced-motion: reduce.
 */
export function Tilt3DCard({
  children,
  maxTilt = 3.5,
  perspective = 1000,
  glowColor = 'rgba(200, 164, 93, 0.18)',
  className = '',
}: Tilt3DCardProps) {
  const ref = useRef<HTMLDivElement | null>(null);
  const [state, setState] = useState({ rx: 0, ry: 0, gx: 50, gy: 50, active: false });

  function handleMove(e: MouseEvent<HTMLDivElement>) {
    if (isMotionRestricted()) return;
    const rect = ref.current?.getBoundingClientRect();
    if (!rect) return;
    const px = (e.clientX - rect.left) / rect.width;
    const py = (e.clientY - rect.top) / rect.height;
    setState({
      rx: (0.5 - py) * maxTilt * 2,
      ry: (px - 0.5) * maxTilt * 2,
      gx: px * 100,
      gy: py * 100,
      active: true,
    });
  }

  function handleLeave() {
    setState((prev) => ({ ...prev, rx: 0, ry: 0, active: false }));
  }

  return (
    <div
      ref={ref}
      onMouseMove={handleMove}
      onMouseLeave={handleLeave}
      style={{
        perspective: `${perspective}px`,
      }}
      className={className}
    >
      <div
        className="preserve-3d relative h-full rounded-2xl"
        style={{
          transform: state.active
            ? `rotateX(${state.rx.toFixed(2)}deg) rotateY(${state.ry.toFixed(2)}deg) translateZ(4px)`
            : 'rotateX(0deg) rotateY(0deg) translateZ(0px)',
          transition: state.active
            ? 'transform 140ms ease-out'
            : 'transform 360ms cubic-bezier(0.22, 1, 0.36, 1)',
        }}
      >
        {children}
        {/* Dynamic specular reflection overlay */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 z-20 rounded-2xl transition-opacity duration-300"
          style={{
            opacity: state.active ? 1 : 0,
            background: `radial-gradient(240px circle at ${state.gx.toFixed(1)}% ${state.gy.toFixed(1)}%, ${glowColor}, transparent 70%)`,
          }}
        />
      </div>
    </div>
  );
}

/**
 * Spatial depth wrapper placing child content slightly forward inside a preserve-3d container.
 */
export function DepthLayer({
  children,
  depthPx = 10,
  className = '',
}: {
  children: ReactNode;
  depthPx?: number;
  className?: string;
}) {
  return (
    <div style={{ transform: `translateZ(${depthPx}px)` }} className={className}>
      {children}
    </div>
  );
}

/**
 * Subtle translucent navy glass panel with crisp champagne-gold inner highlight.
 */
export function GlassPanel3D({
  children,
  className = '',
}: {
  children: ReactNode;
  className?: string;
}) {
  return <div className={`glass-panel-3d rounded-2xl ${className}`}>{children}</div>;
}

/**
 * Non-interactive floating decorative element for restrained hero depth.
 */
export function Floating3DElement({
  children,
  delayed = false,
  className = '',
}: {
  children?: ReactNode;
  delayed?: boolean;
  className?: string;
}) {
  return (
    <div
      aria-hidden="true"
      className={`pointer-events-none ${
        delayed ? 'float-3d-delayed' : 'float-3d-slow'
      } ${className}`}
    >
      {children}
    </div>
  );
}

/**
 * Lightweight rAF-throttled scroll parallax background for hero images.
 * Disabled automatically under prefers-reduced-motion: reduce.
 */
export function ParallaxHeroBg({
  src,
  className = '',
  maxShiftPx = 26,
}: {
  src: string;
  className?: string;
  maxShiftPx?: number;
}) {
  const [shiftY, setShiftY] = useState(0);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    if (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return;

    let rafId = 0;
    function onScroll() {
      cancelAnimationFrame(rafId);
      rafId = requestAnimationFrame(() => {
        const next = Math.min(maxShiftPx, Math.max(0, window.scrollY * 0.14));
        setShiftY(next);
      });
    }

    window.addEventListener('scroll', onScroll, { passive: true });
    return () => {
      cancelAnimationFrame(rafId);
      window.removeEventListener('scroll', onScroll);
    };
  }, [maxShiftPx]);

  return (
    <img
      src={src}
      alt=""
      aria-hidden="true"
      style={{ transform: `translate3d(0, ${shiftY.toFixed(1)}px, 0) scale(1.06)` }}
      className={`absolute inset-0 h-full w-full object-cover object-center will-change-transform ${className}`}
    />
  );
}
