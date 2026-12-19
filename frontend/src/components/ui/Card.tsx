import type { HTMLAttributes, ReactNode } from 'react';

export type CardVariant = 'default' | 'subtle' | 'navy' | 'highlight';

const CARD_VARIANTS: Record<CardVariant, string> = {
  default: 'border-line bg-white text-slate-900 shadow-card',
  subtle: 'border-line bg-surface-subtle text-slate-900',
  navy: 'border-navy-800 bg-navy-950 text-white shadow-elevated',
  highlight: 'border-teal-200 bg-gradient-to-br from-white via-white to-teal-50/60 text-slate-900 shadow-card',
};

interface CardProps extends HTMLAttributes<HTMLDivElement> {
  variant?: CardVariant;
  padded?: boolean;
  interactive?: boolean;
  children: ReactNode;
}

export function Card({
  variant = 'default',
  padded = false,
  interactive = false,
  className = '',
  children,
  ...rest
}: CardProps) {
  return (
    <div
      className={`rounded-2xl border transition-all duration-150 ${CARD_VARIANTS[variant]} ${
        padded ? 'p-5 sm:p-6' : ''
      } ${interactive ? 'hover:border-line-strong hover:shadow-card-hover' : ''} ${className}`}
      {...rest}
    >
      {children}
    </div>
  );
}

interface CardHeaderProps {
  title: ReactNode;
  description?: ReactNode;
  action?: ReactNode;
  className?: string;
}

export function CardHeader({ title, description, action, className = '' }: CardHeaderProps) {
  return (
    <div
      className={`flex flex-col gap-3 border-b border-line px-5 py-4 sm:flex-row sm:items-center sm:justify-between sm:px-6 ${className}`}
    >
      <div className="min-w-0">
        <h2 className="text-[15px] font-semibold tracking-[-0.015em] text-navy-950">{title}</h2>
        {description && (
          <p className="mt-0.5 text-xs leading-relaxed text-slate-500">{description}</p>
        )}
      </div>
      {action && <div className="flex shrink-0 flex-wrap items-center gap-2">{action}</div>}
    </div>
  );
}

export function CardBody({
  children,
  className = '',
}: {
  children: ReactNode;
  className?: string;
}) {
  return <div className={`p-5 sm:p-6 ${className}`}>{children}</div>;
}

export function CardFooter({
  children,
  className = '',
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={`flex flex-wrap items-center justify-between gap-3 rounded-b-2xl border-t border-line bg-surface-subtle px-5 py-3.5 sm:px-6 ${className}`}
    >
      {children}
    </div>
  );
}
