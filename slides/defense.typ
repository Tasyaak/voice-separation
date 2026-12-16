// Team defense deck (6-minute talk, 17 December 2026), built on the Skoltech theme.
// Figures: rpca-02-recovery.png and rsvd-01-summary.png are copied from experiments/;
// spectrogram-055.png is rendered by scripts/plot_slide_spectrogram.py.
#import "skoltech-slides.typ": *

#show: skoltech-slides.with(
  project-short: "SVS-RPCA",
  project-long: "Singing Voice Separation via Robust PCA",
  course: "Numerical Linear Algebra",
  affiliation: "Skoltech",
  author: "Amir · Kirill · Oleg · Olesia",
  date: "17 December 2026",
)

#let small(body) = text(size: 19pt, fill: rgb("#4A4A4A"), body)
#let eqs(body) = { show math.equation.where(block: true): set text(size: 30pt); align(center, body) }
#let who(c, name) = box(fill: c, inset: (x: 7pt, y: 3pt), radius: 4pt, text(size: 0.7em, weight: "bold", fill: white, name))
#let cO = rgb("#3030F0")
#let cA = rgb("#2A9D8F")
#let cK = rgb("#8C8C8C")
#let cL = rgb("#E07A1F")
#let stage(c, name, body) = block(
  width: 100%, stroke: 2pt + c, radius: 8pt, inset: (x: 12pt, y: 7pt),
  grid(columns: (1fr, auto), align: (left + horizon, right + horizon),
    text(size: 21pt, body), who(c, name)),
)
#let arrow = align(center, text(size: 18pt, fill: gray, sym.arrow.b))

// ===========================================================================
#title-slide(
  title: [Singing Voice Separation via Robust PCA],
  subtitle: [Low-rank accompaniment + sparse vocals, solved with IALM],
)

// ===========================================================================
#two-column-slide(
  title: [Task and Model],
  ratio: (1.05fr, 1fr),
  left-title: [Idea],
  right-title: [Pipeline and owners],
  [
    - Input: one mono song. Output: vocals and accompaniment, no training
    - Spectrogram $M = |"STFT"(x)|$: frequency $times$ time
    - Accompaniment repeats $=>$ *low rank* $L$; voice is local $=>$ *sparse* $S$
    #v(4pt)
    #eqs[$ min_(L,S) norm(L)_* + lambda norm(S)_1 quad "s.t." quad L + S = M $]
    #small[$norm(L)_* = sum_i sigma_i$ — nuclear norm; $lambda = 1 \/ sqrt(max(m,n))$]
  ],
  [
    #stage(cL)[L][DSD100 subset, splits, SHA-256 manifest]
    #arrow
    #stage(cL)[L][STFT: waveform $->$ $1025 times T$ matrix]
    #arrow
    #stage(cO)[O][RPCA (IALM), fast SVT #h(4pt) #who(cA)[A] weighted]
    #arrow
    #stage(cL)[L][soft masks, ISTFT $->$ two waveforms]
    #arrow
    #stage(cL)[L][SI-SDR evaluation]
    #v(6pt)
    #box(width: 85%, small[#who(cK)[K] end-to-end pipeline, input scaling])
  ],
)

// ===========================================================================
#two-column-slide(
  title: [Solver: IALM, Validated on Planted Matrices],
  ratio: (0.8fr, 1.2fr),
  [
    #eqs[$ L^+ = "SVT"_(1\/mu)(M - S + Y\/mu) $]
    #eqs[$ S^+ = "soft"_(lambda\/mu)(M - L^+ + Y\/mu) $]
    #eqs[$ Y^+ = Y + mu (M - L^+ - S^+) $]
    #v(4pt)
    - 9 synthetic tests, $48 times 64$, rank 3 + 3% spikes
    - Random cases: both parts recovered to $10^(-7)$
    - *Spike / columns* fail — provably: the planted split is not the PCP optimum
    - Input gain $10^(-6), 1, 10^6$ $->$ 145, 39, 19 sweeps $=>$ we normalize $norm(M)_F = 1$
  ],
  [
    #v(30pt)
    #image("assets/rpca-02-recovery.png", width: 100%)
    #small[Left: same matrix at three gains. Right: error of $L$ and $S$ per test.]
  ],
)

// ===========================================================================
#two-column-slide(
  title: [Faster SVT: Partial and Randomized SVD],
  ratio: (0.95fr, 1.05fr),
  [
    Keep only $r$ leading triplets:
    #eqs[$ norm(D_tau (A) - D_tau (A_r))_F^2 = sum_(i > r) (sigma_i - tau)_+^2 $]
    #small[exact iff $sigma_(r+1) <= tau$]
    - Partial (Lanczos): rank 3 matches all 39 sweeps; too small $r$ can pass the stopping tests with a wrong answer (cost 40 vs 36), now flagged
    - Randomized: sketch + QR, oversampling 8; 1 power iteration $->$ 5--8% error, 2 $->$ 1--1.5%
    - $384 times 768$: full 50.5 ms, partial 13.9, *randomized 8.3 ms*
  ],
  [
    #v(30pt)
    #image("assets/rsvd-01-summary.png", width: 100%)
    #small[Left: SVT error vs sketch settings, 3 seeds. Right: median time; full SVD wins on small matrices.]
  ],
)

// ===========================================================================
#two-column-slide(
  title: [Weighted RPCA and Lean Checks],
  left-title: [Weighted nuclear norm],
  right-title: [Lean 4 kernel],
  [
    #eqs[$ norm(L)_(w,*) = sum_i w_i sigma_i (L) $]
    - Prox in closed form for $w_1 <= dots <= w_n$:
    #eqs[$ sigma_i^+ = (sigma_i - w_i \/ mu)_+ $]
    - Reweighting $w_i = C \/ (sigma_i + epsilon)$: big modes shrink less
    - $w = bold(1)$ reproduces classical IALM exactly (tested)
  ],
  [
    Exact integer model, no `sorry`, axioms audited:
    - soft threshold with $tau = 0$ is the identity
    - residual $= 0$ $<=>$ $m = l + s$
    - mask weights sum to 1
    - two estimates sum to the mixture
    #v(6pt)
    #small[Scalar facts only; not a proof about matrices or floats]
  ],
)

// ===========================================================================
#two-column-slide(
  title: [Audio Side: STFT, Masks, Metric],
  ratio: (1fr, 1fr),
  [
    - STFT: Hann 2048, hop 512 $->$ $1025 times T$, exact inverse
    - Soft mask, mixture phase reused:
    #eqs[$ W_v = (|S|^p) / (|S|^p + |L|^p), quad W_a = 1 - W_v $]
    #small[$=>$ vocals + accompaniment $=$ mixture, exactly]
    - SI-SDR: project the estimate onto the truth
    #eqs[$ alpha = (chevron.l hat(s), s chevron.r) / norm(s)^2, quad 10 log_10 norm(alpha s)^2 / norm(hat(s) - alpha s)^2 $]
    - Data: DSD100, val 055, 081; test 005, 049 held out
  ],
  [
    #v(10pt)
    #image("assets/spectrogram-055.png", width: 100%)
    #small[Track 055, 8 s: mixture, true vocals, sparse part $S$, vocal mask]
  ],
)

// ===========================================================================
#slide(title: [First End-to-End Results (validation)])[
  #grid(
    columns: (1.25fr, 0.75fr),
    column-gutter: 36pt,
    [
      #set text(size: 22pt)
      #table(
        columns: (auto, 1fr, 1fr, 1fr, 1fr),
        align: (left, center, center, center, center),
        stroke: none,
        inset: (x: 8pt, y: 8pt),
        table.header(
          [SI-SDR, dB], table.cell(colspan: 2)[*vocals*], table.cell(colspan: 2)[*accompaniment*],
        ),
        [], [055], [081], [055], [081],
        table.hline(stroke: 1pt + gray),
        [mixture as is], [−2.3], [−3.7], [2.3], [3.6],
        [RPCA, soft mask], [*1.3*], [−3.6], [*5.0*], [1.8],
        [RPCA, binary mask], [1.1], [−3.8], [2.6], [−1.3],
        table.hline(stroke: 0.6pt + gray),
        [oracle mask (reference)], [12.8], [10.6], [15.2], [14.4],
      )
      #v(4pt)
      #small[Default $lambda$, full SVD: rank $L approx 600$, $S$ 75% nonzero, $approx 8$ min per track]
    ],
    [
      #block(
        width: 100%, height: 330pt, radius: 12pt,
        stroke: (paint: skoltech-blue, thickness: 2.5pt, dash: "dashed"),
        inset: 16pt,
        align(center + horizon)[
          #text(size: 60pt, fill: skoltech-blue, sym.triangle.filled.r)
          #v(-4pt)
          #text(size: 24pt, weight: "bold", fill: skoltech-blue)[Listen: track 055]
          #v(4pt)
          #set text(size: 19pt)
          #set align(left)
          1. mixture
          2. RPCA vocals
          3. RPCA accompaniment
          4. oracle vocals
        ],
      )
    ],
  )
]

// ===========================================================================
#slide(title: [Conclusions])[
  #keybox(title: [Takeaway])[
    The full chain works on real songs: RPCA improves vocals by 3.6 dB on one
    track, but untuned $lambda$ leaves $L$ far from low rank.
  ]
  #v(14pt)
  - Synthetic tests show exactly when PCP can and cannot recover the parts
  - Partial SVD is exact only if all surviving modes fit in the rank cap
  - Next: tune $lambda$ on validation, weighted RPCA on audio, final test on 005, 049
]

// ===========================================================================
#slide(title: [Contributions])[
  #v(20pt)
  #set text(size: 27pt)
  #grid(
    columns: (auto, 1fr),
    column-gutter: 22pt,
    row-gutter: 40pt,
    align: (right + top, left + top),
    who(cO)[Oleg], [Classical RPCA (IALM), synthetic recovery study, partial and randomized SVD backends],
    who(cA)[Amir], [Weighted RPCA with reweighting, Lean 4 kernel and audit, third-party baselines survey],
    who(cK)[Kirill], [Project plan and scope, end-to-end pipeline with input scaling, report and slide template],
    who(cL)[Olesia], [Dataset and splits, STFT/ISTFT, masks, SI-SDR evaluation, first real-audio run],
  )
]
