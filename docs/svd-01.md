# SVD-01 | Fixed-rank SVT in classical RPCA

Three leading modes reproduced the reference solver's 39 sweeps on the RPCA-02 seed-17 mixture. Two modes first missed a surviving singular value on sweep 3 and exhausted the common budget. On a second fixture, an under-ranked run met both stopping tolerances with a provably suboptimal split. [Outer results](../experiments/EXP-2026-12-14-svd-01/outer.csv)

## API and integration

~~~python
from voice_separation.rpca import ialm
from voice_separation.svd import partial_svt

L, positive_shrunk_values, evidence = partial_svt(A, tau, target_rank=r)
reference = ialm(M)
trial = ialm(M, svd_backend="partial", target_rank=r)
for sweep, evidence in zip(trial.history, trial.svt_history):
    print(sweep.rank, evidence.threshold, evidence.guard, evidence.coverage, evidence.method)
print(trial.stop_reason, trial.converged)
~~~

The matrix kernels take a finite, nonempty, real matrix and compute in float64. The requested integer cap lies in $[1,d]$, $d=\min(m,n)$. Effective rank can be zero. The full backend takes no target rank. A standalone threshold must be finite and nonnegative. The return values have input units, and the surviving shrunk values are descending.

Only the low-rank update dispatches on the backend. Both implementations share shrinking and reconstruction. Initialization still uses a dense spectral norm. The sparse and dual steps, conditional penalty growth, two stopping comparisons and iteration budget use the reference code. The existing outer iteration records keep their schema. The partial result adds one scalar diagnostics record per sweep. Full runs and zero inputs have an empty SVT history. [RPCA-01 reference](rpca-01.md)

## Exact operator and rank budget

For descending singular values, $A=U\operatorname{diag}(\sigma)V^T$, define $D_\tau(A)=U\operatorname{diag}((\sigma_i-\tau)_+)V^T$. Cai, Candès and Shen, §2.1, Eqs. (2.2)–(2.3) and Theorem 2.1, identify this operator as the minimizer of $\tfrac12\|X-A\|_F^2+\tau\|X\|_*$. Classical IALM calls it on $A=M-S_k+Y_k/\mu_k$ with $\tau=1/\mu_k$. [Cai et al.](https://arxiv.org/pdf/0810.3286) · [Lin, Chen and Ma, Algorithm 5](https://arxiv.org/pdf/1009.5055)

Write $A_r=\sum_{i\le r}\sigma_i u_iv_i^T$. Orthogonality gives the optimal raw truncation error and the error of the capped proximal step in exact arithmetic:

$$
\|A-A_r\|_F^2=\sum_{i>r}\sigma_i^2,\qquad
\|D_\tau(A)-D_\tau(A_r)\|_F^2=\sum_{i>r}(\sigma_i-\tau)_+^2.
$$

With exact leading triplets, equality with full SVT holds precisely when $r=d$ or $\sigma_{r+1}\le\tau$. Equality at the threshold discards the mode. Splitting a repeated value by the cap can produce several equally good truncated matrices. Their distance to full SVT is the same, so the validation compares spectra, residuals and output matrices without imposing vector signs or a basis within a repeated subspace.

## Triplets, threshold coverage and failures

For $q=r+1<d$, SciPy ARPACK SVDS requests $q$ leading singular triplets. Its implicitly restarted symmetric Lanczos iteration applies the smaller of $B^TB$ and $BB^T$ by matvecs, with $B=A/\max_{ij}|A_{ij}|$. For a tall matrix, a Ritz basis $Q$ approximates the leading right singular space. The thin SVD $BQ=P\Sigma W^T$ gives the triplets $(P,\Sigma,QW)$. For wide matrices the roles of the two sides exchange. Entry scaling limits overflow and underflow in Gram products. Singular values return to original units before comparison and shrinkage. This internal operation has no effect on the outer solver's input-scaling convention. [SciPy SVDS, Parameters and Notes](https://docs.scipy.org/doc/scipy/reference/generated/scipy.sparse.linalg.svds.html)

Each call uses largest magnitude, machine-precision solver tolerance, a Gaussian starting vector from PCG64 seed 0 and SciPy's default Krylov dimension and iteration budget. Sorting permutes both vector factors with the values. All $q$ triplets, including the extra guard, participate in the quality checks. At most $r$ participate in reconstruction.

Let $e$ be the larger Frobenius norm of $BV-U\Sigma$ and $B^TU-V\Sigma$, divided by the leading computed singular value of $B$. The orthogonality diagnostic is the larger of $\|U^TU-I\|_F$ and $\|V^TV-I\|_F$. Both must be at most $64\epsilon\max(m,n)$, with float64 epsilon $\epsilon$. These dimension-scaled limits allow for accumulation error. Small residuals show that vectors satisfy the singular equations accurately. Even an exact singular triplet from the middle of the spectrum satisfies both equations. Leading-subspace identification requires evidence about the complement.

The guard $g=\widehat{\sigma}_{r+1}$ estimates the first omitted value. Its ambiguity band has half-width $\delta=(8\epsilon\max(m,n)+e)\widehat{\sigma}_1$ in input units, floored at the smallest positive float64. Dense results omit the iterative residual term. The factors 8 and 64 are engineering tolerances. The band provides no rigorous enclosure for missed modes. Classification concerns the cap. A retained value close to the threshold can also change the effective rank under rounding.

A repeated singular value illustrates the failure of a single-vector Krylov search. If $P$ projects onto an eigenspace of the Gram matrix $G$ with eigenvalue $\lambda$, then $PG^jv=\lambda^j Pv$. All powers of one start vector explore only one direction there in exact arithmetic. Roundoff and restarts can introduce other directions; the returned multiplicity can depend on the build. Residual and orthogonality tests check the vectors returned and cannot count missing vectors. [Templates for the Solution of Algebraic Eigenvalue Problems, Multiple Eigenvalues](https://www.netlib.org/utk/people/JackDongarra/etemplates/node106.html)

For an independent consistency check, let $s_1,\ldots,s_q$ be the computed values of the **entry-scaled** matrix $B$, and set $E=\|B\|_F^2-\sum_{i=1}^q s_i^2$. If these are the true leading values, every remaining value is at most $s_q$, hence $E\le(d-q)s_q^2$. Conversely, even for an exact **nonleading** block of orthonormal singular triplets, $E$ is the squared Frobenius norm of the complement. Its largest singular value is at most $\sqrt E$. A violation of the first inequality gives a reason to reject the block. Passing that inequality alone does not establish coverage.

In floating point the code permits slack $b=8(mn\epsilon+e+o)\|B\|_F^2$, where $o$ is the larger orthogonality error. If $E>(d-q)s_q^2+b$, the existing dense retry recomputes the triplets at the original cap. Otherwise the code records $H=\max|A_{ij}|\sqrt{\max(0,E)+b}$ as `tail_fro_upper` in input units. This bound excludes all $q$ returned triplets, so **both** the guard and $H$ must clear the threshold. The slack accounts conservatively for the global energy reduction, the approximate triplets and cancellation. It is a numerical allowance, not an interval-arithmetic proof. A diffuse tail or small threshold relative to the energy roundoff floor can leave coverage unresolved.

| Coverage | Interpretation |
|---|---|
| `estimated_covered` | Both $g$ and $H$ are below $\tau-\delta$ and the triplet checks passed. This is numerical evidence for threshold coverage. |
| `insufficient` | $g>\tau+\delta$. Even the computed guard survives shrinkage. The result preserves the requested cap. |
| `uncertain` | The guard is inside its ambiguity band, or the guard clears the threshold but the complement bound does not. The result may still agree with full SVT. |
| `complete` | Zero input, all modes included, or dense reference with a guard separated below threshold. Dense comparisons are subject to floating-point precision. |

Zero input takes an exact shortcut. When $r+1\ge d$, ARPACK cannot provide the requested guard block. The `dense_boundary` path uses dense economy SVD and still enforces the cap, including $r=d-1$. Nonconvergence, malformed or nonfinite triplets, excessive residuals, orthogonality loss or an impossible leading-block energy budget trigger one `dense_retry`. It records the reason and also enforces the original cap. A failed dense decomposition raises, with the earlier failure attached if present. Unrepresentable singular values or outputs raise. Insufficiency or uncertainty alone never expands the rank. Empty iterative-quality fields denote unavailable measurements.

The outer tests stop on the same sweep as prescribed by IALM. If they pass, any known insufficient sweep takes precedence and gives `inexact_svt`. Uncertain sweeps without a known insufficiency give `unverified_svt`. Both return the stopped iterates and `converged=False`. A partial `converged` means both tests passed and every sweep had complete or numerically supported coverage. Budget exhaustion still gives `max_iterations`; zero input is the exact shortcut. Integration and benchmarking should retain the stop reason alongside the sweep evidence. The exact low-rank subgradient identity may acquire a proximal-error term, which the sparse-change residual cannot measure. Lin's Theorem 2 assumes the prescribed updates and a nondecreasing penalty with divergent reciprocal sum. It supplies no convergence guarantee for arbitrary truncation. [Lin et al., Algorithm 5, Theorem 2 and §4, Eqs. (21)–(24)](https://arxiv.org/pdf/1009.5055)

## Alternatives and cost

Slicing a dense SVD isolates ideal truncation loss but pays for every triplet. An above-threshold guard can expose an insufficient cap. A below-threshold guard can also occur when the solver skipped leading modes. The energy reduction adds one $O(mn)$ pass with scalar auxiliary storage, using the scaled input already available. Ambiguity alone does not launch a dense factorization. A larger Krylov space or a different starting vector could repair a particular multiplicity miss but would still leave the complement unchecked. Raw tail energy answers a different question, as the two error formulas show. PROPACK bidiagonalization is also a reasonable choice, particularly when small singular values matter. ARPACK uses the existing SciPy dependency and supports controlled initialization. Its implicit Gram operator squares the nonzero condition number. Scaling addresses dynamic range, while spectral gaps, conditioning and starting-subspace overlap still affect accuracy. A dense SVD remains the small-matrix reference.

Lin et al. already discuss partial SVD, use rank prediction in §4 Eq. (17), and suggest sparse-first updates for efficiency. E1 holds the rank fixed and keeps the reference sweep. The local zero-dual, unconditional penalty-growth sketch and Li et al.'s weighted Algorithm 1 would change the comparison. A guard from an arbitrary randomized sketch would need independent evidence about its unseen subspace. [Lin et al., §4](https://arxiv.org/pdf/1009.5055) · [Li, Hu and Wang, §3](https://doi.org/10.3390/s23063015)

For $t$ Gram matvecs, dense products cost $O(tmn)$. With Krylov dimension $h$, basis orthogonalization can cost $O(tdh)$, plus projected restart solves. Refinement and checks add $O(mnq+(m+n)q^2)$, and rank-$s$ output assembly costs $O(mns)$. The dense reference costs $O(mnd)$. Partial storage includes $O((m+n)q+dh+h^2)$ for factors and Krylov workspace plus $O(mn)$ for the input, scaled copy and output. A dense retry incurs the attempted partial work and full factorization costs. IALM also keeps dense iterates, the one-time full spectral norm and per-sweep scalar history. Small inputs, large caps, clustered spectra, extra sweeps or retries can erase a partial speed advantage. Peak process memory was not measured.

## Reproduction of the repeated-leading-value failure

For $A=\operatorname{diag}(10,\ldots,10,1,\ldots,0.1)$ use ten copies of 10 followed by 14 linearly spaced values from 1 to 0.1, and $\tau=2$. The full SVT has ten singular values of 8. The validation runner calls raw SciPy SVDS with the previous settings and compares its guard-only result and the public backend against the same dense reference. The locked Windows environment reproduced the reported raw survivor counts and errors. [Measured multiplicity controls](../experiments/EXP-2026-12-14-svd-01/multiplicity.csv)

| Cap | Raw guard | Raw survivors | Raw absolute SVT error | Reviewed method / coverage | Returned survivors | Absolute SVT error |
|---:|---:|---:|---:|---|---:|---:|
| 8 | 0.86154 | 6 | 16 | Dense retry / insufficient | 8 | $8\sqrt2$ |
| 10 | 0.93077 | 9 | 8 | Dense retry / complete | 10 | 0 |
| 11 | 0.93077 | 10 | $2.02\times10^{-14}$ | ARPACK / estimated covered | 10 | $2.02\times10^{-14}$ |

All three raw triplet residuals were below $4\times10^{-15}$. Cap 8 cannot recover ten survivors. The retry reaches its best possible Frobenius error. Cap 10 has enough slots: the original error came entirely from a missed direction. Its scaled complement energy was 1.035 against a maximum of 0.113 under the leading-block hypothesis. Cap 11 had a complement bound of 1.860 in input units, safely below 2. Unit tests also inject exact, nonleading triplets, making the regression independent of ARPACK finding a particular basis. Two diffuse-tail controls show that an inconclusive budget is possible with either zero or material SVT error.

## Numerical evidence

Twelve standalone cases cover wide and tall shapes, well-separated and slowly decaying spectra, a repeated value across the cut, a one-ULP threshold crossing, a condition number of $10^{12}$, zero threshold, all modes discarded, a last-mode guard, a single row and silence. Full SVD supplies raw values and ideal tails, full SVT the reference output, and partial SVT at zero threshold the computed raw rank-$r$ approximation. Errors below are divided by $\|A\|_F$ (absolute for zero input). The study's operator agreement tolerance is $10^{-10}$. [All operator results](../experiments/EXP-2026-12-14-svd-01/operator.csv)

| Spectrum | Cap | Raw rank approximation error | SVT error | Coverage |
|---|---:|---:|---:|---|
| Separated | 3 | 0.06853 | $3.00\times10^{-15}$ | Estimated covered |
| Same matrix | 2 | 0.23457 | 0.14955 | Insufficient |
| Slow decay | 5 | 0.66136 | 0.13014 | Insufficient |
| Repeated at cut | 2 | 0.57467 | 0.43066 | Insufficient |
| One ULP above threshold | 2 | 0.19190 | $7.31\times10^{-16}$ | Uncertain |
| Ill-conditioned | 16 | $4.49\times10^{-9}$ | $3.38\times10^{-15}$ | Uncertain |

In the separated fixture the leading values are 12, 5, 3 and 0.8, and $\tau=1$. Cutting from three to two drops a shrunk value of 2, which accounts for the entire observed loss to rounding. Across these twelve general fixtures, the normalized top-value error stayed below $6\times10^{-16}$. Five cases flagged insufficient rank. In the ULP case the full effective rank was three, the capped rank was two, and the matrix agreement test passed.

For IALM, the runner reused the RPCA-02 seed-17 generator and reproduced its input checksum. The fixed common budget of 100 exceeds the reference's 39 sweeps. Three is the full reference's peak effective rank; two removes one slot. A validation-only wrapper evaluates full SVT on each partial sweep's **own** pre-threshold matrix at exactly the same threshold and returns the original partial step to IALM. The `full_run_` columns align the separate full run by sweep number. After the first divergent step those trajectories have different input matrices. [Sweep pairs](../experiments/EXP-2026-12-14-svd-01/sweeps.csv) · [RPCA-02](rpca-02.md)

| Matrix | Backend | Stop | Sweeps | Flagged | Relative planted $L$ error | Planted $S$ error |
|---|---|---|---:|---:|---:|---:|
| Random 17 | Full | Converged | 39 | — | $1.76\times10^{-7}$ | $9.39\times10^{-8}$ relative |
| Random 17 | Partial, 3 | Unverified SVT | 39 | 39 | $1.76\times10^{-7}$ | $9.39\times10^{-8}$ relative |
| Random 17 | Partial, 2 | Budget | 100 | 100 | 0.434 | 0.0845 relative |
| Two blocks | Full | Converged | 5 | — | $3.63\times10^{-16}$ | 0 absolute |
| Two blocks | Partial, 2 | Converged | 5 | 0 | $<10^{-14}$ | 0 absolute |
| Two blocks | Partial, 1 | Inexact SVT | 7 | 4 | 0.124 | 4 absolute |

On Random 17, rank three gave a maximum same-input SVT error of $4.43\times10^{-15}$ (rounded). The diffuse tail left all 39 rank-three sweeps unverified online despite this measured agreement. At cap two the first two sweeps had uncertain coverage. The remaining 98 had insufficient rank, starting at the first material SVT difference on sweep 3. Its final primal residual was 0.289. [Outer metrics](../experiments/EXP-2026-12-14-svd-01/outer.csv)

The second input contains two diagonal $8\times8$ constant blocks with entries 4 and 0.5. Their singular values are 32 and 4. For $\lambda=1/4$ the feasible split $(M,0)$ costs 36. A dual witness with both diagonal blocks equal to $\mathbf1\mathbf1^T/8$ has spectral norm 1, largest absolute entry $1/8$, and inner product 36 with $M$. Hence 36 is the optimum. Rank one moved the smaller block into $S$, giving feasible cost $32+(1/4)32=40$. Its primal residual was $8.57\times10^{-16}$ and its sparse-change residual was zero. The objective proves suboptimality independently of the stopping flag.

The timing control used a rank-ten spectrum, cap six, threshold one, seed 35, one warm-up per backend and five interleaved measurements with alternating order. Times include checks, factorization and dense output assembly. Reference comparisons were outside the timed interval. Every partial result had scaled SVT error below $3\times10^{-15}$. [Raw timings](../experiments/EXP-2026-12-14-svd-01/timing.csv)

| Shape | Full median ms (range) | Partial median ms (range) |
|---|---:|---:|
| $48\times64$ | 0.254 (0.233 to 0.269) | 1.121 (1.070 to 1.286) |
| $320\times512$ | 21.216 (21.061 to 21.568) | 5.239 (4.772 to 5.928) |

These are standalone synthetic timings on one CPU. The study does not establish runtime, memory use or separation quality on spectrograms.

## Reproduction and handoff

From the repository root in PowerShell, use the locked environment. The recorded run used Python 3.12.16, NumPy 2.5.5, SciPy 1.18.1 and a Ryzen 7 5700U. NumPy and SciPy report different OpenBLAS builds. The manifest records both, thread settings, base commit, dirty flag, source hashes, configuration and CSV hashes. The operator and outer tables include input checksums. The plots extra is needed for importing the existing RPCA-02 fixture module. [Run manifest](../experiments/EXP-2026-12-14-svd-01/manifest.json)

~~~powershell
# Fresh environment if needed
uv sync --locked --extra dev --extra plots --inexact

$env:OPENBLAS_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
uv run --no-sync python scripts/validate_partial_svt.py
uv run --no-sync pytest
uv run --no-sync ruff check .
uv run --no-sync python scripts/check_english.py
uv lock --check
~~~

The runner writes to `artifacts/EXP-2026-12-14-svd-01/` and accepts `--output <directory>` for a separate replay. Basis choices within degenerate subspaces, reductions, near-threshold ranks and timings can vary. The regression suite forces ARPACK nonconvergence, malformed or inaccurate triplets and a failed dense retry. The multiplicity fixture exercised two natural dense retries. None of the 151 partial IALM sweeps required one.

All 111 tests passed. A second process reproduced every coverage, retry and stopping decision. The operator, recovery and residual measurements agreed within absolute tolerance `1e-13` and relative tolerance `1e-7`. The energy bound itself varied by up to `1.49e-7` in input units on the two-block fixture. At that sweep it was about `2.96e-5` against a threshold of 10. Subtracting nearly equal total and captured energies makes a tiny tail sensitive to rounding. Replaying RPCA-02 reproduced the original SHA-256 hashes for both its nine-row metrics table and its 762-sweep history. The two replay commands used the thread settings above.

~~~powershell
uv run --no-sync python scripts/validate_partial_svt.py --output artifacts/svd-01-review-replay
uv run --no-sync python scripts/validate_rpca.py --output artifacts/svd-01-review-rpca-02
~~~

| Changed paths | Purpose |
|---|---|
| `src/voice_separation/svd.py` and `rpca.py` | Fixed-cap SVT, accuracy checks, IALM selection and result status |
| `src/voice_separation/README.md` and `docs/svd-01.md` | Entry points, conventions, evidence and handoff |
| `tests/test_partial_svt.py` | Numerical, API and failure-path regression tests |
| `scripts/validate_partial_svt.py` | Fixture definitions, paired measurements, timings and provenance |
| `experiments/EXP-2026-12-14-svd-01/` and `experiments/registry.csv` | Operator, multiplicity, outer, sweep and timing CSVs, run manifest and registry entry |
| `planning/plan.csv`, `planning/gantt.md` and `planning/kanban.md` | SVD-01 status and generated views |

**Review decision.** The comparison with full SVT, coverage checks and insufficient-rank evidence satisfy SVD-01. PIPE-01 can pass the backend and rank to the solver, restore the component units, and propagate the stop reason and coverage records. RSVD-01 can use the same empirical error measures and full references. ADAPT-01 needs an independent check on the unobserved randomized subspace and its own logged rank growth or uncapped fallback. BENCH-01 can freeze caps from validation, stratify by coverage and actual method, and measure end-to-end quality, time and memory. Reviewers should check that estimated coverage is interpreted conditionally and that callers distinguish unmet stopping tests, known truncation loss and unresolved coverage.
