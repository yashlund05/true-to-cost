import {
  AlertTriangle,
  ArrowRight,
  Calculator,
  CheckCircle2,
  Clock,
  FileCheck2,
  FileSearch,
  FileText,
  FileUp,
  FlaskConical,
  IndianRupee,
  Lock,
  Percent,
  Plus,
  Quote,
  ScanText,
  Scale,
  ShieldCheck,
  TrendingUp,
} from 'lucide-react';
import type { CaseDetailResponse, EligibilityStatus, HealthResponse } from '../types/api';
import {
  docTypeLabel,
  formatBps,
  formatBytes,
  formatDateTime,
  formatINR,
  formatPP,
  formatPct,
} from '../utils/format';
import { Badge, type BadgeVariant } from './Badge';
import type { WorkspaceView } from './TopNav';
import {
  Button,
  Card,
  CardHeader,
  DataTable,
  DataTableCell,
  DataTableContainer,
  DataTableHead,
  DataTableHeaderCell,
  DataTableRow,
  EmptyState,
  Floating3DElement,
  GlassPanel3D,
  Magnetic,
  ParallaxHeroBg,
  ScrollReveal,
  SpotlightCard,
  StaggerContainer,
  StaggerItem,
  StatCard,
  Tilt3DCard,
  TiltCard,
} from './ui';

interface DashboardViewProps {
  activeCase: CaseDetailResponse | null;
  health: HealthResponse | null;
  busy: boolean;
  onStartNewCaseFlow: () => void;
  onLoadSample: () => Promise<void>;
  onNavigate: (view: WorkspaceView) => void;
  onOpenAudit: () => void;
}

function eligibilityVariant(status: EligibilityStatus): BadgeVariant {
  switch (status) {
    case 'ELIGIBLE':
      return 'emerald';
    case 'NOT_YET_ELIGIBLE':
      return 'amber';
    case 'INELIGIBLE':
      return 'rose';
    case 'NEEDS_MORE_INFORMATION':
    default:
      return 'sky';
  }
}

function eligibilityLabel(status: EligibilityStatus): string {
  switch (status) {
    case 'ELIGIBLE':
      return 'Eligible to File';
    case 'NOT_YET_ELIGIBLE':
      return 'Not Yet Eligible';
    case 'INELIGIBLE':
      return 'Ineligible';
    case 'NEEDS_MORE_INFORMATION':
    default:
      return 'Needs More Info';
  }
}

export function DashboardView({
  activeCase,
  health,
  busy,
  onStartNewCaseFlow,
  onLoadSample,
  onNavigate,
  onOpenAudit,
}: DashboardViewProps) {
  if (!activeCase) {
    return (
      <div className="space-y-6">
        {/* Vantage-Style Architectural Hero Banner with Subtle Scroll Parallax & Floating 3D Accents */}
        <section className="group relative overflow-hidden rounded-3xl border border-navy-800 bg-navy-950 text-white shadow-elevated">
          <ParallaxHeroBg src="/images/hero-banner.jpg" className="opacity-85" />
          <div className="absolute inset-0 bg-gradient-to-r from-[#0B1B36]/95 via-[#0B1B36]/75 to-[#0B1B36]/30" />
          <Floating3DElement className="absolute right-8 top-6 hidden h-20 w-20 rounded-2xl border border-teal-300/20 bg-teal-400/5 backdrop-blur-sm lg:block" />
          <Floating3DElement delayed className="absolute bottom-6 right-1/3 hidden h-10 w-10 rounded-xl border border-white/15 bg-white/5 backdrop-blur-sm lg:block" />

          <div className="relative grid grid-cols-1 gap-6 p-6 sm:p-9 lg:grid-cols-12 lg:items-center">
            <div className="space-y-4 lg:col-span-7">
              <div className="flex flex-wrap items-center gap-2">
                <span className="inline-flex items-center gap-1.5 rounded-full border border-teal-300/40 bg-teal-400/15 px-3 py-1 text-[11px] font-medium text-teal-200 backdrop-blur-sm">
                  <ShieldCheck className="h-3.5 w-3.5" />
                  RBI KFS & RB-IOS 2026
                </span>
                <span className="inline-flex items-center gap-1.5 rounded-full border border-white/20 bg-navy-950/60 px-3 py-1 text-[11px] font-medium text-slate-200 backdrop-blur-sm">
                  <Lock className="h-3 w-3 text-teal-300" />
                  Approval-Gated Drafting
                </span>
              </div>

              <h2 className="font-serif text-3xl font-semibold leading-[1.15] tracking-[-0.015em] text-white sm:text-[40px]">
                Smarter Loan Audits.
                <span className="block text-teal-300">True Cost Clarity.</span>
              </h2>

              <p className="max-w-xl text-sm leading-relaxed text-slate-200">
                Compare lender Key Facts Statement (KFS) disclosures against actual bank
                deductions and app screenshots. Every rupee verified deterministically.
              </p>

              <div className="flex flex-wrap items-center gap-3 pt-1">
                <Magnetic strength={4}>
                  <Button
                    variant="primary"
                    size="lg"
                    pill
                    onClick={onStartNewCaseFlow}
                    rightIcon={<ArrowRight className="h-4 w-4" />}
                    className="gold-pill-gradient border-teal-200 text-navy-950 hover:opacity-95 shadow-gold"
                  >
                    Start New Loan Audit
                  </Button>
                </Magnetic>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void onLoadSample()}
                  className="inline-flex min-h-[44px] items-center justify-center gap-2 rounded-full border border-white/30 bg-white/10 px-5 py-2.5 text-sm font-semibold text-white backdrop-blur-sm transition-colors hover:bg-white/20 disabled:opacity-50"
                >
                  <FlaskConical className="h-4 w-4 text-teal-300" />
                  {busy ? 'Loading…' : 'Try Synthetic Case A'}
                </button>
              </div>
            </div>

            {/* Translucent Glass Snapshot Card (3D Glass Panel) */}
            <div className="lg:col-span-5 lg:justify-self-end">
              <GlassPanel3D className="w-full max-w-sm p-5">
                <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-teal-300">
                  Core Architecture
                </p>
                <ol className="mt-3.5 space-y-3">
                  {[
                    { num: '01', title: 'Gemini reads', desc: 'KFS, bank debits & app claims with SourceRef quotes.', icon: ScanText },
                    { num: '02', title: 'Code calculates', desc: 'Deterministic Python effective APR (1 + r_m)^12 - 1.', icon: Calculator },
                    { num: '03', title: 'You approve', desc: 'Backend HTTP 403 gate blocks unapproved drafts.', icon: FileCheck2 },
                  ].map((step) => {
                    const Icon = step.icon;
                    return (
                      <li key={step.num} className="flex items-start gap-3">
                        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-teal-300/35 bg-teal-400/15 text-teal-300">
                          <Icon className="h-4 w-4" />
                        </div>
                        <div className="min-w-0">
                          <div className="flex items-center gap-2">
                            <span className="font-mono text-[10px] font-semibold text-teal-200">{step.num}</span>
                            <span className="text-xs font-semibold text-white">{step.title}</span>
                          </div>
                          <p className="mt-0.5 text-[11px] leading-relaxed text-slate-300">{step.desc}</p>
                        </div>
                      </li>
                    );
                  })}
                </ol>
              </GlassPanel3D>
            </div>
          </div>
        </section>

        {/* Vantage-Style 4 White KPI Cards (3D Tilt + Staggered Entrance) */}
        <StaggerContainer className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Tilt3DCard>
            <StatCard
              className="h-full"
              label="Active Loan Cases"
              value="0"
              icon={<FileText className="h-5 w-5" />}
              footnote="Start a case or load demo"
            />
          </Tilt3DCard>
          <Tilt3DCard>
            <StatCard
              className="h-full"
              variant="gold"
              label="Calculated Effective APR"
              value="—"
              icon={<Percent className="h-5 w-5" />}
              footnote="Formula: (1 + r_m)^12 - 1"
            />
          </Tilt3DCard>
          <Tilt3DCard>
            <StatCard
              className="h-full"
              label="Undisclosed Charges"
              value="—"
              icon={<IndianRupee className="h-5 w-5" />}
              footnote="Verified from bank statement"
            />
          </Tilt3DCard>
          <Tilt3DCard>
            <StatCard
              className="h-full"
              variant="gold"
              label="Runtime Environment"
              value={
                health
                  ? health.storage_mode === 'firestore_gcs'
                    ? 'Cloud'
                    : 'Local'
                  : '…'
              }
              icon={<ShieldCheck className="h-5 w-5" />}
              delta={health?.gemini_configured ? 'Live Gemini' : 'Demo Mode'}
              deltaTone={health?.gemini_configured ? 'positive' : 'warning'}
            />
          </Tilt3DCard>
        </StaggerContainer>

        {/* Middle Row: Empty Workspace + Luxury Vault Promo Card */}
        <ScrollReveal>
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
          <Card className="lg:col-span-8">
            <CardHeader
              title="Active Loan Audit Workspace"
              description="No case is currently loaded in this browser session."
            />
            <EmptyState
              icon={<FileUp className="h-6 w-6" />}
              title="Start your first loan transparency audit"
              description="Upload your Key Facts Statement, bank statement, and optional loan app screenshot. Demo Case A uses fictional data stamped SYNTHETIC — FOR DEMO."
              action={
                <>
                  <Button
                    variant="navy"
                    pill
                    onClick={onStartNewCaseFlow}
                    leftIcon={<Plus className="h-4 w-4 text-teal-300" />}
                  >
                    Create Loan Audit Case
                  </Button>
                  <Button
                    variant="outline"
                    pill
                    loading={busy}
                    onClick={() => void onLoadSample()}
                    leftIcon={<FlaskConical className="h-3.5 w-3.5 text-teal-600" />}
                  >
                    Load Sample Case A
                  </Button>
                </>
              }
            />
          </Card>

          {/* Luxury Vault Card (Vantage Bank right-side promo card with subtle 3D tilt + spotlight) */}
          <TiltCard className="lg:col-span-4">
          <SpotlightCard className="group flex h-full min-h-[260px] flex-col justify-between rounded-2xl border border-navy-800 bg-navy-950 p-6 text-white shadow-elevated">
            <img
              src="/images/vault-promo.jpg"
              alt=""
              aria-hidden="true"
              className="media-hover-zoom absolute inset-0 h-full w-full object-cover object-right opacity-90"
            />
            <div className="absolute inset-0 bg-gradient-to-r from-[#0B1B36]/95 via-[#0B1B36]/70 to-transparent" />
            <div className="relative max-w-[230px] space-y-2">
              <span className="text-[10px] font-semibold uppercase tracking-[0.12em] text-teal-300">
                Security Guarantee
              </span>
              <h3 className="font-serif text-xl font-semibold leading-snug text-white">
                Hard 403 Approval Gate
              </h3>
              <p className="text-xs leading-relaxed text-slate-300">
                No complaint draft is ever generated until you explicitly verify and approve each
                finding.
              </p>
            </div>
            <div className="relative pt-4">
              <button
                type="button"
                disabled={busy}
                onClick={() => void onLoadSample()}
                className="gold-pill-gradient inline-flex items-center gap-1.5 rounded-full px-4 py-2 text-xs font-semibold text-navy-950 shadow-gold transition-transform hover:scale-[1.02] disabled:opacity-50"
              >
                Explore Demo Case
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            </div>
          </SpotlightCard>
          </TiltCard>
        </div>
        </ScrollReveal>

        {/* Bottom Editorial Quote Banner (Vantage Bank mountain card) */}
        <ScrollReveal delayMs={60}>
        <section className="relative overflow-hidden rounded-2xl border border-line bg-white shadow-card">
          <img
            src="/images/journey-mountain.jpg"
            alt=""
            aria-hidden="true"
            className="absolute inset-0 h-full w-full object-cover object-right opacity-75"
          />
          <div className="absolute inset-0 bg-gradient-to-r from-white via-white/92 to-white/15" />
          <div className="relative flex flex-col gap-2 px-6 py-7 sm:flex-row sm:items-center sm:justify-between sm:px-8">
            <div className="max-w-xl">
              <Quote className="h-7 w-7 text-teal-400" />
              <p className="mt-1 font-serif text-xl font-semibold text-navy-950 sm:text-2xl">
                Gemini reads. Code calculates. You approve.
              </p>
              <p className="mt-1 text-xs text-slate-600">
                Built for transparent, evidence-backed retail loan verification in India.
              </p>
            </div>
          </div>
        </section>
        </ScrollReveal>
      </div>
    );
  }

  // Active Case Dashboard
  const analysis = activeCase.analysis;
  const disclosedEff = analysis?.disclosed_apr_effective_pct ?? analysis?.disclosed_apr_pct ?? null;
  const calcEff = analysis?.apr_effective_pct ?? null;
  const gapPP = disclosedEff !== null && calcEff !== null ? calcEff - disclosedEff : null;
  const gapBps = analysis?.apr_variance_bps ?? (gapPP !== null ? Math.round(gapPP * 100) : null);

  const activeFindings = activeCase.findings.filter((f) => f.lifecycle_status !== 'SUPERSEDED');
  const approvedCount =
    activeCase.approval && !activeCase.approval.stale
      ? activeCase.approval.approved_finding_ids.length
      : 0;
  const recentEvents = [...activeCase.audit_events]
    .sort((a, b) => b.sequence_no - a.sequence_no)
    .slice(0, 5);

  const nextRecommended: { view: WorkspaceView; label: string } = !activeCase.extraction
    ? {
        view: activeCase.documents.length > 0 ? 2 : 1,
        label:
          activeCase.documents.length > 0
            ? 'Continue to Review'
            : 'Upload Documents',
      }
    : !analysis
      ? { view: 2, label: 'Run Analysis' }
      : activeCase.drafts.length === 0
        ? { view: 3, label: 'View True Cost Reveal' }
        : { view: 4, label: 'View Complaint Drafts' };

  const workflowSteps = [
    {
      id: 1 as WorkspaceView,
      title: 'Case & Upload',
      meta: `${activeCase.documents.length} document${activeCase.documents.length === 1 ? '' : 's'}`,
      done: activeCase.documents.length > 0,
      unlocked: true,
      icon: FileUp,
    },
    {
      id: 2 as WorkspaceView,
      title: 'Reading & Review',
      meta: activeCase.extraction
        ? `Extraction v${activeCase.extraction.extraction_version}`
        : 'Pending extraction',
      done: Boolean(activeCase.extraction),
      unlocked: activeCase.documents.length > 0 || Boolean(activeCase.extraction),
      icon: ScanText,
    },
    {
      id: 3 as WorkspaceView,
      title: 'Financial Analysis',
      meta: analysis
        ? analysis.stale
          ? `v${analysis.analysis_version} (stale)`
          : `${activeFindings.length} finding${activeFindings.length === 1 ? '' : 's'}`
        : 'Pending calculation',
      done: Boolean(analysis) && !analysis?.stale,
      unlocked: Boolean(analysis),
      stale: Boolean(analysis?.stale),
      icon: TrendingUp,
    },
    {
      id: 4 as WorkspaceView,
      title: 'Approve & Draft',
      meta:
        activeCase.drafts.length > 0
          ? `${activeCase.drafts.length} draft${activeCase.drafts.length === 1 ? '' : 's'} ready`
          : approvedCount > 0
            ? `${approvedCount} approved`
            : 'Approval required',
      done: activeCase.drafts.length > 0,
      unlocked: Boolean(analysis),
      icon: Scale,
    },
  ];

  return (
    <div className="space-y-6">
      {/* Vantage-Style Architectural Active Case Hero Banner with Parallax, Spotlight & Floating 3D Accents */}
      <SpotlightCard
        glowColor="rgba(200, 164, 93, 0.14)"
        className="group relative rounded-3xl border border-navy-800 bg-navy-950 text-white shadow-elevated"
      >
        <ParallaxHeroBg src="/images/hero-banner.jpg" className="opacity-80" />
        <div className="absolute inset-0 bg-gradient-to-r from-[#0B1B36]/95 via-[#0B1B36]/75 to-[#0B1B36]/40" />
        <Floating3DElement className="absolute right-8 top-5 hidden h-16 w-16 rounded-2xl border border-teal-300/20 bg-teal-400/5 backdrop-blur-sm lg:block" />
        <Floating3DElement delayed className="absolute bottom-5 right-1/3 hidden h-9 w-9 rounded-xl border border-white/15 bg-white/5 backdrop-blur-sm lg:block" />

        <div className="relative flex flex-col gap-5 p-6 sm:p-8 lg:flex-row lg:items-center lg:justify-between">
          <div className="min-w-0 space-y-2.5">
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-full border border-teal-300/40 bg-teal-400/15 px-3 py-0.5 font-mono text-[11px] font-semibold text-teal-200 backdrop-blur-sm">
                {activeCase.status}
              </span>
              {activeCase.synthetic_badge && (
                <span className="rounded-full border border-amber-300/50 bg-amber-400/20 px-3 py-0.5 text-[11px] font-semibold text-amber-200">
                  {activeCase.synthetic_badge}
                </span>
              )}
            </div>
            <h2 className="truncate font-serif text-2xl font-semibold tracking-[-0.015em] text-white sm:text-3xl">
              {activeCase.title || 'Personal Loan Audit'}
            </h2>
            <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-300">
              <span className="font-mono">{activeCase.case_id}</span>
              <span>·</span>
              <span className="tabular-nums">Updated {formatDateTime(activeCase.updated_at)}</span>
            </p>
            <div className="pt-1">
              <Magnetic strength={4}>
                <button
                  type="button"
                  onClick={() => onNavigate(nextRecommended.view)}
                  className="gold-pill-gradient inline-flex items-center gap-2 rounded-full px-5 py-2.5 text-xs font-semibold text-navy-950 shadow-gold transition-transform hover:scale-[1.02]"
                >
                  {nextRecommended.label}
                  <ArrowRight className="h-4 w-4" />
                </button>
              </Magnetic>
            </div>
          </div>

          <Tilt3DCard maxTilt={4} glowColor="rgba(229, 209, 161, 0.22)" className="w-full max-w-xs shrink-0">
            <GlassPanel3D className="p-5">
              <p className="text-[11px] font-medium text-slate-300">Calculated Effective APR</p>
              <p className="tabular-nums mt-1 text-3xl font-semibold text-white">
                {formatPct(calcEff)}
              </p>
              {gapPP !== null && (
                <p className="tabular-nums mt-1.5 inline-flex items-center rounded-full border border-rose-400/35 bg-rose-500/20 px-2.5 py-0.5 text-[11px] font-semibold text-rose-200">
                  {formatPP(gapPP)} · {formatBps(gapBps)} vs KFS
                </p>
              )}
            </GlassPanel3D>
          </Tilt3DCard>
        </div>
      </SpotlightCard>

      {/* 4 Crisp White KPI Cards (3D Tilt + Staggered Entrance) */}
      <StaggerContainer className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Tilt3DCard>
          <StatCard
            className="h-full"
            label="Disclosed Effective APR"
            value={formatPct(disclosedEff)}
            icon={<Percent className="h-5 w-5" />}
            footnote={analysis ? 'From Key Facts Statement' : 'Awaiting extraction'}
          />
        </Tilt3DCard>

        <Tilt3DCard>
          <StatCard
            className="h-full"
            variant="gold"
            label="Calculated Effective APR"
            value={formatPct(calcEff)}
            icon={<TrendingUp className="h-5 w-5" />}
            delta={gapPP !== null ? formatBps(gapBps) : undefined}
            deltaTone={gapPP !== null && gapPP > 0.1 ? 'negative' : 'positive'}
            footnote="(1 + r_m)^12 - 1"
          />
        </Tilt3DCard>

        <Tilt3DCard>
          <StatCard
            className="h-full"
            label="Undisclosed Charges"
            value={analysis ? formatINR(analysis.total_undisclosed_charges_inr) : '—'}
            icon={<IndianRupee className="h-5 w-5" />}
            delta={
              analysis && analysis.total_undisclosed_charges_inr > 0 ? 'Discrepancy' : undefined
            }
            deltaTone="warning"
            footnote={
              analysis?.net_disbursed_inr ? `Net: ${formatINR(analysis.net_disbursed_inr)}` : 'From statement'
            }
          />
        </Tilt3DCard>

        <Tilt3DCard>
          <StatCard
            className="h-full"
            variant="gold"
            label="Findings & Approvals"
            value={analysis ? activeFindings.length : '—'}
            icon={<FileCheck2 className="h-5 w-5" />}
            delta={approvedCount > 0 ? `${approvedCount} approved` : analysis ? 'Needs approval' : undefined}
            deltaTone={approvedCount > 0 ? 'positive' : 'neutral'}
            footnote={`${activeCase.documents.length} doc(s) uploaded`}
          />
        </Tilt3DCard>
      </StaggerContainer>

      {analysis?.stale && (
        <div className="flex items-start gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900 shadow-card">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
          <div>
            <p className="font-semibold">Analysis needs to be re-run</p>
            <p className="mt-0.5 text-amber-800">
              Extracted loan values were edited after Analysis v{analysis.analysis_version}. Re-run
              analysis to refresh APR, findings, and approvals.
            </p>
          </div>
        </div>
      )}

      {/* Main 2-Column Grid */}
      <ScrollReveal>
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <div className="space-y-5 lg:col-span-8">
          <Card>
            <CardHeader
              title="Loan Audit Pipeline"
              description="Open any unlocked section on its own dedicated page."
            />
            <div className="grid grid-cols-1 gap-3 p-5 sm:grid-cols-2 sm:p-6">
              {workflowSteps.map((st, idx) => {
                const Icon = st.icon;
                return (
                  <StaggerItem key={String(st.id)} index={idx} stepMs={70}>
                    <button
                      type="button"
                      disabled={!st.unlocked}
                      onClick={() => onNavigate(st.id)}
                      className={`paper-depth-hover flex w-full items-center justify-between gap-3 rounded-xl border p-4 text-left ${
                        st.stale
                          ? 'border-amber-300 bg-amber-50/50 hover:border-amber-400'
                          : st.done
                            ? 'border-emerald-200 bg-emerald-50/35 hover:border-emerald-300'
                            : st.unlocked
                              ? 'border-line bg-white hover:border-teal-400 hover:bg-teal-50/30'
                              : 'cursor-not-allowed border-line bg-surface-subtle opacity-65'
                      }`}
                    >
                      <div className="flex min-w-0 items-center gap-3">
                        <div
                          className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-full border transition-transform duration-300 ${
                            st.done
                              ? 'border-emerald-200 bg-white text-emerald-600'
                              : st.unlocked
                                ? 'border-navy-900 bg-navy-950 text-teal-300'
                                : 'border-line bg-surface-muted text-slate-400'
                          }`}
                        >
                          {st.done ? (
                            <CheckCircle2 className="h-4 w-4" />
                          ) : !st.unlocked ? (
                            <Lock className="h-3.5 w-3.5" />
                          ) : (
                            <Icon className="h-4 w-4" />
                          )}
                        </div>
                        <div className="min-w-0">
                          <span className="block font-mono text-[10px] font-semibold text-slate-400">
                            STEP 0{idx + 1}
                          </span>
                          <span className="block truncate text-[13px] font-semibold text-navy-950">
                            {st.title}
                          </span>
                          <span className="block truncate text-[11px] text-slate-500">{st.meta}</span>
                        </div>
                      </div>
                      {st.unlocked && <ArrowRight className="h-4 w-4 shrink-0 text-slate-400" />}
                    </button>
                  </StaggerItem>
                );
              })}
            </div>
          </Card>

          <Card>
            <CardHeader
              title={`Uploaded Documents (${activeCase.documents.length})`}
              description="Validated by size, MIME type, and magic bytes."
              action={
                <Button variant="outline" size="sm" pill onClick={() => onNavigate(1)}>
                  Manage Files
                </Button>
              }
            />
            {activeCase.documents.length === 0 ? (
              <div className="p-6 text-xs text-slate-500">
                No documents uploaded for this case yet.
              </div>
            ) : (
              <DataTableContainer>
                <DataTable>
                  <DataTableHead>
                    <DataTableHeaderCell>Document</DataTableHeaderCell>
                    <DataTableHeaderCell>Type</DataTableHeaderCell>
                    <DataTableHeaderCell className="text-right">Size</DataTableHeaderCell>
                    <DataTableHeaderCell className="text-right">Status</DataTableHeaderCell>
                  </DataTableHead>
                  <tbody>
                    {activeCase.documents.map((doc) => (
                      <DataTableRow key={doc.document_id}>
                        <DataTableCell className="font-medium text-navy-950">
                          <div className="flex items-center gap-2.5">
                            <FileText className="h-4 w-4 shrink-0 text-teal-600" />
                            <span className="max-w-[220px] truncate">{doc.original_filename}</span>
                          </div>
                        </DataTableCell>
                        <DataTableCell className="text-slate-600">
                          {docTypeLabel(doc.doc_type)}
                        </DataTableCell>
                        <DataTableCell className="tabular-nums text-right font-mono text-xs text-slate-500">
                          {formatBytes(doc.size_bytes)}
                        </DataTableCell>
                        <DataTableCell className="text-right">
                          <Badge variant="emerald" dot>
                            Verified
                          </Badge>
                        </DataTableCell>
                      </DataTableRow>
                    ))}
                  </tbody>
                </DataTable>
              </DataTableContainer>
            )}
          </Card>
        </div>

        {/* Right Column: Luxury Vault Card + Recent Activity */}
        <div className="space-y-5 lg:col-span-4">
          <TiltCard>
          <SpotlightCard className="group relative flex min-h-[215px] flex-col justify-between rounded-2xl border border-navy-800 bg-navy-950 p-5 text-white shadow-elevated">
            <img
              src="/images/vault-promo.jpg"
              alt=""
              aria-hidden="true"
              className="media-hover-zoom absolute inset-0 h-full w-full object-cover object-right opacity-90"
            />
            <div className="absolute inset-0 bg-gradient-to-r from-[#0B1B36]/95 via-[#0B1B36]/75 to-transparent" />
            <div className="relative max-w-[220px] space-y-1.5">
              <span className="text-[10px] font-semibold uppercase tracking-[0.12em] text-teal-300">
                RB-IOS 2026
              </span>
              <h3 className="font-serif text-lg font-semibold leading-snug text-white">
                {analysis ? eligibilityLabel(analysis.eligibility.eligibility_status) : 'Approval-Gated Vault'}
              </h3>
              <p className="line-clamp-2 text-[11px] leading-relaxed text-slate-300">
                {analysis
                  ? analysis.eligibility.reason
                  : 'Every draft stays locked behind HTTP 403 until you approve findings.'}
              </p>
            </div>
            <div className="relative pt-3">
              <button
                type="button"
                onClick={() => onNavigate(analysis ? 4 : 1)}
                className="gold-pill-gradient inline-flex items-center gap-1.5 rounded-full px-4 py-1.5 text-xs font-semibold text-navy-950 shadow-gold"
              >
                {analysis ? 'Open Approve & Draft' : 'Upload Documents'}
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            </div>
          </SpotlightCard>
          </TiltCard>

          <Card>
            <CardHeader
              title="Recent Activity"
              action={
                <button
                  type="button"
                  onClick={onOpenAudit}
                  className="text-xs font-semibold text-navy-900 hover:text-teal-700 hover:underline"
                >
                  View all →
                </button>
              }
            />
            {recentEvents.length === 0 ? (
              <div className="p-6 text-xs text-slate-500">No audit events recorded yet.</div>
            ) : (
              <ol className="divide-y divide-line">
                {recentEvents.map((ev) => (
                  <li key={ev.event_id} className="px-5 py-3.5">
                    <div className="flex items-start justify-between gap-2">
                      <span className="truncate text-xs font-semibold text-navy-950">
                        {ev.event_type}
                      </span>
                      <span className="tabular-nums shrink-0 font-mono text-[10px] font-medium text-slate-400">
                        #{ev.sequence_no}
                      </span>
                    </div>
                    <p className="mt-1 line-clamp-2 text-xs text-slate-600">{ev.summary}</p>
                    <p className="tabular-nums mt-1.5 flex items-center gap-1 text-[10px] text-slate-400">
                      <Clock className="h-3 w-3" />
                      {formatDateTime(ev.timestamp)}
                    </p>
                  </li>
                ))}
              </ol>
            )}
          </Card>

          <Card padded>
            <h3 className="text-sm font-semibold text-navy-950">Quick Actions</h3>
            <div className="mt-3 space-y-2">
              <Button
                variant="navy"
                pill
                className="w-full justify-start"
                leftIcon={<FileUp className="h-4 w-4 text-teal-300" />}
                onClick={() => onNavigate(1)}
              >
                Upload / Replace Documents
              </Button>
              <Button
                variant="outline"
                pill
                className="w-full justify-start"
                leftIcon={<FileSearch className="h-4 w-4 text-teal-600" />}
                onClick={onOpenAudit}
              >
                Open Hash-Chained Audit Log
              </Button>
            </div>
          </Card>
        </div>
      </div>
      </ScrollReveal>

      {/* Bottom Mountain Quote Banner */}
      <ScrollReveal delayMs={80}>
      <section className="relative overflow-hidden rounded-2xl border border-line bg-white shadow-card">
        <img
          src="/images/journey-mountain.jpg"
          alt=""
          aria-hidden="true"
          className="absolute inset-0 h-full w-full object-cover object-right opacity-75"
        />
        <div className="absolute inset-0 bg-gradient-to-r from-white via-white/92 to-white/15" />
        <div className="relative flex flex-wrap items-center justify-between gap-3 px-6 py-6 sm:px-8">
          <div>
            <Quote className="h-6 w-6 text-teal-400" />
            <p className="mt-1 font-serif text-lg font-semibold text-navy-950 sm:text-xl">
              Financial transparency is a borrower right, not a privilege.
            </p>
          </div>
          {analysis && (
            <Badge variant={eligibilityVariant(analysis.eligibility.eligibility_status)} size="md" dot>
              {analysis.eligibility.eligibility_status}
            </Badge>
          )}
        </div>
      </section>
      </ScrollReveal>
    </div>
  );
}
