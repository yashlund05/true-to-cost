import { useRef, useState, type MouseEvent, type ReactNode } from 'react';

interface MagneticProps {
  children: ReactNode;
  strength?: number;
  className?: string;
}

/**
 * Restrained magnetic cursor pull for selected primary CTAs only.
 * Disabled on touch devices and prefers-reduced-motion: reduce.
 */
export function Magnetic({ children, strength = 5, className = '' }: MagneticProps) {
  const ref = useRef<HTMLDivElement | null>(null);
  const [offset, setOffset] = useState({ x: 0, y: 0 });

  function handleMove(e: MouseEvent<HTMLDivElement>) {
    if (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return;
    if (window.matchMedia?.('(pointer: coarse)').matches) return;
    const rect = ref.current?.getBoundingClientRect();
    if (!rect) return;
    const relX = (e.clientX - rect.left) / rect.width - 0.5;
    const relY = (e.clientY - rect.top) / rect.height - 0.5;
    setOffset({ x: relX * strength * 2, y: relY * strength * 2 });
  }

  return (
    <div
      ref={ref}
      onMouseMove={handleMove}
      onMouseLeave={() => setOffset({ x: 0, y: 0 })}
      style={{
        transform: `translate3d(${offset.x.toFixed(1)}px, ${offset.y.toFixed(1)}px, 0)`,
        transition:
          offset.x === 0 && offset.y === 0
            ? 'transform 350ms cubic-bezier(0.22, 1, 0.36, 1)'
            : 'transform 120ms ease-out',
      }}
      className={`inline-block ${className}`}
    >
      {children}
    </div>
  );
}

interface TiltCardProps {
  children: ReactNode;
  maxTilt?: number;
  className?: string;
}

/**
 * Restrained 3D perspective hover tilt for featured cards.
 * Disabled on touch devices and prefers-reduced-motion: reduce.
 */
export function TiltCard({ children, maxTilt = 2.5, className = '' }: TiltCardProps) {
  const ref = useRef<HTMLDivElement | null>(null);
  const [tilt, setTilt] = useState({ rx: 0, ry: 0 });

  function handleMove(e: MouseEvent<HTMLDivElement>) {
    if (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return;
    if (window.matchMedia?.('(pointer: coarse)').matches) return;
    const rect = ref.current?.getBoundingClientRect();
    if (!rect) return;
    const px = (e.clientX - rect.left) / rect.width - 0.5;
    const py = (e.clientY - rect.top) / rect.height - 0.5;
    setTilt({ rx: -py * maxTilt * 2, ry: px * maxTilt * 2 });
  }

  return (
    <div
      ref={ref}
      onMouseMove={handleMove}
      onMouseLeave={() => setTilt({ rx: 0, ry: 0 })}
      style={{
        transform:
          tilt.rx === 0 && tilt.ry === 0
            ? 'perspective(900px) rotateX(0deg) rotateY(0deg)'
            : `perspective(900px) rotateX(${tilt.rx.toFixed(2)}deg) rotateY(${tilt.ry.toFixed(2)}deg)`,
        transition:
          tilt.rx === 0 && tilt.ry === 0
            ? 'transform 450ms cubic-bezier(0.22, 1, 0.36, 1)'
            : 'transform 140ms ease-out',
      }}
      className={className}
    >
      {children}
    </div>
  );
}
