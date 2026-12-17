# Singing Voice Separation via Robust PCA

## Build the defense PDF

From `slides/` run the following command with Typst 0.15.1. It compiles **slides.typ** to **slides.pdf**. The deck uses the local Skoltech theme, bundled Liberation Sans fonts and the figures in `assets/`.

```powershell
typst compile --font-path fonts slides.typ slides.pdf
```

From the repository root, `make slides` compiles `slides/slides.typ` to
`slides/slides.pdf` with the bundled fonts. `make speaker-notes` compiles the
standalone rehearsal script `slides/speaker-notes.typ` to
`slides/speaker-notes.pdf`.

## Six-minute defense slot

Target **5:30**, including two eight-second excerpts and speaker changes. Stop on slide 12. Slides 13–15 cover SVT diagnostics, the equivalent RMS tolerance and references.

| Slide | Speaker | Target | Cue |
| --- | --- | ---: | --- |
| 1. Singing Voice Separation via Robust PCA | Amir | 0:12 | Introduce the one-recording question. |
| 2. One mixture, two sources | Amir | 0:28 | Define M, L, S and identify the roles of the two penalties. |
| 3. Can the solver finish and still get the split wrong? | Oleg | 0:46 | Explain IALM and the nine synthetic checks; distinguish stopping from recovery. |
| 4. Can we speed up singular value thresholding (SVT)? | Oleg | 0:45 | Explain the SVT formula and the reciprocal penalty, then compare one call with the whole solve. |
| 5. Weighted RPCA shrinks each singular value differently | Amir | 0:29 | Contrast a fixed-weight step with the outer iteration. |
| 6. From a magnitude decomposition back to sound | Olesia | 0:16 | Explain complementary masks. |
| 7. Separation pipeline: one recording to two tracks | Olesia | 0:16 | Trace the magnitude and phase paths. |
| 8. BENCH-01: Did input scaling improve separation? | Olesia | 0:34 | Distinguish development clips from the six MUSDB18 test clips. Read the gain column. |
| 9. Input scaling changed the time to stop | Amir | 0:37 | Read the time and stopping count together. |
| 10. Live Audio Demonstration | Olesia | 0:35 | Play the two eight-second phone files at the same volume. |
| 11. What did we learn beyond the original paper? | Kirill | 0:22 | Contrast the paper’s aim with our timing and recovery tests. |
| 12. Team contributions | Kirill | 0:10 | Invite questions and hold this slide. |

## Reproduce the external listening example

DSD100 Dev validation 055, Angels In Amplifiers, *I'm Alright*, recording time 30–38 s. From the repository root, use the existing locked environment, extracted data and frozen manifest:

```powershell
$env:OPENBLAS_NUM_THREADS = "1"
$env:OMP_NUM_THREADS = "1"
$env:MKL_NUM_THREADS = "1"
uv run --no-sync python scripts/prepare_defense_demo.py
```

The script verifies the stored mixture, downmixes it and separates the excerpt with classical full SVD, RMS normalization, no row scaling, Hann 2048 / hop 512 and a power-one soft mask. The figures in `slides/assets/` allow a PDF build without audio data. Regenerating the demo writes both figures there and the matched mono 44.1 kHz PCM16 phone files in the ignored directory:

1. `artifacts/defense-demo-055/01-original-mixture.wav`
2. `artifacts/defense-demo-055/02-estimated-vocals.wav`

Both files use the same gain. The earlier DSD100 scores refer to full validation recordings. The held-out benchmark uses MUSDB18.

## Evidence

| Topic | Record |
| --- | --- |
| Full-SVD IALM and planted truth | [Nine recovery, stopping and scale cases](../experiments/EXP-2026-12-13-rpca-02/metrics.csv) |
| Partial SVT | [Same-input differences, two-block cost and stop reasons](../experiments/EXP-2026-12-14-svd-01/outer.csv) |
| Randomized SVT | [Operator errors](../experiments/EXP-2026-12-16-rsvd-01/operator.csv), [interleaved single-call timings](../experiments/EXP-2026-12-16-rsvd-01/timing.csv), [whole-solver timings](../experiments/EXP-2026-12-16-rsvd-01/outer.csv) |
| Weighted updates and sensitivity | [Fixed-weight assumptions, inverse update and all-sparse case](../docs/wrpca-01.md) |
| DSD100 validation | [Per-recording SI-SDR and improvement](../experiments/EXP-2026-12-14-eval-01-smoke/metrics.csv), rows labeled `rpca_soft` |
| MUSDB18 test | [Protocol](../experiments/EXP-2026-12-16-bench-01/protocol.md), [six per-clip records](../experiments/EXP-2026-12-16-bench-01/per_track.json), [medians and stopping counts](../experiments/EXP-2026-12-16-bench-01/summary.json), [equivalent tolerance derivation](../docs/bench-01.md) |
