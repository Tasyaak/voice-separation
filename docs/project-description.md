# Singing Voice Separation via Robust PCA and Randomized SVD

**Project brief.** Reproduction and extension of Li, Hu & Wang (2023), *Sensors* **23**(6):3015, DOI [10.3390/s23063015](https://doi.org/10.3390/s23063015).

**Team.** Four MSc students (A, O, L, K). A owns weighted RPCA, numerical stability, parameter ablations, and Lean 4 verification. O owns classical RPCA and the full, partial/truncated, randomized, and adaptive-rank SVD backends. L owns the audio front end, masks, datasets, metrics, and gammatone/harmonic/VAD extensions. K owns integration, controlled benchmarking, reproducibility, the report, and the slides. This document is a research plan, not a report of completed results.

**Language note.** This document is written in English. An earlier source brief, with grammar and formatting corrected, is preserved as an English translation in Appendix A; its technical content is unchanged.

**Status of claims.** The baseline, the source-paper method, and the proposed extensions are kept separate below. A statement is marked as reported only when it is attributable to the source paper. All numerical comparisons in this repository are hypotheses until measured. The source paper's reported dataset-level improvements are not reproduced or independently verified here.

---

## 1. Task and relevance

Singing Voice Separation (SVS) is the problem of recovering a vocal signal `v[n]` and an instrumental accompaniment `a[n]` from a single observed mixture

$$
x[n] = v[n] + a[n].
$$

SVS is useful for karaoke and remix creation, audio restoration, lyric recognition, and melodic analysis of singing. In the single-channel case the problem is underdetermined: infinitely many source pairs can produce the same mixture. A conventional band-pass filter does not solve the problem because the frequency ranges of voice and instruments overlap substantially. Additional structural assumptions about the two sources are therefore required.

The project has two goals:

1. Determine how well a low-rank-plus-sparse matrix decomposition separates singing voice from accompaniment.
2. Determine whether partial, randomized, and adaptive-rank SVD variants can accelerate the decomposition without materially degrading separation quality.

## 2. Mathematical formulation

A short-time Fourier transform (STFT) maps the waveform to a complex matrix `X ∈ C^{m×n}`, where rows index frequency bins and columns index time frames. The working representation is the magnitude spectrogram

$$
M = |X|.
$$

The central RPCA hypothesis is that accompaniment contains recurring and correlated spectral patterns, whereas the changing vocal is concentrated in a comparatively small number of time-frequency cells. Hence

$$
M \approx L + S,
$$

where `L` is a low-rank component (accompaniment) and `S` is a sparse component (vocal). This is an approximate model. The STFT itself is linear, but in general

$$
|V + A| \neq |V| + |A|,
$$

so magnitude-domain low-rank/sparse structure is not an exact consequence of source additivity.

### 2.1 Principal Component Pursuit (PCP)

The baseline convex program is

$$
\min_{L,S}\ \|L\|_* + \lambda \|S\|_1
\quad\text{subject to}\quad L + S = M,
$$

where `||L||_*` is the nuclear norm (the sum of singular values) and `||S||_1` is the elementwise `ℓ1` norm (the sum of absolute entries). The choice

$$
\lambda = \frac{1}{\sqrt{\max(m,n)}}
$$

is an initial guide, not a universal constant. It must be tested on the actual representation, preprocessing, and dataset.

### 2.2 Masks and reconstruction

Given `L` and `S`, soft ratio masks are formed as

$$
W_v = \frac{|S|^p}{|S|^p + |L|^p + \varepsilon},
\qquad
W_a = 1 - W_v,
$$

with `p = 1` or `p = 2` and a small positive `ε`. The estimated sources are

$$
\widehat v = \operatorname{ISTFT}(W_v \odot X),
\qquad
\widehat a = \operatorname{ISTFT}(W_a \odot X),
$$

where `⊙` is elementwise multiplication. The masks are complementary by construction, so

$$
W_v \odot X + W_a \odot X = X.
$$

This preserves consistency with the observed mixture at the complex-STFT level. It does **not** recover the true source phases: both estimates reuse the mixture phase, and phase errors remain a fundamental limitation of this masking approach.

### 2.3 Why the model can fail

- Drums and other percussive events are sparse in time-frequency, so they may be assigned to `S` rather than to the accompaniment.
- Repeated vocal phrases may themselves be low-rank, so parts of the vocal may be assigned to `L`.
- Complex arrangements may be high-rank, violating the low-rank hypothesis for accompaniment.
- The decomposition can be ambiguous even when `L + S = M` holds.
- RPCA incoherence and rank-sparsity conditions are not automatic for music.
- Spectral overlap and phase errors limit achievable separation.
- Repeated full SVDs are expensive for realistic spectrograms.

### 2.4 End-to-end separation pipeline (PIPE-01)

The integration task connects the independently tested audio, numerical, and
masking components. It does not reimplement them.

```text
Mixture -> complex STFT X -> magnitude M = |X|
                             |
                             v
                       normalize M
                             |
                             v
                    RPCA / WRPCA solver
                   (selected SVD backend)
                             |
                             v
                      inverse scaling
                             |
                             v
                       masks Wv, Wa
                             |
                 apply to original complex X
                             |
                             v
                   ISTFT -> estimated sources
```

For nonzero inputs the common classical-RPCA convention is

$$
c = \|M\|_F,\qquad \widetilde M = M/c,\qquad
(L,S) = (c\widetilde L,c\widetilde S).
$$

Handle zero input without division. Positive homogeneity preserves the
classical PCP minimizers under scaling, but the finite-tolerance IALM stopping
policy depends on the input scale; see [RPCA-01](rpca-01.md). Apply scaling once
outside the solver, retain the original complex STFT for masking, and restore
component units before constructing masks. Keep the full-SVD reference policy
unchanged. Record the scaling factor, effective solver settings (including
penalty units), convergence status, and diagnostics. If weighted RPCA uses
scale-dependent weights or parameters, document and validate that convention
rather than assume classical scale invariance transfers to it.

K owns this common pipeline; O and A review the numerical contract and L
reviews the audio contract. Integrate the baseline first and add other methods
as their interfaces become available. Final benchmarks compare identical
inputs and frozen settings, with IALM parameter changes evaluated separately
from changes to the SVD backend.

## 3. Baseline: PCP solved by IALM with full SVD

The repository baseline is unweighted PCP solved by the inexact augmented Lagrange multiplier (IALM) method, with a full dense SVD at each iteration and soft ratio masks for reconstruction. Exact initialization, stopping tolerances, and penalty update rules must be taken from the source paper or a documented implementation; they should not be guessed.

Let `T_τ` denote the elementwise soft-thresholding operator

$$
T_\tau(x) = \operatorname{sign}(x)\max(|x| - \tau, 0),
$$

and let `D_τ` denote singular-value thresholding (SVT):

$$
D_\tau(Y) = U \operatorname{diag}\bigl(\max(\sigma_i - \tau, 0)\bigr) V^*,
\quad Y = U \operatorname{diag}(\sigma_i) V^*.
$$

The IALM updates are

$$
\begin{aligned}
L_{k+1} &= D_{1/\mu_k}\left(M - S_k + Y_k/\mu_k\right),\\
S_{k+1} &= T_{\lambda/\mu_k}\left(M - L_{k+1} + Y_k/\mu_k\right),\\
Y_{k+1} &= Y_k + \mu_k\left(M - L_{k+1} - S_{k+1}\right),
\end{aligned}
$$

with a positive penalty parameter `μ_k` and dual variable `Y_k`. A full dense SVD costs `O(mn min(m,n))` per iteration, which is the main computational bottleneck for large `m` and `n`.

## 4. Source-paper method: weighted RPCA on a cochleagram

Li, Hu & Wang (2023) propose an unsupervised weighted RPCA (WRPCA) method. The low-rank term uses singular-value-dependent weights:

$$
\min_{L,S}\ \|L\|_{w,*} + \lambda \|S\|_1
\quad\text{subject to}\quad L + S = M,
\qquad
\|L\|_{w,*} = \sum_i w_i \sigma_i(L),
$$

with the reweighting rule

$$
w_i^{(k+1)} = \frac{C}{\sigma_i(L_k) + \varepsilon},
$$

where `C > 0` is a compromising constant and `ε > 0` avoids division by zero. The method also uses a gammatone auditory filterbank to obtain a cochleagram, a harmonic mask derived from an estimated fundamental frequency `F0(t)`, a coalescent combination of time-frequency and harmonic masking, and vocal activity detection (VAD) to suppress residual accompaniment. The authors report better separation than RPCA on the ccMixter and DSD100 datasets. No numerical result from that paper is reproduced here.

Important caveats:

- The weighted penalty is nonconvex. Classical convex PCP guarantees do not transfer automatically to WRPCA.
- The method introduces additional parameters and depends on pitch/melody estimation. Melody errors and poorly tuned weights can hurt separation.
- The reported improvement is a source-paper result, not an established property of every implementation or dataset.

## 5. SVD acceleration and adaptive rank (proposed extensions)

The acceleration track is a proposed extension of the baseline and of the source-paper method. Before claiming novelty, the team must check the source paper and its references for any already-used randomized or partial SVD scheme.

### 5.1 Full, partial, and randomized SVD

- **Full SVD:** compute all singular triplets. This is the reference for correctness and the fallback when approximation quality is unacceptable.
- **Partial/truncated SVD:** compute only the leading `r` singular triplets, or all triplets above a threshold. A fixed truncation can miss components that later iterations need.
- **Randomized SVD:** construct a low-dimensional subspace that captures the dominant action of the matrix, then compute an SVD in that subspace.

A standard randomized SVD sketch is:

$$
\Omega \in \mathbb{R}^{n \times (r+b)},\quad
Y = A\Omega,\quad
Y = QR,\quad
B = Q^*A,\quad
B = \widetilde U \Sigma V^*,\quad
U \approx Q\widetilde U,
$$

where `r` is the target rank, `b` is oversampling, and `ℓ = r + b`. The advertised cost is

$$
O\bigl(mn\ell + (m+n)\ell^2\bigr),
$$

which is attractive when `ℓ ≪ min(m,n)`. The approximation is probabilistic and depends on the spectrum of `A`, the oversampling, and the number of power iterations.

### 5.2 Power iterations

Power iterations improve the quality of the approximate subspace when the spectrum decays slowly:

$$
Z = (AA^*)^q A\Omega,
$$

followed by orthonormalization. More iterations improve approximation at additional matvec cost. The team should measure the quality/cost trade-off rather than assume a fixed `q` is sufficient.

### 5.3 Adaptive rank and residual checks

A fixed rank can fail when the effective rank changes across IALM iterations. An adaptive scheme should:

1. Estimate which singular components are relevant to the current SVT threshold.
2. Monitor a computable residual, such as `||(I - QQ^*)A||_2` or a conservative bound derived from the sketch.
3. Increase the rank or oversampling when the residual is too large.
4. Fall back to a full SVD when the approximation cannot be certified to sufficient accuracy.

These are design requirements, not claims that a particular adaptive algorithm is stable or convergent. Residual estimation, rank growth, and fallback thresholds must be validated empirically and, where feasible, formalized in the Lean track.

## 6. Alternatives

The following methods are comparison points, not the main contribution:

- **Harmonic/percussive source separation (HPSS):** median-filtering or related time-frequency methods. Useful as a classical separation reference.
- **Nonnegative matrix factorization (NMF):** a different low-rank model with nonnegativity constraints. Useful for comparing decomposition assumptions.
- **Pretrained neural network separator:** an external quality reference only. The project will not train a neural separator from scratch.

Any comparison must use the same mixtures, preprocessing, and evaluation protocol. A pretrained model's result does not establish that RPCA is inferior in general; it establishes a reference point under the chosen protocol.

## 7. Proposed extension space

| Track | Baseline | Source-paper method | Proposed extension |
| --- | --- | --- | --- |
| Decomposition | Unweighted PCP | Weighted RPCA on a cochleagram | Weighted RPCA with accelerated SVD; ablation of weights |
| Front end | STFT magnitude | Gammatone filterbank / cochleagram | STFT vs cochleagram comparison under matched settings |
| Masks | Soft ratio mask, `p = 1` or `2` | Coalescent T-F + harmonic mask, VAD | Mask ablations; complementarity checks; phase caveat |
| Solver | IALM with full SVD | Inexact ALM with weighted SVT | Partial, randomized, and adaptive-rank SVD |
| Rank policy | Full or fixed target rank | Weight-dependent | Residual-driven rank growth and full-SVD fallback |
| Numerical work | Float64 reference | Paper settings | Float32/64 comparison, residual and orthogonality diagnostics |
| Verification | Numerical experiments | — | Lean 4 proofs of exact algebraic components |

The repository should frame complexity variants around weighted RPCA, the gammatone front end, harmonic/VAD masks, randomized/partial/adaptive SVD, power iterations, numerical stability, and computational efficiency. These are candidate axes, not independent claims of improvement.

## 8. Lean 4 verification track

A owns a bounded formal-verification track in Lean 4. Its purpose is to prove exact mathematical facts that support the implementation, not to verify floating-point audio code or to formalize the full PCP recovery theorem. An initial scaffold in `proofs/` (pinned Lean toolchain, `make lean`) proves four integer-model scalar facts: the zero-threshold identity, the residual criterion, complementary weights, and scalar mixture preservation. The broader candidates — real-valued soft-thresholding, matrix mask algebra, decomposition invariants, selected deterministic randomized-SVD identities, and toy convergence statements — remain proposed. Nuclear-norm and SVT facts are considered only after a documented Mathlib inventory; no SVD or nuclear-norm API availability is assumed.

See [`lean-verification.md`](lean-verification.md) for scope, the exact-math versus floating-point boundary, the `sorry`/axiom audit, CI, and a staged plan.

## 9. Evaluation outline

The main evaluation dimensions are separation quality, runtime, and numerical stability. The experiment matrix and hypotheses are in [`research-questions.md`](research-questions.md). In brief:

- **Quality:** SDR, SAR, and NSDR as used by the source paper; SI-SDR and SIR as supplementary diagnostics where the evaluation toolkit supports them.
- **Runtime:** per-iteration SVD time, total wall-clock time, iteration count, and scaling in `m`, `n`, and target rank.
- **Stability:** relative decomposition residual, reconstruction error, subspace orthogonality error, rank stability, NaN/Inf checks, and sensitivity to random seeds and precision.

No quality or speedup claim should be made until the corresponding experiment has been run under a documented protocol.

---

## Appendix A. Source brief (English translation)

The full original project description is preserved below as an English translation, with corrected grammar and formatting. The technical content is unchanged; the version above is the working description.

### A.1. Task and its relevance

Singing Voice Separation (SVS) is the recovery of the vocal `v[n]` and the instrumental accompaniment `a[n]` from a single audio recording:

$$
x[n] = v[n] + a[n].
$$

The task is useful for creating karaoke, remixes, audio restoration, lyric recognition, and the analysis of vocal melodies. In the single-channel case it is underdetermined: one observed mixture corresponds to infinitely many source pairs. A conventional band-pass filter does not solve the problem because the frequency ranges of the voice and the instruments overlap. Additional assumptions about their structure are therefore necessary.

The goal of the project is to determine how well a low-rank-plus-sparse matrix decomposition is suited to music separation, and whether it can be accelerated with partial and randomized SVD without a substantial loss of quality.

### A.2. Mathematical formulation

Using the STFT, the signal is transformed into a complex matrix `X ∈ C^{m×n}`, where rows correspond to frequencies and columns to time frames. The magnitude spectrogram `M = |X|` is considered.

The central RPCA hypothesis is that the accompaniment contains recurring and correlated spectral patterns, whereas the changing vocal is concentrated in a comparatively small number of time-frequency cells. Hence

$$
M \approx L + S,
$$

where `L` is the low-rank component (accompaniment) and `S` is the sparse component (vocal). This is an approximate model: the STFT is linear, but `|V + A| ≠ |V| + |A|` in general.

Principal Component Pursuit:

$$
\min_{L,S}\ \|L\|_* + \lambda \|S\|_1
\quad\text{subject to}\quad L + S = M;
$$

the nuclear norm and the elementwise `ℓ1` norm are defined above. The value `λ = 1/√max(m,n)` is an initial guide and requires testing.

Soft masks:

$$
W_v = \frac{|S|^p}{|S|^p + |L|^p + \varepsilon},
\qquad
W_a = 1 - W_v,
$$

$$
\widehat v = \operatorname{ISTFT}(W_v \odot X),
\qquad
\widehat a = \operatorname{ISTFT}(W_a \odot X),
$$

where `p = 1` or `2`. The complementary masks preserve consistency with the observed mixture, but they do not recover the true source phases.

Problems: drums are sparse; repeated vocals may be low-rank; complex arrangements may be high-rank; the decomposition is ambiguous, and the incoherence conditions for RPCA do not hold automatically; spectral overlap and phase errors; expensive repeated SVDs.

### A.3. Classical RPCA: IALM

IALM iterations:

$$
\begin{aligned}
L_{k+1} &= D_{1/\mu_k}\left(M - S_k + Y_k/\mu_k\right),\\
S_{k+1} &= T_{\lambda/\mu_k}\left(M - L_{k+1} + Y_k/\mu_k\right),\\
Y_{k+1} &= Y_k + \mu_k\left(M - L_{k+1} - S_{k+1}\right),
\end{aligned}
$$

where `T_τ` is soft thresholding and `D_τ` is singular-value thresholding (SVT). A full dense SVD costs `O(mn min(m,n))`.

### A.4. Weighted RPCA from Li, Hu, Wang (2023)

A gammatone auditory filterbank and a cochleagram are used; the weights are

$$
w_i^{(k+1)} = \frac{C}{\sigma_i(L_k) + \varepsilon};
$$

a harmonic mask is constructed from an estimate of `F0(t)`, and VAD is applied. The authors report improved separation on ccMixter and DSD100 compared with RPCA. Additional parameters and melody-estimation errors can degrade the result; the nonconvex weighted penalty means that classical convex guarantees do not transfer automatically.

### A.5. SVD acceleration

Full, partial/truncated, and randomized SVD are compared. Randomized SVD:

$$
\Omega \in \mathbb{R}^{n \times (r+b)},\quad
Y = A\Omega,\quad
Y = QR,\quad
B = Q^*A,\quad
B = \widetilde U \Sigma V^*,\quad
U \approx Q\widetilde U,
$$

has cost `O(mnℓ + (m+n)ℓ²)`, where `ℓ = r + b`; power iterations improve the approximation. Adaptive rank should identify components above the SVT threshold and monitor the residual `||(I - QQ^*)A||_2` or a conservative bound; when necessary, it should increase the rank or fall back to a full SVD.

### A.6. Alternatives

HPSS, NMF, and a pretrained neural network serve only as an external quality reference; training a neural separator from scratch is not planned in the project.

### A.7. Complexity variants

The extensions should be grouped around weighted RPCA, the gammatone front end, harmonic/VAD masks, randomized/partial/adaptive SVD, power iterations, numerical stability, and efficiency.
