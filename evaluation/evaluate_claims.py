"""Measure the demo cases and a separate post-development synthetic suite."""

import argparse
import json
import math
from collections import Counter
from pathlib import Path
from statistics import mean
from time import perf_counter

from jsonschema.exceptions import ValidationError

from vericlaim.extractors.image import ImageExtractor
from vericlaim.pipeline import run_decision, run_extraction
from vericlaim.risk.fraud import REVIEW_THRESHOLD

ROOT = Path(__file__).resolve().parents[1]
DEV = ROOT / "data/synthetic-dataset"
SYNTHETIC = ROOT / "evaluation/fixtures"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def evaluate(folder):
    expected = read(folder / "expected-results.json")
    rows, example, latencies = [], None, []
    failures, issue_counts = Counter(), Counter()
    reference = {entry["evidence_id"]: entry for entry in read(DEV / "reference-evidence-store.json")["evidences"]
                 if entry["source_type"] in {"form", "pdf", "image"}}
    extraction = None
    images = ImageExtractor(ROOT / "data/sample-claim")
    for label in expected:
        claim_id = label["claim_id"]
        start = perf_counter()
        row = {"claim_id": claim_id, "expected_route": label["route"]}
        try:
            store = run_extraction(folder / "claims.json", claim_id,
                                   schema_path=ROOT / "contracts/evidence-store.schema.json", images=images,
                                   policies_path=folder / "policies.json",
                                   contract_path=DEV / "contracts/auto-policy-synthetic.md")
            result = run_decision(store)
        except (ValidationError, OSError, ValueError) as exc:
            code = "schema" if isinstance(exc, ValidationError) else "citation_invalid" if str(exc).startswith("citation_invalid:") else "other"
            failures[code] += 1
            row.update(error=code, detail=str(exc))
        else:
            issue_counts.update(f"{issue['kind'] or 'assessment'}:{issue['code']}" for issue in result["issues"])
            row.update(decision=result["decision"], route=result["route"], fraud_score=result["fraud_score"],
                       coverage_match=result["decision"] == label["coverage_decision"],
                       routing_match=result["route"] == label["route"], risk_match=result["fraud_risk"] == label["fraud_risk"],
                       required_clauses_present=set(label["required_citations"]) <= set(result["clause_ids"]),
                       amount_match=result["eligible_amount_eur"] == label.get("eligible_amount_eur", 1550 if claim_id == "CLM-SYN-001" else None),
                       issues=result["issues"])
            if claim_id == "CLM-SYN-001":
                example = result
                actual = {entry["evidence_id"]: entry for entry in store["evidences"]}
                checks = [actual.get(key, {}).get("attributes", {}).get(field) == value
                          for key, entry in reference.items() for field, value in entry["attributes"].items()]
                extraction = {"claim_id": claim_id, "reference_fields": len(checks), "exact_matches": sum(checks)}
        latencies.append((perf_counter() - start) * 1000)
        rows.append(row)
    n = len(rows)
    published = [row for row in rows if "route" in row]
    def fraction(num, denom):
        return num / denom if denom else None

    tp = sum(row["expected_route"] == row.get("route") == "fraud_review" for row in rows)
    fp = sum(row["expected_route"] != "fraud_review" and row.get("route") == "fraud_review" for row in rows)
    fn = sum(row["expected_route"] == "fraud_review" and row.get("route") != "fraud_review" for row in rows)
    tn = n - tp - fp - fn
    return {
        "cases": n, "published": len(published), "failures": dict(failures), "issues_by_kind_and_code": dict(issue_counts),
        "coverage_correct": sum(row.get("coverage_match", False) for row in rows),
        "routing_correct": sum(row.get("routing_match", False) for row in rows),
        "required_clauses_correct": sum(row.get("required_clauses_present", False) for row in rows),
        "review_rate": fraction(sum(row["route"] != "automatic" for row in published), len(published)),
        "routing_precision": {route: fraction(sum(row["expected_route"] == route for row in published if row["route"] == route),
                                              sum(row["route"] == route for row in published))
                              for route in ("automatic", "human_review", "fraud_review")},
        "published_citations_passed_rule_validator": len(published),
        "reference_extraction": extraction,
        "fraud_review": {"threshold": REVIEW_THRESHOLD, "tp": tp, "fp": fp, "fn": fn, "tn": tn,
                         "precision": fraction(tp, tp + fp), "recall": fraction(tp, tp + fn), "f1": fraction(2 * tp, 2 * tp + fp + fn)},
        "latency_ms": {"mean": round(mean(latencies), 3), "p95_nearest_rank": round(sorted(latencies)[math.ceil(0.95 * n) - 1], 3)},
        "rows": rows,
    }, example


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    demo, example = evaluate(DEV)
    held_out, _ = evaluate(SYNTHETIC)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "claim-metrics.json").write_text(json.dumps({"development": demo, "held_out_synthetic": held_out}, indent=2) + "\n")
    if example is not None:
        (args.output / "example-decision.json").write_text(json.dumps(example, indent=2) + "\n")
    for name, report in [("Development", demo), ("Separate synthetic suite", held_out)]:
        print(f"{name}: coverage {report['coverage_correct']}/{report['cases']}, routing {report['routing_correct']}/{report['cases']}")
    return int(bool(demo["failures"] or held_out["failures"]))


if __name__ == "__main__":
    raise SystemExit(main())
