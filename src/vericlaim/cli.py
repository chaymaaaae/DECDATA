import argparse
import json
from pathlib import Path

from jsonschema.exceptions import ValidationError

from .extractors.image import ImageExtractor
from .pipeline import run_decision, run_extraction

DEFAULT_WEIGHTS = Path("data/raw/vehide-yolo-full/detector/weights/best.pt")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Extract VeriClaim evidence and check policy clauses")
    parser.add_argument("--source", type=Path, default=Path("data/synthetic-dataset/claims.json"))
    parser.add_argument("--claim-id", help="Required for a batch other than the default example")
    parser.add_argument("--schema", type=Path, default=Path("contracts/evidence-store.schema.json"))
    parser.add_argument("--fixtures", type=Path, default=Path("data/sample-claim"))
    parser.add_argument("--weights", type=Path, default=DEFAULT_WEIGHTS,
                        help=f"Local YOLO weights for real photos (default: {DEFAULT_WEIGHTS})")
    parser.add_argument("--imgsz", type=int, default=640, help="YOLO inference image size (default: 640)")
    parser.add_argument("--threshold", type=float, default=0.25)
    parser.add_argument("--policies", type=Path, default=Path("data/synthetic-dataset/policies.json"))
    parser.add_argument("--contract", type=Path, default=Path("data/synthetic-dataset/contracts/auto-policy-synthetic.md"),
                        help="Fallback contract for unbound policies; bound versions are resolved beside this file")
    parser.add_argument("--extract-only", action="store_true", help="Skip policy and contract checks")
    parser.add_argument("--decision", action="store_true", help="Print the final decision instead of the EvidenceStore")
    args = parser.parse_args(argv)
    if not 0 < args.threshold <= 1:
        parser.error("--threshold must be greater than zero and at most one")
    if args.imgsz <= 0:
        parser.error("--imgsz must be positive")
    if args.decision and args.extract_only:
        parser.error("--decision requires policy and contract checks")
    claim_id = args.claim_id
    if claim_id is None and args.source == parser.get_default("source"):
        claim_id = "CLM-SYN-001"
    try:
        store = run_extraction(args.source, claim_id, schema_path=args.schema,
                               images=ImageExtractor(args.fixtures, args.weights, args.threshold, imgsz=args.imgsz),
                               policies_path=None if args.extract_only else args.policies,
                               contract_path=None if args.extract_only else args.contract)
        output = run_decision(store) if args.decision else store
    except (OSError, ValueError, ValidationError) as exc:
        parser.exit(2, f"Extraction failed: {exc}\n")
    print(json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
