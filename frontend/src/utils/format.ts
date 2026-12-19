import type { AuditEvent, DocumentType } from '../types/api';

const inrFormatter = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  maximumFractionDigits: 2,
  minimumFractionDigits: 0,
});

export function formatINR(value: number | null | undefined, showSign = false): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return '—';
  }
  const abs = inrFormatter.format(Math.abs(value));
  if (value < 0) return `-${abs}`;
  if (showSign && value > 0) return `+${abs}`;
  return abs;
}

export function formatPct(value: number | null | undefined, decimals = 2): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return '—';
  }
  return `${value.toFixed(decimals)}%`;
}

export function formatPP(value: number | null | undefined, decimals = 2): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return '—';
  }
  const sign = value > 0 ? '+' : '';
  return `${sign}${value.toFixed(decimals)} pp`;
}

export function formatBps(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return '—';
  }
  const sign = value > 0 ? '+' : '';
  return `${sign}${Math.round(value)} bps`;
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return '—';
  try {
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return iso;
    return d.toLocaleString('en-IN', {
      year: 'numeric',
      month: 'short',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
      hour12: false,
    });
  } catch {
    return iso;
  }
}

export function docTypeLabel(docType: DocumentType): string {
  switch (docType) {
    case 'kfs':
      return 'Key Facts Statement (KFS)';
    case 'statement':
      return 'Bank Statement';
    case 'screenshot':
      return 'Loan App Screenshot';
    default:
      return docType;
  }
}

export function shortHash(hash: string | null | undefined, len = 10): string {
  if (!hash) return '—';
  if (hash.length <= len) return hash;
  return `${hash.slice(0, len)}…`;
}

export function verifyChainLinkage(events: AuditEvent[]): {
  valid: boolean;
  reason: string;
} {
  if (events.length === 0) {
    return { valid: true, reason: 'No audit events recorded yet.' };
  }
  const sorted = [...events].sort((a, b) => a.sequence_no - b.sequence_no);
  const expectedGenesis = '0'.repeat(64);
  for (let i = 0; i < sorted.length; i++) {
    const ev = sorted[i];
    if (i === 0) {
      if (ev.sequence_no !== 1) {
        return { valid: false, reason: `First sequence number is ${ev.sequence_no}, expected 1.` };
      }
      if (ev.prev_hash && ev.prev_hash !== expectedGenesis) {
        return { valid: false, reason: 'Genesis event prev_hash does not match zero hash.' };
      }
    } else {
      const prev = sorted[i - 1];
      if (ev.sequence_no !== prev.sequence_no + 1) {
        return {
          valid: false,
          reason: `Sequence gap between #${prev.sequence_no} and #${ev.sequence_no}.`,
        };
      }
      if (ev.prev_hash !== prev.event_hash) {
        return {
          valid: false,
          reason: `prev_hash mismatch at sequence #${ev.sequence_no}.`,
        };
      }
    }
  }
  return {
    valid: true,
    reason: `Sequential linkage intact across ${sorted.length} event${sorted.length === 1 ? '' : 's'}.`,
  };
}

export function downloadTextFile(filename: string, content: string, mime = 'text/plain'): void {
  const blob = new Blob([content], { type: `${mime};charset=utf-8` });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

export const ALLOWED_UPLOAD_TYPES: Record<DocumentType, string[]> = {
  kfs: ['application/pdf', 'image/png', 'image/jpeg'],
  statement: ['application/pdf', 'image/png', 'image/jpeg'],
  screenshot: ['image/png', 'image/jpeg'],
};

export const ALLOWED_UPLOAD_EXTENSIONS: Record<DocumentType, string[]> = {
  kfs: ['.pdf', '.png', '.jpg', '.jpeg'],
  statement: ['.pdf', '.png', '.jpg', '.jpeg'],
  screenshot: ['.png', '.jpg', '.jpeg'],
};

export const MAX_UPLOAD_MB = 10;

export function validateClientFile(docType: DocumentType, file: File): string | null {
  const allowedLabels = docType === 'screenshot' ? 'PNG or JPEG' : 'PDF, PNG, or JPEG';
  if (file.type) {
    if (!ALLOWED_UPLOAD_TYPES[docType].includes(file.type)) {
      return `Unsupported file type (${file.type}). Upload ${allowedLabels}.`;
    }
  } else {
    const lowerName = file.name.toLowerCase();
    const lastDot = lowerName.lastIndexOf('.');
    const ext = lastDot > 0 ? lowerName.slice(lastDot) : '';
    if (!ALLOWED_UPLOAD_EXTENSIONS[docType].includes(ext)) {
      return `Unsupported file type (${ext || 'unknown'}). Upload ${allowedLabels}.`;
    }
  }
  if (file.size === 0) {
    return 'Selected file is empty.';
  }
  if (file.size > MAX_UPLOAD_MB * 1024 * 1024) {
    return `File exceeds ${MAX_UPLOAD_MB} MB limit (${formatBytes(file.size)}).`;
  }
  return null;
}
