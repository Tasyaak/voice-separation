# WRPCA-01 · Weighted singular-value penalty

## Scope

`voice_separation.weighted_rpca` implements the weighted low-rank penalty that
the source paper writes as $\|L\|_{w,*}=\sum_i w_i\sigma_i(L)$. It provides a
fixed-weight proximal step, a weighted IALM driver, and the paper's inverse
singular-value reweighting rule. The waveform pipeline accepts both weighted
modes with full SVD. It does not implement the gammatone front end, VAD, F0
estimation, or weighted partial/randomized SVD. The classical `rpca.ialm` and
`svd.full_svt` reference behavior is unchanged.

## API

```python
import numpy as np
from voice_separation.weighted_rpca import weighted_ialm, weighted_svt

# Fixed weights, e.g. a controlled comparison or the unit-weight control.
fixed = weighted_ialm(magnitude, weights=np.ones(min(magnitude.shape)))

# Inverse singular-value reweighting, initialized from L_0 = M.
reweighted = weighted_ialm(
    magnitude,
    weight_constant=max(magnitude.shape),  # paper's C > 0
    weight_epsilon=1e-6,  # paper's epsilon > 0
)

# One weighted proximal step. threshold = 1/mu inside IALM.
step = weighted_svt(matrix, threshold=1.0 / mu, weights=weights)

# End-to-end pipeline. Illustrative values only; choose/freeze on validation.
# The parameters are in normalized-magnitude units, not universal defaults.
from voice_separation.pipeline import PipelineConfig, separate

audio_result = separate(
    waveform,
    config=PipelineConfig(
        solver="weighted_reweighted",
        weight_constant=0.01,
        weight_epsilon=0.01,
    ),
)
```

`weights` must be finite, nonnegative, and sorted in nondecreasing order.
This is the condition under which Gu et al. prove the closed-form weighted
proximal solution. Decreasing or otherwise unordered weights require the
constrained quadratic program from Gu et al. and are intentionally rejected by
this focused API.

`weighted_svt(matrix, threshold, weights)` returns

- `matrix`: the thresholded dense matrix,
- `singular_values`: the full descending input spectrum of length
  `min(matrix.shape)`,
- `shrunk_singular_values`: the aligned output spectrum
  `max(sigma_i - threshold * w_i, 0)`. Discarded modes are exactly zero, so
  this array is enough to update the weights without a second SVD.

`weighted_ialm` returns a `WeightedRPCAResult` with `low_rank`, `sparse`,
`dual`, effective `lambda_`, final `weights`, `weighting`
(`"fixed"` or `"inverse_singular"`), the supplied `weight_constant` and
`weight_epsilon` (or `None`), a tuple of per-sweep `history`, and `stop_reason`
(`"converged"`, `"max_iterations"`, or `"zero_input"`). `converged` is false
only for an exhausted iteration budget.

Each `WeightedIteration` records the penalty `mu`, both stopping residuals, the
effective rank, the number of nonzero sparse entries, the weighted nuclear
norm at that sweep, the sparse $\ell_1$ norm, and the weights actually used.
`history[k].weights` are frozen during sweep `k`. With reweighting enabled,
`result.weights` is one update ahead of the last history entry.

## Objective and fixed-weight proximal map

For a data matrix $M$, weighted PCP is

$$
\min_{L,S}\ \|L\|_{w,*}+\lambda\|S\|_1
\quad\text{subject to}\quad L+S=M,
\qquad
\|L\|_{w,*}=\sum_i w_i\sigma_i(L),
$$

with $w_i\ge 0$. Gu et al. show that the weighted nuclear norm is generally
nonconvex, even for a fixed weight vector. Its proximal problem can nevertheless
be reduced to a convex quadratic program with the ordering constraint
$d_1\ge\cdots\ge d_n\ge0$. When the weights are nondecreasing,
$0\le w_1\le\cdots\le w_n$, the global solution has the closed form used here.
The low-rank block of the augmented Lagrangian is

$$
\min_L\ \sum_i w_i\sigma_i(L)+\frac{\mu}{2}\left\|A-L\right\|_F^2,
\qquad A=M-S+Y/\mu.
$$

The proximal point keeps the singular vectors of $A$ and applies

$$
\sigma_i^+=\max\left(\sigma_i(A)-\frac{w_i}{\mu},0\right).
$$

`weighted_svt(A, 1/mu, w)` implements exactly this formula for nondecreasing
weights. Because the input singular values are descending and the weights are
nondecreasing, the shrunk values remain descending and the closed form is
globally optimal for the weighted proximal subproblem. With $w_i=1$ this
reduces to ordinary singular-value thresholding; `weighted_svt` then reproduces
`full_svt`, and `weighted_ialm` reproduces the classical `ialm` iterates
exactly. The two implementations use different floating-point reductions for
the nuclear-norm diagnostic, so that history field can differ in the last bits
(about $10^{-15}$ on a seeded test matrix) even though the returned low-rank
and sparse arrays are identical; do not claim bitwise equality for every
history field.

## Weighted IALM driver

The driver intentionally preserves the verified classical reference
conventions:

$$
\begin{aligned}
L^+ &= \operatorname{SVT}_{1/\mu}^{w}(M-S+Y/\mu),\\
S^+ &= \operatorname{soft}_{\lambda/\mu}(M-L^++Y/\mu),\\
Y^+ &= Y+\mu(M-L^+-S^+).
\end{aligned}
$$

Initialization follows Lin, Chen and Ma and the repository baseline:
$S_0=0$, $Y_0=M/\max(\|M\|_2,\max_{ij}|M_{ij}|/\lambda)$, and
$\mu_0=1.25/\|M\|_2$ unless `mu` is supplied. The sparse threshold is
$\lambda/\mu$ with $\lambda=\lambda_\text{scale}/\sqrt{\max(m,n)}$. The dual
update and both stopping residuals use the same formulas as `rpca.ialm`; the
penalty grows by `rho` only when the dual test passes but the primal test does
not (Lin et al., Eq. (24)). Only the low-rank threshold is weighted.

### Fixed weights

Pass nondecreasing `weights` of length `min(M.shape)`. They are validated as
finite, nonnegative, and ordered, and are never modified in place. This mode is
intended for controlled comparisons: holding weights fixed isolates the effect
of the low-rank penalty from the effect of reweighting. It does not make the
weighted nuclear norm convex.

### Inverse singular-value reweighting

When `weights is None`, both `weight_constant` ($C$) and `weight_epsilon`
($\varepsilon$) are required and must be finite and positive. The paper's rule

$$
w_i^{(l+1)}=\frac{C}{\delta_i(L^l)+\varepsilon}
$$

is implemented with $\delta_i(L^0)$ taken from the singular values of
$L^0=M$. The weights are frozen during each sweep and refreshed after that
sweep from the singular values of its low-rank output. The shrunk spectrum
returned by `weighted_svt` supplies those values directly, so no second SVD is
needed for the update. A zero mode therefore receives weight $C/\varepsilon$;
$\varepsilon$ controls this cap and must not be zero. If $C/\varepsilon$
exceeds the float64 range, the zero-input path raises `FloatingPointError`
instead of returning infinite weights.

The paper's reweighting discussion also states
$0<\varepsilon<\min(\sqrt{C},C/\sigma_1(M))$. This module accepts any finite
positive $\varepsilon$ and treats the broader domain as a documented heuristic
extension; callers who want the paper's condition enforced should validate it
themselves.

### Input scaling and parameter units

`weighted_ialm` interprets $C$ and $\varepsilon$ in the amplitude units of its
input matrix. The audio pipeline divides each nonzero magnitude spectrogram by
$a=\|M\|_F$ before solving. Its `weight_constant` and `weight_epsilon`
configuration values are therefore defined directly in **normalized-magnitude
units**; fixed weights are dimensionless. The pipeline does not infer or
transform these values automatically. This gives BENCH-01 one explicit
convention: solver inputs and solver parameters are frozen in the same
unit-Frobenius domain.

For users who instead want a normalized run to reproduce a solver call made on
the original matrix, let $M_n=M/a$. The equivalent reweight parameters are
$C_n=C/a$ and $\varepsilon_n=\varepsilon/a$, which preserve each weight
$C/(\sigma_i+\varepsilon)$. Keep `lambda_scale`, `tolerance`, and $\rho$
unchanged; transform an explicit penalty to $\mu_n=a\mu$ and the dual
tolerance to $\eta_{d,n}=a\eta_d$. The default penalty already follows the
same scaling. These transformations follow from the solver's normalized dual
residual, which scales inversely with input gain. The public pipeline chooses
parameters directly in normalized units instead; it does not silently apply
this equivalence mapping.

The paper's empirical $C=\max(m,n)$ is not an amplitude-invariant default.
For the review case $M=\mathbf{1}_{8\times8}/8$, the Frobenius norm is one.
Using $C=8$, $\varepsilon=10^{-6}$ makes the solver report convergence with
$L=0$ and $S=M$. The same all-sparse outcome occurred on two seeded normalized
synthetic low-rank-plus-sparse fixtures. This is a parameter/model outcome,
not a failed equality residual or an arithmetic defect: at that weighting the
low-rank penalty is large relative to the sparse penalty. Bounded sanity
checks with other values produce different behavior, but do not establish a
universally suitable pair. BENCH-01 must freeze $C$ and $\varepsilon$ on
validation data, record them in normalized units, and report degenerate or
unsuccessful outcomes. The test split must not be used to choose them.

## Source-paper equations, deviations, and ambiguities

The source is Li, Hu and Wang (2023), DOI
[10.3390/s23063015](https://doi.org/10.3390/s23063015), PMC10056690. The
closed-form proximal condition is from Gu et al. (2017), DOI
[10.1007/s11263-016-0930-5](https://doi.org/10.1007/s11263-016-0930-5).

- **Eq. (2)** is the objective
  $\min \|L\|_{w,*}+\lambda\|S\|_1$ subject to $M=L+S$.
- **Eq. (3)** defines $\|L\|_{w,*}=\sum_i w_i\sigma_i$ but inconsistently
  prints $\sigma_i(M)$. The objective must use the singular values of the
  low-rank variable $L$; the implementation does so.
- **Eq. (6)** gives the inverse-singular reweighting above with $C>0$ and
  $\varepsilon>0$. The paper reports using $C=\max(m,n)$ empirically. This
  module treats $C$ and $\varepsilon$ as explicit caller inputs and does not
  silently choose them.
- **Eq. (9)** gives a piecewise closed form involving
  $c_1=\delta_i(M)-\varepsilon$ and
  $c_2=(\delta_i(M)+\varepsilon)^2-4C$. That expression belongs to a
  log-like singular-value surrogate and is **not** the ordinary fixed-weight
  nuclear-norm proximal map implemented here. The two formulas should not be
  interchanged. Eq. (9) is documented as a distinct paper formula and is not
  implemented in this task.
- **Printed Algorithm 1** initializes $L_0=M$ and $J_0=0$, updates the sparse
  block before the low-rank block, grows $\mu$ unconditionally, and its sparse
  subproblem omits $\lambda$. Those choices conflict with the repository's
  classical Lin--Chen--Ma reference, which was verified in RPCA-01. The
  weighted driver deliberately retains the classical reference: low-rank
  first, sparse threshold $\lambda/\mu$, and conditional penalty growth. This
  is a documented deviation from the paper's printed pseudocode, not an
  unrecorded change to the baseline.

## Nonconvexity and convergence caveats

The weighted nuclear norm is generally nonconvex even when its weights are
fixed. With data-dependent weights the outer problem is additionally
nonconvex because $w_i$ depends on $\sigma_i(L)$. Classical PCP recovery
guarantees and the usual convex-analysis arguments do not transfer
automatically. The alternating weight update and proximal sweep is a
fixed-point heuristic. It can cycle, stall, or converge to a local stationary
point, and different initializations or constants can produce different
answers.

The fixed-weight mode uses the same empirical residual test as the classical
solver: both the relative primal residual and the scaled sparse-change dual
residual must fall below their tolerances.

Inverse-weight mode adds a consistency check before reporting convergence.
Because the weights are refreshed at the end of a sweep, both residuals can be
zero while the refreshed weights make the next low-rank update move
materially. The driver therefore performs one provisional low-rank/sparse
update with the refreshed weights and requires the relative iterates to
change by less than the same tolerances. This check is still empirical. A
scalar regression case (`M=[[1.0]]`, $C=1.3125$, $\varepsilon=0.5$, $\mu=0.5$,
$\rho=1$) previously stopped at sweep 3 with $L=1$; the refreshed weight
$0.875$ then moved $L$ to $0.75$, a 25% change at a point reported as
converged. The driver now continues to the fixed point.

Passing either test certifies only that the last sweep and the refreshed-weight
lookahead are settled, not that the nonconvex problem has been solved globally. Exhausting `max_iterations` returns the last usable
iterate with `converged == False`. Report `stop_reason`, residuals, iteration
count, and the final weights alongside any comparison.

When fixed weights are nondecreasing, the weighted singular-value threshold is
the global solution of that sweep's weighted proximal subproblem. This is a
statement about the subproblem only: it does not make the weighted nuclear norm
convex, and it does not provide a global-convergence proof for the outer
reweighted iteration.

## Validation and expected behavior

`tests/test_weighted_rpca.py` covers:

- exact reproduction of `full_svt` and of the `ialm` iterates when all
  weights are one, with history diagnostics agreeing up to floating-point
  reduction differences (about $10^{-15}$);
- Python-scalar tolerance for the count diagnostics, matching NumPy releases
  where `np.count_nonzero` returns a Python `int`;
- the inverse-weight scalar regression where a zero-residual sweep is not yet
  a fixed point, and the zero-input overflow rejection for $C/\varepsilon$;
- zero, large, and nondecreasing nonunit weights and the expected
  singular-value shrinkage;
- rejection of decreasing weights, for which the closed form is not valid
  without the constrained quadratic-program fallback;
- the exact inverse-singular update
  $w_i=C/(\sigma_i(L)+\varepsilon)$ after the first sweep, checked against an
  independent SVD when every mode survives;
- rejection of wrong-length, decreasing, negative, nonfinite, and non-real
  weights, and of missing, zero, infinite, or NaN $C$ and $\varepsilon$;
- rejection of invalid solver parameters and matrices, including on zero
  input;
- zero-input behavior, frozen nonunit weights, diagnostics recomputed from
  returned iterates, absence of NaN/Inf, and no mutation of input arrays.

Run from the repository root:

```bash
uv sync --all-extras --locked
uv run --locked pytest
uv run --locked ruff check .
```

These checks establish numerical and API behavior on deterministic synthetic
matrices. They do **not** establish separation quality, parameter optimality,
or agreement with the paper's reported dataset results. No experimental
separation numbers are claimed here.

## Complexity

Each IALM sweep performs one dense economy SVD, costing
$O(mn\min(m,n))$ time, plus $O(mn)$ array work and up to $O(mnr)$ to assemble a
rank-$r$ low-rank iterate. Inverse reweighting adds one values-only SVD of $M$
at initialization (the spectral norm needed for the classical initialization
is its largest value); fixed-weight mode also computes a spectral norm there.
An eligible inverse-weight convergence decision performs an extra full SVD
lookahead. `WeightedRPCAResult.svd_decompositions` counts initialization,
iteration, and lookahead decompositions; `lookahead_svd_decompositions` reports
the lookahead subset. Elapsed time around `weighted_ialm` includes all of them.
Do not infer computational cost from `len(history)` alone. Memory is $O(mn)$ for working matrices and SVD factors;
each history entry stores $O(\min(m,n))$ weights plus scalar diagnostics.
For a large spectrogram, the dense SVD dominates. Weighted RPCA does not by
itself make the decomposition cheaper.

## Handoff

The pipeline can run weighted RPCA through `PipelineConfig` and the
`separate_audio.py` CLI. Weighted modes currently require full SVD. Choose
$C$ and $\varepsilon$ in normalized units, or supply fixed weights, and record
the solver mode and parameters alongside the same audio, mask and metric
settings used for classical variants. The weighted solver is not a complete
reproduction of Li et al.'s singing-voice system and does not itself establish
separation quality.
