"""Throwaway solver and verifier for True-To-Cost synthetic hero loan Case A.

Convention (fixed):
- Monthly IRR r solved on net disbursed cash flows:
    sum_{t=1..N} EMI / (1 + r)^t = NetDisbursed
  via bisection on [0, 1] with tolerance 1e-12.
- APR (%) = r * 12 * 100.
- Standard reducing-balance EMI rounded to whole rupees.

Usage:
  python data/synthetic/_tools/solve_case.py --search
  python data/synthetic/_tools/solve_case.py --verify data/synthetic/case_a_params.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def compute_emi(principal: int, annual_rate_pct: float, tenure_months: int) -> int:
    """Standard reducing-balance EMI rounded to nearest whole rupee."""
    r = (annual_rate_pct / 100.0) / 12.0
    if r == 0:
        return round(principal / tenure_months)
    factor = (1.0 + r) ** tenure_months
    emi = principal * r * factor / (factor - 1.0)
    return round(emi)


def solve_monthly_irr(net_disbursed: float, cashflows: list[float], tol: float = 1e-12) -> float:
    """Solve sum_{t=1..N} cf_t / (1 + r)^t = net_disbursed via bisection on [0, 1]."""
    def npv(r: float) -> float:
        total = -net_disbursed
        denom = 1.0
        one_plus_r = 1.0 + r
        for cf in cashflows:
            denom *= one_plus_r
            total += cf / denom
        return total

    lo, hi = 0.0, 1.0
    f_lo = npv(lo)
    f_hi = npv(hi)
    if f_lo < 0 or f_hi > 0:
        raise ValueError(f"IRR not bracketed in [0, 1]: f(0)={f_lo}, f(1)={f_hi}")

    for _ in range(200):
        mid = (lo + hi) / 2.0
        if hi - lo < tol:
            return mid
        f_mid = npv(mid)
        if f_mid > 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def apr_from_net_disbursed(net_disbursed: float, emi: int, tenure_months: int) -> tuple[float, float]:
    """Return (monthly_irr, apr_pct) for level monthly EMIs."""
    r = solve_monthly_irr(net_disbursed, [float(emi)] * tenure_months)
    return r, r * 12.0 * 100.0


def apr_from_net_disbursed_fast(net_disbursed: float, emi: int, tenure_months: int, tol: float = 1e-12) -> tuple[float, float]:
    """Fast bisection using closed-form annuity PV for level monthly EMIs (identical to general IRR)."""
    lo, hi = 0.0, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2.0
        if hi - lo < tol:
            break
        if mid == 0.0:
            pv = emi * tenure_months
        else:
            pv = emi * (1.0 - (1.0 + mid) ** (-tenure_months)) / mid
        if pv > net_disbursed:
            lo = mid
        else:
            hi = mid
    r = (lo + hi) / 2.0
    return r, r * 12.0 * 100.0


def search_candidates() -> list[dict]:
    """Search realistic Indian personal loan parameters hitting 14.84% / 18.82% / 26,720."""
    target_disclosed = 14.84
    target_true = 18.82
    undisclosed_total = 26720

    principals = [300_000, 350_000, 400_000, 450_000, 500_000, 550_000, 600_000, 650_000, 700_000, 750_000, 800_000]
    tenures = [24, 30, 36, 42, 48, 60]
    pf_rates = [1.0, 1.25, 1.5, 1.75, 2.0, 2.25, 2.5]

    r_disc_target = target_disclosed / 1200.0
    matches = []

    for principal in principals:
        for tenure in tenures:
            # Annuity factor at target disclosed APR
            af_disc = (1.0 - (1.0 + r_disc_target) ** (-tenure)) / r_disc_target
            for pf_pct in pf_rates:
                pf_base = round(principal * pf_pct / 100.0)
                pf_gst = round(pf_base * 0.18)
                disclosed_fees = pf_base + pf_gst
                net_disclosed = principal - disclosed_fees
                net_true = net_disclosed - undisclosed_total
                if net_true <= 0:
                    continue

                # Approximate EMI needed to hit 14.84% disclosed APR
                est_emi = net_disclosed / af_disc
                # Check nominal rates whose EMI is within ±5 of est_emi
                for rate_bp in range(1100, 1601):
                    rate = rate_bp / 100.0
                    emi = compute_emi(principal, rate, tenure)
                    if abs(emi - est_emi) > 15:
                        continue

                    _, disc_apr = apr_from_net_disbursed_fast(net_disclosed, emi, tenure)
                    if round(disc_apr, 2) != target_disclosed:
                        continue

                    _, true_apr = apr_from_net_disbursed_fast(net_true, emi, tenure)
                    if round(true_apr, 2) != target_true:
                        continue

                    # Cross-check with general cash-flow bisection
                    _, disc_apr_gen = apr_from_net_disbursed(net_disclosed, emi, tenure)
                    _, true_apr_gen = apr_from_net_disbursed(net_true, emi, tenure)
                    if round(disc_apr_gen, 2) != target_disclosed or round(true_apr_gen, 2) != target_true:
                        continue

                    rate_roundness = 0
                    if rate_bp % 100 == 0:
                        rate_roundness = 4
                    elif rate_bp % 50 == 0:
                        rate_roundness = 3
                    elif rate_bp % 25 == 0:
                        rate_roundness = 2
                    elif rate_bp % 10 == 0:
                        rate_roundness = 1

                    principal_roundness = 2 if principal % 100_000 == 0 else 1
                    tenure_roundness = 2 if tenure in (24, 36, 48, 60) else 1
                    err = abs(disc_apr_gen - target_disclosed) + abs(true_apr_gen - target_true)

                    matches.append({
                        "principal": principal,
                        "tenure_months": tenure,
                        "nominal_rate_pa": rate,
                        "pf_base_pct": pf_pct,
                        "pf_base": pf_base,
                        "pf_gst": pf_gst,
                        "disclosed_fees": disclosed_fees,
                        "undisclosed_fees": undisclosed_total,
                        "net_disbursed_disclosed": net_disclosed,
                        "net_disbursed_true": net_true,
                        "emi": emi,
                        "disclosed_apr": disc_apr_gen,
                        "true_apr": true_apr_gen,
                        "score": (rate_roundness, principal_roundness, tenure_roundness, -err),
                    })

    matches.sort(key=lambda x: x["score"], reverse=True)
    return matches


def verify_params(path: Path) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    principal = data["principal"]
    tenure = data["tenure_months"]
    rate = data["nominal_rate_pa"]
    emi = compute_emi(principal, rate, tenure)
    assert emi == data["emi"], f"EMI mismatch: computed {emi} vs file {data['emi']}"

    disclosed_fees = sum(item["total"] for item in data["fees"] if item["disclosed"])
    undisclosed_fees = sum(item["total"] for item in data["fees"] if not item["disclosed"])
    for item in data["fees"]:
        assert item["base"] + item["gst"] == item["total"], f"Fee math error in {item['name']}"

    net_disclosed = principal - disclosed_fees
    net_true = principal - disclosed_fees - undisclosed_fees

    assert net_disclosed == data["net_disbursed_disclosed"], "net_disbursed_disclosed mismatch"
    assert net_true == data["net_disbursed_true"], "net_disbursed_true mismatch"

    r_disc, apr_disc = apr_from_net_disbursed(net_disclosed, emi, tenure)
    r_true, apr_true = apr_from_net_disbursed(net_true, emi, tenure)

    print(f"Disclosed APR : {apr_disc:.6f}% -> rounded {apr_disc:.2f}% (monthly r = {r_disc:.12f})")
    print(f"True APR      : {apr_true:.6f}% -> rounded {apr_true:.2f}% (monthly r = {r_true:.12f})")
    print(f"Undisclosed   : INR {undisclosed_fees:,}")

    assert round(apr_disc, 2) == 14.84, f"Expected 14.84%, got {apr_disc:.4f}%"
    assert round(apr_true, 2) == 18.82, f"Expected 18.82%, got {apr_true:.4f}%"
    assert undisclosed_fees == 26720, f"Expected 26720, got {undisclosed_fees}"
    print("VERIFICATION PASSED: 14.84% / 18.82% / INR 26,720 reproduced exactly.")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--search", action="store_true")
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()

    if args.search:
        matches = search_candidates()
        print(f"Found {len(matches)} exact matches.")
        for m in matches[:20]:
            print(
                f"P={m['principal']:,} N={m['tenure_months']} rate={m['nominal_rate_pa']:.2f}% "
                f"PF={m['pf_base_pct']}% ({m['pf_base']}+{m['pf_gst']}={m['disclosed_fees']}) "
                f"EMI={m['emi']:,} net_disc={m['net_disbursed_disclosed']:,} net_true={m['net_disbursed_true']:,} "
                f"APR={m['disclosed_apr']:.4f}% -> {m['true_apr']:.4f}%"
            )
    elif args.verify:
        verify_params(args.verify)
    else:
        default_path = Path("data/synthetic/case_a_params.json")
        if default_path.exists():
            verify_params(default_path)
        else:
            matches = search_candidates()
            print(f"Found {len(matches)} exact matches.")
            for m in matches[:10]:
                print(m)


if __name__ == "__main__":
    main()
