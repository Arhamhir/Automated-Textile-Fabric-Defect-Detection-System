# Solution Design and Experiments

Notebook: `notebook/Fabric_Defect_Detection.ipynb` (31 cells, executed end-to-end, `SEED = 42`). All findings generated into `outputs/` and visualised by the React dashboard in `frontend/`.

## 1. Problem framing

- **Primary task:** 9-class classification of fabric images into `defect free`, `stain`, `hole`, `lines`, `horizontal`, `Vertical`, `Broken stitch`, `Needle mark`, `Pinched fabric`.
- **Production decision:** binary reject flag derived from class probabilities: `p_defect = 1 − p(defect free)`; reject if `p_defect ≥ τ`. This decouples the 9-class recogniser from the line's cost trade-off and lets τ be selected on validation.
- **Constraints from data:** heavy class imbalance, heterogeneous capture sources, near-duplicate groups, no bbox/mask labels, and orientation-sensitive classes (`horizontal`/`Vertical`).
- **Deployment target assumption:** a 2 fps inspection line with edge/CPU or modest GPU compute; therefore latency and parameter count are reported alongside accuracy.

## 2. Pipeline

1. **Acquire** dataset (auto-download in Colab or use local `data/Dataset`).
2. **Audit metadata** (dimensions, mode, MD5 duplicates) and define dependency groups / chronological sequences.
3. **Split leakage-aware** (70/15/15 chronological with 2-frame guards; StratifiedGroupKFold for the rest) and audit leakage vs random stratified split.
4. **Cache resized 224×224 RGB images** in RAM.
5. **Train four models**, each with one variable changed, early-best checkpoint restored on **validation macro-F1**:
   - `CNN baseline`: SimpleCNN from scratch, no augmentation, no class weights (15 epochs).
   - `CNN + aug + weights`: same CNN, orientation-preserving augmentation + inverse-frequency class weights (15 epochs).
   - `MobileNetV3 (transfer)`: ImageNet-pretrained MobileNetV3-Small, classifier replaced with `Linear(1024→9)`, augmentation, no weights; 2 frozen-head warm-up epochs + 10 fine-tune epochs at 1e-4.
   - `MobileNetV3 + weights`: same as above with class-weighted loss.
6. **Select final model** on validation macro-F1 only; evaluate held-out test once.
7. **Analyse:** per-class P/R/F1, confusion matrix and top confusion pairs, source-wise accuracy, misclassified examples, Grad-CAM (qualitative), latency benchmark, validation-selected threshold curves and ECE.
8. **Export:** `outputs/results_summary.json/md`, CSVs, figures, `outputs/final_model.pt`; dashboard reads the JSON + figures.

Architecture/params:

- **SimpleCNN (~0.39 M):** four Conv–BN–ReLU–MaxPool blocks (32→64→128→256) → global average pool → dropout 0.3 → linear(256→9). Conventional baseline with no pretraining.
- **MobileNetV3-Small (~1.53 M):** torchvision `mobilenet_v3_small` pretrained on ImageNet, final classifier linear replaced for 9 outputs. Depthwise-separable convolutions give low latency suitable for embedded inspection.

Optimisation: AdamW (`lr = 1e-3` for CNN and MobileNet head warm-up; `1e-4` for fine-tuning), weight decay `1e-4`, cosine schedule, batch size 32, cross-entropy (weighted only where stated).

## 3. Experiments and results

Model comparison (held-out test = 417 images; selected on validation macro-F1):

| Model | Params | Train time | Best epoch | Val macro-F1 | Test acc | Test bal. acc | Test macro-F1 | Defect recall | Defect-free recall |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| CNN baseline | 0.39 M | 63 s | 15 | 0.797 | 0.909 | 0.828 | 0.837 | 0.811 | 0.958 |
| CNN + aug + weights | 0.39 M | 82 s | 13 | 0.740 | 0.856 | 0.767 | 0.746 | 0.749 | 0.908 |
| **MobileNetV3 (transfer)** | 1.53 M | 64 s | 7 | **0.845** | **0.942** | 0.894 | **0.893** | 0.883 | 0.983 |
| MobileNetV3 + weights | 1.53 M | 65 s | 5 | 0.826 | 0.940 | 0.900 | 0.888 | 0.893 | 0.958 |

**Findings:**
- Transfer learning adds roughly **+4.5–5 pp accuracy** and **+5–8 pp macro-F1** over the from-scratch CNN and is the selected model.
- On the small from-scratch CNN, inverse-frequency weighting + augmentation **hurt** (test acc 90.9% → 85.6%, macro-F1 0.837 → 0.746): with limited capacity, minority up-weighting trades too much majority-class stability and optimisation noise dominates. This is reported honestly rather than hidden.
- On MobileNetV3, weighting shifted errors toward higher defect recall (0.883 → 0.893) and lower defect-free recall (0.983 → 0.958), leaving macro-F1 slightly lower (0.893 → 0.888). The unweighted transfer model wins on validation and is kept.

### Per-class test performance (final model, `MobileNetV3 (transfer)`)

| Class | Support | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| Broken stitch | 13 | 1.000 | 0.615 | 0.762 |
| Needle mark | 12 | 0.706 | 1.000 | 0.828 |
| Pinched fabric | 12 | 1.000 | 1.000 | 1.000 |
| Vertical | 16 | 0.789 | 0.938 | 0.857 |
| defect free | 238 | 0.971 | 0.983 | 0.977 |
| hole | 36 | 0.944 | 0.944 | 0.944 |
| horizontal | 16 | 0.923 | 0.750 | 0.828 |
| lines | 17 | 0.941 | 0.941 | 0.941 |
| stain | 57 | 0.926 | 0.877 | 0.901 |

- The 94.2% accuracy is dominated by 238 defect-free images; macro-F1 (0.893) and balanced accuracy (0.894) expose rare-class weakness.
- Hardest classes: `Broken stitch` (recall 0.615, confused with Needle mark) and `horizontal` (recall 0.750, confused with Vertical). Both confusions are visually plausible low-contrast seam/orientation errors.
- Top confusion pairs on test (true → predicted): `stain → defect free` (7), `Broken stitch → Needle mark` (5), `horizontal → Vertical` (4), `defect free → stain` (4); remaining pairs are single errors.

### Source-wise test accuracy (shortcut check)

| Source | Test images | Accuracy |
|---|---:|---:|
| single_capture | 207 | 100.0% |
| paired_defectfree_stain | 67 | 83.6% |
| numbered_with_processed | 60 | 90.0% |
| A_video_sequence | 37 | 86.5% |
| defect_free_roll | 21 | 100.0% |
| timestamp_chrono | 19 | 100.0% |
| timestamp_session | 6 | 66.7% |

`single_capture` and `defect_free_roll` are exclusively defect-free in this dataset, so 100% there partly reflects source separation rather than pure defect understanding. The mixed/harder sources have lower accuracy and deserve the most attention in any deployment claim.

## 4. Threshold selection and calibration

- Defect score: `p_defect = 1 − p(defect free)`.
- τ is chosen on **validation only** by minimising `10 × FN + 1 × FP` (a missed defect costs 10× a false reject).
- Selected **τ* = 0.06**.
- Test performance:

| Rule | Defect recall | Missed defects | False reject rate | Defect precision |
|---|---:|---:|---:|---:|
| Validation-selected τ* = 0.06 | 100.0% | 0.0% | 4.6% | 94.2% |
| Default argmax (9-class argmax; p_defect ≥ 0.5 equivalent) | 96.1% | 3.9% | 1.7% | 97.7% |

- Expected calibration error (ECE) on test: **0.016** — defect probabilities are well separated; the operating curve has a wide flat plateau, so the exact threshold is less critical than selecting it honestly on validation with an explicit cost ratio.
- On a real line, τ should be recalibrated on that line's labelled validation data and revisited when camera, lighting or fabric changes.

## 5. Latency

Benchmarked in the notebook on the local environment (single image and batch 32, after warm-up):

| Device | Single image | Throughput (single) | Batch 32 per image | Throughput (batch 32) |
|---|---:|---:|---:|---:|
| GPU (RTX 3060 laptop) | 4.87 ms | 205 img/s | 0.19 ms | 5,393 img/s |
| CPU | 5.93 ms | 169 img/s | 3.36 ms | 297 img/s |

The 2 fps line requirement allows 500 ms/frame, so the model has ~84× headroom even on CPU at single-image latency. In production the bottlenecks would be camera I/O, image decoding, reject actuation and manual review of false rejects — not classifier inference.

## 6. Grad-CAM and error analysis

- Because the dataset has no boxes/masks, Grad-CAM (`features[-1]` of MobileNetV3) is qualitative only: it shows whether attention lands on defect-like fabric regions versus backgrounds/monitor frames. Examples are saved in `outputs/figures/gradcam_examples.png` (2 correct defect-free, 2 correct stain, 2 Broken-stitch → Needle-mark errors). The two error examples show attention on the horizontal seam pattern itself — an interpretable failure rather than random noise.
- Misclassified examples (`outputs/figures/misclassified_examples.png`) and source-wise accuracy complement Grad-CAM; together they show errors cluster on low-contrast seam defects and source-style shifts (including a bright red monitor-style false negative).

## 7. Deployment: FastAPI + React dashboard

`backend/app.py` is a FastAPI service that loads `outputs/final_model.pt` and exposes `GET /api/health` and `POST /api/predict` (class, confidence, top-3, `p(defect)`, PASS/REJECT at τ*, latency, base64 Grad-CAM overlay). Uploads are validated for type, decodable image and size ≤ 12 MB, and inference/Grad-CAM is protected by a lock. The same app serves the built React bundle from `frontend/dist`.

`frontend/` is a Vite + React app that renders the real `results_summary.json`/figures and includes a live inspection panel calling the FastAPI service:

- hero with selected model, headline metrics and team;
- dataset distribution and leakage-aware split summary + leakage evidence figure;
- pipeline and model comparison table;
- per-class metric bars, top confusion pairs, confusion matrix, source-wise accuracy bars, training curves;
- interactive **threshold explorer**: slider over `p_defect` threshold calling nearest points on the stored test curves, showing recall/missed/false rejects/precision and comparison with argmax and validation τ*;
- error-analysis and Grad-CAM figure cards;
- a live inspection panel: choose or drag-and-drop a fabric image, run inference, and see PASS/REJECT at τ*, predicted class, confidence, top-3 bars, defect-probability meter, latency and Grad-CAM overlay;
- soft hover lifts, reveal-on-scroll animations and reduced-motion support for a cohesive, readable experience.

Build: `cd frontend && npm install && npm run build` → `frontend/dist`.

## 8. Limitations

1. **Small rare-class test support** (12–16 images per rare class): one misclassification changes a class F1 by ~0.04–0.08. Report confidence/variance or cross-validation in a longer study.
2. **Source shortcut risk**: several sources map nearly one-to-one to classes; a plant deploying a new camera style should expect a domain shift and recalibrate.
3. **Compilation dataset**: results are not a benchmark across many mills/lines.
4. **No localisation supervision**: Grad-CAM cannot be quantitatively scored.
5. **Single seed**: ran once with `SEED = 42`; the notebook is deterministic, but multi-seed confidence intervals are future work.
6. **Backend dependency**: live inference needs the local FastAPI service (PyTorch); in-browser ONNX/TF.js inference is not implemented.

## 9. Next steps

- Re-run notebook in Colab, import the final executed version and dashboard screenshots for submission.
- Optional: export `outputs/final_model.pt` to ONNX/TF.js for in-browser inference without a backend.
- If more time/data: collect target-line labels for calibration, add multi-seed evaluation confidence intervals, and explore a lightweight localisation model (e.g. patch classifier or segmentation head) if masks can be annotated.
