# Dataset Analysis

Source: Kaggle `ziya07/multi-class-fabric-defect-detection-dataset` (CC0). Local copy under `data/Dataset/` (not tracked in git). All numbers below are computed by the notebook (`notebook/Fabric_Defect_Detection.ipynb`) and saved in `outputs/`.

## 1. Basics

- **3,067 images**, **9 classes**, strongly imbalanced:

| Class | Images | Share |
|---|---:|---:|
| defect free | 1,666 | 54.3% |
| stain | 398 | 13.0% |
| hole | 281 | 9.2% |
| lines | 157 | 5.1% |
| horizontal | 136 | 4.4% |
| Broken stitch | 112 | 3.7% |
| Needle mark | 108 | 3.5% |
| Pinched fabric | 108 | 3.5% |
| Vertical | 101 | 3.3% |

- **No bounding boxes or masks** — this is a classification dataset only.
- Resolutions and styles vary widely by class: for example `Broken stitch`/`Needle mark`/`Pinched fabric` are mostly 224×224 close-ups, `Vertical`/`hole`/`horizontal` ~640×360, `lines` ~1280×720, `stain` ~1984×1488, and `defect free` includes large ~2446×1000 images. Colour modes are mixed (RGB and greyscale converted to RGB for training).
- The folder is a **merge of at least five capture setups**, not one controlled line: monitor/phone photos, video sequences, automated roll crops, hash-named single captures and clean/stained sample pairs.

## 2. Why a random split is invalid here

The notebook audits five near-duplicate leakage mechanisms and saves visual evidence in `outputs/figures/leakage_evidence.png`:

1. **Exact duplicates**: 17 MD5 groups covering 34 images; no group spans two classes, but a random split can still put copies on both sides.
2. **Derived variants**: names such as `base.jpg`, `base_processed.jpg`, `base_processed (k).jpg`, `name (1).jpg`, `name - Copy.jpg` are processed versions of one photograph (mostly `Vertical`, `Vertical`/`hole`/`horizontal` numbered families).
3. **Consecutive video frames**: `A_02_001.jpg` … `A_02_...` (Also `A_08_`, `A_03_`) are adjacent frames of the same fabric; rollout crops `defect free/0001_000_00.png` … are 7-frame roll sequences.
4. **Paired clean/stained samples**: numbered `defect free/N.jpg` and `stain/N.jpg` are the same physical sample before and after staining. This is a hard but legitimate pair: it must stay in one split, otherwise the model memorises the sample instead of the stain.
5. **Timestamp sessions**: `line_YYYY-MM-DD HH_MM_SS` and `YYYYMMDD_HHMMSS` files form capture sessions; long sessions (≥10 frames, 300 s gap chaining), including cross-class holes/lines captures, are chronological sequences.

A quick source × class crosstab shows how strongly source and label are entangled:

| Source | Broken stitch | Needle mark | Pinched fabric | Vertical | defect free | hole | horizontal | lines | stain |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A_video_sequence | 112 | 108 | 108 | 0 | 0 | 0 | 0 | 0 | 0 |
| defect_free_roll | 0 | 0 | 0 | 0 | 141 | 0 | 0 | 0 | 0 |
| exp_copies | 0 | 0 | 0 | 9 | 0 | 0 | 0 | 0 | 0 |
| numbered_with_processed | 0 | 0 | 0 | 92 | 0 | 184 | 136 | 0 | 0 |
| paired_defectfree_stain | 0 | 0 | 0 | 0 | 72 | 0 | 0 | 0 | 398 |
| single_capture | 0 | 0 | 0 | 0 | 1453 | 0 | 0 | 0 | 0 |
| timestamp_chrono | 0 | 0 | 0 | 0 | 0 | 80 | 0 | 129 | 0 |
| timestamp_session | 0 | 0 | 0 | 0 | 0 | 17 | 0 | 28 | 0 |

**Consequence:** results must be read alongside the source-wise breakdown. In particular, `single_capture` (1,453 hash-named strips) is exclusively defect-free; any evaluation mix containing it makes the task partly a source-detection problem. The leakage-aware split keeps sources/groups intact, and the report treats source-wise accuracy as a shortcut warning rather than a victory.

## 3. Leakage-aware split design

Implemented in notebook section 3 and saved to `outputs/splits.csv`.

Rules:
- **Independent groups** from filenames:
  - `paired_N` for numbered `defect free`/`stain` pairs;
  - `num_<class>_N` for numbered `Vertical`/`hole`/`horizontal` and `_processed` derivatives;
  - `df_roll_<prefix>` for roll crops;
  - `exp_<base>` for `Vertical/exp*` copies;
  - each hash-named single capture is its own group.
- **Chronological sequences** (all `A_*` frame series and timestamp sessions with ≥10 frames chained at ≤300 s gaps, including cross-class sessions): sorted by frame index/time and split **70% train / 15% validation / 15% test** with **2 guard frames withheld** between train→val and val→test (guard images are excluded entirely, not assigned).
- **Remaining non-sequence images**: `StratifiedGroupKFold(n_splits=7, shuffle=True, random_state=42)`, grouped by dependency group; folds 0–4 train, fold 5 validation, fold 6 test. This keeps every leakage group and every exact MD5 duplicate entirely within one split.

Result:

| Split | Images |
|---|---:|
| train | 2,183 |
| validation | 441 |
| test | 417 |
| guard withheld | 26 |
| total | 3,067 |

Class × split:

| Class | Train | Val | Test | Guard |
|---|---:|---:|---:|---:|
| Broken stitch | 78 | 17 | 13 | 4 |
| Needle mark | 76 | 16 | 12 | 4 |
| Pinched fabric | 76 | 16 | 12 | 4 |
| Vertical | 71 | 14 | 16 | 0 |
| defect free | 1,190 | 238 | 238 | 0 |
| hole | 200 | 39 | 36 | 6 |
| horizontal | 100 | 20 | 16 | 0 |
| lines | 107 | 25 | 17 | 8 |
| stain | 285 | 56 | 57 | 0 |

Integrity checks asserted in the notebook:
- no non-chronological group spans more than one split;
- no exact MD5 duplicate spans splits;
- chronological order is monotonic inside every sequence.

### Quantified leakage audit

Ten random stratified splits (same overall split ratios, ignoring group structure) were compared with our split:

| Split strategy | Test images whose group appears in train (mean ± std) |
|---|---:|
| Random stratified split | **23.6% ± 1.5%** |
| Our leakage-aware split | **0.0%** |

In one random-split draw (seed 93), leaked test images came from `numbered_with_processed` (58), `defect_free_roll` (16), `paired_defectfree_stain` (11), `timestamp_session` (5) and `exp_copies` (3). This is the core reason reported accuracies here are lower but more trustworthy than a naive split.

## 4. Preprocessing and augmentation

- All images converted to RGB, resized **once** to 224×224 and cached in RAM (~462 MB as `uint8`, 3,067 × 224 × 224 × 3) for fast epochs.
- ImageNet mean/std normalisation shared by both model families.
- Training augmentation is **orientation-preserving only**: `RandomResizedCrop(224, scale=(0.7, 1.0), ratio=(0.9, 1.1))` + mild `ColorJitter(0.2, 0.2, 0.1, 0.02)`. No flips or rotations because `horizontal` vs `Vertical` is an explicit label axis and rotation/flip would corrupt labels.
- Class imbalance: class weights are computed from the **training split only** (`n / (K × count)`) and used only in the two `+ weights` configurations; the selected model uses unweighted cross-entropy.

## 5. Dataset risks to mention in the report

1. **Source-class correlation** can inflate scores on some sources and hurt transfer to a new camera/line; per-source accuracy must be reported.
2. **Small rare-class test support** (12–16 images) gives high variance per-class; treat single-split class metrics as indicative, and lean on macro-F1/balanced accuracy plus confusion pairs.
3. **Derived/processed variants** may include harsh thresholded images (`_processed` copies) that test robustness in odd ways.
4. **No localisation labels**, so Grad-CAM is qualitative only.
5. **Heterogeneous dataset provenance**: results demonstrate methodology on this compilation, not a certified plant-wide benchmark.
