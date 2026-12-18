# Dependency Graph — True-To-Cost

```mermaid
flowchart TD
    P0["Phase 0: Environment Audit (DONE)"] --> SA["Stage A: Pre-Build Prep (IN PROGRESS)"]

    subgraph StageA["Stage A — Documentation & Prep Only (Pre-09:00 IST)"]
        A00["AGENT-00: Docs & Governance"]
        A01["AGENT-01: Product & Regulatory"]
        A02["AGENT-02: Architecture & API Freeze"]
        A08A["AGENT-08: Security Threat Model"]
        A03["AGENT-03: APR Derivation"]
        A10["AGENT-10: Synthetic Fixtures"]
        A04A["AGENT-04: Prompts & Tool Spec"]
        A11A["AGENT-11: Deploy Scaffold & README"]
    end

    SA --> A00
    SA --> A01
    SA --> A02
    SA --> A08A
    SA --> A03
    SA --> A04A
    SA --> A11A

    A03 --> A10
    A01 --> A02
    A02 --> GATE{"Build-Window Gate: 2026-12-19 09:00 IST + Owner OK"}
    A00 --> GATE
    A08A --> GATE
    A10 --> GATE
    A04A --> GATE
    A11A --> GATE

    subgraph StageB["Stage B — Application Build & Verification"]
        A05["AGENT-05: FastAPI Backend & APR Engine"]
        A04B["AGENT-04: Gemini AI Wiring"]
        A06["AGENT-06: React/Vite/Tailwind UI"]
        A07["AGENT-07: Full-Stack Integration"]
        A09["AGENT-09: QA & Automated Tests"]
        A08B["AGENT-08: Security Audit"]
        A11B["AGENT-11: Cloud Run Deploy"]
        A12["AGENT-12: Demo & Submission Review"]
    end

    GATE --> A05
    GATE --> A04B
    GATE --> A06

    A05 --> A07
    A04B --> A07
    A06 --> A07

    A07 --> A09
    A07 --> A08B
    A09 --> A11B
    A08B --> A11B
    A11B --> A12
```

## Critical Handoffs

1. **AGENT-01 -> AGENT-02:** Regulatory maintainability rules (`RB-IOS 2026`) and borrower screen requirements feed the frozen API and data models.
2. **AGENT-03 -> AGENT-10 & AGENT-05:** Exact verified Case A APR derivation (`docs/apr_derivation.md`) governs `data/synthetic/golden.json`, synthetic PDFs/images, and the deterministic Python engine.
3. **AGENT-02 -> AGENT-05, AGENT-06, AGENT-07:** Frozen 10-endpoint API (`docs/API_SPECIFICATION.md`) and schemas (`docs/DATA_MODEL.md`) allow parallel backend and frontend builds in Stage B.
4. **AGENT-04 (Stage A) -> AGENT-04 (Stage B) & AGENT-05:** Prompt templates and `compute_apr` FunctionDeclaration spec define the exact tool round-trip contract.
5. **AGENT-09 & AGENT-08 -> AGENT-11 & AGENT-12:** Green test suite (`1e-10` APR precision, 403 approval gate, upload validation, security audit) gates Cloud Run deployment and final demo sign-off.
