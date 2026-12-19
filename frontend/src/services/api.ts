import type {
  AnalyzeResponse,
  ApiErrorEnvelope,
  ApprovalRequestPayload,
  ApprovalResponse,
  AuditResponse,
  CaseDetailResponse,
  CreateCaseResponse,
  DocumentType,
  DraftRequestPayload,
  DraftResponse,
  ExtractResponse,
  HealthResponse,
  PatchExtractionPayload,
  PatchExtractionResponse,
  SampleCaseResponse,
  UploadDocumentsResponse,
} from '../types/api';

const SESSION_TOKEN_KEY = 'ttc_session_token';
const ACTIVE_CASE_ID_KEY = 'ttc_active_case_id';

export class ApiError extends Error {
  status: number;
  code: string;
  details?: Record<string, unknown>;
  requestId?: string;
  retryAfterSeconds?: number;

  constructor(
    status: number,
    code: string,
    message: string,
    details?: Record<string, unknown>,
    requestId?: string,
    retryAfterSeconds?: number,
  ) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.details = details;
    this.requestId = requestId;
    this.retryAfterSeconds = retryAfterSeconds;
  }
}

export function getStoredSessionToken(): string | null {
  try {
    return window.sessionStorage.getItem(SESSION_TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setStoredSessionToken(token: string | null): void {
  try {
    if (token) {
      window.sessionStorage.setItem(SESSION_TOKEN_KEY, token);
    } else {
      window.sessionStorage.removeItem(SESSION_TOKEN_KEY);
    }
  } catch {
    // Ignore storage unavailability
  }
}

export function getStoredCaseId(): string | null {
  try {
    return window.sessionStorage.getItem(ACTIVE_CASE_ID_KEY);
  } catch {
    return null;
  }
}

export function setStoredCaseId(caseId: string | null): void {
  try {
    if (caseId) {
      window.sessionStorage.setItem(ACTIVE_CASE_ID_KEY, caseId);
    } else {
      window.sessionStorage.removeItem(ACTIVE_CASE_ID_KEY);
    }
  } catch {
    // Ignore storage unavailability
  }
}

export function clearCaseSession(): void {
  setStoredSessionToken(null);
  setStoredCaseId(null);
}

function buildHeaders(extra?: Record<string, string>): HeadersInit {
  const headers: Record<string, string> = { ...(extra ?? {}) };
  const token = getStoredSessionToken();
  if (token) {
    headers['X-Case-Session'] = token;
  }
  return headers;
}

const MAX_RETRY_AFTER_SECONDS = 3_600;
const REQUEST_TIMEOUT_MS = 15_000;
const AI_LONG_TIMEOUT_MS = 90_000;
const DRAFT_UPLOAD_TIMEOUT_MS = 60_000;
const TIMEOUT_USER_MESSAGE =
  'The server is still working; wait a moment and refresh the case before retrying.';

function parseRetryAfterSeconds(
  headerVal: string | null,
  details?: Record<string, unknown>,
): number | undefined {
  if (headerVal !== null) {
    const match = /^\s*(\d+)\s*$/.exec(headerVal);
    if (match?.[1]) {
      const n = Number(match[1]);
      if (Number.isFinite(n) && Number.isInteger(n) && n > 0) {
        return Math.min(n, MAX_RETRY_AFTER_SECONDS);
      }
    }
  }
  const raw = details?.retry_after_seconds;
  if (typeof raw === 'number' && Number.isFinite(raw) && Number.isInteger(raw) && raw > 0) {
    return Math.min(raw, MAX_RETRY_AFTER_SECONDS);
  }
  return undefined;
}

async function parseErrorResponse(res: Response): Promise<ApiError> {
  const fallbackMessage = res.statusText || `Request failed with HTTP ${res.status}`;
  const retryHeader = res.headers.get('Retry-After');
  try {
    const body = (await res.json()) as Partial<ApiErrorEnvelope> & { detail?: unknown };
    if (body && typeof body === 'object' && body.error && typeof body.error === 'object') {
      return new ApiError(
        res.status,
        body.error.code || `HTTP_${res.status}`,
        body.error.message || fallbackMessage,
        body.error.details,
        body.error.request_id,
        parseRetryAfterSeconds(retryHeader, body.error.details),
      );
    }
    if (body && typeof body.detail === 'string') {
      return new ApiError(
        res.status,
        `HTTP_${res.status}`,
        body.detail,
        undefined,
        undefined,
        parseRetryAfterSeconds(retryHeader),
      );
    }
    if (body && body.detail && typeof body.detail === 'object') {
      const detailObj = body.detail as Record<string, unknown>;
      return new ApiError(
        res.status,
        String(detailObj.code || `HTTP_${res.status}`),
        String(detailObj.message || fallbackMessage),
        detailObj,
        undefined,
        parseRetryAfterSeconds(retryHeader, detailObj),
      );
    }
  } catch {
    // Non-JSON error body
  }
  return new ApiError(
    res.status,
    `HTTP_${res.status}`,
    fallbackMessage,
    undefined,
    undefined,
    parseRetryAfterSeconds(retryHeader),
  );
}

function parseFilenameFromDisposition(
  disposition: string | null,
  fallback: string,
): string {
  if (!disposition) return fallback;
  const utf8Match = disposition.match(/filename\*=UTF-8''([^;\s]+)/i);
  if (utf8Match?.[1]) {
    try {
      return decodeURIComponent(utf8Match[1].replace(/["']/g, ''));
    } catch {
      return fallback;
    }
  }
  const match = disposition.match(/filename="?([^";\r\n]+)"?/i);
  return match?.[1]?.trim() || fallback;
}

async function requestJson<T>(
  path: string,
  init: RequestInit = {},
  timeoutMs = REQUEST_TIMEOUT_MS,
): Promise<T> {
  const isFormData = init.body instanceof FormData;
  const headers = buildHeaders(
    isFormData ? undefined : { 'Content-Type': 'application/json' },
  );

  const controller = new AbortController();
  const externalSignal = init.signal;
  const onExternalAbort = () => controller.abort();
  if (externalSignal) {
    if (externalSignal.aborted) {
      controller.abort();
    } else {
      externalSignal.addEventListener('abort', onExternalAbort, { once: true });
    }
  }
  const timeoutId = window.setTimeout(() => controller.abort(), timeoutMs);

  let response: Response;
  try {
    response = await fetch(path, {
      ...init,
      signal: controller.signal,
      credentials: 'include',
      headers: {
        ...headers,
        ...(init.headers as Record<string, string> | undefined),
      },
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') {
      throw new ApiError(0, 'NETWORK_TIMEOUT', TIMEOUT_USER_MESSAGE);
    }
    throw new ApiError(0, 'NETWORK_ERROR', 'Unable to reach the backend API.');
  } finally {
    window.clearTimeout(timeoutId);
    if (externalSignal) {
      externalSignal.removeEventListener('abort', onExternalAbort);
    }
  }

  if (!response.ok) {
    throw await parseErrorResponse(response);
  }
  return (await response.json()) as T;
}

export const api = {
  getHealth(): Promise<HealthResponse> {
    return requestJson<HealthResponse>('/api/health', { method: 'GET' });
  },

  async createCase(title?: string, borrowerNote?: string): Promise<CreateCaseResponse> {
    const data = await requestJson<CreateCaseResponse>('/api/cases', {
      method: 'POST',
      body: JSON.stringify({
        ...(title ? { title } : {}),
        ...(borrowerNote ? { borrower_note: borrowerNote } : {}),
      }),
    });
    if (data.session_token) {
      setStoredSessionToken(data.session_token);
    }
    setStoredCaseId(data.case_id);
    return data;
  },

  async loadSampleCase(caseKey = 'case_a'): Promise<SampleCaseResponse> {
    const data = await requestJson<SampleCaseResponse>('/api/sample', {
      method: 'POST',
      body: JSON.stringify({ case_key: caseKey }),
    });
    if (data.session_token) {
      setStoredSessionToken(data.session_token);
    }
    setStoredCaseId(data.case_id);
    return data;
  },

  getCase(caseId: string): Promise<CaseDetailResponse> {
    return requestJson<CaseDetailResponse>(`/api/cases/${encodeURIComponent(caseId)}`, {
      method: 'GET',
    });
  },

  uploadDocuments(
    caseId: string,
    items: Array<{ docType: DocumentType; file: File }>,
  ): Promise<UploadDocumentsResponse> {
    const form = new FormData();
    for (const item of items) {
      form.append('file', item.file, item.file.name);
      form.append('doc_type', item.docType);
    }
    return requestJson<UploadDocumentsResponse>(
      `/api/cases/${encodeURIComponent(caseId)}/documents`,
      {
        method: 'POST',
        body: form,
      },
      DRAFT_UPLOAD_TIMEOUT_MS,
    );
  },

  extract(caseId: string, forceReextract = false): Promise<ExtractResponse> {
    return requestJson<ExtractResponse>(
      `/api/cases/${encodeURIComponent(caseId)}/extract`,
      {
        method: 'POST',
        body: JSON.stringify({ force_reextract: forceReextract }),
      },
      AI_LONG_TIMEOUT_MS,
    );
  },

  patchExtraction(
    caseId: string,
    payload: PatchExtractionPayload,
  ): Promise<PatchExtractionResponse> {
    return requestJson<PatchExtractionResponse>(
      `/api/cases/${encodeURIComponent(caseId)}/extraction`,
      {
        method: 'PATCH',
        body: JSON.stringify(payload),
      },
    );
  },

  analyze(caseId: string, includeAiSummary = true): Promise<AnalyzeResponse> {
    return requestJson<AnalyzeResponse>(
      `/api/cases/${encodeURIComponent(caseId)}/analyze`,
      {
        method: 'POST',
        body: JSON.stringify({ include_ai_summary: includeAiSummary }),
      },
      AI_LONG_TIMEOUT_MS,
    );
  },

  submitApprovals(
    caseId: string,
    payload: ApprovalRequestPayload,
  ): Promise<ApprovalResponse> {
    return requestJson<ApprovalResponse>(
      `/api/cases/${encodeURIComponent(caseId)}/approvals`,
      {
        method: 'POST',
        body: JSON.stringify(payload),
      },
    );
  },

  generateDraft(caseId: string, payload: DraftRequestPayload): Promise<DraftResponse> {
    return requestJson<DraftResponse>(
      `/api/cases/${encodeURIComponent(caseId)}/draft`,
      {
        method: 'POST',
        body: JSON.stringify(payload),
      },
      DRAFT_UPLOAD_TIMEOUT_MS,
    );
  },

  async downloadDraft(
    caseId: string,
    draftId: string,
    format: 'pdf' | 'docx',
  ): Promise<{ blob: Blob; filename: string }> {
    const controller = new AbortController();
    const timeoutId = window.setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

    let response: Response;
    try {
      response = await fetch(
        `/api/cases/${encodeURIComponent(caseId)}/drafts/${encodeURIComponent(draftId)}/download?format=${encodeURIComponent(format)}`,
        {
          method: 'GET',
          signal: controller.signal,
          credentials: 'include',
          headers: buildHeaders(),
        },
      );
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') {
        throw new ApiError(0, 'NETWORK_TIMEOUT', TIMEOUT_USER_MESSAGE);
      }
      throw new ApiError(0, 'NETWORK_ERROR', 'Unable to reach the backend API.');
    } finally {
      window.clearTimeout(timeoutId);
    }

    if (!response.ok) {
      throw await parseErrorResponse(response);
    }

    const filename = parseFilenameFromDisposition(
      response.headers.get('Content-Disposition'),
      `true-to-cost-${draftId}.${format}`,
    );
    const blob = await response.blob();
    return { blob, filename };
  },

  getAudit(caseId: string): Promise<AuditResponse> {
    return requestJson<AuditResponse>(
      `/api/cases/${encodeURIComponent(caseId)}/audit`,
      { method: 'GET' },
    );
  },

  revokeSession(
    caseId: string,
    explicitToken?: string | null,
  ): Promise<{ status: string; case_id: string }> {
    return requestJson<{ status: string; case_id: string }>(
      `/api/cases/${encodeURIComponent(caseId)}/auth/revoke`,
      {
        method: 'POST',
        ...(explicitToken ? { headers: { 'X-Case-Session': explicitToken } } : {}),
      },
    );
  },
};
