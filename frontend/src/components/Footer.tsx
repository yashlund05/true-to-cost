import { Scale } from 'lucide-react';
import { MANDATORY_LEGAL_DISCLAIMER } from '../types/api';

export function Footer() {
  return (
    <footer className="no-print mt-10 border-t border-line bg-white">
      <div className="mx-auto max-w-[1360px] px-4 py-4 sm:px-6 lg:px-8">
        <div className="flex flex-col gap-2.5 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-start gap-2.5 text-xs leading-relaxed text-slate-600">
            <Scale className="mt-0.5 h-3.5 w-3.5 shrink-0 text-navy-700" />
            <p>{MANDATORY_LEGAL_DISCLAIMER}</p>
          </div>
          <p className="shrink-0 font-mono text-[11px] text-slate-500">
            Effective APR: (1 + r_m)^12 - 1
          </p>
        </div>
      </div>
    </footer>
  );
}
