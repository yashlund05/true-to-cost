import { Scale } from 'lucide-react';
import { MANDATORY_LEGAL_DISCLAIMER } from '../types/api';

export function Footer() {
  return (
    <footer className="no-print mt-12 border-t border-[#1E2D45] bg-[#0B1220]">
      <div className="mx-auto max-w-7xl px-4 py-5 sm:px-6">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-start gap-2.5 text-xs leading-relaxed text-[#94A3B8]">
            <Scale className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#64748B]" />
            <p>{MANDATORY_LEGAL_DISCLAIMER}</p>
          </div>
          <p className="shrink-0 text-[11px] text-[#64748B]">
            Deterministic APR engine · Effective annualisation `(1 + r_m)^12 - 1`
          </p>
        </div>
      </div>
    </footer>
  );
}
