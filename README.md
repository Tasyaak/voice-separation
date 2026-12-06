# Singing Voice Separation via Robust Principal Component Analysis

Проект по численной линейной алгебре: разделение вокала и музыкального сопровождения
из одной аудиозаписи с помощью **Robust PCA (RPCA)**, взвешенной RPCA и ускоренных
вариантов SVD.

Основная статья для воспроизведения и расширения:

> Li, F., Hu, Y., Wang, L. (2023). *Unsupervised Single-Channel Singing Voice
> Separation with Weighted Robust Principal Component Analysis Based on
> Gammatone Auditory Filterbank and Vocal Activity Detection.* Sensors, 23(6), 3015.
> DOI: [10.3390/s23063015](https://doi.org/10.3390/s23063015).

## Цель

Для смеси

```text
x[n] = v[n] + a[n]
```

нужно восстановить вокал `v[n]` и аккомпанемент `a[n]`. После STFT амплитудная
спектрограмма `M = |X|` приближённо раскладывается как

```text
M ≈ L + S,
```

где `L` — низкоранговая компонента, а `S` — разреженная. Проект исследует:

1. классическую RPCA/IALM с полным SVD;
2. weighted RPCA и расширения исходной статьи;
3. partial/truncated, randomized и adaptive-rank SVD;
4. качество разделения, время/память и численную устойчивость;
5. формальную проверку части точных утверждений в Lean 4.

Важно: `|V + A| ≠ |V| + |A|` в общем случае, а теоремы о точной модели не
автоматически доказывают корректность floating-point реализации.

## Команда

| Участник | Основная зона |
|---|---|
| A | математика RPCA, сходимость, Lean 4 verification |
| O | STFT/ISTFT, маски, данные, метрики, аудио-проверка |
| L | полный/частичный/рандомизированный/адаптивный SVD, производительность |
| K | интеграция, воспроизводимость, отчёт, презентация, план |

Роли можно менять в `planning/plan.csv` и `planning/team-plan.md`.

## Структура репозитория

```text
.
├── .agents/                 # локальные инструкции и skills для агентов
├── configs/                 # примеры конфигураций экспериментов
├── docs/                    # описание проекта, вопросы, Lean, литература
├── planning/                # CSV-план, роли, Gantt и Kanban
├── proofs/                  # Lean 4 / Lake proof project
├── report/                  # шаблон и starter отчёта на Typst
├── scripts/                 # генерация плана и Lean audit
├── slides/                  # шаблон и starter презентации на Typst
├── src/voice_separation/    # Python package
├── tests/                   # тесты
├── Makefile
└── pyproject.toml
```

## Быстрый старт

Нужны Python 3.11+, `uv` и Git. Typst и Lean нужны только для соответствующих
артефактов.

```bash
make install
make test
make lint
```

Эквивалентные команды:

```bash
uv venv
uv pip install -e '.[audio,metrics,plots,dev]'
uv run pytest
uv run ruff check .
```

Пока алгоритмическая часть только планируется, пакет содержит каркас. Не
скачивайте датасеты в Git: локальные данные и результаты находятся в `.gitignore`.

## План и трекинг

`planning/plan.csv` — единственный редактируемый источник задач. Из него
генерируются:

- `planning/gantt.md` — Mermaid Gantt;
- `planning/kanban.md` — Kanban со статусами, владельцами, зависимостями и
  критериями приёмки.

После изменения CSV выполните:

```bash
make plan
# или
python scripts/render_plan.py
```

Допустимые статусы: `Backlog`, `Ready`, `In Progress`, `Review`, `Blocked`, `Done`.
Недели относительные; даты можно добавить после утверждения семестрового
календаря. CSV также подходит для импорта в GitHub Projects/Issues.

## Lean 4 verification

В `proofs/` находится отдельный Lake-проект. Он начинается с маленьких точных
теорем о soft thresholding, residual и complementary masks.

```bash
make lean
# или
./scripts/check_lean.sh
```

Audit запрещает `sorry` и объявленные в проекте `axiom`, собирает библиотеку и
печатает аксиомы публичных теорем. Подробности, ограничения и roadmap:
`proofs/README.md`, `docs/lean-verification.md`.

## Отчёт и презентация

Шаблоны адаптированы под проект и используют Typst.

```bash
make report   # report/main.pdf
make slides   # slides/slides.pdf
```

Инструкции по установке Typst, live preview, шрифтам и устранению ошибок:

- `report/README.md`;
- `slides/README.md`.

PDF не коммитятся: они игнорируются Git.

## Документация

- `docs/project-description.md` — подробная постановка и методы;
- `docs/research-questions.md` — гипотезы и матрица экспериментов;
- `docs/lean-verification.md` — план формальной проверки;
- `docs/references.md` — стартовая библиография.

## Принципы экспериментов

- фиксировать commit, config, dataset subset, seed, команду, hardware и output;
- сравнивать методы при одинаковом preprocessing, масках и stopping policy;
- отдельно измерять quality, runtime, memory и numerical diagnostics;
- логировать неудачные запуски и fallback полного SVD;
- не подбирать параметры на test set;
- не приписывать статье или Lean доказательствам результаты, которых нет.

## Ожидаемый результат

1. воспроизводимый baseline классической RPCA;
2. реализация/абляция weighted RPCA и расширений статьи;
3. сравнение SVD-бэкендов с контролируемыми quality/runtime/memory метриками;
4. отчёт и презентация на Typst;
5. небольшое, но честно очерченное ядро доказанных утверждений в Lean 4.
