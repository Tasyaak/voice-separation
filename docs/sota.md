# State of the Art — Singing Voice Separation

Last verified: 2026-12-13
Owner: project team (K maintains this file)
Scope: vocals-vs-accompaniment (V/A) and 4-stem music source separation
(MSS) systems relevant to weighted-RPCA SVS.
Our baseline: Li, Hu & Wang (2023), DOI
[10.3390/s23063015](https://doi.org/10.3390/s23063015).
Metric policy: every row carries metric name, metric version, window, and
aggregation. Reported values and our measurements are never merged into one
number.

This is a living document. Add rows only with a source location (table, figure,
abstract, or official docs) and a URL. Never digitize a bar chart into a
number. See `docs/third-party-runs.md` for executable probes and
`docs/datasets.md` for storage and licence rules.

## 0. Our fixed evaluation contract

The metric set is pinned here. The audio/evaluation pipeline is not yet
implemented, so numeric acceptance thresholds remain unset (see "Targets").

### Inputs and tooling

- Audio: mono downmix by channel mean, 44.1 kHz, 30 s excerpts for
  paper-compatible runs; full-length for stability runs.
- References: vocals = vocal stem; accompaniment = `bass + drums + other`
  for DSD100/MUSDB18, corpus accompaniment file for ccMixter.
- Implementation: `museval` 0.4.1 (BSSEval v4) only for reported numbers;
  `mir_eval` 0.8.x only for cross-checks. Never mix the two in one table.
- Window/hop: `museval` default 1.0 s / 1.0 s unless explicitly varied.
- Aggregation: median of frames, then median of tracks. Also report mean,
  per-track values, and a spread (IQR or bootstrap CI); never a single mean
  alone.
- Source order for BSSEval: `[vocals, accompaniment]` in both reference and
  estimate arrays, or an explicit permutation test.

### Pinned metric hierarchy

1. **Primary:** SDR (museval v4).
2. **Secondary diagnostics:** SIR and SAR (museval v4, same decomposition).
3. **Paper comparability:** NSDR, computed from the same SDR implementation
   and window, with the mixture baseline defined and recorded.
4. **Cross-check only:** SI-SDR (whole-signal, no BSSEval filtering).
5. **Not reported for this mono project:** ISR, `nSDR`, `uSDR`, `cSDR`.
   `GNSDR` is used only when comparing with MIR-1K papers.

The source paper reports SDR, SAR, and NSDR and omits SIR. We keep SDR as the
primary metric for comparability, add SIR as a diagnostic because it separates
interference leakage from reconstruction artifacts, and report NSDR so the
paper's metric set is covered.

### Solver and numerical metrics (co-reported)

Quality metrics alone cannot distinguish a better mask from a better SVD
backend. Every run also records: primal and dual residuals, sweep count,
effective rank, sparse support size, weighted nuclear norm, convergence status,
wall-clock time, SVD time, and peak memory. These are motivated in
`docs/research-questions.md` Section 3.2.

### Targets

No absolute dB threshold is pinned yet. Setting one before a valid baseline
would be arbitrary. The pre-registration rule is:

- choose thresholds on the validation split only, before any test run;
- freeze the validation config, split manifest, and seed;
- relative success criteria already fixed: weighted RPCA should improve
  paired vocals SDR over the unweighted IALM baseline on the same split and
  preprocessing; randomized/adaptive SVD backends should match full-SVT
  recovery within the tolerance stated in their run config while reducing
  runtime or memory.

Any row measured before this contract was pinned is marked `provisional`.

## 1. Approaches

`Comparable?` uses: **A** = same corpus, split, target, metric version,
window, and aggregation; **B** = same corpus/target but a different metric
version, aggregation, or task formulation; **C** = different corpus, task, or
metric family.

| ID | System (year) | Family | Task | Dataset / split | Metric & version | Reported by authors | Measured by us | Comparable? | Code / licence |
|---|---|---|---|---|---|---|---|---|---|
| A1 | RPCA / PCP (Candès et al. 2011; Huang et al. 2012) | Convex low-rank + sparse | V/A | MIR-1K | GNSDR, BSSEval family | +1–1.4 dB GNSDR vs two SOTA (abstract only) | — | C | No official code verified |
| A1b | RPCA baseline reimplementation (`RPCA_b`) | Convex low-rank + sparse | V/A | MIR-1K test | GNSDR / GSIR / GSAR | Vocals GNSDR 2.72, GSIR 3.10, GSAR 5.90 (Li et al. 2022, Table 3) | — | C | Reimplementation |
| A2 | REPET (2013) | Repetition / median filtering | V/A | MIR-1K | GNSDR, SDR/SIR/SAR | No numeric table; figures only | — | C | No verified code |
| A3 | KAM (2014) | Kernel additive | V/A | ccMixter, 350 × 30 s excerpts | SDR, "BSSeval" (version unstated) | "approximately 3 dB" improvement (Fig. 9, text) | — | B | MATLAB, AGPLv3 |
| A4 | HPSS (2010) | Harmonic/percussive median filtering | Harmonic vs percussive | Real-world examples | None | No objective SDR reported | — | C | No official code verified |
| A5 | NMF family (SiSEC 2016 `OZE`) | Non-negative factorization | V/A / 4-stem | DSD100 test | BSSEval v3-era | Results only in figures | — | C | Not verified |
| A6 | Weighted RPCA + gammatone + VAD (Li, Hu & Wang 2023) | Weighted RPCA + auditory front end + masks | V/A | ccMixter 43 tracks; DSD100 36 dev + 46 test; 30 s | SDR/SAR/NSDR, "BSS-EVAL 3.0" | **No numeric dB value anywhere; 0 tables, 8 figures** (Figs. 6–8) | — | B (task/corpora) | No code, no data release |
| A7 | RPCA-DRNN (2022) | RPCA + deep recurrent correction | V/A | MIR-1K test | GNSDR | Proposed 8.46; `RPCA_b` 2.72; `RPCA_p` 4.76 (Table 3) | — | C | No verified code |
| A7b | RPCA-DRNN (2022) | RPCA + deep recurrent correction | V/A | MUSDB18 | SDR/ISR/SIR/SAR, BSSEval v4 | Vocals SDR 6.41 vs Open-Unmix 5.57; accompaniment 8.70 vs 11.06 (Table 7) | — | B | No verified code |
| D2 | MMDenseLSTM (2018) | Dense CNN + LSTM | 4-stem | DSD100 test | SDR, BSSEval v3 | Vocals 6.31; bass 3.73; drums 5.46; other 4.33 (Table 3) | — | B | No verified code |
| D2b | MMDenseLSTM (2018) | Dense CNN + LSTM | 4-stem | MUSDB18 test | SDR, `museval` | Vocals 4.94; bass 5.19; drums 6.62; other 4.93 (Table 4) | — | B | No verified code |
| D3 | Open-Unmix (2019) | BLSTM magnitude masking | 4-stem | MUSDB18 test | SDR, `museval`-style | Vocals: UMX 6.32, UMXHQ 6.25, UMXL 7.21 (official README) | — | B | MIT code; `umxl` weights CC BY-NC-SA 4.0 |
| D4 | Spleeter (2020) | Spectrogram U-Net | 4-stem | MUSDB18 test | SDR/SIR/SAR/ISR, BSSEval family | Vocals 6.86 / SIR 15.86 / SAR 6.99 / ISR 11.95, MWF (official wiki) | — | B | MIT code |
| D5 | Demucs (2019) | Waveform U-Net + BiLSTM | 4-stem | MUSDB test | SDR, `museval` | All 6.28, vocals 6.84; with extra data vocals 7.29 (Table 1) | — | C | MIT code |
| D6 | Hybrid Demucs (2021) | Hybrid spectrogram + waveform | 4-stem | MUSDB18-HQ test | SDR, 1 s medians | All 7.68, vocals 8.13; bag vocals 8.35 (Tables 3, 6) | — | C | MIT code |
| D7 | HT Demucs (2023) | Hybrid + cross-domain Transformer | 4-stem | MUSDB18-HQ test | SDR, 1 s medians | All 7.52, vocals 7.93; with extra data 9.20 / 9.37 (Table 1) | — | C | MIT code; weight terms not verified |
| D8 | BSRNN (2023) | Frequency-band RNN | 4-stem | MUSDB18-HQ / MUSDB18 | `cSDR`, `uSDR` | Vocals `cSDR` 10.01 HQ / 10.21 non-HQ; 10.53 finetuned; all 8.24 / 8.97 (Table III) | — | C | Full code unavailable |
| D9 | SCNet (2024) | Sparse-compression frequency network | 4-stem | MUSDB18-HQ | Unverified | Abstract-only ~9.0 dB; verify before adding a number | — | C | Not verified |

### Reading the table

- The 2023 method (A6) has **no numeric results**. Its claim is qualitative:
  better SDR/SAR/NSDR than RPCA on ccMixter and DSD100. Do not attribute a dB
  value to it.
- Deep 4-stem systems report vocals SDR on MUSDB18, not V/A on ccMixter or
  DSD100. They are context, not a like-for-like baseline.
- Demucs-family numbers use `museval` 1 s medians; MMDenseLSTM's DSD100 row
  uses the BSSEval v3 toolbox. These are different metrics (Section 2).

### Reported metric coverage (is there a number for each pinned metric?)

This table is a coverage map, not a second set of results. A check mark means a
numeric value for that metric is present in the source we audited; "figure
only", "not reported", and "not comparable" are explicit gaps. Missing values
are never inferred.

| ID | System | Corpus/task | SDR | SIR | SAR | NSDR | SI-SDR | Other |
|---|---|---|---|---|---|---|---|---|
| A1 | RPCA / Huang 2012 | MIR-1K V/A | — | — | — | relative GNSDR only | — | GNSDR |
| A1b | RPCA `RPCA_b` (2022) | MIR-1K V/A | — | — | — | GNSDR 2.72 | — | GSIR/GSAR |
| A2 | REPET | MIR-1K V/A | figure only | figure only | figure only | — | — | GNSDR figure only |
| A3 | KAM | ccMixter V/A | relative only (~3 dB) | — | — | — | — | — |
| A4 | HPSS | examples | — | — | — | — | — | — |
| A5 | NMF / SiSEC `OZE` | DSD100 | figure only | figure only | figure only | — | — | — |
| A6 | Weighted RPCA + gammatone + VAD (2023) | ccMixter/DSD100 V/A | stated, no value | not reported | stated, no value | stated, no value | — | — |
| A7 | RPCA-DRNN | MIR-1K V/A | — | — | — | GNSDR 8.46 | — | GNSDR |
| A7b | RPCA-DRNN | MUSDB18 V/A | 6.41 | reported, value not transcribed | reported, value not transcribed | — | — | ISR reported |
| D2 | MMDenseLSTM | DSD100 4-stem | 6.31 | — | — | — | — | — |
| D2b | MMDenseLSTM | MUSDB18 4-stem | 4.94 | — | — | — | — | — |
| D3 | Open-Unmix | MUSDB18 4-stem | 6.32 / 6.25 / 7.21 | — | — | — | — | — |
| D4 | Spleeter | MUSDB18 4-stem | 6.86 | 15.86 | 6.99 | — | — | ISR 11.95 |
| D5 | Demucs | MUSDB 4-stem | 6.84 | — | — | — | — | — |
| D6 | Hybrid Demucs | MUSDB18-HQ 4-stem | 8.13 | — | — | — | — | MDX nSDR |
| D7 | HT Demucs | MUSDB18-HQ 4-stem | 7.93 | — | — | — | — | — |
| D8 | BSRNN | MUSDB18(-HQ) 4-stem | — | — | — | — | — | cSDR/uSDR |
| D9 | SCNet | MUSDB18-HQ 4-stem | unverified | — | — | — | — | — |

What the coverage shows:

- **SDR is the only metric with broad coverage**, and most SDR values are
  4-stem vocals SDR on MUSDB18, not V/A SDR on ccMixter/DSD100.
- **SIR and SAR are rare**: Spleeter reports them, and RPCA-DRNN's MUSDB18
  paper reports them but their values were not transcribed here. The 2023
  source paper claims SAR without giving a number.
- **NSDR has no numeric value for any compared SOTA system.** The only NSDR-like
  numbers are MIR-1K GNSDR values, which are a different corpus and aggregation.
- **SI-SDR is absent** from every audited row.
- **The 2023 method has no numbers at all**, so the closest-row in the table is
  empty by source limitation, not by our omission.

Consequences for our work: a like-for-like table across SDR/SIR/SAR/NSDR/SI-SDR
does not exist in the literature for our task. We will produce our own rows
under the pinned contract and compare only within the comparable groups
(SDR-only context vs our V/A numbers, labelled `Comparable? = B/C`).

## 2. Metrics and implementations

All quality metrics in this project are "higher is better": a larger SDR, SIR,
SAR, NSDR, GNSDR, SI-SDR, ISR, nSDR, uSDR, or cSDR value means better
separation. This does not make them interchangeable: a higher SIR can come at
the cost of a lower SAR, and values from different BSSEval versions or
definitions must not be compared. Infinite values (for example SIR when a
source is perfectly removed) are valid but must be flagged, not silently
treated as ordinary numbers.

| Metric | Version / implementation | Definition | Direction | Window / aggregation | Known pitfalls | Used by us? |
|---|---|---|---|---|---|---|
| SDR | BSSEval v3 (MATLAB) or v4 (`museval`) | Target energy over interference + noise + artifacts after optimal linear filtering | Higher is better (dB) | v4 default 1.0 s / 1.0 s; median of frames, median of tracks | v3 and v4 are not interchangeable; filtering can absorb gain/EQ | Yes — primary |
| SIR | Same as SDR | Target over interference | Higher is better (dB) | Same | Undefined/infinite when a source is silent or perfectly removed | Yes — diagnostic |
| SAR | Same as SDR | Target + interference + noise over artifacts | Higher is better (dB) | Same | Artifact/interference split depends on the projection family | Yes — diagnostic |
| ISR | BSSEval v3 addition; `museval` outputs a field | Image-to-spatial distortion ratio for multichannel estimates | Higher is better (dB) | v3/v4 | Not a mono quality score | No |
| SI-SDR | `torchmetrics`, `asteroid`, many codebases | Scale-invariant SDR: `10 log10(||αs||²/||αs−ŝ||²)`, `α = ŝᵀs/||s||²` | Higher is better (dB) | Whole signal | Removes only a global gain, not an FIR filter; not BSSEval SDR | Cross-check only |
| NSDR | Computed from any SDR implementation | `SDR(ŝ,s) − SDR(x,s)` | Higher is better (dB); zero means no change over mixture | Per excerpt/track | Baseline SDR version/window must match the estimate | Yes — paper comparability, baseline recorded |
| GNSDR | Computed from NSDR | Length-weighted mean NSDR over mixtures | Higher is better (dB) | Per set of clips | Mean-of-ratios, sensitive to outliers | MIR-1K comparisons only |
| nSDR (MDX) | MDX challenge / Hybrid Demucs Eq. (1) | Plain SNR-like ratio, no BSSEval filtering | Higher is better (dB) | Average across songs | **Not BSSEval SDR** | No |
| uSDR / cSDR | BSRNN code/paper | `uSDR` is SNR-like; `cSDR` is chunk-level BSSEval-style | Higher is better (dB) | `cSDR`: 1 s chunks | Not identical to BSSEval v4 SDR | No |
| BSSEval v3 vs v4 | v3: time-varying filters per window; v4: fixed whole-track filters | Different estimators | Not a metric — version label, no direction | v4 is the `museval` default | v3 over-estimates on short/silent windows; v4 is more robust | Always label |

### Why the versions differ

The SiSEC 2018 organisers state that BSSEval v3 computes optimal distortion
filters per evaluation window and includes ISR, while v4 keeps filters fixed for
the entire track. Fixed filters reduce cost, add dynamics, and are more robust
because real sources are not silent for the whole recording. `museval` is the
Python v4 implementation; it matches v3 only when time-varying filters are
selected. A v3 SDR and a v4 SDR on the same audio can therefore differ
materially, especially on short excerpts with vocal silences.

### Aggregation

`museval` defaults: 1 s windows, 1 s hop, frame median, then track median. The
2019–2024 MSS literature usually reports "median over tracks of the median SDR
over each track". This is not mean SDR and not an overall energy ratio. Window
and hop choices change numbers; BSRNN reports `uSDR` changing from 10.04 to 9.75
dB when the hop changes from 0.5 s to 3 s.

### Permutation and silence

`museval` matches estimates to references; passing sources in a different order
can give catastrophically wrong scores. For two sources, always pass
`[vocals, accompaniment]` in the reference order or test the permutation.
Silent estimated sources are rejected by `museval`; use a real estimate.
Reference accompaniment is `bass + drums + other` for DSD100/MUSDB18 and the
corpus accompaniment file for ccMixter.

### Why these metrics, and what the others are

- **SDR** is the ratio of target energy to the combined interference, noise,
  and artifact energy after optimal linear filtering (Vincent et al. 2006). It
  compresses overall separation quality into one number and is the standard
  reported in SiSEC, MUSDB, and the source paper's metric set. Its weakness is
  that the optimal filter can absorb gain or EQ changes, so SDR is not a
  perceptual score.
- **SIR** measures target energy over interference from the other source. For
  vocals-versus-accompaniment it answers "how much accompaniment leaks into the
  vocal estimate?". It is the natural diagnostic for mask-based methods, which
  trade leakage against artifacts. It is undefined or infinite when a source is
  silent or perfectly removed, so it is reported as a diagnostic, not a primary
  score.
- **SAR** measures target-plus-interference energy over artifacts. It answers
  "how much musical noise or reconstruction damage did masking and ISTFT
  introduce?". SDR decreases can come from either leakage (SIR down) or
  artifacts (SAR down); reporting SIR and SAR makes that visible. The
  interference/artifact split depends on the BSSEval projection family.
- **NSDR** is `SDR(estimate, reference) - SDR(mixture, reference)`: the
  improvement over the unprocessed mixture. It originates in the REPET line of
  work and is reported by the source paper. It is only meaningful when the
  estimate and the mixture baseline use the exact same SDR version, window, and
  aggregation; otherwise the subtraction mixes two different estimators.
- **GNSDR** is the length-weighted mean of NSDR over a set of clips. It is used
  in the MIR-1K literature; for full-track corpora we report per-track NSDR and
  aggregates instead of a single GNSDR.
- **SI-SDR** is a scale-invariant SNR: it removes one global gain but no FIR
  filter. It is cheap, deterministic, and useful as an independent cross-check
  that a result is not an artifact of BSSEval's filtering. It is not BSSEval
  SDR and is never placed in the same column.
- **ISR** (image-to-spatial distortion ratio) is a BSSEval v3 addition for
  multichannel estimates. This project evaluates mono downmixes, so ISR is not a
  meaningful quality score and is not reported.
- **nSDR** is the MDX challenge's plain SNR-like ratio without BSSEval
  filtering. Many deep-system papers use it (Hybrid Demucs explicitly renames
  it to avoid confusion). It is a different quantity.
- **uSDR / cSDR** are the BSRNN paper's custom metrics: `uSDR` is SNR-like, and
  `cSDR` is a chunk-level BSSEval-style measure. Neither is identical to
  `museval` v4 SDR.
- **BSSEval v3 vs v4** are different estimators. v3 uses time-varying
  distortion filters per window and includes ISR; v4 uses whole-track fixed
  filters and is implemented in `museval`. v4 is more robust to vocal-silent
  windows and is the only version we report.

## 3. Datasets, splits, and licences

| Dataset | Tracks / duration | Stems | Format | Official split | Licence / redistribution | Used by us? |
|---|---|---|---|---|---|---|
| MIR-1K | 1,000 clips, 4–13 s, from 110 karaoke songs | Vocal and music on separate stereo channels (synthetic mix) | 16 kHz WAV | Fixed 1,000-clip set | Public research dataset; check the official page | No |
| ccMixter corpus | 50 full tracks, mean 231 ± 77 s | Vocals + accompaniment + mixture | Stereo 44.1 kHz | No canonical split | Per-track CC licences, many NonCommercial | Planned (subset) |
| DSD100 | 100 full tracks, mean 251 ± 60 s | mixture + vocals + drums + bass + other | Stereo 44.1 kHz WAV | 50 Dev / 50 Test | Rights deferred to Mixing Secrets; educational/non-commercial | Yes (4-track subset) |
| MUSDB18 | 150 tracks, ~10 h | mixture + 4 stems, STEMS AAC | Stereo 44.1 kHz | 100 train / 50 test | Zenodo `other-nc`, educational only | Yes (7 s sample) |
| MUSDB18-HQ | Same 150 tracks | mixture + 4 stems, WAV | Stereo 44.1 kHz | 100 train / 50 test | Zenodo `other-nc` | No |
| MedleyDB | 108 songs in the 2014 release; 63 with vocals | Mix + per-instrument multitracks | 44.1 kHz | No standard MSS split | CC BY-NC-SA 3.0 | No |

Details and download instructions are in `docs/datasets.md`.

## 4. Comparability rules

- Never compare BSSEval v3 with `museval` v4 without an explicit label.
- Never compare MDX `nSDR` with BSSEval SDR.
- Never compare 4-stem vocals SDR with V/A vocals SDR unless the reference
  construction and metric version match.
- Never compare MIR-1K (16 kHz synthetic karaoke) with ccMixter/DSD100
  (44.1 kHz real mixtures).
- Never compare a figure-digitized value with a table value.
- State the split. MUSDB18 test is not DSD100 test.
- State the dataset variant. Open-Unmix's UMX and UMXHQ scores differ
  (vocals 6.32 vs 6.25), so "MUSDB18" alone is insufficient.
- The 2023 paper uses unpublished custom subsets (43 ccMixter, 36 + 46
  DSD100). Its dataset-level numbers are not reproducible from public
  information.

## 5. Our measurements (append-only)

No separation-quality measurement exists yet. The only executable evidence so
far is the negative control and runtime probes in `docs/third-party-runs.md`.

| Run ID | Date | Config / git SHA | Dataset manifest | Metric version | Vocals SDR | Vocals SIR | Vocals SAR | Accompaniment SDR | Notes |
|---|---|---|---|---|---|---|---|---|---|
| probe-museval-mixture | 2026-12-13 | `da4a01b` | DSD100 subset, Test/005 | `museval` 0.4.1 (v4) | −5.279 | inf | −4.390 | — | Negative control: mixture used as the vocal estimate |
| probe-museval-oracle | 2026-12-13 | `da4a01b` | DSD100 subset, Test/005 | `museval` 0.4.1 (v4) | inf | inf | 237.178 | — | Oracle sanity check, not a method result |
| probe-ialm-50 | 2026-12-13 | `da4a01b` | DSD100 subset, Test/005 | none | — | — | — | — | 50 sweeps, not converged; runtime probe only |
| probe-rpca-admm | 2026-12-13 | `da4a01b` | DSD100 subset, Test/005 | none | — | — | — | — | Third-party ADMM, 415 s; runtime probe only |
| run-dsd005-rpca | 2026-12-13 | demo script | DSD100 Test/005, 10 s at 5 s | `museval` 0.4.1 (v4) | 0.263 | -2.191 | 9.226 | 4.764 | 300 sweeps, soft mask; smoke test |

Add rows only from a frozen manifest and a logged run. Do not copy a reported
paper value into this table.

## 6. Watchlist

- MDX 2023–2025 leaderboard entries: private data and `nSDR`; do not add to the
  main table without a peer-reviewed table and a metric crosswalk.
- SCNet (2024): abstract-only ~9.0 dB; verify the table and metric before
  promotion.
- BSRNN: full code unavailable; treat replication claims as unverified.
- Paper-companion code for weighted RPCA / gammatone / VAD: none found.

## 7. Update log

| Date | Change | Source | Verified by |
|---|---|---|---|
| 2026-12-13 | Initial living document from the third-party/SOTA research pass | `outputs/.drafts/svs-third-party-ecosystem-research-sota.md` | A/K review pending |
