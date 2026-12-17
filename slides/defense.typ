#import "skoltech-slides.typ": *

#show: skoltech-slides.with(
  project-short: "SVS-RPCA",
  project-long: "Singing Voice Separation via Robust PCA",
  course: "Numerical Linear Algebra",
  affiliation: "Skoltech",
  author: "Amir · Kirill · Oleg · Olesia",
  date: "17 December 2026",
)

#let muted = rgb("#414755")
#let tint = rgb("#eff1ff")
#let head(body) = text(size: 28pt, weight: "bold", fill: skoltech-blue, body)
#let caption(body) = text(size: 21pt, fill: muted, body)
#let display(body) = { show math.equation.where(block: true): set text(size: 34pt); body }
#let split(a, b, widths: (1fr, 1fr)) = grid(columns: widths, column-gutter: 46pt, align: top, a, b)
#let data-table(widths, ..cells) = {
  set text(size: 25pt)
  table(
    columns: widths, stroke: none, inset: (x: 12pt, y: 13pt),
    align: (col, row) => if col == 0 { left + horizon } else { right + horizon },
    fill: (col, row) => if row == 0 { tint },
    ..cells,
  )
}
#let result-line(body) = block(width: 95%, inset: (left: 15pt, y: 5pt),
  stroke: (left: 4pt + skoltech-blue), text(size: 27pt, body))

#title-slide(
  title: [Singing Voice Separation via Robust PCA],
  subtitle: [How reliably can matrix structure isolate a singing voice?],
)

#slide(title: [One mixture, two sources])[
  Estimate vocals and accompaniment from one mono recording $x$. No training data.
  #v(14pt)
  #split([
    #head[Repeated accompaniment]
    #v(3pt)
    Repeated spectra span a few directions: low-rank $L$.
  ], [
    #head[Localized vocals]
    #v(3pt)
    A moving vocal line occupies relatively few bins: sparse $S$.
  ])
  #v(17pt)
  #display[$ min_(L,S) norm(L)_* + lambda norm(S)_1 quad "subject to" quad L + S = M $]
  #align(center)[Principal component pursuit (PCP) on $M = abs("STFT"(x))$.]
  #v(15pt)
  #align(center)[Default $lambda = 1 slash sqrt(max(m,n))$ for $m$ frequency bins and $n$ frames.]
]

#slide(title: [Classical IALM recovered both components in 6 of 9 cases])[
  #split([
    #head[One IALM sweep]
    #v(2pt)
    #caption[Inexact augmented Lagrange multiplier method]
    #v(2pt)
    #display[$ L^+ = D_(1 slash mu)(M - S + Y slash mu) $]
    #display[$ S^+ = "soft"_(lambda slash mu)(M - L^+ + Y slash mu) $]
    #display[$ R = M - L^+ - S^+, quad Y^+ = Y + mu R $]
    Shrink singular values for $L$ and entries for $S$. Update the multiplier $Y$ with residual $R$.
  ], [
    #head[Nine designed cases, $48 times 64$]
    #v(5pt)
    *8/9 converged* under both residual tests.

    *6/9 recovered both parts* to relative error below $10^(-4)$.

    Spike and corrupted columns: cheaper splits. Five-sweep case: budget exhausted.
  ])
  #v(15pt)
  #result-line[Same draw, fixed tolerances: gains $10^(-6), 1, 10^6$ took *145, 39, 19 sweeps*, respectively.]
]

#slide(title: [Can we speed up singular value thresholding (SVT)?])[
  #split([
    #head[Two fixed-rank alternatives]
    #v(5pt)
    *Partial SVD:* compute leading triplets iteratively.

    *Randomized SVD:* sketch the range, refine it with power iterations, factor the projection.

    *Fixed cap:* cover every value above $tau$ and check retained triplet accuracy.
  ], [
    #head[Standalone synthetic SVT]
    #v(4pt)
    #caption[$384 times 768$, rank 10, six survivors. Median of five calls.]
    #v(8pt)
    #grid(columns: (auto, 1fr, auto), column-gutter: 12pt, row-gutter: 15pt,
      align: (left + horizon, left + horizon, right + horizon),
      [Full], rect(width: 100%, height: 15pt, fill: rgb("#606879"), stroke: none), [50.54 ms],
      [Partial], rect(width: 27.46%, height: 15pt, fill: skoltech-navy, stroke: none), [13.88 ms],
      [Randomized], rect(width: 16.42%, height: 15pt, fill: skoltech-blue, stroke: none), [*8.30 ms*])
    #v(6pt)
    #caption[Both caps = 6. Full / randomized = *6.09×*.]
  ])
  #v(8pt)
  #result-line[Whole solve on a $48 times 64$ draw: full SVD converged in *39 sweeps (17 ms)*. At cap~3, randomized hit the *100-sweep limit (40 ms)*.]
]

#slide(title: [Weighted RPCA shrinks each singular value differently])[
  #split([
    #head[With weights fixed for one sweep]
    #v(4pt)
    Weighted penalty $sum_i w_i sigma_(i) (L)$, largest singular value first.
    #display[$ 0 <= w_1 <= dots <= w_d, quad d = min(m,n) $]
    #display[$ hat(sigma)_i = max(sigma_(i) (A) - w_i slash mu, 0) $]
    Global proximal solution for fixed, ordered weights. Unit weights give classical SVT.
  ], [
    #head[Refreshing the weights]
    #v(4pt)
    #display[$ w_i^("next") = C / (sigma_(i) (L^+) + epsilon), quad C, epsilon > 0 $]
    Large modes shrink less. Refreshing weights makes the outer iteration nonconvex.

    *All-sparse outcome.* With $M_(i j) = 1/8$ ($8 times 8$), $C=8$ and $epsilon=10^(-6)$: *$L=0$, $S=M$*.
  ])
  #v(14pt)
  #result-line[Full SVD only. Classical versus weighted audio quality remains untested.]
]

#slide(title: [From a magnitude decomposition back to sound])[
  #split([
    #head[Analysis and synthesis]
    #v(4pt)
    #display[$ X = "STFT"(x), quad M = abs(X) $]
    Optionally scale rows, normalize $M$, then solve PCP.

    Restore component units before masking.
    #display[$ W_v = abs(S)^p / (abs(S)^p + abs(L)^p + epsilon), quad W_a = 1 - W_v $]
    Invert each masked complex STFT. Complementary masks preserve the mixture up to floating-point error.
  ], [
    #image("assets/demo-055-spectrograms.png", width: 100%)
    #caption[Track 055, 30–38 s, shared dB reference.]
  ], widths: (1.02fr, 1fr))
]

#slide(title: [Separation quality varied across recordings])[
  #caption[SI-SDR improvement over the mixture (dB). Higher is better. Classical full SVD and soft masks throughout.]
  #v(15pt)
  #split([
    #head[DSD100 validation]
    #v(5pt)
    #caption[Two full recordings before common normalization.]
    #v(6pt)
    #data-table((1fr, auto, auto), [*Track*], [*Vocals*], [*Accomp.*],
      [055], [+3.581], [+2.716], [081], [+0.038], [−1.804])
    #v(7pt)
    055 improved for both sources. On 081 the vocals barely changed.
  ], [
    #head[MUSDB18 held-out test]
    #v(5pt)
    #caption[Medians over six 6 s clips, mono 22.05 kHz.]
    #v(6pt)
    #data-table((1fr, auto, auto), [*Norm / row scaling*], [*Vocals*], [*Accomp.*],
      [Frobenius / none], [−0.451], [−3.005], [Frobenius / clipped], [−0.498], [−2.924],
      [RMS / none], [−0.451], [−3.005], [RMS / clipped], [−0.498], [−2.925])
    #v(7pt)
    #block(width: 85%)[Negative medians in all four arms. Some clips improved.]
  ])
]

#slide(title: [Input scaling changed the time to stop])[
  #caption[Six held-out clips, full SVD. Median separation time, one run per cell. Cap: 4,000 sweeps.]
  #v(12pt)
  #data-table((1.25fr, 1fr, 1fr, 1fr, 1.15fr), [*Configuration*], [*Row scaling*], [*Scalar norm*], [*Time*], [*Met both tests*],
    [base], [None], [Frobenius], [69.74 s], [1 / 6],
    [plain_clipped], [Clipped], [Frobenius], [40.05 s], [6 / 6],
    [rms_base], [None], [RMS], [8.46 s], [6 / 6],
    [rms_clipped], [Clipped], [RMS], [6.22 s], [6 / 6])
  #v(11pt)
  #result-line[Base hit the cap on *5/6 clips*. RMS relaxes the effective dual test. Clipped row scaling changes the PCP objective.]
  #v(6pt)
  #caption[Base / RMS time ratios: 8.25× and 11.2×. Matched-tolerance speedup remains unmeasured.]
]

#slide(title: [Live Audio Demonstration])[
  #text(size: 34pt, weight: "bold")[Angels In Amplifiers, #emph[I'm Alright]]
  #v(6pt)
  #caption[Selected listening example from DSD100 validation track 055, 00:30–00:38.]
  #v(16pt)
  #grid(columns: (1fr, 1fr), align: center, head[Original Mixture], head[Estimated Vocals])
  #v(5pt)
  #image("assets/demo-055-waveforms.png", width: 96%)
  #v(9pt)
  #block(width: 86%)[#caption[Same interval and playback gain. Classical full SVD, RMS normalization, soft mask.]]
]

#slide(title: [Conclusions and limitations])[
  #grid(columns: (auto, 1fr), column-gutter: 32pt, row-gutter: 32pt,
    head[Recovery], [Six of nine cases recovered both parts. Structured errors can yield a cheaper split.],
    head[Computation], [Randomized SVT was 6.09× faster on one synthetic matrix. Approximation errors can cost extra sweeps.],
    head[Audio quality], [Results varied by recording. Held-out median improvements were negative for both sources.],
    head[Next experiment], [Freeze rank and weights on validation. Compare backends and weighted RPCA on the same audio at matched accuracy.],
  )
]

#slide(title: [Team contributions])[
  #v(14pt)
  #grid(columns: (auto, 1fr), column-gutter: 35pt, row-gutter: 34pt,
    head[Oleg], [Classical IALM, planted recovery, partial and randomized SVD, numerical diagnostics.],
    head[Amir], [Fixed-weight and reweighted RPCA, input normalization and frequency-row scaling.],
    head[Olesia], [DSD100 splits and manifest, STFT, masks, evaluation, validation runs and initial deck.],
    head[Kirill], [End-to-end pipeline and the held-out MUSDB18 benchmark.],
  )
]

#backup-slide(title: [Which SVT errors can the solver detect?])[
  For the *exact* leading rank-$r$ truncation $A_r$, discarded modes give the identity
  #display[$ norm(D_(tau) (A) - D_(tau) (A_r))_F^2 = sum_(i>r) max(sigma_(i) (A)-tau, 0)^2. $]
  A sketch can also perturb retained triplets. On a slowly decaying spectrum, cap 8 and eight extra columns gave 4.95–7.72% relative SVT error with one power iteration and 1.03–1.46% with two (three seeds).
  #v(10pt)
  #grid(columns: (auto, 1fr), column-gutter: 20pt, row-gutter: 14pt,
    [*inexact_svt*], [Both outer tests passed, but at least one sweep had known insufficient rank.],
    [*unverified_svt*], [Both passed, with no known insufficiency. Coverage or randomized proximal accuracy remained unresolved on at least one sweep.],
    [*max_iterations*], [The solver used its sweep budget before meeting both outer tests.])
  #v(12pt)
  #result-line[Two-block example, partial cap 1: primal residual $8.57 times 10^(-16)$, feasible cost 40. Full SVD reached cost 36. A small residual alone cannot identify the split.]
]

#backup-slide(title: [Why the RMS dual tolerance changes])[
  #split([
    #head[Scalar normalization]
    #v(4pt)
    Fix the row weights. RMS normalization multiplies the unit-Frobenius input by $g=sqrt(m n)$.
    #display[$ d_k = mu_k norm(S_(k+1)-S_k)_F / norm(M)_F $]
    With default initialization, $mu_0$ falls by $g$. Along corresponding sweeps, $d_k$ also falls by $g$. Equivalent tolerances satisfy
    #display[$ eta_("RMS") = eta_("Frob") / sqrt(m n) $]
  ], [
    #head[What BENCH-01 measured]
    #v(4pt)
    All arms used $10^(-7)$ primal and $10^(-5)$ dual tolerances. When only the dual test passes, IALM multiplies $mu$ by 1.6 for the next sweep.

    Row scaling by a positive diagonal $D$ effectively penalizes $norm(D L)_* + lambda norm(D S)_1$ in restored coordinates.

    Complete SVT calls accounted for 94.4–95.3% of wall time (per-arm medians, field `svd_seconds`).
  ])
  #v(12pt)
  #caption[Six clips, 0–6 s. Hann 512, hop 256, mask power 1, one pinned CPU core.]
]

#backup-slide(title: [References and experiment records])[
  #split([
    #head[Methods]
    #v(5pt)
    Candès, Li, Ma & Wright (2011). #emph[Robust Principal Component Analysis?]

    Lin, Chen & Ma (2010). #emph[The Augmented Lagrange Multiplier Method for Exact Recovery of Corrupted Low-Rank Matrices.]

    Halko, Martinsson & Tropp (2011). #emph[Finding Structure with Randomness.]

    Gu et al. (2017), weighted nuclear norm minimization. Li, Hu & Wang (2023), singing voice separation, #emph[Sensors] 23, 3015.
  ], [
    #head[Committed artifacts in experiments/]
    #v(5pt)
    *EXP-2026-12-13-rpca-02* \
    Planted recovery and scaling · metrics.csv

    *EXP-2026-12-14-svd-01* \
    Truncation failures · outer.csv

    *EXP-2026-12-16-rsvd-01* \
    Operator and solver · timing.csv, outer.csv

    *EXP-2026-12-14-eval-01-smoke* \
    DSD100 validation · metrics.csv

    *EXP-2026-12-16-bench-01* \
    Held-out clips · per_track.json, summary.json
  ])
]
