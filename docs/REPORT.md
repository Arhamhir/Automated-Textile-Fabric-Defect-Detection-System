# Automated Textile Fabric Defect Detection System

**Project 9 — Project Report** · [PDF version](REPORT.pdf)

| Member | ID |
|---|---|
| Muhammad Arham Tahir | FA23-BAI-027 |
| Muhammad Bilal | FA23-BAI-029 |
| Syed Ashtar Ali Zaidi | FA23-BAI-049 |

> **At a glance.** We compared a from-scratch CNN with a lightweight ImageNet-pretrained MobileNetV3-Small on 3,067 real production-line fabric images across nine classes. After removing near-duplicate leakage with a grouped chronological split, the transfer model reached **94.2% test accuracy**, **0.893 macro-F1**, **100% defect recall** at a validation-selected threshold (4.6% false rejects), and runs in **~6 ms per image on CPU**. The trained model is served through FastAPI and an interactive React inspection dashboard.

## 1. Objective

Build a reliable fabric-defect classifier that (a) avoids leakage from a messy, heterogeneous dataset, (b) compares a conventional CNN against transfer learning fairly, (c) reports class-wise behaviour rather than a single accuracy number, and (d) provides a usable inspection demo and deployment path.

## 2. Dataset and leakage audit

Source: Kaggle [`ziya07/multi-class-fabric-defect-detection-dataset`](https://www.kaggle.com/datasets/ziya07/multi-class-fabric-defect-detection-dataset) (CC0). The folder is a merge of 5+ capture sources with mixed resolutions; it has **no bounding boxes or masks**.

| Class | Images | Share | Class | Images | Share |
|---|---:|---:|---|---:|---:|
| defect free | 1,666 | 54.3% | horizontal | 136 | 4.4% |
| stain | 398 | 13.0% | Broken stitch | 112 | 3.7% |
| hole | 281 | 9.2% | Needle mark | 108 | 3.5% |
| lines | 157 | 5.1% | Pinched fabric | 108 | 3.5% |
| Vertical | 101 | 3.3% | | | |

**Why a random split is invalid.** The data contains 17 exact-MD5 duplicate groups (34 images), `_processed` / `(1)` / `- Copy` variants, consecutive video frames (`A_*` series), 7-frame roll crops, paired clean/stained samples (`defect free/N.jpg` ↔ `stain/N.jpg`), and timestamp sessions. We build filename-derived dependency groups and keep every group inside one split; chronological sequences are split 70/15/15 in time order with **2 guard frames withheld** between train→val and val→test. Remaining images use `StratifiedGroupKFold(n_splits=7, shuffle=True, random_state=42)`.

| Split strategy | Test images sharing a group with train |
|---|---:|
| Random stratified split (10 draws, mean ± std) | **23.6% ± 1.5%** |
| Our leakage-aware split | **0.0%** |

| Split | Train | Validation | Test | Guard withheld |
|---|---:|---:|---:|---:|
| Images | 2,183 | 441 | 417 | 26 |

![Leakage evidence: processed copies, clean/stained pairs, consecutive frames and roll crops](../outputs/figures/leakage_evidence.png)

> **Important caveat.** Some capture sources map almost one-to-one to labels (`single_capture` is exclusively defect-free, `A_video_sequence` contains only three defect types). We therefore treat source-wise accuracy as a shortcut check, not just a score.

## 3. Methodology

1. **Preprocess:** convert to RGB, resize once to 224×224, cache in RAM (~460 MB), ImageNet normalisation.
2. **Augment:** random resized crop (zoom 0.7–1.0, aspect ±10%) + mild colour jitter. **No flips or rotations**, because `horizontal` and `Vertical` are distinct labels.
3. **Imbalance:** inverse-frequency class weights computed on the training split only; used only in the `+ weights` runs.
4. **Train four configurations, one variable at a time:**

| # | Configuration | Backbone | Augmentation | Class weights |
|---|---|---|---|---|
| 1 | CNN baseline | SimpleCNN from scratch (~0.39 M) | no | no |
| 2 | CNN + aug + weights | same SimpleCNN | yes | yes |
| 3 | MobileNetV3 (transfer) | ImageNet MobileNetV3-Small (~1.53 M) | yes | no |
| 4 | MobileNetV3 + weights | same MobileNetV3-Small | yes | yes |

Optimisation: AdamW (`weight_decay=1e-4`), cosine schedule, batch size 32; CNN 15 epochs at `1e-3`; MobileNetV3 2 frozen-head warm-up epochs at `1e-3` followed by 10 fine-tune epochs at `1e-4`. Best checkpoint per model is selected on **validation macro-F1** only; test is evaluated once.

5. **Evaluate:** per-class precision/recall/F1, confusion matrix, source-wise accuracy, Grad-CAM (qualitative), latency, and a validation-selected reject threshold on `p(defect) = 1 − p(defect free)`.

## 4. Results

### 4.1 Model comparison

| Model | Params | Val macro-F1 | Test acc | Test bal. acc | Test macro-F1 | Defect recall | Defect-free recall |
|---|---:|---:|---:|---:|---:|---:|---:|
| CNN baseline | 0.39 M | 0.797 | 90.9% | 0.828 | 0.837 | 0.811 | 0.958 |
| CNN + aug + weights | 0.39 M | 0.740 | 85.6% | 0.767 | 0.746 | 0.749 | 0.908 |
| **MobileNetV3 (transfer)** — selected | 1.53 M | **0.845** | **94.2%** | 0.894 | **0.893** | 0.883 | 0.983 |
| MobileNetV3 + weights | 1.53 M | 0.826 | 94.0% | 0.900 | 0.888 | 0.893 | 0.958 |

**Takeaways**
- Transfer learning improves accuracy by **+4.5–5 pp** and macro-F1 by **+5–8 pp** over the from-scratch CNN.
- On the small CNN, class weighting + augmentation **hurt** (90.9% → 85.6% accuracy); with limited capacity, minority up-weighting adds too much optimisation noise. We report this negative result.
- On MobileNetV3, weighting slightly increased defect recall (0.883 → 0.893) but reduced defect-free recall (0.983 → 0.958) and macro-F1 (0.893 → 0.888), so the unweighted transfer model was selected.

### 4.2 Per-class performance (selected model, test split)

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

- Accuracy is dominated by 238 defect-free images; macro-F1 (0.893) and balanced accuracy (0.894) expose rare-class weakness.
- Rare-class test supports are only 12–16 images, so one error moves a class score by several points.
- Top confusions (true → predicted): `stain → defect free` (7), `Broken stitch → Needle mark` (5), `horizontal → Vertical` (4), `defect free → stain` (4); remaining pairs are single images.

![Counts and row-normalised confusion matrices for the final model](../outputs/figures/confusion_matrix.png)

### 4.3 Source-wise accuracy (shortcut check)

| Source | Test images | Accuracy |
|---|---:|---:|
| single_capture | 207 | 100.0% |
| paired_defectfree_stain | 67 | 83.6% |
| numbered_with_processed | 60 | 90.0% |
| A_video_sequence | 37 | 86.5% |
| defect_free_roll | 21 | 100.0% |
| timestamp_chrono | 19 | 100.0% |
| timestamp_session | 6 | 66.7% |

`single_capture` and `defect_free_roll` are exclusively defect-free in this dataset, so 100% there partly reflects source separation. Harder mixed sources (paired clean/stain, A-video, timestamp sessions) are the honest stress test.

### 4.4 Reject threshold and calibration

The threshold τ is chosen on **validation only** by minimising `10 × missed defects + 1 × false reject`. This selected **τ* = 0.06**.

| Rule on test | Defect recall | Missed defects | False reject rate | Defect precision |
|---|---:|---:|---:|---:|
| Validation-selected τ* = 0.06 | **100.0%** | 0.0% | 4.6% | 94.2% |
| Default argmax rule | 96.1% | 3.9% | 1.7% | 97.7% |

Expected calibration error (ECE) on test is **0.016**: defect probabilities are well calibrated and the operating curve has a wide flat safe region. On a real line, τ should be re-selected on that line's own labelled validation images and cost ratio.

![Threshold trade-off curves on the test split](../outputs/figures/threshold_tradeoff.png)

### 4.5 Latency

| Device | Single image | Throughput | Batch 32 per image | Throughput |
|---|---:|---:|---:|---:|
| GPU (RTX 3060 laptop) | 4.87 ms | 205 img/s | 0.19 ms | 5,393 img/s |
| CPU | 5.93 ms | 169 img/s | 3.36 ms | 297 img/s |

A 2 fps line allows 500 ms/frame, giving ~**84× headroom** even on CPU. Production bottlenecks would be camera I/O, decoding and manual review, not classifier inference.

## 5. Error analysis and Grad-CAM

- **Stain vs defect-free** errors are low-contrast illumination/surface cases; **Broken stitch vs Needle mark** are visually similar seam disruptions; **Horizontal vs Vertical** are orientation mix-ups. The full error gallery is in `outputs/figures/misclassified_examples.png`.
- **Grad-CAM** (no ground-truth masks exist, so qualitative only) shows attention on the seam/defect region for both correct predictions and the Broken-stitch → Needle-mark errors, suggesting the model learned relevant texture cues rather than only background style.

![Grad-CAM examples on correct and incorrect test images](../outputs/figures/gradcam_examples.png)

## 6. Deployment: FastAPI service and inspection dashboard

The selected checkpoint (`outputs/final_model.pt`) is served by **FastAPI** (`backend/app.py`):

- `GET /api/health` — service status, model name, device, classes, threshold.
- `POST /api/predict` — multipart image upload; returns predicted class, confidence, top-3 probabilities, `p(defect)`, PASS/REJECT decision at τ*, latency, and a base64 Grad-CAM overlay.
- Image uploads are validated (type, size ≤ 12 MB, decodable image); inference is serialised with a lock for safe Grad-CAM hooks.
- The same FastAPI app serves the built React dashboard from `frontend/dist`.

The dashboard shows the dataset audit, model comparison, per-class bars, confusions, source-wise accuracy, an interactive threshold explorer and error/Grad-CAM figures. A dedicated **Inspect fabric** studio separates the upload section, model/decision summary and inspection-result section, calling the live FastAPI model. Users can drag-and-drop, pick a file, **paste directly from the clipboard** (`Ctrl+V` or the **Paste image** button), or load one of six held-out test samples. A three-step workflow, scanning animation, confidence ring, downloadable JSON result, equal-height layout, scrollspy navigation, soft hover lifts, reveal-on-scroll animations and `prefers-reduced-motion` support make the inspection flow feel like a real line-side tool.

**Run locally:**
```bash
# backend + built UI
uvicorn backend.app:app --host 0.0.0.0 --port 8000
# open http://localhost:8000

# or dev mode with hot reload
uvicorn backend.app:app --port 8000
cd frontend && npm run dev   # Vite proxies /api to port 8000
```

## 7. Limitations and future work

1. **Small rare-class test support** (12–16 images) makes per-class metrics noisy; multi-seed / group k-fold confidence intervals are future work.
2. **Source-class correlation** means some accuracy can come from capture style; new camera/lighting setups should expect domain shift and threshold recalibration.
3. **Compilation dataset** is not a controlled multi-line benchmark.
4. **No localisation supervision**; Grad-CAM is qualitative only.
5. **Single seed** (`SEED = 42`) and one split; determinism is ensured but variance is not quantified.
6. **Inference deployment** uses a local PyTorch/FastAPI service; ONNX Runtime / TF.js in-browser inference would remove the backend dependency.

**Next steps:** quantify variance across seeds, collect or simulate target-line validation data to recalibrate τ, explore a lightweight localisation model if masks can be annotated, and optionally export ONNX for edge deployment.

## 8. Conclusion

With a leakage-aware split and an honest held-out evaluation, a compact 1.53 M-parameter MobileNetV3-Small outperforms a from-scratch CNN on every headline metric (94.2% test accuracy, 0.893 macro-F1) while running in milliseconds. A validation-selected threshold reaches 100% defect recall at 4.6% false rejects, and the FastAPI + React stack turns the experiment into a working inspection demo. The main lesson is that **careful dataset auditing and class-wise reporting matter as much as the model**: a random split would have inflated every score by hiding near-duplicate leakage.

## Appendix — reproduction and files

- **Notebook:** `notebook/Fabric_Defect_Detection.ipynb` — executed, 31 cells, deterministic `SEED = 42`; downloads the Kaggle dataset automatically in Colab if absent.
- **Artifacts:** `outputs/results_summary.json`/`.md`, `splits.csv`, `test_predictions.csv`, `per_class_metrics.csv`, `source_accuracy.csv`, `threshold_analysis.json`, `timings.json`, figures in `outputs/figures/`, checkpoint `outputs/final_model.pt`.
- **Backend:** `backend/app.py`, `backend/requirements.txt`.
- **Frontend:** `frontend/src/App.jsx`, `frontend/src/styles.css`, built into `frontend/dist`.
- **Deeper notes:** `docs/DATASET_ANALYSIS.md`, `docs/SOLUTION_DESIGN.md`, `docs/VIVA_NOTES.md`.
