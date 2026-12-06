# References

A starter bibliography for the singing-voice-separation project. Bibliographic metadata was checked against Crossref, arXiv, PubMed/Europe PMC, or the publisher record where a DOI is given. This is not an exhaustive survey. Items without a DOI are marked accordingly; no bibliographic detail is invented to fill a gap.

## Primary source

**[Li2023]** Li, F.; Hu, Y.; Wang, L. Unsupervised Single-Channel Singing Voice Separation with Weighted Robust Principal Component Analysis Based on Gammatone Auditory Filterbank and Vocal Activity Detection. *Sensors* **2023**, *23*(6), 3015. DOI: [10.3390/s23063015](https://doi.org/10.3390/s23063015). PMID: 36991724. PMCID: [PMC10056690](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC10056690/).

*Role in this project:* source paper for weighted RPCA, the gammatone/cochleagram front end, harmonic/T-F masking, VAD, and the reported comparison with RPCA on ccMixter and DSD100. The paper reports better separation than RPCA; this repository has not independently reproduced that result.

## RPCA and proximal algorithms

**[Candes2011]** Candès, E. J.; Li, X.; Ma, Y.; Wright, J. Robust Principal Component Analysis? *Journal of the ACM* **2011**, *58*(3), Article 11, 1–37. DOI: [10.1145/1970392.1970395](https://doi.org/10.1145/1970392.1970395). arXiv: [0912.3599](https://arxiv.org/abs/0912.3599).

**[Lin2010]** Lin, Z.; Chen, M.; Ma, Y. The Augmented Lagrange Multiplier Method for Exact Recovery of Corrupted Low-Rank Matrices. arXiv: [1009.5055](https://arxiv.org/abs/1009.5055), 2010.

*Note:* this is the IALM technical report. A peer-reviewed journal version is not asserted here; cite the arXiv version unless a venue is verified separately.

**[Cai2010]** Cai, J.-F.; Candès, E. J.; Shen, Z. A Singular Value Thresholding Algorithm for Matrix Completion. *SIAM Journal on Optimization* **2010**, *20*(4), 1956–1982. DOI: [10.1137/080738970](https://doi.org/10.1137/080738970). arXiv: [0810.3286](https://arxiv.org/abs/0810.3286).

**[Gu2017]** Gu, S.; Xie, Q.; Meng, D.; Zuo, W.; Feng, X.; Zhang, L. Weighted Nuclear Norm Minimization and Its Applications to Low Level Vision. *International Journal of Computer Vision* **2017**, *121*(2), 183–208. DOI: [10.1007/s11263-016-0930-5](https://doi.org/10.1007/s11263-016-0930-5).

*Role:* background for singular-value weighting; the source paper's reweighting scheme should be cited to [Li2023], not inferred from this reference.

## Randomized numerical linear algebra

**[Halko2011]** Halko, N.; Martinsson, P.-G.; Tropp, J. A. Finding Structure with Randomness: Probabilistic Algorithms for Constructing Approximate Matrix Decompositions. *SIAM Review* **2011**, *53*(2), 217–288. DOI: [10.1137/090771806](https://doi.org/10.1137/090771806). arXiv: [0909.4061](https://arxiv.org/abs/0909.4061).

*Role:* randomized SVD, oversampling, power iterations, and approximation-error analysis. Any specific error-bound statement used in the project should be checked against this source and its assumptions.

## Audio source separation and evaluation

**[FitzGerald2010]** FitzGerald, D. Harmonic/Percussive Separation Using Median Filtering. In *Proceedings of the 13th International Conference on Digital Audio Effects (DAFx-10)*, Graz, Austria, 2010.

*Note:* no DOI is asserted. This is the classical HPSS reference used as an alternative/comparison point.

**[Lee1999]** Lee, D. D.; Seung, H. S. Learning the Parts of Objects by Non-Negative Matrix Factorization. *Nature* **1999**, *401*, 788–791. DOI: [10.1038/44565](https://doi.org/10.1038/44565).

*Role:* background for NMF as an alternative decomposition. It is not a music-specific separation recipe.

**[Vincent2006]** Vincent, E.; Gribonval, R.; Févotte, C. Performance Measurement in Blind Audio Source Separation. *IEEE Transactions on Audio, Speech, and Language Processing* **2006**, *14*(4), 1462–1469. DOI: [10.1109/TSA.2005.858005](https://doi.org/10.1109/TSA.2005.858005).

*Role:* BSS-EVAL metrics (SDR, SIR, SAR) used in the evaluation protocol.

**[Salamon2012]** Salamon, J.; Gómez, E. Melody Extraction From Polyphonic Music Signals Using Pitch Contour Characteristics. *IEEE Transactions on Audio, Speech, and Language Processing* **2012**, *20*(6), 1759–1770. DOI: [10.1109/TASL.2012.2188515](https://doi.org/10.1109/TASL.2012.2188515).

*Role:* background for F0/melody estimation, which feeds the harmonic mask in the source-paper pipeline.

**[Liutkus2017]** Liutkus, A.; Stöter, F.-R.; Rafii, Z.; Kitamura, D.; Rivet, B.; Ito, N.; Ono, N.; Fontecave-Jallon, J. The 2016 Signal Separation Evaluation Campaign. In *Latent Variable Analysis and Signal Separation (LVA/ICA 2017)*, Lecture Notes in Computer Science, Vol. 10169; Springer: Cham, 2017; pp. 323–332. DOI: [10.1007/978-3-319-53547-0_31](https://doi.org/10.1007/978-3-319-53547-0_31).

*Role:* SiSEC 2016 campaign report; the source paper cites this line of work for DSD100. Verify the exact dataset version and license before redistribution.

## Lean 4 and Mathlib

**[Moura2021]** de Moura, L.; Ullrich, S. The Lean 4 Theorem Prover and Programming Language. In *Automated Deduction – CADE 28*, Lecture Notes in Computer Science, Vol. 12699; Springer: Cham, 2021; pp. 625–635. DOI: [10.1007/978-3-030-79876-5_37](https://doi.org/10.1007/978-3-030-79876-5_37).

**[Mathlib2020]** The Mathlib Community. The Lean Mathematical Library. In *Proceedings of the 9th ACM SIGPLAN International Conference on Certified Programs and Proofs (CPP 2020)*; ACM: New York, 2020; pp. 367–381. DOI: [10.1145/3372885.3373824](https://doi.org/10.1145/3372885.3373824).

*Role:* Lean 4 proof assistant and mathematical library. Specific theorem names and Mathlib module paths are intentionally not asserted here; see the inventory stage in [`lean-verification.md`](lean-verification.md).

## Citation notes

- Prefer DOI links for journal articles and arXiv links for preprints.
- Do not cite a result as "known" solely because it appears in a paper's related-work section; verify the original source when the claim matters.
- Record the exact dataset version, evaluation toolkit version, and preprocessing parameters alongside any reported metric.
- The source paper's reference list is the next place to look for gammatone, VAD, and music-specific RPCA variants. This starter list covers only the methodological core and the evaluation infrastructure.
