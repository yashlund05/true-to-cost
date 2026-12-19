import type { ReactNode, TdHTMLAttributes, ThHTMLAttributes } from 'react';

export function DataTableContainer({
  children,
  className = '',
}: {
  children: ReactNode;
  className?: string;
}) {
  return <div className={`w-full overflow-x-auto ${className}`}>{children}</div>;
}

export function DataTable({
  children,
  className = '',
}: {
  children: ReactNode;
  className?: string;
}) {
  return <table className={`w-full border-collapse text-left text-[13px] ${className}`}>{children}</table>;
}

export function DataTableHead({ children }: { children: ReactNode }) {
  return (
    <thead>
      <tr className="border-b border-line bg-surface-subtle text-[11px] font-semibold uppercase tracking-[0.04em] text-slate-500">
        {children}
      </tr>
    </thead>
  );
}

export function DataTableHeaderCell({
  children,
  className = '',
  ...rest
}: ThHTMLAttributes<HTMLTableCellElement>) {
  return (
    <th className={`whitespace-nowrap px-4 py-3 font-semibold first:pl-5 last:pr-5 ${className}`} {...rest}>
      {children}
    </th>
  );
}

export function DataTableRow({
  children,
  className = '',
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <tr
      className={`border-b border-line/80 transition-colors last:border-b-0 hover:bg-surface-subtle ${className}`}
    >
      {children}
    </tr>
  );
}

export function DataTableCell({
  children,
  className = '',
  ...rest
}: TdHTMLAttributes<HTMLTableCellElement>) {
  return (
    <td className={`px-4 py-3.5 text-slate-700 first:pl-5 last:pr-5 ${className}`} {...rest}>
      {children}
    </td>
  );
}
