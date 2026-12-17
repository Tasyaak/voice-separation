// main.typ — Singing Voice Separation via Robust PCA
// Course project report, Skoltech, Numerical Methods in Linear Algebra.
// Compile from the repository root:
//   typst compile --font-path report/fonts report/main.typ report/main.pdf

#import "skthesis.typ": *

#set document(
  title: "Singing Voice Separation via Robust Principal Component Analysis",
  author: "Amir, Kirill, Oleg, and Olesia",
)

// --------------------------------------------------------------------- helpers

#let datatable(columns, ..cells) = align(center, text(size: 9pt, table(
  columns: columns,
  align: center + horizon,
  inset: (x: 6pt, y: 3pt),
  stroke: 0.4pt + luma(170),
  ..cells,
)))

#let small(body) = text(size: 9pt, body)

// ------------------------------------------------------------------ frontmatter

#show: thesis.with(
  title-ru: "Singing Voice Separation via Robust Principal Component Analysis",
  author-ru: "Amir, Kirill, Oleg, and Olesia",
  department-ru: "Numerical Methods in Linear Algebra",
  document-type-ru: "COURSE PROJECT REPORT",
  thesis-date-ru: "December 2026",
  degree-year: "2026",
  short-title: "Singing Voice Separation (RPCA)",
  lang: "en",
  chapter-supplement: [Chapter],
  contents-title: [Contents],
  figures-title: [List of Figures],
  tables-title: [List of Tables],
  supervisors-ru: (),
  abstract-ru: [
    This report studies singing voice separation with principal component
    pursuit (PCP), a classical robust PCA (RPCA) formulation. A non-negative
    magnitude spectrogram is decomposed into a low-rank accompaniment matrix
    and an entrywise sparse vocal matrix. We implement inexact augmented
    Lagrange multipliers with full singular value thresholding (SVT), fixed-rank
    partial SVT, fixed-rank randomized SVT, and fixed-weight/reweighted nuclear
    norms; complementary ratio masks reconstruct both sources.

    The report combines synthetic recovery studies, operator and whole-solver
    timings, a small real-audio validation check, a controlled held-out
    benchmark, and a bounded Lean 4 verification audit. On nine planted PCP
    cases, full-SVD IALM met both stopping tests in eight runs and recovered
    both components in six; gain changed the stopping sweep from 145 to 39 to
    19. Randomized SVT was 6.09 times faster than full SVT on one 384x768
    synthetic operator call, but randomized IALM exhausted its sweep budget on
    a planted solve. In a six-clip MUSDB18 test benchmark, default full-SVD
    RPCA hit the 4000-sweep cap on five clips; RMS input normalization converged
    on all six and reduced median runtime from 69.74 s to 8.46 s, while clipped
    frequency-row scaling added a further reduction to 6.22 s with small mixed
    SDR changes. Held-out vocal SDR medians were negative, so this report claims
    a controlled characterization of the method, not competitive separation
    quality. Only four exact integer scalar lemmas are machine-checked in Lean;
    the floating-point implementation and PCP recovery theorem are not formally
    verified.
  ],
)

#show heading.where(level: 1): set heading(supplement: [Chapter])
#show figure.where(kind: image): set figure(supplement: [Figure])
#show figure.where(kind: table): set figure(supplement: [Table])

// ===========================================================================
= Introduction

A single-microphone recording contains voice and accompaniment simultaneously.
Given a mixture $x(t) = v(t) + a(t)$, singing voice separation (SVS) estimates
$hat(v)(t)$ and $hat(a)(t)$. In real recordings the number of sources,
reverberation, and phase relations are unknown, so this is a blind source
separation task.

Methods range from non-negative matrix factorization and sparse coding to
learned neural separators. This project studies a matrix-based approach:
in the magnitude short-time Fourier transform (STFT), repeating accompaniment
is approximately low-rank, while a moving vocal line occupies relatively few
time-frequency bins and is approximately sparse. Principal component pursuit
turns that intuition into a convex low-rank plus sparse optimization problem.

*Goal.* Reproduce and analyze the RPCA-based SVS approach associated with
@li2023, implement a controlled audio pipeline, test its numerical behavior and
separation quality, and state clearly what the evidence and formal proofs do
and do not establish.

*Contributions.* The project provides: (i) a Python implementation of classical
IALM, weighted RPCA, full/partial/randomized SVD backends, STFT/mask/ISTFT
reconstruction, and evaluation; (ii) synthetic recovery, operator-accuracy,
timing, and convergence studies; (iii) a held-out MUSDB18 benchmark; (iv) a
bounded Lean 4 scalar-mask audit; and (v) this report and the accompanying
defense presentation. The method itself is not claimed to be novel: classical
RPCA/mask separation, weighted RPCA, partial/randomized SVD, and row scaling are
existing ideas. The contribution is a reproducible characterization of when the
implemented method works, where it fails, and what its numerical costs are.

// ===========================================================================
= Problem formulation

== Time-frequency representation

For a mono waveform $x$ sampled at $f_s$, we compute the complex STFT
$
  X(f,t) = sum_n x(n) w(n - t H) e^(-2 pi i f n / N),
$
where $w$ is a Hann window of length $N$ and $H$ is the hop. We solve on the
magnitude matrix $M = abs(X) in RR^(F times T)$ while retaining the original
complex phase for reconstruction.

== Principal component pursuit

PCP seeks
$
  min_(L,S) norm(L)_* + lambda norm(S)_1
  quad "subject to" quad M = L + S,
$
where $norm(L)_* = sum_i sigma_i(L)$ is the nuclear norm, $norm(S)_1$ is the
entrywise $ell_1$ norm, and $lambda > 0$ controls the trade-off @candes2011.
The default rectangular choice used here is
$lambda = lambda_("scale") slash sqrt(max(F, T))$ with $lambda_("scale")=1$.
Under incoherence and sparsity assumptions, PCP has exact-recovery guarantees,
but those assumptions are not certificates for arbitrary music spectrograms.

== Inexact augmented Lagrange multipliers

We use the Lin--Chen--Ma IALM ordering @lin2010. With multiplier $Y$ and
penalty $mu > 0$, each sweep computes
$
  L^(k+1) & = cal(D)_(1 slash mu)(M - S^k + Y^k slash mu),
            S^(k+1) & = cal(S)_(lambda slash mu)(M - L^(k+1) + Y^k slash mu),
                      Y^(k+1) & = Y^k + mu (M - L^(k+1) - S^(k+1)).
$
Here $cal(D)_tau$ is singular value thresholding,
$cal(D)_tau(A) = U cal(S)_tau(Sigma) V^top$ for $A=U Sigma V^top$
@cai2010, and $cal(S)_tau$ is elementwise soft thresholding.
The initial penalty is $mu_0 = 1.25 slash norm(M)_2$; when the dual residual
passes, $mu$ is multiplied by $rho=1.6$ if another sweep is needed. The primal
and dual relative residuals are checked against tolerances $10^(-7)$ and
$10^(-5)$.

== Masks and reconstruction

Let $L$ and $S$ be the returned non-negative-component matrices. For mask power
$p>0$ and small $epsilon_0$,
$
  W_V(f,t) = frac(abs(S(f,t))^p, abs(S(f,t))^p + abs(L(f,t))^p + epsilon_0),
  quad W_A = 1 - W_V.
$
We apply the masks to the original complex STFT, $hat(V)=W_V tilde(X)$ and
$hat(A)=W_A tilde(X)$, and apply the inverse STFT. Complementary masks preserve
the mixture in the time-frequency domain up to floating-point error, independent
of separation quality.

== Optional scaling variants

The `main` pipeline keeps the original baseline defaults and adds two opt-in
preprocessing controls. `input_normalization="rms"` rescales the magnitude input
by a scalar to unit RMS; `row_scaling="clipped_full"` multiplies frequency row
$i$ by $c_i = op("clip")(r_("ref") slash r_i, 1 slash 4, 4)$, where $r_i$ is
a row norm and $r_("ref")$ its reference value. In the weighted form, the
row-scaled model changes the objective to
$norm(D L)_* + lambda sum_(i,j) w_i abs(S_(i,j))$ with $w_i$ equal to the row
weight; it is a changed weighted PCP objective rather than objective-preserving
solver preconditioning. RMS normalization is a scalar input convention that
also changes the effective scale of the fixed dual stopping tolerance. These
facts are important when interpreting the benchmark.

// ===========================================================================
= Related work

@candes2011 introduced robust PCA as low-rank plus sparse recovery and analyzed
principal component pursuit. @cai2010 gave the singular value thresholding
operator used in proximal updates, and @lin2010 developed the augmented
Lagrange multiplier algorithm used by the implementation. @li2023 applies RPCA
to singing voice separation and proposes weighted extensions involving a
gammatone representation, harmonic masks, and voice activity detection. The
public implementation in this repository does not reproduce the full weighted
gammatone/harmonic/VAD pipeline; it implements classical RPCA, fixed/reweighted
nuclear-norm variants, and several SVD backends. Separation quality in this
report is therefore not a reproduction of the paper's full system.

Randomized subspace iteration and sketching are standard numerical linear
algebra @halko2011; they are useful here because each IALM sweep performs a
large SVT computation. Evaluation follows blind source separation conventions
from @vincent2006, using SDR, SIR, and SAR alongside SI-SDR and NSDR.

// ===========================================================================
= Implementation

The implementation is in `src/voice_separation/` and is driven by
`scripts/separate_audio.py`. Main modules are:

- `stft.py`: Hann STFT/ISTFT and magnitude/phase handling;
- `rpca.py`: classical full-SVD IALM and shared residual/stopping logic;
- `weighted_rpca.py`: fixed-weight and inverse-reweighted nuclear norm updates;
- `svd.py`: full, fixed-rank partial (ARPACK), and randomized SVD/SVT;
- `pipeline.py`: input normalization, optional row scaling, solver selection,
  masking, and reconstruction;
- `metrics.py`: `mir_eval` BSS Eval v3 metrics, SI-SDR, and NSDR.

The pipeline returns estimates, diagnostics, and per-sweep SVT coverage records.
For partial/randomized backends, the code distinguishes numerical stopping from
SVT qualification: `converged` requires both residual tests plus supported SVT
coverage; otherwise it reports `inexact_svt`, `unverified_svt`, or
`max_iterations`. Weighted RPCA currently supports full-SVD updates only.

// ===========================================================================
= Experimental protocol

== Synthetic RPCA-02 study

Nine cases on a $48 times 64$ grid compare planted recovery, stopping, and gain
sensitivity. Three random draws use seeds 17, 18, 19 with a rank-three
low-rank component and 96 sparse entries. Two structural fixtures replace
either the low-rank term by a single spike or the sparse term by two whole
columns. A five-sweep budget case and three gain cases ($10^(-6), 1, 10^6$)
test stopping behavior. Recovery requires both relative component errors below
$10^(-4)$; convergence requires both residual tests. Full details and raw
metrics are in `experiments/EXP-2026-12-13-rpca-02/`.

== SVD backend studies

SVD-01 tests fixed-rank partial SVT against full SVD on synthetic spectra and
on the seed-17 IALM fixture. RSVD-01 tests randomized SVD/SVT with oversampling
and power iterations, reporting range residual, triplet residual, omitted
singular-value bounds, and coverage flags. Standalone timings use one warm-up
and five interleaved calls; whole-solver timings use three interleaved repeats.
The `main` pipeline records actual IALM convergence and sweep diagnostics.

== Audio validation and held-out BENCH-01

The EVAL-01 validation smoke test uses two DSD100 Dev tracks (055 and 081),
mono 44.1 kHz, Hann 2048/512, classical full-SVD IALM, and soft masks. It is an
interface check, not a statistical benchmark.

BENCH-01 is the controlled comparison on `main`. Six MUSDB18 test clips are
selected by SHA-256 ordering with seed `20261215`, excluding the recording
title shared with DSD100 validation. Each clip is decoded from stereo stems to
6 seconds at offset 0, mixed to mono, and resampled to 22.05 kHz. The frozen
profile is Hann STFT 512/256, full-SVD classical IALM, soft mask $p=1$,
`lambda_scale=1`, tolerances $10^(-7)$ and $10^(-5)$, `rho=1.6`, and a
4000-sweep cap. Four arms differ only in preprocessing: `base`
(Frobenius, no row scaling), `plain_clipped` (Frobenius, clipped rows),
`rms_base` (RMS, no row scaling), and `rms_clipped` (RMS, clipped rows). Each
arm/clip runs once in a fresh child process pinned to one CPU core with BLAS,
OMP, MKL, and NUMEXPR threads set to one. Wall time covers `separate()`;
SVD time wraps solver SVT calls during that solve; peak RSS is child
`ru_maxrss`. Metrics are whole-signal `mir_eval` BSS Eval v3 SDR/SIR/SAR,
NSDR relative to the mixture, and SI-SDR.

// ===========================================================================
= Results

== Full-SVD IALM on planted matrices

#figure(
  datatable(
    (1.15fr, auto, auto, auto, auto, auto, auto, auto),
    [Case],
    [Gain],
    [Stop],
    [Sweeps],
    [$e_L$],
    [$e_S$],
    [Recovered],
    [Random 17],
    [1],
    [converged],
    [39],
    [1.76e-7],
    [9.39e-8],
    [yes],
    [Random 18],
    [1],
    [converged],
    [32],
    [4.93e-8],
    [2.04e-8],
    [yes],
    [Random 19],
    [1],
    [converged],
    [51],
    [1.59e-7],
    [8.81e-8],
    [yes],
    [Spike],
    [1],
    [converged],
    [3],
    [1.00],
    [0.816],
    [no],
    [Columns],
    [1],
    [converged],
    [429],
    [1.05],
    [0.986],
    [no],
    [Budget 5],
    [1],
    [limit],
    [5],
    [4.19e-2],
    [1.58e-2],
    [no],
    [Small gain],
    [$10^(-6)$],
    [converged],
    [145],
    [2.13e-9],
    [1.53e-9],
    [yes],
    [Large gain],
    [$10^6$],
    [converged],
    [19],
    [1.20e-7],
    [6.83e-8],
    [yes],
    [Gain control],
    [$10^6$],
    [converged],
    [39],
    [1.76e-7],
    [9.39e-8],
    [yes],
  ),
  caption: [RPCA-02 planted cases. $e_L$ and $e_S$ are relative Frobenius errors; recovery threshold is $10^(-4)$. The gain-control run uses dual tolerance $10^(-11)$ instead of $10^(-5)$. Source: `experiments/EXP-2026-12-13-rpca-02/metrics.csv`.],
)

Eight of nine runs met both stopping tests; six recovered both components. The
spike and whole-column fixtures are feasible but structurally suboptimal: moving
the spike or columns into the sparse/low-rank term lowers the PCP objective, so
the solver converges to a cheaper split rather than the planted truth. Changing
gain on the same recoverable mixture changes the stopping sweep from 145 to 39
to 19 because the dual residual scales with input gain; the gain-control run
with rescaled dual tolerance restores the unit-gain trajectory. Faster stopping
is therefore not evidence of a general speed or accuracy advantage.

#figure(
  image("images/rpca-02-recovery.png", width: 90%),
  caption: [RPCA-02 stopping and component-error diagnostics. Generated from the recorded synthetic fixture by the validation workflow; source data and figure are stored under `experiments/EXP-2026-12-13-rpca-02/`.],
)

== Partial and randomized SVT

Partial SVT with cap three reproduced the full-SVD seed-17 IALM path in 39
sweeps, whereas cap two missed a surviving value and exhausted the 100-sweep
budget. On a two-block fixture, an under-ranked run met both residual tests but
produced a provably suboptimal objective. Standalone timing on a well-separated
$320 times 512$ spectrum was 5.24 ms for partial SVT versus 21.22 ms for full
SVT; on a $48 times 64$ matrix full SVD was faster. Repeated singular values
require special care: a single-vector Krylov method can miss directions in a
repeated leading eigenspace even when its triplet residuals are tiny.

Randomized SVT on a $384 times 768$, rank-ten matrix recovered all six
surviving modes in 8.30 ms median versus 50.54 ms full and 13.88 ms partial
(both caps six, seed 0). Relative output error was below $3.2 times 10^(-15)$
on both timing matrices. On a slowly decaying spectrum, coverage was uncertain
and SVT error depended strongly on power iterations (4.95--7.72% with one power,
1.03--1.46% with two at oversampling eight). Randomized IALM at the reference
peak rank still hit its 100-sweep budget on the planted fixture. The operator
speedup therefore does not automatically transfer to end-to-end solver speed.

== Weighted RPCA

The weighted implementation supports fixed ordered singular-value weights and
the inverse reweighting $w_i^("next") = C slash (sigma_i(L^+) + epsilon)$.
For fixed nondecreasing weights, the weighted SVT step is a global proximal
solution; refreshing weights makes the outer problem nonconvex. With an
all-constant $8 times 8$ matrix $M_(i j)=1 slash 8$, $C=8$, and
$epsilon=10^(-6)$, reweighting drives $L$ to zero and $S$ to $M$. Classical
versus weighted audio quality on real tracks remains untested; no weighted
audio numbers are claimed here.

== DSD100 validation smoke test

#figure(
  datatable(
    (1.1fr, auto, auto, auto, auto, auto, auto),
    [Track],
    [Method],
    [Vocal SI-SDR],
    [Vocal improve],
    [Accomp. SI-SDR],
    [Accomp. improve],
    [055],
    [mixture],
    [$-2.308$],
    [0.000],
    [2.268],
    [0.000],
    [055],
    [RPCA soft],
    [1.273],
    [3.581],
    [4.983],
    [2.716],
    [055],
    [RPCA binary],
    [1.066],
    [3.374],
    [2.562],
    [0.294],
    [055],
    [Oracle IRM],
    [12.807],
    [15.115],
    [15.165],
    [12.898],
    [081],
    [mixture],
    [$-3.645$],
    [0.000],
    [3.611],
    [0.000],
    [081],
    [RPCA soft],
    [$-3.607$],
    [0.038],
    [1.807],
    [$-1.804$],
    [081],
    [RPCA binary],
    [$-3.810$],
    [$-0.165$],
    [$-1.271$],
    [$-4.882$],
    [081],
    [Oracle IRM],
    [10.582],
    [14.227],
    [14.398],
    [10.787],
  ),
  caption: [DSD100 Dev validation SI-SDR values in dB. Two tracks only; this is an interface and mask check, not a benchmark or upper-bound claim. Source: `experiments/EXP-2026-12-14-eval-01-smoke/metrics.csv`.],
)

Track 055 improves for both sources under the soft mask. On track 081 the vocal
estimate barely changes and the accompaniment soft mask degrades relative to
the mixture. The oracle IRM is included as a diagnostic reference only; it is
not a formal upper bound for every estimator.

== Held-out MUSDB18 BENCH-01

#figure(
  datatable(
    (1.25fr, auto, auto, auto, auto, auto),
    [Arm],
    [Time (s)],
    [SVD (s)],
    [Sweeps],
    [Peak RSS (MiB)],
    [Converged / caps],
    [`base`],
    [69.74],
    [66.46],
    [4000.0],
    [118.2],
    [1/6 / 5],
    [`plain_clipped`],
    [40.05],
    [38.17],
    [2297.5],
    [117.4],
    [6/6 / 0],
    [`rms_base`],
    [8.46],
    [8.00],
    [496.0],
    [115.8],
    [6/6 / 0],
    [`rms_clipped`],
    [6.22],
    [5.88],
    [360.5],
    [115.0],
    [6/6 / 0],
  ),
  caption: [BENCH-01 median runtime, SVD time, sweeps, peak RSS, and convergence over six held-out MUSDB18 test clips. Each cell is one pinned-core run. Base timing is a capped fixed-budget baseline, not a converged reference. Source: `experiments/EXP-2026-12-16-bench-01/summary.json`.],
)

Almost all measured wall time (94--95%) is SVT/SVD work. `rms_base` and
`rms_clipped` converged on every clip; relative to the capped base median they
are about 8.25 and 11.2 times faster. Most of the gain comes from RMS input
normalization: adding clipped row scaling reduces the RMS arm from 8.46 s to
6.22 s (about 1.36 times further). Peak RSS differs by only about 3 MiB across
arms, so no meaningful memory advantage is claimed. The default base arm hit
the cap on five of six clips, which limits how its timing can be interpreted.

#figure(
  datatable(
    (1.25fr, auto, auto, auto, auto, auto),
    [Arm],
    [V SDR],
    [A SDR],
    [V ΔSDR],
    [A ΔSDR],
    [V / A wins],
    [`base`],
    [$-7.842$],
    [5.655],
    [0.000],
    [0.000],
    [--],
    [`plain_clipped`],
    [$-7.798$],
    [5.826],
    [$-0.094$],
    [0.052],
    [2/6 / 5/6],
    [`rms_base`],
    [$-7.842$],
    [5.655],
    [0.000],
    [0.000],
    [3/6 / 4/6],
    [`rms_clipped`],
    [$-7.798$],
    [5.826],
    [$-0.095$],
    [0.052],
    [2/6 / 5/6],
  ),
  caption: [BENCH-01 median SDR and paired per-track deltas versus `base` in dB. Higher is better. Absolute vocal medians are negative under this short-clip, untuned pipeline; this table compares arms, not separation quality against the state of the art. Source: `experiments/EXP-2026-12-16-bench-01/summary.json`.],
)

`rms_base` reproduces the base medians to displayed precision while converging
in fewer sweeps. Clipped row scaling gives a tiny mixed change (slightly lower
vocal SDR median, slightly higher accompaniment SDR median), with win counts
split across tracks; it is not a quality improvement claim. This benchmark uses
whole-signal `mir_eval` metrics and must not be pooled with the older PR15
`museval` v4 development table. Partial/randomized SVD and weighted-RPCA arms
are deferred to TUNE-01 because no target-rank or weight settings were frozen on
validation.

#figure(
  image("images/demo-055-spectrograms.png", width: 96%),
  caption: [DSD100 Dev track 055, 30--38 s: mixture and estimated vocal/accompaniment magnitude spectrograms under the shared dB reference. Reproduced by `scripts/prepare_defense_demo.py`; figure source and asset are under `slides/assets/`.],
)

// ===========================================================================
= Discussion and limitations

The evidence supports the following characterization:

- Classical PCP/IALM can recover planted low-rank plus sparse components, but
  only under compatible structure and numerical stopping. Structured
  inconsistencies can converge to a lower-cost suboptimal split while residual
  diagnostics still pass.
- Partial and randomized SVT can be much faster on individual operator calls,
  but approximate spectra, repeated singular values, diffuse tails, and extra
  IALM sweeps can erase the advantage. Coverage and proximal-accuracy flags are
  necessary companions to speed measurements.
- In the short-clip held-out benchmark, RMS input normalization is the dominant
  runtime effect and clipped row scaling changes the weighted objective and
  metrics slightly. Absolute separation quality is poor on several clips, and
  the implementation is not competitive with pretrained neural separators.
  The project does not claim a new separator or state-of-the-art quality.
- The weighted gammatone/harmonic/VAD extensions from @li2023 are not fully
  implemented or evaluated here; weighted audio quality is an open experiment.
- The Lean artifact proves only four exact integer scalar facts. It does not
  prove real-valued SVT optimality, matrix nuclear-norm properties, IALM
  convergence, floating-point accuracy, or the PCP recovery theorem.

Additional limitations include the small number of tracks, mono/22.05 kHz
short clips, one run per benchmark cell with no timing dispersion, no listening
test, and no independent parameter tuning on a validation split. These are
documented as deferred work rather than hidden behind headline numbers.

// ===========================================================================
= Reproducibility

All experiment IDs, commands, manifests, and raw artifacts are stored under
`experiments/` and indexed in `experiments/registry.csv`. Representative
commands from a clean checkout (with the audio extras and extracted data):

```bash
export PYTHONPATH="$PWD/src"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1

uv run --no-sync pytest
uv run --no-sync ruff check .
uv run --no-sync python scripts/check_english.py

# Synthetic RPCA-02 / SVD validation
uv run --no-sync python scripts/validate_rpca.py
uv run --no-sync python scripts/validate_partial_svt.py
uv run --no-sync python scripts/validate_randomized_svt.py --audio-smoke

# Held-out BENCH-01 replay (writes a new directory)
taskset -c 0 uv run --no-sync python scripts/run_bench_01.py \
  --output artifacts/EXP-2026-12-16-bench-01-replay
```

Key artifacts:

- `experiments/EXP-2026-12-13-rpca-02/` and `docs/rpca-02.md`;
- `experiments/EXP-2026-12-14-svd-01/` and `docs/svd-01.md`;
- `experiments/EXP-2026-12-16-rsvd-01/` and `docs/rsvd-01.md`;
- `experiments/EXP-2026-12-14-eval-01-smoke/`;
- `experiments/EXP-2026-12-16-bench-01/` and `docs/bench-01.md`.

// ===========================================================================
= Lean 4 verification

The `proofs/` project contains four exact integer-model theorems in
`proofs/VoiceSeparation/Scalar.lean`:

- `softThreshold_zero`: zero-threshold scalar soft thresholding is the identity;
- `residual_eq_zero_iff`: the scalar residual vanishes exactly when
  $m = l + s$;
- `weights_sum_to_one`: complementary scalar weights sum to one;
- `estimates_sum_to_mixture`: complementary scalar masks preserve the mixture.

`scripts/check_lean.sh` (run by `make lean`) rejects `sorry`, `admit`,
project-level `axiom`, `unsafe`, `@[extern]`, `implemented_by`, and
`native_decide` in project sources, builds the proofs, and prints the axioms of
the exported theorems. The audit reports only standard axioms (`propext`,
`Quot.sound`, and `Classical.choice` where needed). This is an exact-model
kernel, not a verification of Python floats, STFT/ISTFT, SVD stability, or IALM
convergence.

// ===========================================================================
= Conclusion

We implemented and characterized an RPCA-based singing-voice separation pipeline
with classical IALM, multiple SVD backends, weighted updates, masks, and
held-out evaluation. Full-SVD IALM recovered planted components in six of nine
cases and exposed predictable structural and gain-sensitivity failures.
Randomized/partial SVT gave large operator speedups but did not automatically
accelerate end-to-end solves. On six held-out MUSDB18 test clips, RMS input
normalization reduced median runtime from a capped 69.74 s base to 8.46 s, and
clipped row scaling reduced it further to 6.22 s, with small mixed SDR changes
and negative absolute vocal medians. The work is therefore a reproducible
analysis of matrix-based separation behavior and limitations, not a
state-of-the-art separator.

Future work is to freeze validation settings for rank/weights, evaluate weighted
RPCA and gammatone/harmonic/VAD extensions, test repeated timing and full-track
stereo audio, and strengthen the Lean kernel only where exact statements can be
proved without overclaiming floating-point or convergence guarantees.

// ===========================================================================
#bibliography-page("references.bib", title: "Bibliography")
