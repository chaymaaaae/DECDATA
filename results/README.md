# Phase 6 — Results and demo

## Claims

| Set | Coverage correct | Routing correct | Decisions passing citation checks | Sent to review |
| --- | ---: | ---: | ---: | ---: |
| Supplied development cases | 4/4 | 4/4 | 4/4 | 2/4 |
| Separate synthetic evaluation cases | 6/6 | 6/6 | 6/6 | 4/6 |

[Claim metrics](claim-metrics.json) include exact route precision, issue counts, claim-level outcomes, and mean/p95 latency. In this local run, mean/p95 was about 1/1–3 ms per synthetic claim, excluding Python startup and real-photo inference. The baseline extractor matched 15/15 reference attributes on the scripted `CLM-SYN-001` fixture. All ten outputs included the expected clauses, with no schema errors or citation rejections. Citation checks here are deterministic rule checks, not an independent human audit. Each suite had one labeled fraud-review case and it was routed correctly; these are **review labels**, not confirmed fraud labels. No paid API was used (zero external API fees; hardware and training cost excluded).

The six new scenarios were written after the rules were implemented and their results were not used to adjust those rules. They cover a policy start boundary, expired coverage, a missing file, a single material amount discrepancy, an unknown policy, and unresolved damage consistency. They reuse the supplied synthetic attachments and contract; this small suite checks workflow behavior, not real-world accuracy.

## VehiDE photo detector

YOLO11n was fine-tuned for 5 epochs on 500 VehiDE photos, tuned/selected on 100 development photos, and evaluated on 150 reserved photos with 419 annotated regions. Images were resized for model input at size 416. Train and development samples came from the official `image/` split; the reserved sample came from `validation/`. Filenames were disjoint. Vehicle-level independence was not verified.

| Split | Precision | Recall | mAP@50 | mAP@50–95 |
| --- | ---: | ---: | ---: | ---: |
| Development validation (100 photos) | 17.9% | 17.1% | 12.8% | 8.0% |
| Held-out test (150 photos) | 12.9% | 13.7% | 9.9% | 6.4% |

[Vision metrics](vision-metrics.json) record the frozen checkpoint and split hashes. Model inference averaged about 7.8 ms/image in the batched MPS evaluation (Apple M1 Pro). The examples use the application's `0.25` confidence threshold and same-class IoU ≥ 0.50 to check a region match: the broken-glass example matched at IoU 0.979; the paint-scratch example had no matching box. Ultralytics reports aggregate precision/recall at its own operating point, not the demo threshold. Low recall makes image detections supporting evidence only; no detection is inconclusive. SVG demo observations are scripted and excluded from these vision metrics.

## Reproduce

Run from the repository root after the [README setup](../README.md):

```sh
python -m pytest
python evaluation/evaluate_claims.py
```

That regenerates [the cited decision example](example-decision.json) and the claim report. For vision, install the `vision` extra, download VehiDE, and use the original trained checkpoint to reproduce the exact figures. If the local split and checkpoint are absent, `python scripts/train_vision.py --device mps` recreates the seeded split and trains a new checkpoint; metrics may differ. The evaluator accepts `--data` and `--weights` for alternate paths.

```sh
python evaluation/evaluate_vision.py --device mps
```

Use `--device cpu` without Apple acceleration. Downloaded images, checkpoints, and raw training output stay local. VehiDE source and license information are in [its dataset guide](../data/vehide/README.md).

## 5–8 minute demo

1. **1 minute — inputs:** Show the claim form, repair estimate and image for `CLM-SYN-001`. Explain that the decision engine sees the EvidenceStore only.
2. **2 minutes — covered case:** Run the first two commands below. Point to the estimate, `C-01`, `C-05` and the €300 deductible that leaves **€1,550 eligible**.
3. **1–2 minutes — review case:** Run the third command. Show the missing-estimate issue, clause `C-03`, and the action to supply a readable estimate. Mention that the fraud-review fixture routes contradictory evidence without making a fraud allegation.
4. **1–2 minutes — real photo and results:** Show the matched broken-glass box and the missed paint-scratch region from the vision report. If the model and dataset are local, the final command renders the matched box under `data/raw/vision-demo/`. End with the held-out metrics and the limits above.

```sh
vericlaim --claim-id CLM-SYN-001
vericlaim --claim-id CLM-SYN-001 --decision
vericlaim --claim-id CLM-SYN-002 --decision
yolo predict model=data/raw/vehide-yolo/detector/weights/best.pt \
  source=data/raw/vehide-yolo/images/test/03032020_145717image955709.jpg \
  imgsz=416 conf=0.25 save=True project="$PWD/data/raw/vision-demo"
```
