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
  author: "TODO: команда",
  date: "2026",
)

// Compact gloss under a formula.
#let gloss(body) = align(center, text(size: 18pt, fill: rgb("#4A4A4A"), body))

// Slightly smaller display maths for long lines.
#let eq(body) = align(center, text(size: 31pt, body))

// ===========================================================================
// 1 — title
#title-slide(
  title: [Разделение вокала и аккомпанемента],
  subtitle: [Singing Voice Separation via Robust Principal Component Analysis],
)

// ===========================================================================
// 2 — motivation
#slide(title: [Зачем разделять вокал и музыку])[
  - Вход: одна моно-запись — смесь вокала и инструментального аккомпанемента
  - Выход: оценка вокальной дорожки (и, при желании, аккомпанемента)
  - Применения: караоке, ремиксы, транскрипция, анализ исполнения
  - Классические методы разделения источников требуют нескольких каналов
    или обученной модели
  #v(10pt)
  #keybox(title: [Ключевая идея RPCA])[
    В спектрограмме аккомпанемент повторяется и хорошо описывается
    низкоранговой матрицей, а вокал — разреженной.
  ]
  #v(8pt)
  #gloss[Нужен метод без обучения, с интерпретируемой линейно-алгебраической моделью]
]

// ===========================================================================
// 3 — problem formulation
#slide(title: [Формулировка задачи])[
  Пусть $V in RR^(m times n)$ — магнитудная спектрограмма смеси
  (частоты $times$ время). Ищем разложение
  #v(4pt)
  #eq[$ V = L + S, $]
  #gloss[$L$ — низкоранговая матрица аккомпанемента; $S$ — разреженная матрица вокала]
  #v(10pt)
  #eq[$ min_(L,S) norm(L)_* + lambda norm(S)_1 quad "s.t." quad V = L + S $]
  #gloss[$norm(dot)_*$ — ядерная норма (сумма сингулярных чисел); $norm(dot)_1$ — сумма модулей]
  #v(8pt)
  - Типичный выбор: $lambda = 1 \/ sqrt(max(m, n))$
  - После разложения: маска по $S$, обратное STFT, оценка сигнала
  - #note[TODO: зафиксировать параметры STFT (окно, hop, $n_("fft")$)]
]

// ===========================================================================
// 4 — RPCA / IALM
#slide(title: [RPCA и алгоритм IALM])[
  Задача RPCA выпукла, но содержит негладкие нормы. Решаем через
  augmented Lagrangian:
  #v(2pt)
  #eq[$
    cal(L)_mu (L,S,Y) = norm(L)_* + lambda norm(S)_1 + <Y, V - L - S> + frac(mu, 2) norm(V - L - S)_F^2
  $]
  #v(4pt)
  IALM: чередуем два проксимальных шага и обновляем множитель
  #v(2pt)
  #eq[$ L_(k+1) = cal(S)_(1\/mu_k)(V - S_k + Y_k\/mu_k) $]
  #eq[$ S_(k+1) = cal(T)_(lambda\/mu_k)(V - L_(k+1) + Y_k\/mu_k) $]
  #eq[$ Y_(k+1) = Y_k + mu_k (V - L_(k+1) - S_(k+1)) $]
  #v(4pt)
  #gloss[$cal(S)_tau$ — сингулярное сжатие (SVT), $cal(T)_tau$ — soft-thresholding]
]

// ===========================================================================
// 5 — weighted RPCA
#slide(title: [Weighted RPCA: Li et al. (2023)])[
  Обычный RPCA путает вокал с громкими ударными и реверберацией.
  Li et al. добавляют веса из слуховой модели и детектора вокала:
  #v(4pt)
  #eq[$
    min_(L,S) norm(L)_* + lambda norm(W dot S)_1 quad "s.t." quad V = L + S
  $]
  #gloss[$W$ — матрица весов; $dot$ — поэлементное произведение]
  #v(8pt)
  - Веса строятся по gammatone-фильтрбанку (cochleagram) и vocal activity
    detection (VAD)
  - В областях вероятного вокала вес меняется так, чтобы не штрафовать
    полезную разреженную структуру
  - Дополнительно: coalescent masking на gammatone-представлении
  - #note[TODO: воспроизвести точную формулу весов и порядок масок по статье]
]

// ===========================================================================
// 6 — randomized SVD
#slide(title: [Randomized SVD для ускорения])[
  На каждой итерации IALM нужен SVD матрицы $m times n$ для SVT.
  Полный SVD стоит $O(m n min(m, n))$ — дорого для длинных треков.
  #v(6pt)
  Идея randomized range finder:
  #v(2pt)
  #eq[$ Omega in RR^(n times (k+p)), quad Y = (V V^T)^q V Omega $]
  #eq[$ Q = op("qr")(Y), quad B = Q^T V, quad B = U_B Sigma_B V_B^T $]
  #gloss[Приближённый SVD: $L approx Q U_B Sigma_B V_B^T$; берём только $k$ главных компонент]
  #v(6pt)
  - Сложность $O(m n k)$ вместо полного SVD; память $O((m+n)k)$
  - $p$ — oversampling, $q$ — число power iterations
  - #note[TODO: сравнить точность и время с полным SVD на реальных спектрограммах]
]

// ===========================================================================
// 7 — Lean 4 verification (small exact-arithmetic kernel + roadmap)
#slide(title: [Верификация в Lean 4])[
  #grid(
    columns: (1fr, 1fr),
    column-gutter: 36pt,
    [
      *Уже доказано в `proofs/`*
      - $cal(S)_0(x)=x$ для целочисленной модели
      - Невязка равна нулю $arrow.l.r.double m=l+s$
      - Дополнительные веса и маски сохраняют смесь
    ],
    [
      *Границы применимости*
      - Это точные скалярные утверждения, не полный RPCA/SVD
      - Lean не доказывает поведение `f32`/`f64`
      - Матричные, SVT и сходимость — roadmap
    ],
  )
  #v(10pt)
  - Локальный аудит: `make lean` → `lake build` + `#print axioms`
  - В исходниках запрещены `sorry` и объявленные проектом `axiom`
  - #note[TODO: подключить аудит к CI; сейчас работает локально]
]

// ===========================================================================
// 8 — experiment design
#slide(title: [План эксперимента])[
  #grid(
    columns: (1fr, 1fr),
    column-gutter: 36pt,
    [
      *Данные*
      - Публичные наборы: ccMixter, DSD100
      - #note[TODO: выбрать подмножество треков и split]
      - Моно, единая частота дискретизации
      - #note[TODO: указать sample rate]
    ],
    [
      *Пайплайн*
      - STFT $arrow.r$ магнитуда $arrow.r$ RPCA
      - Маска $arrow.r$ обратный STFT
      - Baselines: RPCA, weighted RPCA
      - #note[TODO: добавить oracle-маску / IRM для верхней границы]
    ],
  )
  #v(10pt)
  - Протокол: разбиение по трекам, без утечки между train/val/test
  - Все методы получают одинаковые STFT-параметры и постобработку
  - #note[TODO: зафиксировать бюджет итераций IALM и критерий остановки]
]

// ===========================================================================
// 9 — metrics
#slide(title: [Метрики качества])[
  Оцениваем восстановленный сигнал $hat(s)$ относительно чистого $s$:
  #v(4pt)
  #eq[$ "SDR" = 10 log_10 frac(norm(s)^2, norm(s - hat(s))^2) $]
  #v(2pt)
  #gloss[SDR — общая ошибка; SIR — интерференция; SAR — артефакты; SI-SDR — scale-invariant вариант]
  #v(8pt)
  - BSS Eval: SDR, SIR, SAR (выше — лучше)
  - SI-SDR удобен, когда громкость оценки произвольна
  - Дополнительно: субъективная оценка или MUSHRA — при возможности
  - #note[TODO: таблица результатов; сейчас чисел нет и они не выдумываются]
]

// ===========================================================================
// 10 — team plan
#slide(title: [Команда и план работы])[
  *Роли (A/O/L/K; имена уточнить)*
  - A — RPCA/IALM, сходимость, Lean 4 и аудит доказательств
  - O — STFT/маски, данные, метрики и аудио-проверка
  - L — partial/randomized/adaptive SVD и производительность
  - K — интеграция, воспроизводимость, отчёт, слайды и план
  #v(10pt)
  *График (12 недель; детали в `planning/`)*
  - Недели 1–4: данные, STFT, метрики, baseline RPCA
  - Недели 5–8: weighted RPCA, SVD-ускорение, Lean-ядро
  - Недели 9–10: устойчивость, benchmark и ablation
  - Недели 11–12: воспроизведение, аудит, отчёт и защита
]

// ===========================================================================
// 11 — risks
#slide(title: [Риски и способы снижения])[
  - *Низкоранговое допущение нарушается* (ударные, реверберация)
    $arrow.r$ веса, робастные нормы, предобработка
  - *Выбор ранга и $lambda$* $arrow.r$ валидация на отложенных треках,
    сетка параметров
  - *Ошибка randomized SVD* $arrow.r$ oversampling, power iterations,
    контроль по остатку
  - *Несопоставимая оценка* $arrow.r$ единый preprocessing, BSS Eval + SI-SDR
  - *Вычислительное время* $arrow.r$ randomized SVD, кэширование STFT, GPU
  - #note[TODO: обновить после первых замеров]
]

// ===========================================================================
// 12 — conclusion
#slide(title: [Что планируем получить])[
  #keybox(title: [Цель проекта])[
    Рабочая реализация RPCA и weighted RPCA для single-channel singing voice
    separation, ускоренная randomized SVD, с честным сравнением по SDR/SI-SDR.
  ]
  #v(12pt)
  - Линейно-алгебраическая модель: низкоранговый аккомпанемент + разреженный вокал
  - IALM даёт практический алгоритм; SVT — ключевой вычислительный шаг
  - Weighted RPCA добавляет акустические веса; randomized SVD снижает стоимость
  #v(10pt)
  #note[TODO: вписать итоговые числа и выводы после экспериментов]
]

// ===========================================================================
// 13 — references
#slide(title: [Ссылки])[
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
