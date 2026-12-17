// slides.typ — starter deck: Singing Voice Separation via Robust PCA
// Course project, Numerical Linear Algebra (Skoltech).
//
// This is an editable skeleton, not a finished talk. Every claim that still
// needs data is marked TODO (red) and no experimental numbers are invented.
//
// Compile from this directory:
//   typst compile slides.typ
// or with a watch loop:
//   typst watch slides.typ
//
// Slide order:
//   1  title
//   2  motivation
//   3  problem formulation
//   4  RPCA / IALM
//   5  weighted RPCA (Li et al., 2023)
//   6  randomized SVD
//   7  Lean 4 verification (small verified kernel + roadmap)
//   8  experiment design
//   9  metrics
//  10  team plan
//  11  risks
//  12  conclusion
//  13  references

#import "skoltech-slides.typ": *

#show: skoltech-slides.with(
  project-short: "SVS-RPCA",
  project-long: "Singing Voice Separation via Robust PCA",
  course: "Numerical Linear Algebra",
  affiliation: "Skoltech",
  author: "Vocal separation team",
  date: "2026",
)

// Compact gloss under a formula.
#let gloss(body) = align(center, text(size: 18pt, fill: rgb("#4A4A4A"), body))

// Slightly smaller display maths for long lines.
#let eq(body) = align(center, text(size: 31pt, body))

// ===========================================================================
// 1 — title
#title-slide(
  title: [Vocal and Accompaniment Separation],
  subtitle: [Singing Voice Separation via Robust Principal Component Analysis],
)

// ===========================================================================
// 2 — motivation
#slide(title: [Why Separate Vocals and Music])[
  - Input: a single mono recording — a mixture of vocals and instrumental accompaniment
  - Output: an estimate of the vocal track (and, optionally, the accompaniment)
  - Applications: karaoke, remixes, transcription, performance analysis
  - Classical source separation methods require multiple channels
    or a trained model
  #v(10pt)
  #keybox(title: [Key Idea of RPCA])[
    In the spectrogram, the accompaniment repeats and is well described by a
    low-rank matrix, while the vocals are sparse.
  ]
  #v(8pt)
  #gloss[We need a training-free method with an interpretable linear-algebraic model]
]

// ===========================================================================
// 3 — problem formulation
#slide(title: [Problem Formulation])[
  Let $V in RR^(m times n)$ be the magnitude spectrogram of the mixture
  (frequency $times$ time). We seek the decomposition
  #v(4pt)
  #eq[$ V = L + S, $]
  #gloss[$L$ — low-rank accompaniment matrix; $S$ — sparse vocal matrix]
  #v(10pt)
  #eq[$ min_(L,S) norm(L)_* + lambda norm(S)_1 quad "s.t." quad V = L + S $]
  #gloss[$norm(dot)_*$ — nuclear norm (sum of singular values); $norm(dot)_1$ — sum of absolute values]
  #v(8pt)
  - Typical choice: $lambda = 1 \/ sqrt(max(m, n))$
  - After decomposition: a mask from $S$, inverse STFT, signal estimate
  - #note[TODO: fix the STFT parameters (window, hop, $n_("fft")$)]
]

// ===========================================================================
// 4 — RPCA / IALM
#slide(title: [RPCA and the IALM Algorithm])[
  The RPCA problem is convex but contains nonsmooth norms. We solve it via the
  augmented Lagrangian:
  #v(2pt)
  #eq[$
    cal(L)_mu (L,S,Y) = norm(L)_* + lambda norm(S)_1 + <Y, V - L - S> + frac(mu, 2) norm(V - L - S)_F^2
  $]
  #v(4pt)
  IALM: alternate two proximal steps and update the multiplier
  #v(2pt)
  #eq[$ L_(k+1) = cal(S)_(1\/mu_k)(V - S_k + Y_k\/mu_k) $]
  #eq[$ S_(k+1) = cal(T)_(lambda\/mu_k)(V - L_(k+1) + Y_k\/mu_k) $]
  #eq[$ Y_(k+1) = Y_k + mu_k (V - L_(k+1) - S_(k+1)) $]
  #v(4pt)
  #gloss[$cal(S)_tau$ — singular value shrinkage (SVT), $cal(T)_tau$ — soft-thresholding]
]

// ===========================================================================
// 5 — weighted RPCA
#slide(title: [Weighted RPCA: Li et al. (2023)])[
  Plain RPCA confuses vocals with loud drums and reverberation.
  Li et al. add weights from an auditory model and a vocal detector:
  #v(4pt)
  #eq[$
    min_(L,S) norm(L)_* + lambda norm(W dot S)_1 quad "s.t." quad V = L + S
  $]
  #gloss[$W$ — weight matrix; $dot$ — elementwise product]
  #v(8pt)
  - Weights are built from a gammatone filterbank (cochleagram) and vocal activity
    detection (VAD)
  - In regions of likely vocals, the weight is adjusted so as not to penalize
    useful sparse structure
  - Additionally: coalescent masking on the gammatone representation
  - #note[TODO: reproduce the exact weight formula and mask order from the paper]
]

// ===========================================================================
// 6 — randomized SVD
#slide(title: [Randomized SVD for Speedup])[
  Each IALM iteration needs an SVD of the $m times n$ matrix for SVT.
  A full SVD costs $O(m n min(m, n))$ — expensive for long tracks.
  #v(6pt)
  The randomized range finder idea:
  #v(2pt)
  #eq[$ Omega in RR^(n times (k+p)), quad Y = (V V^T)^q V Omega $]
  #eq[$ Q = op("qr")(Y), quad B = Q^T V, quad B = U_B Sigma_B V_B^T $]
  #gloss[Approximate SVD: $L approx Q U_B Sigma_B V_B^T$; keep only the $k$ leading components]
  #v(6pt)
  - Complexity $O(m n k)$ instead of a full SVD; memory $O((m+n)k)$
  - $p$ — oversampling, $q$ — number of power iterations
  - #note[TODO: compare accuracy and runtime against a full SVD on real spectrograms]
]

// ===========================================================================
// 7 — Lean 4 verification (small exact-arithmetic kernel + roadmap)
#slide(title: [Verification in Lean 4])[
  #grid(
    columns: (1fr, 1fr),
    column-gutter: 36pt,
    [
      *Already proved in `proofs/`*
      - $cal(S)_0(x)=x$ for the integer model
      - Residual is zero $arrow.l.r.double m=l+s$
      - Additional weights and masks preserve the mixture
    ],
    [
      *Scope and Limits*
      - These are exact scalar statements, not full RPCA/SVD
      - Lean does not prove `f32`/`f64` behavior
      - Matrix-level results, SVT, and convergence are roadmap
    ],
  )
  #v(10pt)
  - Local audit: `make lean` → `lake build` + `#print axioms`
  - `sorry` and project-declared `axiom` are forbidden in the sources
  - #note[TODO: wire the audit into CI; it currently runs locally]
]

// ===========================================================================
// 8 — experiment design
#slide(title: [Experiment Plan])[
  #grid(
    columns: (1fr, 1fr),
    column-gutter: 36pt,
    [
      *Data*
      - Public datasets: ccMixter, DSD100
      - #note[TODO: choose a subset of tracks and the split]
      - Mono, uniform sampling rate
      - #note[TODO: specify the sample rate]
    ],
    [
      *Pipeline*
      - STFT $arrow.r$ magnitude $arrow.r$ RPCA
      - Mask $arrow.r$ inverse STFT
      - Baselines: RPCA, weighted RPCA
      - #note[TODO: add an oracle mask / IRM as an upper bound]
    ],
  )
  #v(10pt)
  - Protocol: track-level split, no leakage between train/val/test
  - All methods receive identical STFT parameters and postprocessing
  - #note[TODO: fix the IALM iteration budget and stopping criterion]
]

// ===========================================================================
// 9 — metrics
#slide(title: [Quality Metrics])[
  We evaluate the reconstructed signal $hat(s)$ against the clean $s$:
  #v(4pt)
  #eq[$ "SDR" = 10 log_10 frac(norm(s)^2, norm(s - hat(s))^2) $]
  #v(2pt)
  #gloss[SDR — overall error; SIR — interference; SAR — artifacts; SI-SDR — scale-invariant variant]
  #v(8pt)
  - BSS Eval: SDR, SIR, SAR (higher is better)
  - SI-SDR is convenient when the estimate's loudness is arbitrary
  - Additionally: subjective evaluation or MUSHRA, when possible
  - #note[TODO: results table; there are no numbers yet and none are invented]
]

// ===========================================================================
// 10 — team plan
#slide(title: [Team and Work Plan])[
  *Roles (A/O/L/K; names to be confirmed)*
  - A — weighted RPCA, stability, ablations, Lean 4, and proof audit
  - O — classical RPCA and full/partial/randomized/adaptive SVD
  - L — STFT/masks, data, metrics, gammatone/harmonic/VAD, and listening checks
  - K — integration, controlled benchmarks, reproducibility, report, slides, and plan
  #v(10pt)
  *Schedule (12 weeks; details in `planning/`)*
  - Weeks 1–4: data, STFT, metrics, RPCA baseline
  - Weeks 5–8: weighted RPCA, SVD speedup, Lean kernel
  - Weeks 9–10: robustness, benchmark, and ablation
  - Weeks 11–12: reproduction, audit, report, and defense
]

// ===========================================================================
// 11 — risks
#slide(title: [Risks and Mitigations])[
  - *The low-rank assumption breaks* (drums, reverberation)
    $arrow.r$ weights, robust norms, preprocessing
  - *Choosing the rank and $lambda$* $arrow.r$ validation on held-out tracks,
    parameter grid
  - *Randomized SVD error* $arrow.r$ oversampling, power iterations,
    residual monitoring
  - *Incomparable evaluation* $arrow.r$ unified preprocessing, BSS Eval + SI-SDR
  - *Compute time* $arrow.r$ randomized SVD, STFT caching, GPU
  - #note[TODO: update after the first measurements]
]

// ===========================================================================
// 12 — conclusion
#slide(title: [Expected Outcome])[
  #keybox(title: [Project Goal])[
    A working implementation of RPCA and weighted RPCA for single-channel
    singing voice separation, accelerated by randomized SVD, with an honest
    comparison on SDR/SI-SDR.
  ]
  #v(12pt)
  - Linear-algebraic model: low-rank accompaniment + sparse vocals
  - IALM provides a practical algorithm; SVT is the key computational step
  - Weighted RPCA adds acoustic weights; randomized SVD reduces the cost
  #v(10pt)
  #note[TODO: fill in the final numbers and conclusions after the experiments]
]

// ===========================================================================
// 13 — references
#slide(title: [References])[
  #set text(size: 19pt)
  #set par(leading: 0.62em)
  #enum(
    indent: 1.2em,
    spacing: 0.8em,
    [
      F. Li, Y. Hu, L. Wang. Unsupervised Single-Channel Singing Voice
      Separation with Weighted Robust Principal Component Analysis Based on
      Gammatone Auditory Filterbank and Vocal Activity Detection.
      *Sensors*, 23(6):3015, 2023.
      DOI: #link("https://doi.org/10.3390/s23063015")[10.3390/s23063015]
    ],
    [
      E. J. Candès, X. Li, Y. Ma, J. Wright. Robust Principal Component
      Analysis? *Journal of the ACM*, 58(3):1–37, 2011.
    ],
    [
      N. Halko, P.-G. Martinsson, J. A. Tropp. Finding Structure with
      Randomness: Probabilistic Algorithms for Constructing Approximate
      Matrix Decompositions. *SIAM Review*, 53(2):217–288, 2011.
    ],
  )
]
