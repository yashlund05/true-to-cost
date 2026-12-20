export type Severity = 'HIGH' | 'MEDIUM' | 'INFO';
export type ConsentStatus = 'CONFIRMED' | 'NOT_FOUND' | 'DISPUTED' | 'UNKNOWN';
export type EligibilityStatus = 'ELIGIBLE' | 'NOT_YET_ELIGIBLE' | 'INELIGIBLE' | 'NEEDS_MORE_INFORMATION';

export interface SourceRefDetail {
  id: string;
  label: string;
  docType: 'KFS' | 'BANK_STATEMENT' | 'APP_SCREENSHOT';
  filename: string;
  page: number;
  quote: string;
  bbox: [number, number, number, number];
  confidence: number;
}

export interface FindingItem {
  id: string;
  ruleId: string;
  title: string;
  severity: Severity;
  consentStatus: ConsentStatus;
  disclosedValue: string;
  actualValue: string;
  deltaLabel: string;
  sourceRef: SourceRefDetail;
  explanation: string;
}

export interface AuditEventItem {
  seq: number;
  actor: 'borrower' | 'gemini' | 'python_engine' | 'system';
  action: string;
  timestamp: string;
  hash: string;
  prevHash: string;
}

export interface LoanCasePreset {
  id: string;
  label: string;
  caseId: string;
  lender: string;
  loanType: string;
  sanctionedInr: number;
  netDisbursedInr: number;
  tenureMonths: number;
  emiInr: number;
  disclosedAprPct: number;
  effectiveAprPct: number;
  nominalAprPct: number;
  monthlyIrrPct: number;
  hiddenDeductionsInr: number;
  eligibility: EligibilityStatus;
  draftMode: 'READY_TO_FILE' | 'PRELIMINARY_DRAFT';
  analysisVersion: string;
  auditHashPrefix: string;
  documents: {
    kfs: { filename: string; lines: string[] };
    bank: { filename: string; lines: string[] };
    app: { filename: string; lines: string[] };
  };
  findings: FindingItem[];
  auditEvents: AuditEventItem[];
  toolTrace: {
    tool: string;
    model: string;
    durationMs: number;
    args: { net_disbursed: number; emi: number; tenure_months: number };
    result: { effective_apr_pct: number; nominal_apr_pct: number; monthly_irr: number };
  };
}

export const LOAN_CASE_PRESETS: LoanCasePreset[] = [
  {
    id: 'personal-instant',
    label: 'Instant Personal Loan',
    caseId: 'TTC-2026-8841',
    lender: 'ApexFin Digital NBFC',
    loanType: 'Unsecured Personal Loan · 12M',
    sanctionedInr: 150000,
    netDisbursedInr: 136800,
    tenureMonths: 12,
    emiInr: 13890,
    disclosedAprPct: 18.5,
    effectiveAprPct: 37.84,
    nominalAprPct: 32.51,
    monthlyIrrPct: 2.71,
    hiddenDeductionsInr: 13200,
    eligibility: 'ELIGIBLE',
    draftMode: 'READY_TO_FILE',
    analysisVersion: 'v2.4.1',
    auditHashPrefix: '8f3a9c2e...d41b',
    documents: {
      kfs: {
        filename: 'KFS_ApexFin_2026_11.pdf',
        lines: [
          'Sanctioned Principal: ₹1,50,000.00',
          'Disclosed Processing Fee: ₹2,500.00 (1.67%)',
          'Disclosed Annualised Percentage Rate (APR): 18.50%',
          'Cooling-off / Look-up Period: 3 days (undisclosed exit fee)',
        ],
      },
      bank: {
        filename: 'HDFC_Stmt_Nov2026.pdf',
        lines: [
          'NEFT Cr · APEXFIN DISBURSAL: +₹1,36,800.00',
          'Unexplained Shortfall vs Sanction: -₹13,200.00',
          'Deducted Insurance Bundle (unconsented): -₹6,400.00',
          'Platform Convenience + Broken-Period Fee: -₹4,300.00',
        ],
      },
      app: {
        filename: 'App_Offer_Screenshot.png',
        lines: [
          'Headline Banner: "Zero Hidden Charges · 18.5% APR Fixed"',
          'Toggle State: "Credit Shield Insurance" pre-checked by default',
          'Disbursal Estimate Shown: ₹1,47,500',
        ],
      },
    },
    findings: [
      {
        id: 'f-1',
        ruleId: 'R1 · APR_MISMATCH',
        title: 'Effective APR exceeds KFS disclosure by +19.34 pp',
        severity: 'HIGH',
        consentStatus: 'DISPUTED',
        disclosedValue: '18.50%',
        actualValue: '37.84%',
        deltaLabel: '+1,934 bps',
        sourceRef: {
          id: 'sr-1',
          label: 'KFS p.1 §4 · Bank Stmt p.2 row 14',
          docType: 'KFS',
          filename: 'KFS_ApexFin_2026_11.pdf',
          page: 1,
          quote: 'Annualised Percentage Rate (APR): 18.50% p.a. | Processing Fee: ₹2,500.00',
          bbox: [210, 115, 278, 860],
          confidence: 0.98,
        },
        explanation:
          'Deterministic IRR on ₹1,36,800 net cash inflow over 12 EMIs of ₹13,890 yields 2.71% monthly (37.84% effective APR).',
      },
      {
        id: 'f-2',
        ruleId: 'R2 · UNDISCLOSED_DEDUCTION',
        title: 'Pre-checked ₹6,400 Credit Shield insurance deducted without consent',
        severity: 'HIGH',
        consentStatus: 'NOT_FOUND',
        disclosedValue: '₹0.00',
        actualValue: '₹6,400.00',
        deltaLabel: '+₹6,400',
        sourceRef: {
          id: 'sr-2',
          label: 'App Screen §2 · Bank Stmt row 14',
          docType: 'APP_SCREENSHOT',
          filename: 'App_Offer_Screenshot.png',
          page: 1,
          quote: '[x] Credit Shield Group Cover (₹6,400) — pre-selected by lender UI',
          bbox: [490, 96, 560, 890],
          confidence: 0.95,
        },
        explanation:
          'Third-party insurance premium was netted from disbursal without an explicit borrower opt-in artifact in the KFS.',
      },
      {
        id: 'f-3',
        ruleId: 'R4 · MARKETING_CLAIM_GAP',
        title: 'App banner promised ₹1,47,500 net disbursal vs ₹1,36,800 credited',
        severity: 'MEDIUM',
        consentStatus: 'DISPUTED',
        disclosedValue: '₹1,47,500',
        actualValue: '₹1,36,800',
        deltaLabel: '-₹10,700',
        sourceRef: {
          id: 'sr-3',
          label: 'Bank Stmt p.2 row 14',
          docType: 'BANK_STATEMENT',
          filename: 'HDFC_Stmt_Nov2026.pdf',
          page: 2,
          quote: '14/11/2026 NEFT CR-APEXFIN DIGITAL-DISB  +1,36,800.00',
          bbox: [330, 74, 372, 912],
          confidence: 0.99,
        },
        explanation:
          'Platform convenience and broken-period interest charges were omitted from the pre-sanction summary screen.',
      },
    ],
    auditEvents: [
      {
        seq: 1,
        actor: 'borrower',
        action: 'DOCUMENTS_UPLOADED (KFS, BANK_STMT, APP_SCREENSHOT)',
        timestamp: '2026-12-20 17:10:02 IST',
        hash: '4b12e90a...81f3',
        prevHash: '00000000...0000',
      },
      {
        seq: 2,
        actor: 'gemini',
        action: 'EXTRACTION_COMPLETED · 3 SourceRefs anchored',
        timestamp: '2026-12-20 17:10:08 IST',
        hash: '7c99d412...2b0e',
        prevHash: '4b12e90a...81f3',
      },
      {
        seq: 3,
        actor: 'python_engine',
        action: 'IRR_COMPUTED · effective_apr=37.84%, nominal=32.51%',
        timestamp: '2026-12-20 17:10:09 IST',
        hash: '8f3a9c2e...d41b',
        prevHash: '7c99d412...2b0e',
      },
    ],
    toolTrace: {
      tool: 'compute_apr',
      model: 'gemini-2.5-flash',
      durationMs: 14,
      args: { net_disbursed: 136800, emi: 13890, tenure_months: 12 },
      result: { effective_apr_pct: 37.84, nominal_apr_pct: 32.51, monthly_irr: 0.02709 },
    },
  },
  {
    id: 'salary-advance',
    label: 'Salary Advance · 6M',
    caseId: 'TTC-2026-9104',
    lender: 'QuickPay Credit Line',
    loanType: 'Short-Term Digital Credit · 6M',
    sanctionedInr: 45000,
    netDisbursedInr: 40950,
    tenureMonths: 6,
    emiInr: 8210,
    disclosedAprPct: 24.0,
    effectiveAprPct: 52.18,
    nominalAprPct: 42.96,
    monthlyIrrPct: 3.58,
    hiddenDeductionsInr: 4050,
    eligibility: 'ELIGIBLE',
    draftMode: 'READY_TO_FILE',
    analysisVersion: 'v2.4.1',
    auditHashPrefix: '3c71b04a...99e2',
    documents: {
      kfs: {
        filename: 'KFS_QuickPay_Line.pdf',
        lines: [
          'Sanctioned Credit Line: ₹45,000.00',
          'Disclosed Annualised Interest: 24.00% p.a.',
          'Technology & Onboarding Fee: Not itemized in KFS summary',
        ],
      },
      bank: {
        filename: 'SBI_Account_Oct2026.pdf',
        lines: [
          'IMPS Cr · QUICKPAY: +₹40,950.00',
          'Upfront Deduction Gap: -₹4,050.00 (9.00% of principal)',
        ],
      },
      app: {
        filename: 'QuickPay_Checkout.png',
        lines: [
          'Instant Transfer Fee: ₹1,800 + GST',
          'Mandatory E-Mandate Setup Fee: ₹1,250',
        ],
      },
    },
    findings: [
      {
        id: 'f-4',
        ruleId: 'R1 · APR_MISMATCH',
        title: 'Effective APR is 2.17x the disclosed 24.00% rate',
        severity: 'HIGH',
        consentStatus: 'DISPUTED',
        disclosedValue: '24.00%',
        actualValue: '52.18%',
        deltaLabel: '+2,818 bps',
        sourceRef: {
          id: 'sr-4',
          label: 'KFS p.1 §2 · SBI Stmt p.1 row 6',
          docType: 'KFS',
          filename: 'KFS_QuickPay_Line.pdf',
          page: 1,
          quote: 'Interest Rate: 24.00% p.a. (Reducing Balance)',
          bbox: [180, 120, 224, 790],
          confidence: 0.97,
        },
        explanation:
          'Net disbursal of ₹40,950 repaid via 6 × ₹8,210 EMIs produces 3.58% monthly IRR (52.18% effective APR).',
      },
      {
        id: 'f-5',
        ruleId: 'R5 · COOLING_OFF_OMISSION',
        title: 'Mandatory cooling-off window missing from KFS header',
        severity: 'MEDIUM',
        consentStatus: 'NOT_FOUND',
        disclosedValue: '≥ 3 days',
        actualValue: 'Omitted',
        deltaLabel: 'RBI Digital Lending',
        sourceRef: {
          id: 'sr-5',
          label: 'KFS p.1–2',
          docType: 'KFS',
          filename: 'KFS_QuickPay_Line.pdf',
          page: 2,
          quote: 'No look-up or exit period clause present in extracted KFS pages.',
          bbox: [100, 80, 880, 920],
          confidence: 0.94,
        },
        explanation:
          'No exit window or proportionate-APR cancellation clause was extracted from the Key Fact Statement.',
      },
    ],
    auditEvents: [
      {
        seq: 1,
        actor: 'borrower',
        action: 'DOCUMENTS_UPLOADED (KFS, BANK_STMT, APP_SCREENSHOT)',
        timestamp: '2026-12-20 17:14:11 IST',
        hash: '19e8f220...41a7',
        prevHash: '00000000...0000',
      },
      {
        seq: 2,
        actor: 'python_engine',
        action: 'IRR_COMPUTED · effective_apr=52.18%, nominal=42.96%',
        timestamp: '2026-12-20 17:14:15 IST',
        hash: '3c71b04a...99e2',
        prevHash: '19e8f220...41a7',
      },
    ],
    toolTrace: {
      tool: 'compute_apr',
      model: 'gemini-2.5-flash',
      durationMs: 11,
      args: { net_disbursed: 40950, emi: 8210, tenure_months: 6 },
      result: { effective_apr_pct: 52.18, nominal_apr_pct: 42.96, monthly_irr: 0.0358 },
    },
  },
  {
    id: 'msme-capital',
    label: 'MSME Working Capital',
    caseId: 'TTC-2026-9312',
    lender: 'BharatVyapar Finance',
    loanType: 'Business Term Loan · 24M',
    sanctionedInr: 500000,
    netDisbursedInr: 472500,
    tenureMonths: 24,
    emiInr: 25450,
    disclosedAprPct: 16.0,
    effectiveAprPct: 26.82,
    nominalAprPct: 23.98,
    monthlyIrrPct: 2.0,
    hiddenDeductionsInr: 27500,
    eligibility: 'NOT_YET_ELIGIBLE',
    draftMode: 'PRELIMINARY_DRAFT',
    analysisVersion: 'v2.4.1',
    auditHashPrefix: '9a02e71c...4f08',
    documents: {
      kfs: {
        filename: 'KFS_BharatVyapar_MSME.pdf',
        lines: [
          'Sanctioned Facility: ₹5,00,000.00',
          'Disclosed Processing Fee: ₹10,000.00 (2.00%)',
          'Disclosed APR: 16.00%',
        ],
      },
      bank: {
        filename: 'ICICI_Current_Nov2026.pdf',
        lines: [
          'RTGS Cr · BHARATVYAPAR: +₹4,72,500.00',
          'Unexplained Shortfall: -₹17,500.00 beyond KFS fee',
        ],
      },
      app: {
        filename: 'Portal_Offer_Summary.png',
        lines: ['Documentation & Stamp Duty Bundle: ₹17,500 (added post-sanction)'],
      },
    },
    findings: [
      {
        id: 'f-6',
        ruleId: 'R1 · APR_MISMATCH',
        title: 'Effective APR exceeds KFS by +10.82 pp due to post-sanction deductions',
        severity: 'HIGH',
        consentStatus: 'DISPUTED',
        disclosedValue: '16.00%',
        actualValue: '26.82%',
        deltaLabel: '+1,082 bps',
        sourceRef: {
          id: 'sr-6',
          label: 'KFS p.2 · ICICI Stmt row 22',
          docType: 'BANK_STATEMENT',
          filename: 'ICICI_Current_Nov2026.pdf',
          page: 1,
          quote: 'RTGS CR BHARATVYAPAR FIN +4,72,500.00',
          bbox: [412, 84, 452, 902],
          confidence: 0.99,
        },
        explanation:
          'Net disbursal of ₹4,72,500 over 24 × ₹25,450 EMIs yields 2.00% monthly IRR (26.82% effective APR).',
      },
      {
        id: 'f-7',
        ruleId: 'R6 · RBIOS_WAIT_WINDOW',
        title: 'Internal lender grievance wait period (< 30 days) active',
        severity: 'INFO',
        consentStatus: 'UNKNOWN',
        disclosedValue: 'Day 14',
        actualValue: '30-day window',
        deltaLabel: '16 days left',
        sourceRef: {
          id: 'sr-7',
          label: 'Grievance Log · RB-IOS 2026',
          docType: 'KFS',
          filename: 'KFS_BharatVyapar_MSME.pdf',
          page: 3,
          quote: 'Internal Nodal Officer Ticket #BV-1042 filed 14 days ago.',
          bbox: [620, 110, 665, 840],
          confidence: 0.96,
        },
        explanation:
          'Complaint draft unlocks in PRELIMINARY_DRAFT mode until the 30-day lender response window completes.',
      },
    ],
    auditEvents: [
      {
        seq: 1,
        actor: 'borrower',
        action: 'DOCUMENTS_UPLOADED (KFS, BANK_STMT, PORTAL_OFFER)',
        timestamp: '2026-12-20 17:16:40 IST',
        hash: '6d44b810...11c9',
        prevHash: '00000000...0000',
      },
      {
        seq: 2,
        actor: 'python_engine',
        action: 'RBIOS_ELIGIBILITY · NOT_YET_ELIGIBLE (16d remaining)',
        timestamp: '2026-12-20 17:16:43 IST',
        hash: '9a02e71c...4f08',
        prevHash: '6d44b810...11c9',
      },
    ],
    toolTrace: {
      tool: 'compute_apr',
      model: 'gemini-2.5-flash',
      durationMs: 16,
      args: { net_disbursed: 472500, emi: 25450, tenure_months: 24 },
      result: { effective_apr_pct: 26.82, nominal_apr_pct: 23.98, monthly_irr: 0.01999 },
    },
  },
];
