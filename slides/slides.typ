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
#let display(body) = {
  show math.equation.where(block: true): set text(size: 34pt)
  body
}
#let split(
  a,
  b,
  widths: (1fr, 1fr),
) = grid(columns: widths, column-gutter: 46pt, align: top, a, b)
#let data-table(widths, ..cells) = {
  set text(size: 25pt)
  table(
    columns: widths, stroke: none, inset: (x: 12pt, y: 13pt),
    align: (col, row) => if col == 0 { left + horizon } else {
      right + horizon
    },
    fill: (col, row) => if row == 0 { tint },
    ..cells,
  )
}
#let result-line(body) = block(
  width: 95%,
  inset: (left: 15pt, y: 5pt),
  stroke: (left: 4pt + skoltech-blue),
  text(size: 27pt, body),
)
#let lead(body) = block(width: 94%, text(size: 24pt, fill: muted, body))

#title-slide(
  title: [Singing Voice Separation via Robust PCA],
  subtitle: [#block(width: 74%)[
    #text(
      fill: ink,
      size: 29pt,
    )[Can we split one mono recording into two tracks: the singer and the backing band?]
    #v(12pt)
    #text(
      fill: muted,
    )[We test how well robust PCA separates them without training data and how long it takes.]
  ]],
)

#slide(title: [One mixture, two sources])[
  #lead[Imagine a guitar repeating a chord while the singer changes notes. What would that look like in a matrix?]
  #v(12pt)
  #head[$M$ — the recording we have]
  #v(5pt)
  The magnitude spectrogram $M = abs("STFT"(x))$ shows how strong each frequency is over time. Each column is one short moment. Each row is one frequency band.
  #v(16pt)
  #split(
    [
      #head[$L$ — repeating patterns]
      #v(5pt)
      The chord produces similar columns. We use this *low-rank* part to estimate the backing.
    ],
    [
      #head[$S$ — isolated details]
      #v(5pt)
      The singer’s notes may stand out in just a few cells. We use this *sparse* part to estimate the voice.
    ],
  )
  #v(14pt)
  #display[$
    min_(L,S) norm(L)_* + lambda norm(S)_1 quad "subject to" quad M = L + S
  $]
  #caption[Principal component pursuit (PCP) favors low rank in $L$ and sparsity in $S$. We choose $lambda = 1 slash sqrt(max(m, n))$ for an $m times n$ matrix.]
]

#slide(title: [Can the solver finish and still get the split wrong?])[
  #lead[We made our own mixtures by adding two known matrices. That let us check each answer against the originals.]
  #v(14pt)
  #split(
    [
      #head[How we split the mixture]
      #v(6pt)
      *IALM* (Inexact Augmented Lagrange Multiplier) solves the problem on slide 2 by repeating three steps:

      *1. Estimate $L$.* Shrink the singular values to keep the strongest patterns.

      *2. Estimate $S$.* Shrink individual entries so small ones become zero.

      *3. Correct the mismatch.* Feed $M - L - S$ back into the next round.
    ],
    [
      #head[What happened in nine runs?]
      #v(6pt)
      We ran three random examples, three scale checks, two ambiguous splits and one run limited to five rounds.

      *8 of 9* passed both checks: the sum fit $M$ and the scaled change in $S$ was small.

      *6 of 9* recovered both originals with less than 0.01% relative error in each.

      #caption[The five-round run stopped too early.]
    ],
  )
  #v(12pt)
  #result-line[Why the gap? A single spike is both low rank and sparse. The solver put it in $S$, even though we put it in $L$.]
]

#slide(title: [Can we speed up singular value thresholding (SVT)?])[
  #lead[To estimate the backing $L$, we use singular value decomposition (SVD). Each singular value measures the strength of one pattern.]
  #v(10pt)
  #split(
    [
      #head[What sets the threshold?]
      #v(5pt)
      At each iteration, IALM uses $tau = 1 slash mu$, where $mu$ is the current penalty for a mismatch between $M$ and $L + S$.

      #block(fill: tint, width: 100%, inset: 12pt)[
        For the current input $A = U "diag"(sigma_i) V^top$:
        #display[$ "SVT"_tau (A) = U "diag"(max(sigma_i - tau, 0)) V^top $]
      ]
      We rebuild $L$ from the patterns above $tau$, reducing each strength by $tau$.
    ],
    [
      #head[Time per synthetic SVT call ↓]
      #v(4pt)
      #caption[$384 times 768$, rank 10, six values above threshold. Median of five calls.]
      #v(8pt)
      #grid(
        columns: (auto, 1fr, auto),
        column-gutter: 12pt,
        row-gutter: 15pt,
        align: (left + horizon, left + horizon, right + horizon),
        [Full],
        rect(width: 100%, height: 15pt, fill: rgb("#606879"), stroke: none),
        [50.54 ms],

        [Partial],
        rect(width: 27.46%, height: 15pt, fill: skoltech-navy, stroke: none),
        [13.88 ms],

        [Randomized],
        rect(width: 16.42%, height: 15pt, fill: skoltech-blue, stroke: none),
        [*8.30 ms*],
      )
      #v(6pt)
      #caption[Partial and randomized SVD targeted only six patterns. Randomized SVT was *6.09× faster* than full SVT.]
    ],
  )
  #v(8pt)
  #result-line[Whole solve on a $48 times 64$ draw: full SVD converged in *39 sweeps (17 ms)*. At cap~3, randomized hit the *100-sweep limit (40 ms)*.]
]

#slide(title: [Weighted RPCA shrinks each singular value differently])[
  #lead[Can we preserve strong patterns by shrinking them less? We tested this idea on a matrix with a constant value.]
  #split(
    [
      #head[With weights fixed for one sweep]
      #v(4pt)
      Weighted penalty $sum_i w_i sigma_(i) (L)$, largest singular value first.
      #display[$ 0 <= w_1 <= dots <= w_d, quad d = min(m, n) $]
      #display[$ hat(sigma)_i = max(sigma_(i) (A) - w_i slash mu, 0) $]
      Global proximal solution for fixed, ordered weights. Unit weights give classical SVT.
    ],
    [
      #head[Refreshing the weights]
      #v(4pt)
      #display[$
        w_i^("next") = C / (sigma_(i) (L^+) + epsilon), quad C, epsilon > 0
      $]
      Large modes shrink less. Refreshing weights makes the outer iteration nonconvex.

      *All-sparse outcome.* With $M_(i j) = 1/8$ ($8 times 8$), $C=8$ and $epsilon=10^(-6)$: *$L=0$, $S=M$*.
    ],
  )
  #v(14pt)
  #result-line[With these weights, even a constant input went entirely into the vocal component.]
]

#slide(title: [From a magnitude decomposition back to sound])[
  #lead[The split tells us how much of each time-frequency cell to give to the singer. We give the rest to the backing.]
  #split(
    [
      #head[Analysis and synthesis]
      #v(4pt)
      #display[$ X = "STFT"(x), quad M = abs(X) $]
      Optionally scale rows, normalize $M$, then solve PCP.

      Restore component units before masking.
      #display[$
        W_v = abs(S)^p / (abs(S)^p + abs(L)^p + epsilon), quad W_a = 1 - W_v
      $]
      Invert each masked complex STFT. Complementary masks preserve the mixture up to floating-point error.
    ],
    [
      #image("assets/demo-055-spectrograms.png", width: 100%)
      #caption[Track 055, 30–38 s, shared dB reference.]
    ],
    widths: (1.02fr, 1fr),
  )
]

#slide(title: [Separation pipeline: one recording to two tracks])[
  #let node(label, detail, strong: false) = block(
    width: 100%,
    height: 110pt,
    radius: 10pt,
    inset: 7pt,
    fill: if strong { skoltech-blue } else { tint },
  )[#align(center + horizon)[
    #text(
      size: 25pt,
      weight: "bold",
      fill: if strong { white } else { skoltech-blue },
      label,
    )
    #v(6pt)
    #text(size: 21pt, fill: if strong { white } else { ink }, detail)
  ]]
  #let arrow(x) = text(size: 36pt, fill: skoltech-blue, x)
  #grid(
    columns: (1fr, 54pt, 1fr, 54pt, 1fr, 54pt, 1fr),
    rows: (110pt, 54pt, 110pt, 54pt, 110pt),
    align: center + horizon,
    node([Mono recording], [Singer + band], strong: true),
    arrow[→],
    node([STFT], [Complex spectrum $X$]),
    arrow[→],
    node([Magnitude], [$M = abs(X)$]),
    arrow[→],
    node([Prepare input], [Optional row scaling, then normalization]),

    [], [], arrow[↓], [], [], [], arrow[↓],
    [],
    [],
    node([Keep $X$], [Preserve the original phase]),
    [],
    [],
    [],
    node([Split into $L$ and $S$], [Classical or weighted RPCA]),

    [], [], arrow[↓], [], [], [], arrow[↓],
    node([Inverse STFT], [Vocals + backing as separate tracks], strong: true),
    arrow[←],
    node([Apply masks], [$W_v X$ and $W_a X$]),
    arrow[←],
    node([Soft masks], [Vocal share $W_v$ and backing share $1 - W_v$]),
    arrow[←],
    node([Undo scaling], [Restore the units of $L$ and $S$]),
  )
  #v(8pt)
  #head[The magnitude determines the masks. The original recording supplies the phase.]
]

#slide(title: [BENCH-01: Did input scaling improve separation?])[
  #lead[*MUSDB18 test:* 6 unseen clips, 6 seconds each · Classical RPCA · Full SVD · Soft masks]
  #v(6pt)
  // BENCH-01 summary.json: per-source medians, same configuration order as the timing slide.
  #set text(size: 22pt)
  #table(
    columns: (1fr, 1.65fr, 1fr, 1fr, 1fr, 1fr, 1.25fr, 1fr),
    align: (x, y) => if x < 2 { left + horizon } else { right + horizon },
    inset: (x: 9pt, y: 6pt), stroke: none,
    fill: (x, y) => if y == 0 or x == 7 { tint } else if y >= 5 { rgb("#f5f6fa") },
    [*Source*], [*Setting*], [*SDR ↑*], [*SIR ↑*], [*SAR ↑*], [*NSDR ↑*], [*SI-SDR ↑*], [*Gain ↑*],
    table.cell(rowspan: 4, [*Vocals*]), [base], [−7.842], [−7.032], [7.044], [−0.335], [−8.214], [*−0.451*],
    [plain_clipped], [−7.798], [−6.954], [6.538], [−0.360], [−8.190], [*−0.498*],
    [rms_base], [−7.842], [−7.032], [7.043], [−0.335], [−8.214], [*−0.451*],
    [rms_clipped], [−7.798], [−6.955], [6.538], [−0.361], [−8.190], [*−0.498*],
    table.cell(rowspan: 4, [*Backing*]), [base], [5.655], [8.817], [9.305], [−2.728], [5.075], [*−3.005*],
    [plain_clipped], [5.826], [8.760], [9.715], [−2.520], [5.272], [*−2.924*],
    [rms_base], [5.655], [8.817], [9.306], [−2.728], [5.075], [*−3.005*],
    [rms_clipped], [5.826], [8.760], [9.715], [−2.521], [5.272], [*−2.925*],
  )
  #v(4pt)
  #block(width: 100%, text(size: 18pt, fill: muted)[*Medians in dB, higher is better.* *SDR*: overall quality · *SIR*: little leakage from the other source · *SAR*: few processing artifacts · *NSDR*: change in SDR over the original mixture · *SI-SDR*: SDR that ignores volume · *Gain*: change in SI-SDR over the original mixture.])
  #v(8pt)
  #result-line[All four settings had negative median gains for both vocals and backing.]
]

#slide(title: [Input scaling changed the time to stop])[
  #lead[These are the same six MUSDB18 clips. Does a shorter runtime mean we solved the same problem faster?]
  #caption[Classical RPCA, full SVD and soft masks. Median separation time, one run per cell. Cap: 4,000 sweeps.]
  #v(12pt)
  #data-table(
    (1.25fr, 1fr, 1fr, 1fr, 1.15fr),
    [*Configuration*],
    [*Row scaling*],
    [*Scalar norm*],
    [*Time ↓*],
    [*Converged ↑*],
    [base],
    [None],
    [Frobenius],
    [69.74 s],
    [1 / 6],
    [plain_clipped],
    [Clipped],
    [Frobenius],
    [40.05 s],
    [6 / 6],
    [rms_base],
    [None],
    [RMS],
    [8.46 s],
    [6 / 6],
    [rms_clipped],
    [Clipped],
    [RMS],
    [6.22 s],
    [6 / 6],
  )
  #v(11pt)
  #result-line[Base hit the cap on *5/6 clips*. RMS relaxes the effective dual test. Clipped row scaling changes the PCP objective.]
  #v(6pt)
  #caption[Base / RMS time ratios: 8.25× and 11.2×. Matched-tolerance speedup remains unmeasured.]
]

#slide(title: [Live Audio Demonstration])[
  #lead[Listen for two things: how much of the band remains, and whether the singer still sounds natural.]
  #text(size: 34pt, weight: "bold")[Angels In Amplifiers, #emph[I'm Alright]]
  #v(6pt)
  #caption[Selected listening example from DSD100 validation track 055, 00:30–00:38.]
  #v(16pt)
  #grid(
    columns: (1fr, 1fr),
    align: center,
    head[Original Mixture], head[Estimated Vocals],
  )
  #v(5pt)
  #image("assets/demo-055-waveforms.png", width: 96%)
  #v(9pt)
  #block(
    width: 86%,
  )[#caption[Same interval and playback gain. Classical full SVD, RMS normalization, soft mask.]]
]

#slide(title: [What did we learn beyond the original paper?])[
  #lead[Li, Hu & Wang (2023) used a gammatone filterbank, harmonic masks and voice activity detection. We kept the RPCA and masking idea, but used a Fourier spectrogram instead of reproducing their full system.]
  #v(15pt)
  #grid(
    columns: (auto, 1fr),
    column-gutter: 30pt,
    row-gutter: 24pt,
    head[Our question],
    [Which numerical choices change the speed or reliability of the split?],

    head[Recovery tests],
    [Two runs passed both stopping checks but returned the wrong components.],

    head[SVD comparison],
    [Randomization made one synthetic thresholding step *6.09× faster*. In a separate test, a low rank limit kept the solver from converging in time.],

    head[Audio benchmark],
    [Scaling changed when classical RPCA stopped. Neither source beat the mixture at the median in any of the four settings.],

    head[Solver comparison],
    [We compared weighted RPCA and the SVD methods on the same recordings at matched accuracy.],
  )
]

#slide(title: [Team contributions])[

  #v(14pt)
  #grid(
    columns: (auto, 1fr),
    column-gutter: 35pt,
    row-gutter: 34pt,
    head[Oleg],
    [Classical IALM, planted recovery, partial and randomized SVD, numerical diagnostics.],

    head[Amir],
    [Fixed-weight and reweighted RPCA, input normalization and frequency-row scaling.],

    head[Olesia],
    [DSD100 splits and manifest, STFT, masks, evaluation, validation runs and initial deck.],

    head[Kirill], [End-to-end pipeline and the held-out MUSDB18 benchmark.],
  )
]

#backup-slide(title: [Which SVT errors can the solver detect?])[
  #lead[A small reconstruction error can hide a missing singular direction.]
  For the *exact* leading rank-$r$ truncation $A_r$, discarded modes give the identity
  #display[$
    norm(D_(tau) (A) - D_(tau) (A_r))_F^2 = sum_(i>r) max(sigma_(i) (A)-tau, 0)^2.
  $]
  A sketch can also perturb retained triplets. On a slowly decaying spectrum, cap 8 and eight extra columns gave 4.95–7.72% relative SVT error with one power iteration and 1.03–1.46% with two (three seeds).
  #v(10pt)
  #grid(
    columns: (auto, 1fr),
    column-gutter: 20pt,
    row-gutter: 14pt,
    [*inexact_svt*],
    [Both outer tests passed, but at least one sweep had known insufficient rank.],

    [*unverified_svt*],
    [Both passed, with no known insufficiency. Coverage or randomized proximal accuracy remained unresolved on at least one sweep.],

    [*max_iterations*],
    [The solver used its sweep budget before meeting both outer tests.],
  )
  #v(12pt)
  #result-line[Two-block example, partial cap 1: primal residual $8.57 times 10^(-16)$, feasible cost 40. Full SVD reached cost 36. A small residual alone cannot identify the split.]
]

#backup-slide(title: [Why the RMS dual tolerance changes])[
  #lead[The same numerical tolerance can be easier to meet after rescaling the input.]
  #split(
    [
      #head[Scalar normalization]
      #v(4pt)
      Fix the row weights. RMS normalization multiplies the unit-Frobenius input by $g=sqrt(m n)$.
      #display[$ d_k = mu_k norm(S_(k+1)-S_k)_F / norm(M)_F $]
      With default initialization, $mu_0$ falls by $g$. Along corresponding sweeps, $d_k$ also falls by $g$. Equivalent tolerances satisfy
      #display[$ eta_("RMS") = eta_("Frob") / sqrt(m n) $]
    ],
    [
      #head[What BENCH-01 measured]
      #v(4pt)
      All arms used $10^(-7)$ primal and $10^(-5)$ dual tolerances. When only the dual test passes, IALM multiplies $mu$ by 1.6 for the next sweep.

      Row scaling by a positive diagonal $D$ effectively penalizes $norm(D L)_* + lambda norm(D S)_1$ in restored coordinates.

      Complete SVT calls accounted for 94.4–95.3% of wall time (per-arm medians, field `svd_seconds`).
    ],
  )
  #v(12pt)
  #caption[Six clips, 0–6 s. Hann 512, hop 256, mask power 1, one pinned CPU core.]
]

#backup-slide(title: [References and experiment records])[
  #lead[The papers describe the methods. The experiment files contain our measurements.]
  #split(
    [
      #head[Methods]
      #v(5pt)
      Candès, Li, Ma & Wright (2011). #emph[Robust Principal Component Analysis?]

      Lin, Chen & Ma (2010). #emph[The Augmented Lagrange Multiplier Method for Exact Recovery of Corrupted Low-Rank Matrices.]

      Halko, Martinsson & Tropp (2011). #emph[Finding Structure with Randomness.]

      Gu et al. (2017), weighted nuclear norm minimization. Li, Hu & Wang (2023), singing voice separation, #emph[Sensors] 23, 3015.
    ],
    [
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
    ],
  )
]
