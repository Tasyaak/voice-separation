# RPCA-01 · Classical full-SVD baseline

## Calling the solver

```python
from voice_separation.rpca import ialm

result = ialm(magnitude)  # e.g. abs(complex_stft), shape (frequency, time)
if result.converged:
    low_rank, sparse = result.low_rank, result.sparse
else:
    print(result.stop_reason, result.history[-1])
```

The input can be any dense, finite, nonempty real matrix, including signed
synthetic data. The solver works in float64 and preserves shape, orientation
and input units. Both outputs can be signed. The audio interpretation assigns
the low-rank component to accompaniment and the sparse component to vocals.
Mask construction and mixture phase belong to the audio pipeline.

`result.dual` is the unscaled Lagrange multiplier for the sign convention
below. `lambda_` is the effective weight. Each entry in `history` describes one
completed sweep and records the penalty used in that sweep, both stopping
residuals, the number of surviving singular values, the count of nonzero sparse
entries, and both unweighted objective terms. The objective at that iterate is
`nuclear_norm + lambda_ * sparse_l1_norm`. An intermediate iterate may violate
the equality constraint. `len(history)` is the iteration count. `zero_input`
returns independent zero arrays with an empty history. `max_iterations`
returns a usable last iterate with `converged == False`.

## Objective and derivation

For data $M$, Principal Component Pursuit minimizes
$\|L\|_* + \lambda\|S\|_1$ subject to $M-L-S=0$. The nuclear norm sums singular
values and the entrywise $\ell_1$ norm sums absolute entries. With
$R=M-L-S$, the augmented Lagrangian is
$\|L\|_* + \lambda\|S\|_1 + \langle Y,R\rangle + (\mu/2)\|R\|_F^2$.
Completing the square gives $(\mu/2)\|R+Y/\mu\|_F^2$ plus a term independent
of $L,S$. Holding one block fixed at a time gives the following sweep.

$$
\begin{aligned}
L^+ &= \operatorname{SVT}_{1/\mu}(M-S+Y/\mu),\\
S^+ &= \operatorname{soft}_{\lambda/\mu}(M-L^++Y/\mu),\\
Y^+ &= Y+\mu(M-L^+-S^+).
\end{aligned}
$$

For the sparse step, minimizing $\tfrac12(z-x)^2+\tau|z|$ gives
$\operatorname{sign}(x)\max(|x|-\tau,0)$ from its scalar subgradient
condition. For the low-rank step, the nuclear proximal map keeps the singular
vectors and replaces each singular value $s_i$ by $\max(s_i-\tau,0)$.
IALM makes one such sweep per multiplier update. Exact ALM can use several
inner sweeps. Here each individual proximal problem uses the full spectrum or
the closed-form scalar solution. [Cai, Candès & Shen, Theorem 2.1](https://arxiv.org/abs/0810.3286) · [Lin, Chen & Ma, Algorithms 4 and 5](https://arxiv.org/abs/1009.5055)

The stationarity conditions require a common subgradient of both objective
terms. The sparse step gives $Y^+\in\lambda\partial\|S^+\|_1$. The low-rank
step gives $\widehat Y=Y+\mu(M-L^+-S)\in\partial\|L^+\|_*$.
Their difference is $\widehat Y-Y^+=\mu(S^+-S)$. Its Frobenius norm bounds
the distance between the two sets of subgradients. Lin et al. divide this
bound by $\|M\|_F$ for their stopping test. The logged dual residual uses that
same denominator. [Lin, Chen & Ma, §4, Eqs. (21)–(22)](https://arxiv.org/pdf/1009.5055)

## Parameters and conventions

| Choice | Baseline and rationale |
|---|---|
| Sparse penalty | `lambda_scale / sqrt(max(M.shape))`, default scale 1. Candès et al. give the rectangular choice following Theorem 1.1. The recovery result assumes sufficient incoherence, sufficiently low rank and sufficiently sparse corruption with random support. Li et al. use this choice for their singing-voice baseline. |
| Initialization | $S_0=0$, $Y_0=M/\max(\|M\|_2,\max_{ij}|M_{ij}|/\lambda)$. The denominator uses the spectral norm and the largest absolute **entry**. This is the dual normalization in Lin et al., Eq. (10) and Algorithm 5. |
| Initial penalty | Default $\mu_0=1.25/\|M\|_2$ in input units, as in Lin et al., §4. The optional `mu` specifies an absolute penalty in those same units. |
| Stopping | Both $p=\|M-L^+-S^+\|_F/\|M\|_F<\epsilon_p$ and $d=\mu\|S^+-S\|_F/\|M\|_F<\epsilon_d$ must hold. Defaults are `tolerance=1e-7` and `dual_tolerance=1e-5`. |
| Penalty schedule | Eq. (24) sets $\mu_{k+1}=\rho\mu_k$ when $d<\epsilon_d$ and retains $\mu_k$ otherwise. Both proximal steps, the multiplier update and the diagnostic for sweep $k$ use the same $\mu_k$. The default `rho=1.6` comes from §4. Setting `rho=1` gives a fixed penalty. |
| Iteration budget | `max_iterations=5000` is a project limit on dense SVD work. Inspect `stop_reason` when comparing runs. |

The reference uses the matrix at its supplied amplitude. Scaling the input by
$c>0$ and using the default initial penalty scales $L,S$ by $c$ and $\mu$ by
$1/c$ along corresponding iterates. The primal residual is unchanged, while
the reported dual residual becomes $d/c$. With fixed tolerances, the penalty
schedule and the stopping sweep can therefore change. On $I_4$, the first
sweep has $d=0.5$ and the default solver continues. On $10^6 I_4$, it has
$d=5\times10^{-7}$ and both tests pass on sweep one, even though the low-rank
component still contains 60% of each diagonal entry.

For controlled SVD comparisons, pass the same matrix, in the same units, and
use the same initialization, tolerances and iteration budget for each backend.
If an experiment calls for invariance to input gain, normalize each nonzero
matrix to unit Frobenius norm once in preprocessing, then restore the scale of
both returned components. Record that convention. Equivalently, when supplying
$cM$ instead of $M$, divide `dual_tolerance` and any explicit initial `mu` by
$c$ to preserve the exact-arithmetic trajectory.

Lin's Theorem 2 gives asymptotic convergence for a nondecreasing penalty with
a divergent reciprocal sum. It supplies no finite iteration budget or
floating-point error bound. The implementation follows Eq. (24) as printed,
without a separate maximum penalty. The earlier residual-balancing trigger
could change the next SVT threshold even when Eq. (24) would hold it fixed.
Its iteration count on one excerpt was insufficient evidence to adopt that
change as the classical reference. [Lin, Chen & Ma](https://arxiv.org/abs/1009.5055)

The project brief's low-rank-first equations agree with Algorithm 5. Local
pseudocode suggests a zero initial multiplier and unconditional penalty growth.
Lin's §4 also discusses swapping the blocks for partial SVD. This baseline
keeps Algorithm 5's printed order, on which the sparse-change residual above
depends. Li et al.'s Eq. (1) is the classical model. Their Algorithm 1
describes weighted RPCA and its printed sparse subproblem omits the
$\lambda$ appearing in Eq. (4). The classical objective requires the sparse
threshold $\lambda/\mu$. The shared example TOML gives explicit overrides
(`mu=1.0`, `rho=1.5`, and 100 iterations). Callers can pass those values and
the two other numerical keys directly. Backend selection and mask power belong
to the caller. [Li, Hu & Wang, §§2.1, 3.1](https://doi.org/10.3390/s23063015) · [Candès et al., Eq. (1.1) and Theorem 1.1](https://arxiv.org/abs/0912.3599)

## Validation and handoff

From the repository root in the installed Windows environment, run

```powershell
uv run --no-sync pytest
uv run --no-sync ruff check .
```

Two fixtures exercise complementary properties of the solver.

- For $M=I_4$ the first update gives $L=0.6I_4$ and $S=0.4I_4$. Reconstruction already passes while the dual residual is 0.5. The final solution assigns the identity to the sparse component.
- For $M=\mathbf{1}\mathbf{1}^T+4I_{12}$ a dual-feasible witness in the test proves the known feasible split is optimal. The feasible comparison pair $(L,M-L)$ had objective 25.85640860 against an independent optimum of 25.85640646. The signed rectangular test additionally checks component errors and recomputes both residuals from returned iterates.

Observed results from the implementation on Windows (Python 3.12.16, NumPy
2.5.5 with scipy-openblas 0.3.34.237.2, SciPy 1.18.1, SoundFile 0.14.0).
The standalone checks used one BLAS thread. Iteration counts and ranks near a
threshold can vary with the floating-point backend.

| Input | Stop | Sweeps | Primal residual | Dual residual | SVT rank |
|---|---|---:|---:|---:|---:|
| Certified 12 by 12 split | Converged | 13 | 4.01e-8 | 4.41e-8 | 1 |
| Signed 36 by 48 fixture, seed 43 | Converged | 23 | 8.21e-8 | 3.18e-7 | 2 |
| Music excerpt, default budget | Iteration limit | 5,000 | 4.80e-6 | 1.17e-5 | 93 |
| Same excerpt, budget of 12,000 | Converged | 7,642 | 7.20e-8 | 9.95e-6 | 95 |

The rectangular fixture gave relative Frobenius component errors of
$1.26\times10^{-7}$ for $L$ and $7.45\times10^{-8}$ for $S$. All 45 support
locations matched in this run. The audio example is a development smoke test
without reference stems.

<details>
<summary>Reproduce the optional music smoke test in PowerShell</summary>

The excerpt spans 30–31 seconds of Karissa Hobbs's *Let's Go Fishin'*,
distributed by librosa under CC BY 3.0. The command verifies the source file,
decodes in memory, and computes a 257 by 169 magnitude matrix. The STFT here
only supplies a test input. [Recording and credit](https://librosa.org/data/audio/Karissa_Hobbs_-_Lets_Go_Fishin.txt)

```powershell
$env:OPENBLAS_NUM_THREADS = "1"
$env:MKL_NUM_THREADS = "1"
$env:OMP_NUM_THREADS = "1"
@'
from hashlib import sha256
from io import BytesIO
from urllib.request import urlopen

import numpy as np
import soundfile as sf
from scipy.signal import stft
from voice_separation.rpca import ialm

url = "https://librosa.org/data/audio/Karissa_Hobbs_-_Lets_Go_Fishin.ogg"
with urlopen(url, timeout=30) as response:
    payload = response.read()
assert sha256(payload).hexdigest() == "27b3667c396c1831511aa3c415fcf582b6e8be560cafb844c5b67b76b72c1cb3"
with sf.SoundFile(BytesIO(payload)) as source:
    rate = source.samplerate
    source.seek(30 * rate)
    audio = source.read(rate, always_2d=True).mean(axis=1)
_, _, spectrum = stft(audio, fs=rate, window="hann", nperseg=512, noverlap=384,
                      boundary=None, padded=False)
magnitude = np.abs(spectrum)
for budget in (5000, 12000):
    result = ialm(magnitude, max_iterations=budget)
    print(magnitude.shape, result.stop_reason, len(result.history), result.history[-1])
'@ | uv run --no-sync python -
```

</details>

Each sweep costs $O(mn\min(m,n))$ time for a dense economy SVD, plus
$O(mn)$ array operations and up to $O(mnr)$ to assemble the rank-$r$ result.
Initialization also computes a values-only dense SVD for the spectral norm.
Memory is $O(mn)$ for working matrices and SVD factors/workspace, plus
$O(k)$ scalar records after $k$ sweeps. Full-length singular-vector bases,
diagonal matrices and past matrix iterates are unnecessary.

`full_svt(matrix, threshold)` returns the dense proximal point and descending
positive **shrunk** singular values. This isolates the step to compare in
`SVD-01`, `RSVD-01/02`, and `ADAPT-01`. A partial backend must account for
every mode above threshold. A small value at the end of a randomized sketch
alone cannot certify that the sketch captured all larger modes. Use the full
result as a reference or fallback and account for approximation error when
interpreting the dual residual. For an inexact proximal step the exact
subgradient identity used here can acquire an additional error term.

Small residuals describe the optimizer. Separation quality needs reference
stems and masks. Repetition in vocals, sparse percussion, and components that
are simultaneously sparse and low rank can break the source interpretation.
Threshold-near singular values and small sparse entries are sensitive to
roundoff. Extreme penalties, out-of-range Frobenius norms or unrepresentable
diagnostics can cause numerical exceptions. `RPCA-02` owns systematic recovery
and failure analysis. `MASK-01` consumes the signed output and defines the
downstream magnitude and mask conventions.
