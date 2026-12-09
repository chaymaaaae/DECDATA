import argparse
import json
from pathlib import Path

from jsonschema.exceptions import ValidationError

from .extractors.image import ImageExtractor
from .pipeline import run_extraction


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Extract VeriClaim evidence (Phase 2)")
    parser.add_argument("--source", type=Path, default=Path("data/synthetic-dataset/claims.json"))
    parser.add_argument("--claim-id", help="Required for a batch other than the default example")
    parser.add_argument("--schema", type=Path, default=Path("contracts/evidence-store.schema.json"))
    parser.add_argument("--fixtures", type=Path, default=Path("data/sample-claim"))
    parser.add_argument("--weights", type=Path, help="Local YOLO damage detector weights for real photos")
    parser.add_argument("--threshold", type=float, default=0.25)
    args = parser.parse_args(argv)
    if not 0 < args.threshold <= 1:
        parser.error("--threshold must be greater than zero and at most one")
    claim_id = args.claim_id
    if claim_id is None and args.source == parser.get_default("source"):
        claim_id = "CLM-SYN-001"
    try:
        store = run_extraction(args.source, claim_id, schema_path=args.schema,
                               images=ImageExtractor(args.fixtures, args.weights, args.threshold))
    except (OSError, ValueError, ValidationError) as exc:
        parser.exit(2, f"Extraction failed: {exc}\n")
    print(json.dumps(store, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
