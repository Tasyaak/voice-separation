// Standalone speaker script for the defense deck (slides/slides.typ).
// Build: typst compile --font-path fonts speaker-notes.typ speaker-notes.pdf
#set page(
  width: 210mm,
  height: 297mm,
  margin: (x: 18mm, y: 16mm),
  footer: context [
    #set text(size: 9pt, fill: rgb("#4A4A4A"))
    SVS-RPCA · Defense speaker notes · #counter(page).display("1 / 1", both: true)
  ],
)
#set text(font: "Liberation Sans", size: 10.5pt, fill: rgb("#1B1B1B"))
#set par(leading: 0.62em, spacing: 0.8em)
#let blue = rgb("#3030F0")
#let muted = rgb("#4A4A4A")
#let tint = rgb("#F2F4FF")

#let notes-title = [
  #text(
    size: 20pt,
    weight: "bold",
    fill: blue,
  )[Defense rehearsal · 17 December 2026]
  #v(4pt)
  #text(size: 10pt, fill: muted)[
    Main talk: 5:30. Speak at about 110 words per minute. Square brackets are silent
    directions. The heading times include slide changes, pointing, handoffs and phone
    playback. Read the numbers in the script as written. Say "S-V-D," "R-M-S" and
    "L one." Set the phone to local playback and queue the mixture before the talk.
  ]
]

#let note(
  num,
  title,
  who,
  target,
  words,
  direction,
  spoken,
) = block(
  width: 100%,
  inset: (x: 10pt, y: 8pt),
  radius: 6pt,
  fill: tint,
  stroke: (left: 3pt + blue),
  breakable: false,
)[
  #text(size: 12pt, weight: "bold", fill: blue)[#num. #title] \
  #text(
    size: 9.5pt,
    fill: muted,
  )[#who · #target · #words spoken words · about #calc.round(words * 60 / 110) s]
  #v(2pt)

  #text(size: 9.5pt, style: "italic", fill: muted)[\[#direction\]]
  #v(1pt)

  #spoken
]

#let backup-note(num, who, text-body) = block(
  width: 100%,
  inset: (x: 10pt, y: 7pt),
  radius: 6pt,
  fill: rgb("#FAFAFA"),
  stroke: (left: 2pt + rgb("#8C8C8C")),
  breakable: false,
)[
  #text(size: 11pt, weight: "bold", fill: rgb("#303030"))[#num · #who] \
  #text-body
]

#notes-title

#v(4pt)
#note(
  [1],
  [Singing Voice Separation via Robust PCA],
  [Amir],
  [0:12 target · 0:00–0:12 on the clock],
  17,
  [Face the room. Start the clock on the first word.],
  [Can we separate a singer from a band using just one recording? We tried a matrix model.],
)

#note(
  [2],
  [One mixture, two sources],
  [Amir],
  [0:28 target · 0:12–0:40 on the clock],
  43,
  [Point to M, then L and S. Hand over to Oleg.],
  [Imagine a guitar repeating a chord while the singer changes notes. M shows which frequencies are strong at each moment. We call the repeating part L and use it for the backing. We use the sparse part S for vocals. Over to Oleg.],
)

#note(
  [3],
  [Can the solver finish and still get the split wrong?],
  [Oleg],
  [0:46 target · 0:40–1:26 on the clock],
  72,
  [Point to the two counts, then the spike example.],
  [Before trying music, we made mixtures where we knew the answer. Our solver, called IALM, alternates between finding repeating patterns and picking out individual entries. It uses the mismatch to correct the next round. In nine runs, eight passed both stopping checks, but only six recovered both parts. Why? A single spike fits either part. We put it in L. The solver put it in S. Can we speed up each round?],
)

#note(
  [4],
  [Can we speed up singular value thresholding (SVT)?],
  [Oleg],
  [0:45 target · 1:26–2:11 on the clock],
  70,
  [Point to the threshold and the maximum in the formula, then point to the bars. Hand over to Amir.],
  [Each singular value tells us how strong a pattern is. The solver sets the threshold to one divided by its current penalty. We subtract that threshold from every singular value and set negative results to zero. Then we rebuild the backing estimate. Randomized SVD made this step six times faster here. But missing a pattern can slow the whole solver. Amir will show how we can shrink strong patterns less.],
)

#note(
  [5],
  [Weighted RPCA shrinks each singular value differently],
  [Amir],
  [0:29 target · 2:11–2:40 on the clock],
  42,
  [Point to the inverse weight and then L = 0. Hand over to Olesia.],
  [A smaller weight lets a strong mode keep more energy. The formula solves one fixed-weight step. Refreshing the weights gives a nonconvex problem. Here even a constant matrix went entirely into the sparse part. Olesia will show how we get sound back.],
)

#pagebreak()
#note(
  [6],
  [From a magnitude decomposition back to sound],
  [Olesia],
  [0:16 target · 2:40–2:56 on the clock],
  25,
  [Point to the mask denominator and then to the lower spectrogram.],
  [Each mask gives the singer or the band a share of each cell. The two shares add up to one. That preserves the original mixture.],
)

#note(
  [7],
  [From one recording to two audio tracks],
  [Olesia],
  [0:16 target · 2:56–3:12 on the clock],
  27,
  [Trace the outer route, then the shortcut from X.],
  [Follow the two paths. We split the normalized magnitude, then apply both masks to the original spectrum. That keeps the original phase. How good is the separation?],
)

#note(
  [8],
  [BENCH-01: Did input scaling improve separation?],
  [Olesia],
  [0:34 target · 3:12–3:46 on the clock],
  50,
  [Point to vocal Gain. All rows use classical full SVD; only normalization and row scaling vary. Hand over to Amir.],
  [We checked the pipeline on DSD100 development tracks and MUSDB18 training clips, then tested six unseen MUSDB18 clips. Base means Frobenius normalization alone, not the original mixture. Vocal gain was negative because the estimate scored worse than the mix. Repeating vocals can get mistaken for backing. Amir will compare runtimes.],
)

#note(
  [9],
  [Input scaling changed the time to stop],
  [Amir],
  [0:37 target · 3:46–4:23 on the clock],
  59,
  [Trace the time and stopping-count columns together. Signal Olesia to ready the phone.],
  [All four rows used full SVD. The baseline hit four thousand sweeps on five clips. With RMS normalization, the same numerical tolerance makes the dual test easier to pass. Scaling frequency rows also changes the objective. So the shorter times describe these settings. A fair speed comparison also needs checks on achieved accuracy. Now listen to one validation example.],
)

#note(
  [10],
  [Live Audio Demonstration],
  [Olesia],
  [0:35 target · 4:23–4:58 on the clock],
  22,
  [Keep slide 10 on screen. Disable autoplay and keep the phone volume fixed. Point to the left waveform.],
  [First, the original mixture.],
)

#block(
  width: 100%,
  inset: (x: 18pt, y: 2pt),
)[
  #text(size: 9.5pt, style: "italic", fill: muted)[
    [Play 01-original-mixture.wav from 0:00 through 0:08. Let it finish. Point right.]
  ]
  #v(2pt)
  #text(size: 10.5pt)[Now the estimated voice.]
  #v(2pt)
  #text(size: 9.5pt, style: "italic", fill: muted)[
    [Play 02-estimated-vocals.wav from 0:00 through 0:08 at the same volume. Let it finish.]
  ]
  #v(2pt)
  #text(
    size: 10.5pt,
  )[Some backing still leaks through, and the voice can sound thin. Kirill will close.]
]

#note(
  [11],
  [What did we learn beyond the original paper?],
  [Kirill],
  [0:22 target · 4:58–5:20 on the clock],
  32,
  [Point to the SVD comparison, then advance to the team.],
  [We took the paper’s separation idea and tested what happens when we change the solver. One step ran six times faster, but the whole solve could still take longer. Here’s our team.],
)

#note(
  [12],
  [Team contributions],
  [Kirill],
  [0:10 target · 5:20–5:30 on the clock],
  15,
  [Stop on slide 12. Open a backup only if a question calls for it.],
  [These four parts came together in one pipeline. Thank you. What questions do you have?],
)

#pagebreak()
#let h(body) = text(size: 13pt, weight: "bold", fill: blue, body)
#set par(leading: 0.48em, spacing: 0.65em)
#h[Timing check]
#v(2pt)
#table(
  columns: (auto, auto, auto, auto),
  inset: (x: 8pt, y: 4pt),
  align: (left, left, left, left),
  stroke: none,
  fill: (col, row) => if row == 0 { tint },
  [*Speaker*], [*Slides*], [*Spoken words*], [*Target including cues*],
  [Amir], [1, 2, 5, 9], [161], [1:46],
  [Oleg], [3, 4], [142], [1:31],
  [Olesia], [6, 7, 8, 10], [124], [1:41],
  [Kirill], [11, 12], [47], [0:32],
  [*Team*], [*1–12*], [*474*], [*5:30*],
)
#v(4pt)
#text(size: 9.5pt, fill: muted)[
  At 110 wpm the words take about 4:19. The two WAVs take 0:16. That leaves about
  0:55 for pointing, pauses, taps and handoffs. At 105–115 wpm, speech alone takes
  4:07–4:31. Timings are estimates. Use the cumulative marks for rehearsal.
]

#v(6pt)
#h[If time is short]
#parbreak()
#text(
  size: 9.5pt,
)[Use the replacement for the speaker's current turn. Keep the two audio files intact.]
#v(3pt)
#table(
  columns: (auto, 1fr),
  inset: (x: 6pt, y: 4pt),
  align: (left + top, left + top),
  stroke: none,
  fill: (col, row) => if row == 0 { tint },
  [*Turn*], [*Replacement*],
  [Amir, 1–2],
  [“We separate one recording by treating repeated backing as low rank and local vocal energy as sparse. M is the spectrogram, L the backing, S the voice. Oleg will show how we solve that model.”],

  [Oleg, 3–4],
  [“We shrink singular values and entries. Eight runs passed our checks, but only six recovered both originals. A sketch made one synthetic call six times faster. In the full solve it missed the stopping target. Amir will explain weighting.”],

  [Amir, 5],
  [“Weights let strong modes shrink less. Poor settings can send even a constant matrix into the sparse part. Olesia will show the audio pipeline.”],

  [Olesia, 6–8],
  [“The two masks share the mixture phase. Their outputs add up, but quality varies. All four settings had negative median gains for both sources on MUSDB18. Amir compared the runtimes.”],

  [Amir, 9],
  [“Five baselines hit the cap. RMS changes the stopping scale and row scaling changes the objective. Here is one listening example.”],

  [Olesia, 10],
  [“Mixture.” [Play file 01 for eight seconds.] “Estimated voice.” [Play file 02 for eight seconds.] “Some backing remains. Kirill?”],

  [Kirill, 11–12],
  [“Our strongest speed result is for synthetic thresholding. We also compared solvers on the same recordings at matched accuracy. These are our contributions. Thank you.”],
)

#v(6pt)
#h[Backup slides · only if asked]
#v(2pt)
#backup-note(
  [13],
  [Oleg],
  [With exact leading triplets, only discarded values above the threshold contribute to SVT error. A randomized sketch can also give inaccurate directions for values it keeps. In the two-block example the residual was nearly zero, yet the capped split cost forty and the full solution cost thirty-six.],
)
#backup-note(
  [14],
  [Amir (Oleg for the residual)],
  [Fix the row weights. The RMS-normalized input is larger by the square root of the number of entries. With our initialization the dual statistic falls by that factor along corresponding sweeps. To keep the test equivalent we would divide its tolerance by the same factor. The benchmark kept it fixed.],
)
#backup-note(
  [15],
  [Kirill],
  [The first column gives the numerical methods and the audio paper. The second points to our records. Li and colleagues use a gammatone filterbank, harmonic masking and voice activity detection. We implemented weighted shrinkage and classical RPCA in our STFT pipeline; BENCH-01 varied Frobenius versus RMS normalization with and without clipped row scaling. We excluded the song shared with DSD100 validation from the MUSDB18 test selection. SDR measures overall quality, SIR interference rejection, and SAR freedom from artifacts. NSDR is the SDR gain over the mixture. SI-SDR ignores overall volume; Gain uses that score instead.],
)
