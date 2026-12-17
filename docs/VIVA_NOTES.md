# Viva Notes

Compact answers to likely questions, plus the numbers worth memorising.

## One-minute pitch

> We built a fabric-defect classifier on a messy 3,067-image Kaggle dataset with nine classes. The first finding was that the data leaks: it contains processed copies, clean/stained pairs, video frames and timestamp sessions, so a random split puts near-duplicates on both sides. We built a filename-driven, leakage-aware split with chronological guard bands; an audit shows a random split leaks about 24% of test images while ours leaks 0%. We then compared a from-scratch CNN with a lightweight ImageNet-pretrained MobileNetV3-Small, changing one factor at a time. The transfer model won on validation macro-F1 and reached 94.2% test accuracy, macro-F1 0.893 and 100% defect recall at a validation-selected threshold of 0.06, with 5.9 ms per image on CPU — far faster than a 2 fps line. We also expose per-class metrics, source-wise accuracy, confusions, Grad-CAM, an interactive threshold explorer, and a live FastAPI-backed inspection panel that scores uploaded fabric images and returns a Grad-CAM overlay.

Numbers to remember:

- 3,067 images, 9 classes, 54% defect-free.
- Split: 2,183 / 441 / 417 test, 26 guard frames; random leak 23.6% ± 1.5% vs ours 0.0%.
- Final: MobileNetV3-Small, 1.53 M params, val macro-F1 0.845, test acc 94.2%, test macro-F1 0.893, balanced acc 0.894.
- CNN baseline: 0.39 M params, test acc 90.9%, macro-F1 0.837.
- Threshold: τ* = 0.06 on validation (10:1 FN:FP), test defect recall 100%, false reject rate 4.6%, precision 94.2%; argmax recall 96.1%, FRR 1.7%; ECE 0.016.
- Latency: GPU 4.87 ms single; CPU 5.93 ms single (169 img/s), 3.36 ms/img batch 32; 2 fps line = 500 ms/frame.
- Top confusions: stain→defect-free (7), Broken stitch→Needle mark (5), horizontal→Vertical (4), defect-free→stain (4).

## Dataset and leakage

**Q: Why not just use a random train/test split?**
A: Because the dataset has near-duplicates: 17 exact-MD5 groups (34 images), `_processed` copies, `(1)`/`- Copy` variants, consecutive video frames, 7-frame roll crops, paired clean/stained samples and timestamp sessions. A random split puts siblings on both sides, so test measures memorisation. Our audit over 10 random splits shows 23.6% ± 1.5% of test images share a leakage group with train; our grouped/chronological split gives 0.0%.

**Q: How exactly do you define a group?**
A: Filename rules: `paired_N` for numbered defect-free/stain pairs; `num_<class>_N` for numbered `_processed` families; `df_roll_<prefix>` for roll crops; `exp_<base>` for Vertical copies; unique groups for hash-named captures. Separately, `A_*` frame series and timestamp sessions chained at ≤300 s gaps (sessions ≥10 frames) are chronological sequences.

**Q: How do you split sequences without leakage?**
A: Sort each sequence by frame index/timestamp, take 70% train / 15% validation / 15% test, and withhold 2 guard frames between train→val and val→test. Guard frames are excluded from all splits (26 images total), never assigned, so adjacent frames never cross splits.

**Q: Why use `StratifiedGroupKFold`?**
A: For non-sequence images we need both class balance across splits and the constraint that a leakage group stays in one split. We run 7 folds (seed 42), use folds 0–4 as train, fold 5 validation, fold 6 test.

**Q: What is the source-wise accuracy warning?**
A: `single_capture` (1,453 hash-named strips) is exclusively defect-free and scores 100%; `defect_free_roll` is also defect-free-only; `A_video_sequence` contains only three defect types. So some accuracy can come from recognising capture style rather than the defect. That's why we report source-wise accuracy: harder mixed sources (paired clean/stain 83.6%, A-video 86.5%, timestamp sessions 66.7%) are the honest stress test.

**Q: Is `defect free/25.jpg` vs `stain/25.jpg` leakage or legitimate?**
A: It is a paired sample: the same fabric before and after staining. It is legitimate to train/test on stains, but the pair must stay in one split, otherwise the model sees the exact clean background at test and can match the sample rather than the stain. We group them as `paired_N`.

**Q: Why are horizontal vs Vertical separate classes, and how does that affect augmentation?**
A: The defects are line/orientation-specific, so a flip or 90° rotation would change the label. Therefore augmentation is restricted to random resized crop (zoom 0.7–1.0, aspect ±10%) and mild colour jitter only — no flips, no rotations.

## Model and training

**Q: Why compare these four configurations?**
A: To change one variable at a time: (1) CNN baseline, (2) CNN + augmentation + class weights, (3) MobileNetV3 transfer with augmentation, (4) MobileNetV3 + class weights. This isolates the effect of pretraining, augmentation/imbalance and weighting.

**Q: Why did class weighting hurt the CNN?**
A: With only 0.39 M parameters and no pretraining, inverse-frequency weights on rare classes (some <4% of training data) bias the loss and add optimisation noise; test accuracy dropped 90.9% → 85.6% and macro-F1 0.837 → 0.746. On the stronger MobileNetV3 it only shifted the trade-off slightly toward defect recall (0.883 → 0.893) and lowered defect-free recall (0.983 → 0.958), leaving macro-F1 slightly lower (0.893 → 0.888).

**Q: Why was MobileNetV3-Small chosen over a bigger model?**
A: It gives 94.2% accuracy with only 1.53 M parameters and ~5 ms CPU single-image latency, leaving huge headroom for a 2 fps line. The project goal is minimal, high-value, edge-deployable; larger backbones (ResNet50, EfficientNet-B0+) are a natural extension if accuracy plateaus.

**Q: What was the training recipe?**
A: AdamW, weight decay 1e-4, cosine LR, batch 32. CNN: 15 epochs at 1e-3. MobileNetV3: 2 epochs frozen-backbone head warm-up at 1e-3, then 10 epochs fine-tune at 1e-4. Best checkpoint per model is restored on validation macro-F1; test is evaluated once. Seed is set for Python/NumPy/torch.

**Q: Why select on validation macro-F1 rather than accuracy?**
A: Accuracy is dominated by 54% defect-free images; macro-F1 weights all nine classes equally and better reflects rare-defect performance. Final test is never used for selection.

**Q: Is 12–16 test images per rare class enough?**
A: No, it is noisy: one image moves a rare-class recall by ~0.06–0.08. We report that limitation explicitly; macro-F1/balanced accuracy and confusion pairs are more informative than a single class score, and multi-seed or k-fold confidence intervals are future work.

## Metrics and errors

**Q: Interpret the final model's performance.**
A: Test accuracy 94.2%, balanced accuracy 0.894, macro-F1 0.893, weighted-F1 0.942. Rare-class performance is the weak spot: Broken stitch recall 0.615 and horizontal recall 0.750; the model is strong on stain (F1 0.901), hole (0.944), lines (0.941), Pinched fabric (1.000, n=12) and defect-free (0.977).

**Q: What are the top errors and why?**
A: `stain→defect free` (7), `Broken stitch→Needle mark` (5), `horizontal→Vertical` (4), `defect free→stain` (4). Stain vs clean is low-contrast illumination-sensitive; Broken stitch vs Needle mark are visually similar seam disruptions; horizontal vs vertical is an orientation mix-up. Grad-CAM error examples attend to the seam. Remaining errors are single images (hole↔horizontal, Vertical↔hole, hole↔lines).

**Q: What is Grad-CAM and why only qualitative?**
A: Gradient-weighted class activation mapping: gradients of the predicted class w.r.t. the last conv feature maps are averaged to weight the activation maps, producing a coarse heatmap. It shows where the model looks. There are no bbox/mask annotations, so IoU/mAP cannot be computed; we use it only as a qualitative sanity check.

**Q: What is ECE?**
A: Expected calibration error: bins predicted confidence and compares average confidence with empirical accuracy, weighted by bin size. Test ECE = 0.016, meaning the probabilities are well calibrated; that is why the defect/normal probability curve is steep and the threshold plateau is wide.

## Threshold and deployment

**Q: How do you choose the reject threshold?**
A: Compute `p_defect = 1 − p(defect free)`, then minimise expected cost on the validation set: `10 × FN + 1 × FP`. That selects τ* = 0.06. On test it yields 100% defect recall (0 missed), 4.6% false rejects, 94.2% defect precision. The default argmax rule gives 96.1% recall, 1.7% false rejects, 97.7% precision.

**Q: Why is τ* = 0.06 so low? Should it not be 0.5?**
A: A 9-class argmax prediction of "defect" corresponds roughly to p_defect ≥ 0.5, but with class probabilities explicit, the optimal reject point depends on the cost ratio and calibration. With a 10:1 penalty for missing defects, the validation-selected threshold moves down the curve to catch all defects; the calibrated probabilities separate defects from clean well, giving a flat safe region. On a new line, re-select τ on that line's labelled validation images and its real cost ratio.

**Q: What do the latency numbers imply?**
A: On CPU, 5.93 ms per image single (169 img/s) and 3.36 ms/img at batch 32; on GPU 4.87 ms single. A 2 fps line needs 500 ms/frame, so there is ~84× headroom even on CPU. Real bottlenecks will be camera I/O, decoding and manual review of false rejects.

**Q: What is the dashboard and how does live inference work?**
A: A Vite+React dashboard reading `outputs/results_summary.json` and figures (model comparison, per-class bars, confusions, source accuracy, interactive threshold slider, Grad-CAM), plus a live inspection panel. FastAPI (`backend/app.py`) loads `outputs/final_model.pt`, validates the uploaded image, runs the same preprocessing as the notebook, returns class probabilities, PASS/REJECT at τ*, latency and a Grad-CAM overlay; the same service serves the built UI. The backend dependency is the current limitation — ONNX/TF.js browser inference is optional future work.

## Broader / critique questions

**Q: What are the main limitations?**
A: (1) dataset heterogeneity and source-class correlation can inflate some scores; (2) tiny test support for rare classes; (3) no localisation labels, so Grad-CAM is qualitative; (4) one seed/single split, no confidence intervals; (5) live inference needs a local PyTorch/FastAPI service. We report a negative result too (weighting hurt the small CNN) rather than cherry-picking.

**Q: If you had two more weeks, what would you do?**
A: Re-run the final notebook in Colab and package screenshots; optionally export ONNX for in-browser inference, run multi-seed / group k-fold evaluation for confidence intervals, collect or simulate a target-line validation set to recalibrate τ, try a larger backbone or two-stage pipeline if masks become available, and analyse more processed/dark frames for robustness.

**Q: How would you present this demo?**
A: 1) Show dataset crosstab + leakage evidence figure and audit numbers; 2) show four-model comparison table; 3) open dashboard on per-class bars and source-wise accuracy; 4) move threshold slider to show recall vs false rejects; 5) show Grad-CAM error examples; 6) finish with limitations and next iteration.
