# Automated Textile Fabric Defect Detection System

**Project 9 — ANN course deliverable**

| Member | ID |
|---|---|
| Muhammad Arham Tahir | FA23-BAI-027 |
| Muhammad Bilal | FA23-BAI-029 |
| Syed Ashtar Ali Zaidi | FA23-BAI-049 |

A leakage-aware, class-imbalanced image-classification study on 3,067 real production-line fabric images from the Kaggle dataset [`ziya07/multi-class-fabric-defect-detection-dataset`](https://www.kaggle.com/datasets/ziya07/multi-class-fabric-defect-detection-dataset) (CC0), comparing a from-scratch CNN against a lightweight transfer-learning model, with class-wise error analysis, Grad-CAM, latency measurement, a validation-selected inspection threshold, and a live FastAPI + React inspection demo.

**Report:** [`docs/REPORT.pdf`](docs/REPORT.pdf) (theme-matched, 8 pages) · [`docs/REPORT.md`](docs/REPORT.md) (Markdown source) · [`docs/REPORT.docx`](docs/REPORT.docx) (editable source).

## Headline results

| Model | Params | Val macro-F1 | Test accuracy | Test macro-F1 | Defect recall | Defect-free recall |
|---|---|---|---|---|---|---|
| CNN baseline | 0.39 M | 0.797 | 90.9% | 0.837 | 0.811 | 0.958 |
| CNN + aug + weights | 0.39 M | 0.740 | 85.6% | 0.746 | 0.749 | 0.908 |
| **MobileNetV3 (transfer)** — selected | 1.53 M | **0.845** | **94.2%** | **0.893** | 0.883 | 0.983 |
| MobileNetV3 + weights | 1.53 M | 0.826 | 94.0% | 0.888 | 0.893 | 0.958 |

Other key numbers from the seeded run (`SEED = 42`):

- Leakage audit: random stratified split leaks **23.6% ± 1.5%** of test images into train groups; our grouped/chronological split leaks **0.0%**.
- Split: 2,183 train / 441 validation / 417 test / 26 guard frames withheld.
- Threshold: validation-selected τ* = **0.06** (10:1 missed-defect-to-false-reject cost) gives **100% defect recall** and **4.6% false rejects** on test, versus 96.1% / 1.7% for argmax; ECE = 0.016.
- Latency single image: **4.87 ms GPU** (205 img/s), **5.93 ms CPU** (169 img/s) — ~84× headroom over a 2 fps line.

## What is in this repository

```
notebook/Fabric_Defect_Detection.ipynb   Main Colab-ready notebook (executed, outputs embedded)
outputs/                                 Results, figures, splits, predictions, final_model.pt
backend/                                 FastAPI inference service (health + predict + Grad-CAM)
frontend/                                React/Vite results dashboard and live inspection UI
docs/REPORT.pdf                          Theme-matched project report (PDF, generated with LibreOffice)
docs/REPORT.md / docs/REPORT.docx        Report Markdown and editable themed DOCX source
scripts/build_themed_report.py           Builds the themed DOCX and converts it to PDF
docs/assets/inspect_studio.png           Studio screenshot embedded in the report
docs/DATASET_ANALYSIS.md                 Dataset audit, leakage mechanisms, split design
docs/SOLUTION_DESIGN.md                  Pipeline, experiments, results, limitations, next iteration
docs/VIVA_NOTES.md                       One-minute pitch, likely viva questions and answers
data/Dataset/                            Extracted Kaggle dataset (ignored by git)
```

## Reproducing the notebook

**Option A — Google Colab (recommended):**
1. Upload `notebook/Fabric_Defect_Detection.ipynb` to Colab and select a GPU runtime.
2. `Runtime → Run all`. The notebook downloads the Kaggle dataset automatically (no credentials needed; CC0) if `data/Dataset` is absent.
3. Running time is about 6 minutes on a T4-class GPU. All `outputs/` artifacts and figures are regenerated deterministically with `SEED = 42`.

**Option B — Local environment:**
```bash
python -m venv .venv
source .venv/bin/activate
pip install torch torchvision scikit-learn pandas matplotlib seaborn pillow jupyter ipykernel
python -m ipykernel install --user --name fabric --display-name "Python (fabric)"
jupyter nbconvert --to notebook --execute --inplace \
  --ExecutePreprocessor.kernel_name=fabric \
  --ExecutePreprocessor.timeout=-1 notebook/Fabric_Defect_Detection.ipynb
```
If you prefer to download the data manually:
```bash
mkdir -p data && cd data
curl -L -o fabric.zip https://www.kaggle.com/api/v1/datasets/download/ziya07/multi-class-fabric-defect-detection-dataset
unzip fabric.zip -d Dataset
```
Expected layout: `data/Dataset/<class name>/*.jpg|png` for the nine classes.

## Live inspection demo (FastAPI + React)

The FastAPI service (`backend/app.py`) loads the exact final MobileNetV3-Small checkpoint and serves:

- `GET /api/health` — model, device, classes and validation-selected threshold.
- `POST /api/predict` — upload an image; returns predicted class, confidence, top-3, defect probability, PASS/REJECT decision, latency and a Grad-CAM overlay.

The same service serves the built React dashboard (`frontend/dist`), including the dataset audit, model comparison, scrollspy navigation, animated threshold explorer, and a dedicated **Inspect fabric** studio. The studio has a three-step workflow, separate upload and result sections, model/decision card, drag-and-drop or file picker, **direct clipboard paste** (`Ctrl+V` or the Paste image button), six held-out sample images, a scanning animation while inference runs, a confidence ring, PASS/REJECT verdict, top-3 probabilities, Grad-CAM and downloadable JSON result. The studio layout is equal-height and responsive, with reduced-motion support.

```bash
# install backend deps if needed
pip install -r backend/requirements.txt

# option A: backend + built dashboard
uvicorn backend.app:app --host 0.0.0.0 --port 8000   # open http://localhost:8000

# option B: dev mode with hot reload
uvicorn backend.app:app --port 8000
cd frontend && npm install && npm run dev             # http://localhost:5173 (Vite proxies /api)
```

`npm run build` in `frontend/` produces the static bundle served by FastAPI.

### Rebuilding the themed PDF report

The PDF report uses the same palette and visual language as the inspection dashboard (`#0F766E` teal, `#0F172A` ink, soft slate surfaces). It is generated as a styled DOCX with `python-docx` and converted to A4 PDF by LibreOffice:

```bash
pip install python-docx
python scripts/build_themed_report.py     # writes docs/REPORT.docx and docs/REPORT.pdf
```

## Key design decisions

1. **The dataset is not one clean capture setup.** Filenames and hashes reveal processed copies, clean/stained pairs, consecutive video frames, roll crops and timestamp sessions. Metadata-driven grouping plus chronological 70/15/15 splits with 2-frame guard bands prevents near-duplicate leakage.
2. **Augmentation is orientation-preserving only.** Flipping or rotating would change `horizontal`/`Vertical` labels, so only crop/zoom and mild colour jitter are used.
3. **Compare one variable at a time.** Four configs isolate transfer learning, augmentation and class weighting. The final model is chosen on validation macro-F1 only; test is evaluated once.
4. **Accuracy is not enough.** Per-class precision/recall/F1, confusion pairs, source-wise accuracy and a defect/normal threshold analysis expose behaviour that the 94.2% headline hides.
5. **No fake localisation claims.** The dataset has no bounding boxes or masks, so Grad-CAM is presented as qualitative evidence only.

## Limitations

- Small test support for rare defects (12–16 test images per rare class) makes per-class scores noisy; one image moves a class by several points.
- Capture source is strongly class-correlated in this compilation (`single_capture` is exclusively defect-free, `A_video_sequence` only contains three defect types), so source shortcuts remain a risk on truly unseen capture setups.
- Only classification is supervised; defect localisation is qualitative.
- The dataset is a heterogeneous compilation rather than a controlled multi-line benchmark.

## Next steps

- Re-run the notebook in Colab, import the final executed version and screenshots for submission.
- Optional: export the checkpoint to ONNX/TF.js for in-browser inference without a backend, and collect target-line validation data for deployment recalibration.
- Optional stretch: multi-seed confidence intervals and a lightweight localisation model if masks become available.
# Automated-Textile-Fabric-Defect-Detection-System
