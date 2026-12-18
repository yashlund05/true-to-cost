import type { ReactNode } from 'react';

export type BadgeVariant =
  | 'teal'
  | 'emerald'
  | 'amber'
  | 'rose'
  | 'sky'
  | 'slate'
  | 'amber-dashed';

const VARIANT_CLASSES: Record<BadgeVariant, string> = {
  teal: 'border-[#14B8A6]/40 bg-[#14B8A6]/10 text-[#2DD4BF]',
  emerald: 'border-[#10B981]/40 bg-[#10B981]/10 text-[#34D399]',
  amber: 'border-[#F59E0B]/40 bg-[#F59E0B]/10 text-[#FBBF24]',
  'amber-dashed': 'border-dashed border-[#F59E0B]/55 bg-[#F59E0B]/10 text-[#FBBF24]',
  rose: 'border-[#F43F5E]/40 bg-[#F43F5E]/10 text-[#FB7185]',
  sky: 'border-[#38BDF8]/40 bg-[#38BDF8]/10 text-[#7DD3FC]',
  slate: 'border-[#2D4263] bg-[#15223B] text-[#CBD5E1]',
};

interface BadgeProps {
  variant?: BadgeVariant;
  className?: string;
  children: ReactNode;
}

export function Badge({ variant = 'slate', className = '', children }: BadgeProps) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded border px-2 py-0.5 text-[11px] font-medium tracking-[0.02em] ${VARIANT_CLASSES[variant]} ${className}`}
    >
      {children}
    </span>
  );
}
