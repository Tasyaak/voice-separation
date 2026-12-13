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

The contract is not yet frozen because the audio/evaluation pipeline is not
implemented. Until it is:

- Audio: mono downmix by channel mean, 44.1 kHz, 30 s excerpts for
  paper-compatible runs; full-length for stability runs.
- References: vocals = vocal stem; accompaniment = `bass + drums + other` for
  DSD100/MUSDB18, corpus accompaniment file for ccMixter.
- Metric implementation: `museval` 0.4.1 (BSSEval v4) as the primary path;
  `mir_eval` only for cross-checks. Label the version in every table.
- Window/hop: `museval` default 1.0 s / 1.0 s unless explicitly varied.
- Aggregation: median of frames, then median of tracks.
- Report SDR, SIR, SAR; include NSDR only with its mixture baseline defined.

Any row measured before this contract is frozen is marked `provisional`.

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

## 2. Metrics and implementations

| Metric | Version / implementation | Definition | Window / aggregation | Known pitfalls | Used by us? |
|---|---|---|---|---|---|
| SDR | BSSEval v3 (MATLAB) or v4 (`museval`) | Target energy over interference + noise + artifacts after optimal linear filtering | v4 default 1.0 s / 1.0 s; median of frames, median of tracks | v3 and v4 are not interchangeable; filtering can absorb gain/EQ | Planned primary |
| SIR | Same as SDR | Target over interference | Same | Undefined/infinite when a source is silent or perfectly removed | Planned |
| SAR | Same as SDR | Target + interference + noise over artifacts | Same | Artifact/interference split depends on the projection family | Planned |
| ISR | BSSEval v3 addition; `museval` outputs a field | Image-to-spatial distortion ratio for multichannel estimates | v3/v4 | Not a mono quality score | No |
| SI-SDR | `torchmetrics`, `asteroid`, many codebases | Scale-invariant SDR: `10 log10(||αs||²/||αs−ŝ||²)`, `α = ŝᵀs/||s||²` | Whole signal | Removes only a global gain, not an FIR filter; not BSSEval SDR | Cross-check only |
| NSDR | Computed from any SDR implementation | `SDR(ŝ,s) − SDR(x,s)` | Per excerpt/track | Baseline SDR version/window must match the estimate | Planned with explicit baseline |
| GNSDR | Computed from NSDR | Length-weighted mean NSDR over mixtures | Per set of clips | Mean-of-ratios, sensitive to outliers | MIR-1K comparisons only |
| nSDR (MDX) | MDX challenge / Hybrid Demucs Eq. (1) | Plain SNR-like ratio, no BSSEval filtering | Average across songs | **Not BSSEval SDR** | No |
| uSDR / cSDR | BSRNN code/paper | `uSDR` is SNR-like; `cSDR` is chunk-level BSSEval-style | `cSDR`: 1 s chunks | Not identical to BSSEval v4 SDR | No |
| BSSEval v3 vs v4 | v3: time-varying filters per window; v4: fixed whole-track filters | Different estimators | v4 is the `museval` default | v3 over-estimates on short/silent windows; v4 is more robust | Always label |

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
