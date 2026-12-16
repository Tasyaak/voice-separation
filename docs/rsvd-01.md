# RSVD-01 | Fixed-rank randomized SVD for classical RPCA

On a $384\times768$ rank-ten matrix, randomized SVT recovered all six surviving modes with relative output error $1.49\times10^{-15}$ in **8.30 ms**, compared with **50.54 ms** for full SVT and **13.88 ms** for partial SVT. At $48\times64$, full SVT was fastest. On the planted RPCA fixture, randomized IALM at the reference peak rank reached its 100-sweep budget. The standalone speedup therefore applies to the measured operator and spectrum. [Raw timings](../experiments/EXP-2026-12-16-rsvd-01/timing.csv) · [IALM runs](../experiments/EXP-2026-12-16-rsvd-01/outer.csv)

![Relative SVT error across three seeds and four sketch settings, and median times with min–max whiskers on two matrix sizes.](../experiments/EXP-2026-12-16-rsvd-01/summary.png)

## Algorithm and interface

For a finite real $m\times n$ matrix $A$, let $d=\min(m,n)$, target rank $1\le k\le d$, oversampling $p\ge0$, power count $q\ge0$, and sketch width $\ell=\min(k+p,d)$. Calculations use float64. Let $\operatorname{orth}$ be reduced Householder QR. With independent standard normal entries in $\Omega\in\mathbb R^{n\times\ell}$, form

$$
Q=\operatorname{orth}(A\Omega),\qquad
Z=\operatorname{orth}(A^T Q),\quad Q=\operatorname{orth}(AZ)\quad(q\text{ alternating pairs}).
$$

Compute $B=Q^TA=\widetilde U\widehat\Sigma V^T$ by economy SVD. Return the first $k$ columns of $Q\widetilde U$, their descending singular values, and the matching rows of $V^T$. Oversampling improves the search space while the reconstruction cap stays fixed. QR after each product preserves weaker directions during power iteration. Internally the kernel divides by the largest absolute entry and restores units before shrinkage. This protects the products over a wide input range. Pipeline input scaling and IALM penalty units follow PIPE-01. [Halko, Martinsson and Tropp, Algorithms 4.4 and 5.1](https://arxiv.org/abs/0909.4061) · [Classical IALM](rpca-01.md)

| Entry point | Return and random-state convention |
|---|---|
| `randomized_svd(A, *, target_rank, oversampling=8, power_iterations=1, random_state=0)` | `left, singular_values, right_t, diagnostics`. Shapes are $(m,k),(k,),(k,n)$. Integer seeds replay a PCG64 sketch. A supplied NumPy `Generator` consumes its existing stream. |
| `randomized_svt(A, tau, **options)` | `matrix, singular_values, diagnostics`. Surviving values are strictly positive and already shrunk by $\tau\ge0$. Their count is the effective rank. |
| `ialm(A, svd_backend="randomized", **options)` | Integer seed, one generator per solve, fresh draws on each randomized sweep. The fixed-rank history records coverage, accuracy and the actual method. |
| `PipelineConfig` and `scripts/separate_audio.py` | Same solver settings. The CLI records the seed, sketch parameters and sweep diagnostics in `run.json`. |

Zero input returns exact zeros and canonical orthonormal factors. At full sketch width the requested computation already spans the smaller dimension. The preselected `dense_boundary` path directly uses economy SVD and enforces the original cap. Both boundary paths consume no random draws. Failure of the numerical factorization propagates to the caller. Sketch accuracy or coverage never triggers a retry or rank increase.

For a genuine sketch the main products cost $O((q+1)mn\ell)$, with $O((q+1)(m+n)\ell^2)$ for QR and the reduced SVD. Checking the range takes an additional $O(mn\ell)$ product, checking the two singular equations costs $O(mnk)$, and reconstructing $s$ survivors costs $O(mns)$. The implementation holds dense input, scaled input, a temporary dense range residual or dense SVT output, and $O((m+n)\ell)$ sketch storage. Dense-boundary factorization costs $O(mnd)$. All backends pay for the original dense spectral-norm initialization once per IALM solve.

## What the diagnostics establish

Write $E=A-QB$, $h=\|E\|_F$, and $\widehat A_k=U_k\widehat\Sigma_kV_k^T$. The directly evaluated `range_residual_fro` is $h$ in input units. The direct subtraction costs a dense work array and avoids subtracting nearly equal squared energies.

| Field | Meaning |
|---|---|
| `method`, `target_rank`, `sketch_size`, `effective_rank` | Actual numerical path, requested cap $k$, configured width $\ell$, and number $s$ retained after shrinkage. |
| `relative_approximation_error` | $\|A-\widehat A_k\|_F/\|A\|_F$, evaluated by orthogonality as $\sqrt{h^2+\sum_{i>k}\widehat\sigma_i^2}/\|A\|_F$. Entries in the sum are the remaining projected values. The expression is subject to factorization roundoff. |
| `relative_triplet_residual` | Larger of $\|AV_k-U_k\widehat\Sigma_k\|_F$ and $\|A^TU_k-V_k\widehat\Sigma_k\|_F$, divided by $\|A\|_F$. This checks the returned $k$ pairs. An exact nonleading pair also passes it. |
| `orthogonality_error` | Larger of $\|U_k^TU_k-I\|_F$ and $\|V_k^TV_k-I\|_F$. A value above $64\epsilon\max(m,n)$ raises a factorization error. |
| `guard` | $\widehat\sigma_{k+1}$ when available. Projection is a contraction, so this is a **lower** bound on the true $\sigma_{k+1}$ in exact arithmetic. A sketch with $p=0$ has no extra triplet. Silence has a known zero tail. |
| `omitted_upper` | $H=\sqrt{g_s^2+h^2}$, where $g_s$ is the first projected singular value after the **survivors**. Use zero when the projected block is exhausted. $H$ upper-bounds $\sigma_{s+1}(A)$ in exact arithmetic. |
| `threshold`, `margin` | $\tau$ and comparison allowance $\delta=8\epsilon\max(m,n)\|A\|_F$ in input units, floored at the smallest positive float64 on nonzero input. |

To see the upper bound, truncate $QB$ at $s$. Its discarded part has spectral norm $g_s$ and its columns are orthogonal to the columns of $E$. For any unit $x$, the squared reconstruction error in direction $x$ is at most $g_s^2+h^2$. The best rank-$s$ spectral error is $\sigma_{s+1}(A)$. A diffuse tail can make $h$ large even when every omitted singular value individually lies below $\tau$. The margin protects ordinary comparisons near the cut. These floating-point diagnostics use engineering tolerances in place of interval arithmetic.

| Coverage | Decision and interpretation |
|---|---|
| `insufficient` | The guard exceeds $\tau+\delta$. At least $k+1$ modes survive in exact arithmetic up to the comparison allowance. |
| `estimated_covered` | On a genuine sketch $H<\tau-\delta$. The $s$ computed survivors account for the above-threshold count within numerical resolution. Their vectors can still be inaccurate. |
| `uncertain` | The bound or a boundary guard fails to separate the omitted spectrum from the threshold. The operator may still agree with full SVT. |
| `complete` | Zero input, or the dense boundary with every mode included or the cap guard safely below threshold. |

`prox_accuracy_verified` requires supported coverage and either an empty output or a relative triplet residual below $64\epsilon\max(m,n)$ (equality is accepted). Checking all $k$ triplets is conservative when fewer survive. In exact arithmetic, with exact active triplets and an orthogonal complement below $\tau$, shrinking the active block gives full SVT. For approximate active triplets, the two singular equations measure the cross-block errors. Removing those errors gives a nearby matrix with the computed active block and a subthreshold complement when $H$ clears the threshold. SVT is nonexpansive in Frobenius norm. The check therefore concerns accuracy in units of **input norm**. Relative error against an arbitrarily small SVT output can be larger.

IALM still stops on the sweep selected by the original primal and dual tests. If those tests pass, any insufficient sweep gives `inexact_svt`. Otherwise any uncertain coverage or unverified proximal accuracy gives `unverified_svt`. Only supported sweeps can produce `converged`. Budget exhaustion remains `max_iterations` and preserves the diagnostics. The full and ARPACK paths retain their previous policies. [SVD-01 coverage failure and correction](svd-01.md)

## Numerical results

Seven matrix/cap cases use common float64 inputs. The slowly decaying fixture has $\sigma_j=8/\sqrt j$, $\tau=3.05$, and six true survivors. At cap eight, the optimal relative *raw rank-eight approximation* error is 0.625. The table reports a different quantity, $\|\widehat D_\tau-D_\tau(A)\|_F/\|D_\tau(A)\|_F$, across PCG64 seeds 0, 1 and 2. [All 32 operator measurements](../experiments/EXP-2026-12-16-rsvd-01/operator.csv)

| Oversampling | Power iterations | Relative SVT error, min–max | Returned survivors |
|---:|---:|---:|---:|
| 0 | 0 | 61.9–74.6% | 2–3 |
| 8 | 0 | 37.4–51.2% | 4–5 |
| 8 | 1 | 4.95–7.72% | 6 |
| 8 | 2 | 1.03–1.46% | 6 |

In the raw CSV, the full backend supplies the optimal rank-cap reference in `svd_error` and the uncapped reference in `svt_error`. Partial triplet residuals use the leading computed singular value as their denominator. Randomized triplet residuals use the input Frobenius norm. The partial tail bound excludes its guard, while the randomized omitted bound includes the entire discarded projected spectrum through its largest value. Blank cells denote unavailable or inapplicable diagnostics.

Every randomized call on this spectrum reported uncertain coverage at cap eight. For seed 0 with two powers the raw approximation error reached 0.626, the triplet residual was 0.0282 and the omitted bound was 9.12 against $\tau=3.05$. ARPACK reproduced full SVT to $1.64\times10^{-15}$ and also reported uncertain coverage online. At cap four both approximate backends identified insufficiency.

On the SVD-01 repeated-value fixture, $\tau=2$ with ten copies of 10. Cap eight produced relative SVT error 0.447 and flagged insufficiency. At cap ten randomized SVT returned ten survivors. Its omitted bound was 1.294, but triplet residual $1.71\times10^{-4}$ and relative operator error $1.72\times10^{-4}$ exposed inaccurate directions. The code recorded `estimated_covered` and `prox_accuracy_verified=False`. A separate exact nonleading-sketch regression deliberately hides a singular value of 9 behind a guard of 0.3. It checks that a near-zero triplet residual still yields `uncertain`. In the one-ULP threshold fixture the dense-boundary cap was uncertain despite relative SVT error below $5\times10^{-17}$.

**Standalone timing.** Both rotated matrices have ten nonzero singular values with the same spectrum and six values above $\tau=1$. Fixed backends use cap six. Randomized SVT uses $p=8,q=1$, seed 0. Timings include validation, RNG setup, diagnostics and output assembly. Reference comparisons run outside the timed region. Each backend received one warm-up then five interleaved calls in rotating order. Values are median milliseconds with the observed min–max. [Individual timings and output errors](../experiments/EXP-2026-12-16-rsvd-01/timing.csv)

| Matrix | Full | Partial | Randomized | Full / randomized |
|---|---:|---:|---:|---:|
| $48\times64$ | 0.257 (0.240–0.421) | 1.173 (1.135–1.989) | 0.699 (0.412–0.894) | 0.37× |
| $384\times768$ | 50.54 (50.08–54.51) | 13.88 (11.99–14.64) | 8.30 (7.54–9.25) | 6.09× |

On both matrices, all three methods returned six survivors. Randomized relative SVT error was below $3.2\times10^{-15}$ and orthogonality error below $3\times10^{-15}$. The input-relative raw approximation error of 0.0473 includes the four subthreshold modes that full SVT also discards. Peak process memory was outside this experiment.

**Whole-solver timing and recovery.** Runs reproduce the RPCA-02 seed-17 planted matrix at its original gain and the SVD-01 two-block control. Each backend used the same Lin initialization, penalty update, tolerances $10^{-7}$ and $10^{-5}$, and 100-sweep budget. Timings include initialization, one warm-up excluded, three interleaved repeats. The full reference was timed in each cap group. The table shows it once per fixture, from the larger-cap group. Errors use planted component norms except for the zero planted sparse component in the block fixture, where the sparse error is absolute. [All 36 timed solves with residuals and coverage counts](../experiments/EXP-2026-12-16-rsvd-01/outer.csv)

| Fixture | Backend / cap | Stop | Sweeps | Primal / dual | $L$ / $S$ error | Median ms |
|---|---|---|---:|---|---|---:|
| Random 17 | Full | converged | 39 | 9.87e-8 / 2.15e-6 | 1.76e-7 / 9.39e-8 | 16.96 |
| Random 17 | Partial / 3 | unverified_svt | 39 | 9.87e-8 / 2.15e-6 | 1.76e-7 / 9.39e-8 | 64.21 |
| Random 17 | Randomized / 3 | max_iterations | 100 | 2.15e-3 / 4.34e-5 | 3.22e-3 / 5.76e-4 | 39.77 |
| Random 17 | Partial / 2 | max_iterations | 100 | 0.289 / 9.34e-3 | 0.434 / 0.0845 | 126.39 |
| Random 17 | Randomized / 2 | max_iterations | 100 | 0.289 / 9.34e-3 | 0.434 / 0.0844 | 41.75 |
| Two blocks | Full | converged | 5 | 3.63e-16 / 0 | 3.63e-16 / 0 | 0.51 |
| Two blocks | Partial / 2 | converged | 5 | <1e-15 / 0 | <1e-15 / 0 | 6.02 |
| Two blocks | Randomized / 2 | converged | 5 | 3.10e-16 / 0 | 3.10e-16 / 0 | 1.73 |
| Two blocks | Partial / 1 | inexact_svt | 7 | 8.57e-16 / 0 | 0.124 / 4 | 10.13 |
| Two blocks | Randomized / 1 | inexact_svt | 7 | 5.18e-16 / 0 | 0.124 / 4 | 2.20 |

**Audio integration.** The CLI read 0.5 s from the validation mixture for DSD100 Dev track 055, starting at 2 s. The stored mixture matched its SHA-256 entry in the frozen manifest. The reloaded 44.1 kHz FLOAT stems had the expected length and finite samples. Their sum had relative error $2.24\times10^{-8}$ against the mono input. The cap-six run reached its 20-sweep budget, with final rank two and 13 uncertain sweeps. Only the validation mixture entered this check. [Configuration and per-sweep smoke record](../experiments/EXP-2026-12-16-rsvd-01/smoke.json)

## Reproduction and handoff

Run from the repository root in native PowerShell. The locked Windows run used a Ryzen 7 5700U, Python 3.12.16, NumPy 2.5.5 and SciPy 1.18.1. The manifest captures library builds, threads, seeds, timing protocol, base commit, dirty flag, source hashes and evidence hashes. Numerical comparisons across processes should allow roundoff and basis rotations within repeated subspaces. [Run manifest](../experiments/EXP-2026-12-16-rsvd-01/manifest.json)

~~~powershell
$env:OPENBLAS_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
# If the optional study/test packages are missing
uv sync --locked --extra dev --extra plots --extra metrics --inexact
uv run --no-sync python scripts/validate_randomized_svt.py --audio-smoke --output artifacts/rsvd-01-replay
uv run --no-sync pytest
uv run --no-sync ruff check .
uv run --no-sync ruff format --check .
uv run --no-sync python scripts/check_english.py
uv lock --check
~~~

**Verification.** All 104 focused regressions and all 216 repository tests passed. The suite emitted one existing BSS Eval deprecation warning. Ruff lint and formatting, the English-text check and the lockfile check passed. A separate-process replay reproduced every operator measurement and every coverage and stopping decision. The largest absolute difference in the non-timing outer CSV fields was below $5\times10^{-16}$. A replay of SVD-01 also matched its recorded classifications in all 12 operator cases, three multiplicity controls, six outer runs and 151 partial sweeps.

Omit `--audio-smoke` to reproduce all synthetic tables and the figure without audio files. The figure reads the exported operator and timing CSVs. To keep the stems and inspect the per-sweep decisions, run the CLI directly.

~~~powershell
$manifest = Get-Content -Raw data/manifests/dsd100subset.json | ConvertFrom-Json
$track = $manifest.tracks | Where-Object { $_.id -eq '055' -and $_.split -eq 'validation' }
$wav = Join-Path $manifest.extracted_root $track.mixture.path
uv run --no-sync python scripts/separate_audio.py "$wav" --start-seconds 2 --duration-seconds 0.5 --svd-backend randomized --target-rank 6 --oversampling 8 --power-iterations 1 --random-state 0 --max-iterations 20 --output-dir artifacts/rsvd-01-audio
~~~

**ADAPT-01** can use the guard to detect a definite cap failure and the range bound plus triplet residuals to diagnose uncertainty. A sufficient cap with inaccurate vectors can call for a better subspace. Rank changes and an uncapped dense fallback require separate decisions and logs. **BENCH-01** can select the backend now. Freeze cap, oversampling, power count and seed protocol on validation, keep preprocessing and stopping settings paired, and report coverage, proximal accuracy, whole-solve time and convergence alongside quality and memory. These synthetic timings and the waveform-sum check provide no estimate of held-out separation quality.
