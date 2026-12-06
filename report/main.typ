// main.typ — Singing Voice Separation via Robust PCA
// Graduate numerical linear algebra project report, Skoltech.
//
// This is a starter report. Every number, figure and conclusion marked TODO
// must be filled in by the project team after the experiments are run.
//
// Compile from this directory:
//   typst compile --font-path fonts main.typ main.pdf
//
// The report is written in English and uses the bundled CMU Serif fonts.

#import "skthesis.typ": *

#set document(
  title: "Singing Voice Separation via Robust Principal Component Analysis",
  author: "TODO: Author name(s)",
)

// --------------------------------------------------------------------- helpers

/// Conspicuous placeholder. Replace the whole call with real text/results.
#let todo(body) = text(fill: rgb("#B00020"), weight: "bold")[TODO: #body]

/// A boxed placeholder for a missing section, figure or result.
#let placeholder(body) = block(
  width: 100%,
  inset: 10pt,
  stroke: 0.8pt + rgb("#B00020"),
  radius: 4pt,
  fill: rgb("#FFF4F4"),
  [#todo(body)],
)

#let datatable(columns, ..cells) = align(center, text(size: 9pt, table(
  columns: columns,
  align: center + horizon,
  inset: (x: 6pt, y: 3pt),
  stroke: 0.4pt + luma(170),
  ..cells,
)))

// ------------------------------------------------------------------ frontmatter

#show: thesis.with(
  title-ru: "Singing Voice Separation via Robust Principal Component Analysis",
  author-ru: "TODO: Student name(s)",
  department-ru: "TODO: educational program / course “Numerical Methods in Linear Algebra”",
  document-type-ru: "PROJECT REPORT",
  thesis-date-ru: "TODO: month, year",
  degree-year: "2026",
  short-title: "Singing Voice Separation (RPCA)",
  lang: "en",
  chapter-supplement: [Chapter],
  contents-title: [Contents],
  figures-title: [List of Figures],
  tables-title: [List of Tables],
  supervisors-ru: (
    person(
      "TODO: Supervisor name",
      "TODO: position",
      degree: "TODO: academic degree",
    ),
  ),
  abstract-ru: [
    This report addresses the separation of a monophonic musical mixture into
    its vocal and accompaniment components. The starting point is the paper by
    Li, Hu, and Wang (2023) on singing voice separation based on robust
    principal component analysis (robust PCA, RPCA). We present the
    mathematical formulation of the problem, relate RPCA to the decomposition
    of the spectrogram into low-rank and sparse components, describe the
    solution algorithm based on the augmented Lagrangian, singular value
    thresholding, and soft thresholding, and discuss mask construction and the
    inverse STFT.

    The report contains the problem statement, a literature review, a
    description of the method, an experimental plan, templates for result
    tables and figures, a discussion of limitations, and a conclusion.
    Numerical results are not included in this version: all corresponding
    places are marked TODO and must be filled in after the experiments are
    run.
  ],
)

// English labels for the body. The front matter already has its own English
// labels inside skthesis.typ.
#show heading.where(level: 1): set heading(supplement: [Chapter])
#show figure.where(kind: image): set figure(supplement: [Figure])
#show figure.where(kind: table): set figure(supplement: [Table])

// ===========================================================================
= Introduction

A single-microphone recording of a musical signal contains both the voice and
the accompaniment at the same time. The task of *singing voice separation*
(SVS) is to recover the two components from the observed mixture:
$
  x(t) = v(t) + a(t),
$
where $v(t)$ is the singing voice, $a(t)$ is the accompaniment, and $x(t)$ is
the available recording. In real recordings, the number of sources,
reverberation, and phase distortions are unknown a priori, so the task belongs
to the class of blind source separation.

Separation methods can be broadly divided into three groups: non-negative
matrix factorization methods, sparse-representation methods, and learned
neural-network models. This work focuses on a matrix-based approach based on
robust principal component analysis (RPCA). The idea is that the accompaniment
spectrogram often has a repeating structure and is well approximated by a
low-rank matrix, whereas the vocal component occupies relatively few points in
the time-frequency domain and can be modeled by a sparse matrix.

*Goal of the work* — to reproduce and analyze the RPCA-based singing voice
separation approach described in @li2023 and to study its behavior on a chosen
dataset.

*Tasks of the work:*

+ study the mathematical formulation of RPCA and the conditions under which
  separation into low-rank and sparse components is possible;
+ describe the computational algorithm for solving the RPCA problem and the
  construction of masks for signal reconstruction;
+ implement or reproduce the computational separation pipeline;
+ run experiments and compare separation quality against chosen baseline
  methods;
+ discuss the limitations of the method and directions for further work.

#placeholder[
  Clarify here the relevance of the topic for your course and state which
  questions you intend to investigate. If the project is based on a paper, add
  2–3 sentences about what exactly you are reproducing.
]

== Contribution of the work

#todo[
  Briefly list the team's contributions: implementation, experimental
  protocol, analysis, visualization. If the report is by a single student,
  replace this section with “Report structure”.
]

// ===========================================================================
= Problem statement

== Input data

The input is a monophonic recording $x(t)$ with sampling rate $f_s$. The goal
is to estimate signals $hat(v)(t)$ and $hat(a)(t)$ such that
$hat(v)(t) + hat(a)(t) approx x(t)$, with $hat(v)(t)$ as close as possible to
the true vocal signal.

Experiments typically use an annotated dataset in which the separate voice and
accompaniment tracks are known for each mixture. Such tracks are needed to
compute objective quality metrics; in real applications they are unavailable.

== Time-frequency representation

The signal is transformed into the time-frequency domain using the short-time
Fourier transform (STFT):
$
  X(f,t) = sum_(n) x(n) w(n-t H) e^(-2 pi i f n / N),
$
where $w$ is the window function, $N$ is the window size, and $H$ is the hop
size. In what follows, $X$ denotes the magnitude STFT matrix of size
$F times T$, and $tilde(X)$ denotes the complex spectrogram that preserves
phase.

== Quality criteria

Separation is evaluated using standard blind source separation metrics: SDR
(signal-to-distortion ratio), SIR (signal-to-interference ratio), SAR
(signal-to-artifact ratio), and, where necessary, SI-SDR. The exact set of
metrics and the averaging procedure are fixed in the experimental setup
section.

#placeholder[
  State which metrics are primary and which are secondary. Specify whether
  they are averaged over frames, over tracks, or over the entire dataset.
]

// ===========================================================================
= Mathematical formulation

== Low-rank and sparse decomposition

Let $X in RR^(F times T)$ be the non-negative magnitude spectrogram of the
mixture. The RPCA model assumes that
$
  X approx L + S,
$
where $L$ is a low-rank matrix corresponding to the repeating accompaniment
and $S$ is a sparse matrix corresponding to vocal events. In the idealized
noise-free formulation, one seeks the solution of
$
  min_(L,S) norm(L)_* + lambda norm(S)_1
  quad "subject to" quad X = L + S,
$
where $norm(dot)_*$ is the nuclear norm (the sum of singular values),
$norm(dot)_1$ is the sum of absolute values of the entries, and $lambda > 0$
controls the balance between low rank and sparsity.

In real data, the equality $X = L + S$ is violated by noise and model errors,
so the relaxed formulation is used:
$
  min_(L,S) norm(L)_* + lambda norm(S)_1
  + frac(mu, 2) norm(X - L - S)_F^2,
$
where $mu > 0$ is the penalty parameter. The equivalent constrained form is
$
  min_(L,S) norm(L)_* + lambda norm(S)_1
  quad "subject to" quad norm(X - L - S)_F <= delta.
$

#placeholder[
  Check which formulation is used in the reproduced paper (@li2023): exact
  decomposition, the relaxed version, or a modification with a weighted
  nuclear norm. Replace the formulas above if the paper uses a different
  model.
]

== Augmented Lagrangian

For the numerical solution, the method of Lagrange multipliers is used with
the augmented function
$
  cal(L)_mu (L,S,Y) = norm(L)_* + lambda norm(S)_1
  + op("tr")(Y^top (X - L - S))
  + frac(mu, 2) norm(X - L - S)_F^2,
$
where $Y$ is the Lagrange multiplier matrix. The iteration scheme is
$
  L^(k+1) & = cal(D)_(1 / mu)(X - S^k + Y^k / mu), \
  S^(k+1) & = cal(S)_(lambda / mu)(X - L^(k+1) + Y^k / mu), \
  Y^(k+1) & = Y^k + mu (X - L^(k+1) - S^(k+1)),
$
where $cal(D)_tau$ is the singular value thresholding operator and
$cal(S)_tau$ is the element-wise soft thresholding operator:
$
  cal(D)_tau(M) = U cal(S)_tau(Sigma) V^top, quad M = U Sigma V^top,
$
$
  [cal(S)_tau(M)]_(i j) = op("sign")(M_(i j)) max(abs(M_(i j)) - tau, 0).
$

Iteration stopping is controlled by the relative residual
$
  frac(norm(X - L^(k) - S^(k))_F, norm(X)_F) <= epsilon
$
or by the maximum number of iterations. The parameters $lambda$, $mu$,
$epsilon$, and the initial approximation are chosen by a grid search or
according to the recommendations of the original work.

== Signal reconstruction

After the matrices $L$ and $S$ are obtained, a mask for the vocal component is
constructed. One simple option is the amplitude ratio:
$
  M_V(f,t) = frac(
    abs(S(f,t))^p,
    abs(S(f,t))^p + abs(L(f,t))^p + epsilon_0
  ),
$
where $p > 0$ and $epsilon_0 > 0$ are small constants that prevent division by
zero. The estimate of the complex vocal spectrogram is obtained by applying
the mask to the original spectrogram:
$
  hat(V)(f,t) = M_V(f,t) tilde(X)(f,t),
$
after which the inverse STFT is computed:
$
  hat(v)(t) = "ISTFT"(hat(V)).
$
An accompaniment mask $M_A = 1 - M_V$ can be constructed similarly to estimate
$hat(a)(t)$. Instead of a soft mask, a binary mask or a Wiener mask can be
used; the choice of mask is a separate experimental hyperparameter.

#placeholder[
  Describe which mask is used in your implementation and in the original
  paper. Note whether the mixture phase, the phase of the reconstructed
  source, or a separately estimated phase is used.
]

// ===========================================================================
= Literature review and source work

The classical paper @candes2011 formulates RPCA as the problem of decomposing a
matrix into low-rank and sparse components and establishes conditions for
exact recovery under certain assumptions about subspace incoherence and
sparsity. This formulation became the basis for applications in image, video,
and audio processing.

In @li2023 (Sensors, 23(6), 3015; DOI 10.3390/s23063015), the RPCA method is
applied to singing voice separation. The authors study the time-frequency
representation of a musical mixture and exploit the difference between the
low-rank structure of the accompaniment and the sparse structure of the vocal
component. The problem is solved with an iterative scheme based on the
augmented Lagrangian; the method parameters and the mask construction are
specified in the experimental part of the paper.

#placeholder[
  Add a brief but precise description of the original paper here: which
  datasets were used, which metrics were reported, which baseline methods were
  compared, and which limitations the authors noted. Do not copy numbers from
  the paper without verification; if you cite them, give the table or section.
]

A related direction is the evaluation of separation quality. The SDR, SIR, and
SAR metrics described in @vincent2006 allow source estimates to be compared
with reference tracks and are standard in the blind source separation
literature.

#placeholder[
  If necessary, add 3–5 references to modern vocal separation methods (NMF,
  U-Net, Demucs, etc.) and compare them with RPCA in terms of quality,
  computational cost, and training-data requirements.
]

// ===========================================================================
= Methods

== Computational pipeline

The proposed pipeline consists of the following steps:

+ load the mixture and, if available, the reference voice and accompaniment
  tracks;
+ resample the signals to a common sampling rate and length;
+ compute the STFT and the magnitude spectrogram;
+ solve the RPCA problem to obtain $L$ and $S$;
+ construct the mask and reconstruct the complex vocal spectrogram;
+ perform the inverse STFT and save the estimate $hat(v)(t)$;
+ compute the metrics and save the experimental results.

== Implementation

#todo[
  Specify the programming language, libraries, repository structure, and the
  command for running the experiment. For example: Python, NumPy/SciPy,
  librosa, mir_eval; the path to the training script and the path to the
  evaluation script.
]

#todo[
  Describe whether the RPCA algorithm is implemented from scratch or uses an
  existing library. If an existing implementation is used, specify its version
  and reference.
]

== Baselines and ablations

For a meaningful comparison, at least one baseline method must be chosen.
Possible options are ideal binary mask separation (oracle IBM), ideal ratio
mask separation (oracle IRM), non-negative matrix factorization (NMF), or a
neural-network method. Ablations may include:

+ the exact and relaxed RPCA formulations;
+ different values of $lambda$ and $mu$;
+ soft, binary, and Wiener masks;
+ different STFT window sizes and hop sizes.

#placeholder[
  Fix the final list of baseline methods and ablations. Do not add a method to
  the results table if its implementation has not been validated.
]

// ===========================================================================
= Experimental setup

== Dataset

#todo[
  Specify the dataset name (for example, MUSDB18, DSD100, MedleyDB, or a
  custom dataset), license, number of tracks, duration, sampling rate, and the
  method used to form mixtures. Describe the train/validation/test split if one
  is used.
]

#placeholder[
  If the dataset is small, explain how tracks were selected and how
  reproducibility was ensured. For a course project, a fixed test set and a
  fixed seed are sufficient.
]

== STFT and RPCA parameters

#figure(
  datatable(
    (auto, 1fr),
    [Parameter],
    [Value],
    [Sampling rate $f_s$],
    [#todo[Hz]],
    [Window size $N$],
    [#todo[samples]],
    [Hop size $H$],
    [#todo[samples]],
    [Window function],
    [#todo[e.g., Hann]],
    [Parameter $lambda$],
    [#todo[value or selection rule]],
    [Parameter $mu$],
    [#todo[value or selection rule]],

    [Stopping threshold $epsilon$],
    [#todo[value]],
    [Maximum number of iterations],
    [#todo[number]],
    [Mask exponent $p$],
    [#todo[value]],
  ),
  caption: [Parameters of the time-frequency representation and the RPCA algorithm. TODO: fill in after the experimental protocol is fixed.],
)

== Metrics and evaluation protocol

#todo[
  Describe how SDR, SIR, SAR, and SI-SDR are computed: with which tool, with
  which window, and how silence and short tracks are handled. State whether
  the mean and standard deviation over tracks are reported.
]

#todo[
  Describe the computational environment: CPU/GPU, memory size, library
  versions, and the runtime of a single run. This information is needed to
  discuss the cost of the method.
]

// ===========================================================================
= Results

#placeholder[
  This section is intentionally left without numbers. After the experiments
  are run, replace each block below with real tables, figures, and text. Do not
  fill the tables with assumed values.
]

== Quantitative comparison

#figure(
  datatable(
    (auto, 1fr, 1fr, 1fr, 1fr),
    [Method],
    [SDR, dB],
    [SIR, dB],
    [SAR, dB],
    [SI-SDR, dB],
    [RPCA (our implementation)],
    [#todo[]],
    [#todo[]],
    [#todo[]],
    [#todo[]],
    [Baseline method A],
    [#todo[]],
    [#todo[]],
    [#todo[]],
    [#todo[]],
    [Baseline method B],
    [#todo[]],
    [#todo[]],
    [#todo[]],
    [#todo[]],
  ),
  caption: [TODO: mean metrics on the test set. State the number of tracks, the spread, and the averaging method.],
)

== Effect of hyperparameters

#figure(
  datatable(
    (auto, 1fr, 1fr, 1fr),
    [$lambda$],
    [SDR, dB],
    [SIR, dB],
    [Time, s],
    [#todo[value]],
    [#todo[]],
    [#todo[]],
    [#todo[]],
    [#todo[value]],
    [#todo[]],
    [#todo[]],
    [#todo[]],
    [#todo[value]],
    [#todo[]],
    [#todo[]],
    [#todo[]],
  ),
  caption: [TODO: dependence of quality and runtime on the parameter $lambda$.],
)

#placeholder[
  Add plots of the metrics as functions of $lambda$, $mu$, and the STFT window
  size. For each plot, state the number of runs, the averaging procedure, and
  the confidence intervals, if any.
]

== Qualitative examples

#placeholder[
  Insert spectrograms of the mixture, the reference voice, the reconstructed
  voice, and the residual matrix for 2–3 tracks. Label the axes, the color
  normalization, and the units. Do not include figures without captions and
  references in the text.
]

== Computational cost

#todo[
  Report the runtime of RPCA and of the entire pipeline, the number of
  iterations until stopping, memory consumption, and a comparison with the
  baseline methods. Separate the cost of computing the spectrogram from the
  cost of the RPCA iterations.
]

// ===========================================================================
= Discussion

== Interpretation of results

#placeholder[
  Discuss whether the experiments support the hypothesis that the
  accompaniment is low-rank and the vocals are sparse. Compare the results
  with the numbers from the original paper if you reproduced them. Separately
  note the cases where the method performs worse than the baselines.
]

== Limitations

The RPCA method relies on strong assumptions about the structure of the data.
In real recordings, the accompaniment is not always low-rank and the vocals are
not always sparse; in addition, separation in the magnitude domain and the use
of the mixture phase can introduce artifacts. Quality also depends on the
choice of $lambda$, the STFT window size, and the mask.

#todo[
  Add the limitations discovered in your experiments: sensitivity to noise,
  reverberation, polyphony, instrument changes, as well as computational
  budget constraints.
]

== Reproducibility

#todo[
  Describe which files contain the code, parameters, and results; how to run
  the experiment from scratch; which seeds are fixed; and where the output
  spectrograms and metrics are stored.
]

// ===========================================================================
= Formal verification in Lean 4

The repository already contains a separate Lean 4 project `proofs/`. It proves
four small statements about the exact integer model: the identity of soft
thresholding at zero threshold, the zero-residual criterion, the sum of
complementary weights, and preservation of the mixture by complementary masks.
They do not prove the correctness of the full RPCA/SVD or of the Python
implementation on floating-point numbers.

== What is worth verifying

Formalization in Lean 4 (with Mathlib) is realistic for finite-dimensional
real-valued statements that do not depend on the audio pipeline:

+ properties of element-wise soft thresholding, including its relation to the
  proximal operator of $norm(dot)_1$ in the one-dimensional case;
+ the bound $0 <= M_V(f,t) <= 1$ for the mask when $p > 0$ and
  $epsilon_0 > 0$;
+ algebraic identities for the augmented Lagrangian and the update steps under
  explicitly stated assumptions;
+ preservation of non-negativity or boundedness of matrices in a simplified
  discrete iteration model.

#placeholder[
  Choose 1–2 statements that the project actually needs. Start with a simple
  lemma about soft thresholding or the mask: it is useful, checkable, and does
  not require a full formalization of SVD. For each statement, give the exact
  formulation, the assumptions, and the Lean file.
]

== Candidates for proof

#todo[
  Fill in the table: statement, mathematical formulation, status (not started,
  in progress, or proved), file, and dependence on Mathlib. Do not record
  “proved” until `lake build` passes without `sorry` and without unwanted
  axioms.
]

#figure(
  datatable(
    (auto, 2fr, auto, 1fr),
    [Statement],
    [Formulation],
    [Status],
    [File],
    [Soft threshold],
    [$cal(S)_0(x)=x$ in the integer model],
    [proved],
    [`proofs/VoiceSeparation/Scalar.lean`],
    [Residual],
    [$m-l-s=0 arrow.l.r.double m=l+s$],
    [proved],
    [`proofs/VoiceSeparation/Scalar.lean`],
    [Complementary masks],
    [$w+(1-w)=1$ and $w x+(1-w)x=x$],
    [proved for scalars],
    [`proofs/VoiceSeparation/Scalar.lean`],
    [Real threshold],
    [properties of $cal(S)_tau$ for $tau>=0$],
    [#todo[not started]],
    [#todo[]],
    [Lagrange step],
    [algebraic identity under stated assumptions],
    [#todo[not started]],
    [#todo[]],
  ),
  caption: [Current core and candidates for formal verification. Proved rows refer only to the exact integer model.],
)

== Scope of applicability

Formal verification in Lean 4 checks mathematical statements about real numbers
and finite structures, not the behavior of a program on IEEE-754 floating point.
The following aspects remain outside the scope of the proof: rounding and error
accumulation, SVD stability, performance, correctness of STFT/ISTFT and external
libraries, and the statistical validity of experiments. Statements must state
their assumptions explicitly; transferring a result to the real audio pipeline
requires separate analysis.

#placeholder[
  Describe which numerical properties you check with tests rather than in Lean:
  for example, the relative residual, the number of iterations, the range of
  mask values, and agreement with a reference implementation. Do not mix formal
  proof with empirical validation.
]

== `sorry` and axiom audit

From the repository root, run:

```text
make lean
```

The command runs `scripts/check_lean.sh`: it rejects `sorry` and project-level
`axiom` declarations, builds `proofs/`, and prints the axioms of the current
theorems via `proofs/VoiceSeparation/Audit.lean`. The audit is currently local;
CI has not been set up yet.

#todo[
  Extend the audit to `admit`, `unsafe`, `@[extern]`, `implemented_by`, and
  `native_decide`, add an explicit allowlist of standard axioms, and connect
  the check to CI.
]

== CI and synchronization with the report

#todo[
  Add `make lean` to CI and, if necessary, dependency caching. Do not add a
  “verified” badge until CI is green.
]

#placeholder[
  Link the formalized statements to the sections of the report: for each
  lemma, state which formula or assumption it supports. When the model in the
  report changes, update the Lean formulation as well.
]

// ===========================================================================
= Conclusion

This work considered the task of singing voice separation based on robust
principal component analysis. It presented the mathematical formulation of
RPCA, described the low-rank and sparse components of the spectrogram, the
augmented Lagrangian algorithm, and the method for reconstructing signals with
a mask. An experimental plan and templates for comparison with baseline methods
were formulated.

#placeholder[
  Replace this paragraph with final conclusions after the results are obtained.
  State 2–4 main conclusions and list directions for further work: for example,
  a weighted nuclear norm, phase handling, combining RPCA with a neural-network
  mask, or evaluation on more complex datasets.
]

// ===========================================================================
#bibliography-page("references.bib", title: "Bibliography")
