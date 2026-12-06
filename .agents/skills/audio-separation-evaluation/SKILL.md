---
name: audio-separation-evaluation
description: "Use when designing or running singing-voice-separation experiments: dataset and split manifests, train/validation/test hygiene, SDR/SIR/SAR or SI-SDR evaluation, runtime and memory measurement, seeds, listening checks, and ensuring reported numbers are reproducible and not fabricated."
---

# Audio separation evaluation

Load this skill for any experiment that produces separation quality, speed, or
stability numbers. The RPCA algorithm is covered by `rpca-svs`; SVD backends by
`numerical-svd`; formal claims by `lean-verification`.

Reference paper: DOI 10.3390/s23063015. Dataset sizes, licences, split details,
and metric settings marked `[verify]` must be confirmed from the dataset card,
licence, or metric source before being written into the report.

## Trigger conditions

- Selecting a dataset or creating a train/validation/test split.
- Implementing or changing SDR, SIR, SAR, SI-SDR, or another metric.
- Running a benchmark or hyperparameter sweep.
- Reporting runtime, real-time factor, or memory.
- Preparing result tables, figures, or listening examples.
- Reproducing or checking someone else's reported score.

## Non-negotiables

- Never invent, estimate, or "round up" a result. Missing numbers are
  `<TBD>` or absent, never plausible placeholders.
- Never tune on the test split. The final test set is touched once per final
  method/configuration, with the manifest frozen beforehand.
- Never compare scores produced with different datasets, reference stems,
  window lengths, metric implementations, or normalization without saying so.
- Keep raw per-track outputs and logs; summaries must be derived from them.
- Report every seed and every failed run that was part of the planned sweep.

## Datasets and splits

Common choices; confirm details and licences before use:

| Dataset | Typical use | Verify before use |
| --- | --- | --- |
| MUSDB18 | 150 four-stem tracks, official 100 train / 50 test split | exact version, licence, sample rate, stem definitions `[verify]` |
| MUSDB18-HQ | Uncompressed variant of MUSDB18 | same split and licence terms `[verify]` |
| DSD100 | 100 four-stem songs, 50 train / 50 test | split, licence, sample rate `[verify]` |
| MIR-1K | Vocal/accompaniment clips, often used for singing-voice work | clip count, singer/song grouping, sample rate, licence `[verify]` |
| MedleyDB | Multitrack recordings with varied instruments | subset selection, stem availability, licence `[verify]` |

Do not mix datasets in one primary score without a clear per-dataset table.
Do not assume a dataset is mono, 44.1 kHz, or four-stem without checking.

Split hygiene:

- Use the official test split as test. Carve validation from the official
  training data, or use a documented development split. Never move test tracks
  into training/validation.
- Split by track/song, not by chunk or frame. Chunks from one track must not
  appear in two splits.
- Freeze a test manifest before running final experiments: track IDs,
  checksums, sample rate, duration, and reference paths. Changing the manifest
  changes the experiment.
- For unsupervised RPCA, use validation only for hyperparameters (lambda,
  weights, mask power, SVD rank/tolerance). Test remains untouched.
- Check for duplicate recordings, reuploads, or augmented variants across
  splits. Check that pretrained models or downloaded features were not trained
  on the test set. `[verify]`
- If using a subset, sample it with a recorded seed and record inclusion
  criteria. Do not select the subset by observed score.

Reference construction:

- Vocal reference = vocal stem.
- Accompaniment reference = sum of the remaining stems (e.g. drums + bass +
  other), with the same channel/sample-rate policy as the mixture.
- Mixture = sum of all stems, or the dataset's official mixture if defined.
  Document which. Do not use a different mixture formula for different methods.
- Fix downmixing, resampling, and channel handling once for all methods.
  Normalization, if any, must be identical across methods and documented.

## Metrics

Choose metrics before looking at test results and record the implementation and
settings.

- **SDR** (signal-to-distortion ratio): higher is better. BSSEval/museval SDR is
  a windowed, filtered/projection-based measure, not raw SNR. Do not compare
  across implementations, window/hop settings, or filtering policies.
- **SIR** (source-to-interference ratio) and **SAR** (source-to-artifacts
  ratio): report if the implementation defines them unambiguously. Decompose
  errors consistently; check the library version.
- **SI-SDR**: scale-invariant variant; state the zero-mean/alignment convention
  and that it is not the same as BSSEval SDR.
- **Accompaniment metrics**: evaluate the accompaniment estimate against the
  accompaniment reference as well. Vocal-only scores can hide damage.
- **Baselines**: at minimum an unweighted RPCA / plain low-rank baseline and,
  where feasible, an oracle mask (e.g. ideal ratio mask) as an upper reference.
  Use identical STFT, masks (where applicable), and evaluation code.

Metric protocol:

1. Freeze the metric code/version and its parameters (window length, hop,
   filtering, sample rate, channel handling).
2. Compute per-track/per-chunk values first; aggregate only afterwards.
3. Report the number of tracks, aggregation (mean vs median), and spread.
   Prefer median plus 95% bootstrap confidence interval over tracks; also
   report mean if the convention requires it.
4. If comparing methods, use paired differences on the same tracks and report
   the paired interval, not just two independent means.
5. Do not claim statistical significance from overlapping error bars or from a
   single seed.
6. State clearly whether scores are on validation or test.

Metrics can reward artifacts or ignore perceptual quality. Pair objective
scores with listening checks; do not present SDR alone as a perceptual verdict.

## Runtime, memory, and stability

Measure the whole pipeline, and also the decomposition alone:

- wall-clock preprocessing (STFT), RPCA/IALM, SVD backend, mask, ISTFT;
- real-time factor `RTF = processing_seconds / audio_seconds` (define whether
  multi-channel durations are summed);
- peak memory (process-level `ru_maxrss` and/or a documented profiler);
- CPU/GPU model, thread counts (`OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`,
  `MKL_NUM_THREADS`), BLAS backend, dtype;
- warm-up and number of repetitions; report median and spread, not a single
  best run;
- batch size and number of tracks; include I/O if it is part of the claim;
- for numerical stability: failures, non-convergence, NaNs, iteration caps,
  and fallbacks per track. These are results, not noise to hide.

Report speedups only at comparable quality/rank/tolerance and on the same
hardware. See `numerical-svd` for SVD benchmark fairness.

## Seeds and reproducibility

Record in every run manifest:

```text
git commit, dirty flag, branch
dataset name/version/licence, split manifest, track checksums
sample rate, channels, duration, STFT parameters
lambda, weights, mask formula, SVD backend/rank/oversampling/power/tolerance
seeds for sampling, randomized SVD, subset selection, augmentation
software versions (Python, NumPy/SciPy, librosa, museval, BLAS), hardware
exact command, output directory, timestamp
```

Use at least 3 seeds for randomized components and report all of them (or all
planned seeds, including failures). For deterministic RPCA, one run may suffice
but state that it is deterministic and test it. Store machine-readable raw
results (`JSON`/`CSV`), not only the final table.

## Result artifacts and no fabrication

Required layout (adapt names, keep the fields):

```text
artifacts/<experiment-id>/    raw, ignored by git (audio, predictions, per-track JSON)
├── logs/                    stdout/stderr, convergence logs
experiments/<experiment-id>/ committed compact evidence
├── manifest.json            run configuration, hashes, seeds, environment
├── metrics_per_track.json   per-track/chunk metric values
├── metrics_summary.json     aggregates and confidence intervals
└── README.md                what was run, what failed, how to reproduce
```

Link each committed summary to its raw artifact path and checksum. Do not
commit large audio or prediction trees; do not leave a reported number
reachable only from an ignored local directory.

Checklist before any number enters the report or slides:

- The number comes from a stored artifact, not memory or a manual estimate.
- The generating command is recorded and has been rerun successfully.
- The split is the frozen one; no test tuning occurred.
- The metric implementation and settings match the stated caption.
- All seeds/runs are accounted for; exclusions have a stated, pre-specified
  reason.
- Percentages and deltas are computed from the same baseline and aggregation.
- Rounded values are consistent across report, slides, and tables.
- Negative or inconclusive results are reported, not deleted.

## Listening checks

- Select a fixed, recorded subset (e.g. 10-20 excerpts across styles and
  difficulty) before scoring; do not cherry-pick only good examples.
- Listen with headphones in a quiet environment. Note vocal bleed, musical
  noise, dropouts, pitch/phase artifacts, and accompaniment damage.
- Blind the method labels where practical. Two listeners are better than one;
  record disagreements.
- Listening is qualitative evidence. Do not convert it into an invented numeric
  score or claim statistical significance from a few examples.
- Keep excerpts or checksums and the selection seed. Respect dataset licences
  when sharing audio.

## Workflow

Use this sequence for every experiment; skip a step only with a recorded reason.

1. Smoke test on one short track: shapes, finite output, roundtrip, RTF.
2. Validation sweep for `lambda`, weights, mask power, SVD rank/tolerance.
3. Freeze choices and the test manifest.
4. Run baselines and the proposed method with the planned seeds.
5. Compute per-track metrics, aggregates, and paired comparisons from raw files.
6. Listening check on the fixed subset.
7. Update report/slides from the generated summary; log the experiment ID.

## Outputs

- Dataset and split manifest with hashes, licence notes, and frozen test list.
- Run manifest with all parameters, seeds, versions, hardware, and command.
- Per-track raw metrics plus a documented aggregate with uncertainty.
- Runtime/memory table with hardware and thread settings.
- Failure/non-convergence/fallback counts.
- Listening notes and the selected excerpt list.
- Reproducible result directory and a summary suitable for the report.

## Definition of done

- Dataset licence and split are verified or explicitly `[verify]`.
- Test tracks were never used for tuning; the manifest is frozen.
- Metric implementation/version/settings are documented and applied uniformly.
- Per-track results and raw logs exist; aggregates are derived, not hand-typed.
- Committed summaries link to the raw artifact path/checksum; ignored local
  outputs are not the only copy of a reported number.
- All planned seeds and failures are reported.
- Runtime/memory claims include hardware, threads, repeats, and accuracy context.
- Listening checks used a pre-selected subset and are reported as qualitative.
- Every number in the report/slides traces to an artifact; no fabricated values.
