# RPCA-02 | Recovery of planted components with full-SVD IALM

Eight of nine runs met both stopping tests. Six recovered both planted components.
The two structural counterexamples reconstructed the input within tolerance while
losing most or all of one component. On a single recoverable mixture, changing its
gain changed the iteration count from 145 to 39 to 19. This study supplies a
full-SVD reference for later comparisons using the solver from [RPCA-01](rpca-01.md).

![Left: gain changes the sweep at which the same mixture meets feasibility. Right: errors for both components of every fixture, with the recovery tolerance marked.](../experiments/EXP-2026-12-13-rpca-02/recovery.png)

## Design and criteria

For each signed, noiseless matrix $M=L_0+S_0$, Principal Component Pursuit (PCP)
minimizes the nuclear norm of $L$ plus $\lambda$ times the entrywise 1-norm
of $S$, subject to $L+S=M$. The rectangular choice gives
$\lambda=1/\sqrt{64}=0.125$. Exact recovery has a high-probability guarantee
under quantitative incoherence, rank, and random-support sparsity assumptions.
Our finite fixtures mimic or deliberately violate those assumptions. The
theorem supplies no certificate for these particular draws.
[Candès et al., §1.4, Theorem 1.1](https://arxiv.org/abs/0912.3599)

- **Random references.** On a 48 by 64 grid take the thin QR factors of two
  independent standard Gaussian matrices with three columns. Set
  $L_0=U\operatorname{diag}(16,8,4)V^T$. This keeps the nonzero condition
  number at 4 while varying the orientation of the singular spaces. Pick 96
  distinct locations uniformly without replacement and place independent
  equiprobable signs times 2 there. The 3.125% corruption has Frobenius norm
  $2\sqrt{96}$, comparable with the low-rank norm $\sqrt{336}$. Neither
  term is negligible. The modest rectangular grid permits repeat runs with full
  SVD. Consecutive PCG64 seeds 17, 18, and 19 provide three individual draws.
- **Structure.** Starting from seed 17, replace only the low-rank term by a
  single entry of 16 at (0,0), or replace only the sparse term by two whole
  columns of 2. The column fixture keeps the corruption count and amplitude.
  These give two opposite directions of leakage with analytical explanations below.
- **Budget and gain.** Truncate the seed-17 reference to five sweeps for a
  deliberately unfinished iterate. In separate runs pass $cM$ with gains
  $10^{-6}$ and $10^6$, using $cL_0,cS_0$ as truth. Both gains are
  well within float64 range. One control divides the dual tolerance by the
  large gain to isolate the scale dependence. All nine cases were specified
  before measuring recovery.
- **Solver.** The public float64 IALM entry point uses full dense SVT,
  $\mu_0=1.25/\|M\|_2$, and $\rho=1.6$. The budget is 5,000 sweeps except
  for the five-sweep control. The reference increases the penalty only when
  the dual test passes and another sweep is needed.
  [Lin, Chen & Ma, Algorithm 5 and §4, Eqs. 21–24](https://arxiv.org/abs/1009.5055)

Three decisions are evaluated separately.

1. **Feasibility** holds when $p=\|M-L-S\|_F/\|M\|_F<10^{-7}$. We recompute
   the final value from the returned matrices. The trace also identifies the
   first feasible sweep.
2. **Numerical convergence** is the solver's stop reason. It requires both
   feasibility and $d=\mu_k\|S_{k+1}-S_k\|_F/\|M\|_F<10^{-5}$ in the same
   sweep (control $10^{-11}$). The sparse-change test bounds a normalized
   subgradient discrepancy. Finite stopping does not certify exact optimality.
3. **Planted recovery** requires both relative Frobenius errors
   $e_X=\|\hat X-X_0\|_F/\|X_0\|_F$, for $X=L,S$, to be below $10^{-4}$.
   This study tolerance means less than 0.01% error in each nonzero component.
   It allows for finite iteration error and is independent of the stopping flag.

The result table also records the surviving SVT rank, maximum rank over all
sweeps, and a feasible objective ratio. The ratio compares the cost of
$(\hat L,M-\hat L)$ with the known planted cost. Using the feasible pair
avoids attributing a reduced cost to a reconstruction error. A ratio below one
rules out optimality of the planted split beyond rounding. A ratio near one
alone cannot establish component recovery.

## Measured results

| Case | Stop | Sweeps | Final $p$ | Final $d$ | $e_L$ | $e_S$ | Final rank | Recovered |
|---|---|---:|---:|---:|---:|---:|---:|---|
| Random 17 | Converged | 39 | 9.87e-8 | 2.15e-6 | 1.76e-7 | 9.39e-8 | 3 | Yes |
| Random 18 | Converged | 32 | 3.02e-8 | 6.02e-7 | 4.93e-8 | 2.04e-8 | 3 | Yes |
| Random 19 | Converged | 51 | 8.86e-8 | 3.52e-6 | 1.59e-7 | 8.81e-8 | 3 | Yes |
| Spike | Converged | 3 | 9.06e-17 | 2.36e-17 | 1.00 | 0.816 | 0 | No |
| Columns | Converged | 429 | 9.73e-8 | 9.69e-6 | 1.05 | 0.986 | 4 | No |
| Budget 5 | Limit | 5 | 2.61e-2 | 4.34e-4 | 4.19e-2 | 1.58e-2 | 3 | No |
| Small gain | Converged | 145 | 9.36e-10 | 9.58e-6 | 2.13e-9 | 1.53e-9 | 3 | Yes |
| Large gain | Converged | 19 | 6.53e-8 | 1.66e-11 | 1.20e-7 | 6.83e-8 | 3 | Yes |
| Gain control | Converged | 39 | 9.87e-8 | 2.15e-12 | 1.76e-7 | 9.39e-8 | 3 | Yes |

The three unit-gain random cases recover the planted rank and both components.
The five-sweep run already has the correct rank, yet its low-rank error is
4.19%. At normal budget the same input recovers both components on sweep 39.
[Full-precision per-case metrics](../experiments/EXP-2026-12-13-rpca-02/metrics.csv)

**Why the structural failures are predictable.** The spike has nuclear cost
16. Moving it into the sparse term increases the weighted sparse cost by at
most 2 by the triangle inequality. The planted split is therefore strictly
suboptimal. The solver assigns the entire mixture to the sparse component,
with feasible cost 0.6375 times the planted cost. For the columns, the sparse
penalty is $96(2)/8=24$. Moving both columns into $L$ increases its nuclear
cost by at most $2\sqrt{96}\approx19.60$, since the block has rank one. Again the
planted split cannot minimize PCP. The result has rank four and feasible cost
0.91085 times the planted cost. It first met the primal threshold at sweep 137
and met both thresholds at sweep 429.

**Why gain changes the stopping time.** For $c>0$, homogeneity of both terms
maps every exact PCP solution to its scaled counterpart. Along corresponding
IALM sweeps the primal variables scale by $c$, the default penalty by $1/c$,
and the multiplier is invariant. Thus $p$ is unchanged and $d$ scales by
$1/c$ until a different penalty decision changes the trajectory. In the small,
unit, and large gain runs the penalty increased 0, 9, and 18 times respectively.
At small gain, feasibility first passed at sweep 102, 43 sweeps before stopping.
All three gains recovered the planted components for this draw. Faster stopping
did not establish a general accuracy or speed advantage.

At large gain, dividing the dual tolerance by $10^6$ restored the unit-gain
penalty decisions and all 39 rank values. After undoing the gain, the final
components differed from the unit-gain estimates by relative Frobenius errors
of 6.3e-16 or less. This is an experimental control for the stopping law.
Production input scaling belongs to PIPE-01.

## Reproduction and handoff

From the repository root in PowerShell, use the locked environment and request
one BLAS thread. With an existing environment, the first command preserves other
installed extras.

```powershell
uv sync --locked --extra dev --extra plots --inexact
$env:OPENBLAS_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
uv run --no-sync python scripts/validate_rpca.py
uv run --no-sync pytest
uv run --no-sync ruff check .
uv run --no-sync python scripts/check_english.py
```

The runner holds the fixed experiment configuration. Each invocation writes
to `artifacts/EXP-2026-12-13-rpca-02/` by default. Supply `--output` to keep
a separate replay. The directory contains the per-case CSV, figure, manifest,
and `history.csv` with scalar diagnostics for every sweep. Each case's NPZ
contains the exact input, both planted components, both estimates, and the
final low-rank spectrum. The manifest records source and input provenance,
CPU, software, thread settings, per-call elapsed times, and CSV hashes.
The compact snapshot is under `experiments/`. Timing samples describe the run
environment and do not support a benchmark claim.
[Run manifest](../experiments/EXP-2026-12-13-rpca-02/manifest.json) ·
[Experiment registry](../experiments/registry.csv)

For **SVD-01**, replay a stored input with identical scaling, initialization,
tolerances, and budget. Compare approximated components with both the full-SVD
estimates and the planted truth. Align sweep numbers, use the logged $1/\mu_k$
as the SVT threshold, and inspect the first rank or residual disagreement.
To isolate a single SVT error, evaluate both backends on the same pre-threshold
matrix during replay. Separate outer runs can reach different matrices after
the first disagreement. For **STAB-01**, the gain triplet and compensated control
provide a reference for separating a changed stopping schedule from a changed
proximal map.

For the report or slides, the figure and the spike/columns examples support a
claim about optimizer diagnostics and source identifiability. The suite covers
one shape, one nonzero reference spectrum, three random draws, and one BLAS
environment. It provides no recovery-rate estimate or evidence about audio
quality, difficult spectral tails, float32, or runtime at spectrogram scale.
Different LAPACK implementations may round differently near decision thresholds.
