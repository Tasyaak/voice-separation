// skthesis.typ
//
// Idiomatic Typst conversion of the unofficial Skoltech MSc Thesis LaTeX
// template (skthesis.cls + chapters/*.tex), adapted for course research
// reports. Layout is reproduced from the LaTeX class:
//
//   * A4, margins left 3cm / right 1.5cm / top 2cm / bottom 2cm
//   * main font CMU Serif ("Computer Modern"), 12pt, 1.4x line spacing
//   * paragraph indent 1.27cm (first paragraph after a heading not indented)
//   * chapter headings: centered display style, "Chapter N" (or "Appendix A")
//     in 17.3pt bold over a 25pt bold title, 30pt before / 20pt after
//   * sectioning: 17.3pt / 14.4pt / 12pt bold (LaTeX \Large / \large /\normalsize)
//   * title pages (EN + RU) with the Skoltech logo at \includegraphics[scale=0.15]
//   * abstract pages (EN + RU) with the supervisor info blocks
//   * contents, list of figures, list of tables (LaTeX contents.tex)
//   * appendix mode ("Appendix A" chapter labels, A.1 numbering)
//   * plain page numbers at the bottom center (LaTeX `plain` page style)
//     plus a running header with the short title and current chapter
//     (the LaTeX class has no running header; added per project convention)
//
// Usage (see main.typ):
//
//   #import "skthesis.typ": *
//   #set document(title: "...", author: "...")  // required at top level,
//                                               // before any content
//   #show: thesis.with(
//     title: "...", author: "...", ...,
//     abstract: [...], abstract-ru: [...],
//   )
//   = First chapter
//   ...
//
// ---------------------------------------------------------------------------
// Default copyright notices (verbatim from skthesis.cls)
// ---------------------------------------------------------------------------

#let default-copyright-notice = [
  All rights reserved.©\
  The author hereby grants to Skoltech permission to reproduce and to
  distribute publicly paper and electronic copies of this thesis document in
  whole or in part in any medium now known or hereafter created.
]

#let default-copyright-notice-ru = [
  Все права защищены.©\
  Автор настоящим дает Сколковскому институту науки и технологий разрешение
  на воспроизводство и свободное распространение бумажных и электронных
  копий настоящей диссертации в целом или частично на любом ныне
  существующем или созданном в будущем носителе.
]

// ---------------------------------------------------------------------------
// Small helpers
// ---------------------------------------------------------------------------

// Person record used for supervisors: name, professional title, degree.
// LaTeX: \supervisor{name}{title}{degree}
#let person(name, title, degree: "") = (
  name: name,
  title: title,
  degree: degree,
)

// \signature{label}{body} from skthesis.cls: the label sits on a line whose
// right half is a horizontal rule, the body is typeset right-aligned below.
#let signature(label, body) = block(width: 100%, breakable: false, {
  grid(
    columns: (1fr, auto, 1fr),
    column-gutter: 8pt,
    align: horizon,
    [], [#label], line(length: 100%),
  )
  align(right, body)
})

// Supervisor info block used at the end of the abstract pages.
// LaTeX: "Research Advisor: \\ Name: #1 \\ Degree: #3 \\ Title: #2"
#let supervisor-info(
  role-label,
  name-label,
  degree-label,
  title-label,
  s,
) = block(
  above: 1em,
  breakable: false,
  [#role-label \ #name-label #s.name \ #degree-label #s.degree \ #title-label #s.title],
)

// Run-in bold paragraph heading (LaTeX \paragraph{...}), e.g. "Relevance."
#let runin-heading(label) = [#text(weight: "bold")[#label]#h(0.4em)]

// ---------------------------------------------------------------------------
// Title pages (EN + RU)
// ---------------------------------------------------------------------------

#let title-page(
  logo: "images/sklogo-eps-converted-to.pdf",
  document-type: "MASTER'S THESIS",
  title: "",
  program-label: "Master's Educational Program:",
  department: "",
  degree: none,
  student-label: "Student:",
  advisor-label: "Research Advisor:",
  co-advisor-label: "Co-Advisor:",
  author: "",
  date: "",
  supervisors: (),
  co-supervisors: (),
  city-year: "Moscow",
  copyright-notice: default-copyright-notice,
  lang: "en",
) = {
  set page(header: none, footer: none)
  set text(lang: lang)
  set par(first-line-indent: 0pt, leading: 0.65em, justify: false)
  // Logo at LaTeX \includegraphics[scale=0.15]
  align(center, context {
    let nat = measure(image(logo))
    image(logo, width: nat.width * 0.15)
  })
  v(1em)
  align(center, document-type)
  v(1em)
  align(center, text(size: 17.3pt, weight: "bold", title))
  v(1em)
  align(center, text(size: 14.4pt, [#program-label #department]))
  if degree != none {
    v(0.5em)
    align(center, text(size: 14.4pt, degree))
  }
  v(1fr)
  signature(student-label, [#author \ #department \ #date])
  v(1fr)
  for s in supervisors {
    v(10pt)
    signature(advisor-label, [#s.name \ #s.title])
  }
  v(1fr)
  for s in co-supervisors {
    v(10pt)
    signature(co-advisor-label, [#s.name \ #s.title])
  }
  v(1fr)
  align(center, text(size: 11pt, [#city-year \ #copyright-notice]))
  pagebreak()
}

// Russian title page (LaTeX \rusmaketitle). Only override copyright-notice
// or the label arguments when needed; they are consumed by this wrapper and
// must not be passed twice.
#let title-page-ru(
  document-type: "МАГИСТЕРСКАЯ ДИССЕРТАЦИЯ",
  copyright-notice: default-copyright-notice-ru,
  ..args,
) = title-page(
  document-type: document-type,
  program-label: "Магистерская образовательная программа:",
  student-label: "Студент:",
  advisor-label: "Научный руководитель:",
  co-advisor-label: "Со-руководитель:",
  copyright-notice: copyright-notice,
  lang: "ru",
  ..args,
)

// ---------------------------------------------------------------------------
// Abstract pages (EN + RU)
// ---------------------------------------------------------------------------

#let abstract-page(
  title: "",
  author: "",
  submission-line: none,
  heading-text: "Abstract",
  role-label: "Research Advisor:",
  co-role-label: "Co-Advisor:",
  name-label: "Name:",
  degree-label: "Degree:",
  title-label: "Title:",
  supervisors: (),
  co-supervisors: (),
  lang: "en",
  body,
) = {
  set page(header: none) // keep the plain page number in the footer
  set text(lang: lang)
  set par(first-line-indent: 0pt, leading: 0.9em, justify: true)
  align(center, text(size: 14.4pt, weight: "bold", title))
  align(center, author)
  v(1em)
  align(center, submission-line)
  v(1em)
  align(center, text(size: 14.4pt, weight: "bold", heading-text))
  v(0.5em)
  body
  for s in supervisors {
    supervisor-info(role-label, name-label, degree-label, title-label, s)
  }
  for s in co-supervisors {
    supervisor-info(co-role-label, name-label, degree-label, title-label, s)
  }
  pagebreak()
}

// Russian abstract page (LaTeX \abstractpagerus). Label arguments are fixed
// for RU; pass only title/author/submission-line/supervisors as named args.
#let abstract-page-ru(body, ..args) = abstract-page(
  heading-text: "Аннотация",
  role-label: "Научный руководитель:",
  co-role-label: "Со-руководитель:",
  name-label: "Имя:",
  degree-label: "Ученое звание, степень:",
  title-label: "Должность:",
  lang: "ru",
  ..args,
  body,
)

// ---------------------------------------------------------------------------
// Table of contents / list of figures / list of tables
// ---------------------------------------------------------------------------

#let outline-page(
  contents-title: "Contents",
  figures-title: "List of Figures",
  tables-title: "List of Tables",
  depth: 3,
  include-figures: true,
  include-tables: true,
) = {
  set page(header: none) // front matter: page number only
  // LaTeX TOC: bold chapter lines, dotted leaders
  {
    show outline.entry.where(level: 1): set text(weight: "bold")
    outline(title: contents-title, depth: depth, indent: auto)
  }
  if include-figures {
    pagebreak()
    outline(
      title: figures-title,
      target: figure.where(kind: image),
      indent: auto,
    )
  }
  if include-tables {
    pagebreak()
    outline(
      title: tables-title,
      target: figure.where(kind: table),
      indent: auto,
    )
  }
  pagebreak()
}

// ---------------------------------------------------------------------------
// Theorem-like environments (LaTeX \newtheorem, numbered per chapter)
// ---------------------------------------------------------------------------

#let _appendix-mode = state("skthesis-appendix", false)

// Figure/equation numbers encode their chapter:
//   n = appendix-flag + chapter * _num-base + index
// so the numbering functions below are PURE (no context). Pure functions
// render the same number in captions, cross-references and in the lists of
// figures/tables, which display numbers outside the figure's own context
// (a context-based function would there resolve the wrong chapter).
#let _num-base = 1000
#let _num-appendix = 1000000

#let _decode-num(n) = {
  let is-app = n >= _num-appendix
  let m = if is-app { n - _num-appendix } else { n }
  let ch = calc.div-euclid(m, _num-base)
  let idx = calc.rem-euclid(m, _num-base)
  if is-app {
    numbering("A.1", ch, idx)
  } else {
    numbering("1.1", ch, idx)
  }
}

// Theorem-like environments are figure-kind elements (custom kind strings)
// so that labels on them are referenceable (@def:..., @thm:...) and render
// as "Definition 2.1"-style cross-references. The visible heading line is
// printed inside the block from the same per-kind counter; numbering uses
// the pure _decode-num so that references match the displayed number.

// Called on every level-1 heading: anchors figure/equation and theorem-like
// counters to the new chapter (encoded base).
#let _chapter-counter-reset() = {
  context {
    let ch = counter(heading).get().first()
    let base = (
      (if _appendix-mode.get() { _num-appendix } else { 0 }) + ch * _num-base
    )
    counter(figure.where(kind: image)).update(base)
    counter(figure.where(kind: table)).update(base)
    counter(math.equation).update(base)
    counter(figure.where(kind: "thm")).update(base)
    counter(figure.where(kind: "def")).update(base)
    counter(figure.where(kind: "lem")).update(base)
  }
}

#let _thm-env(kind, kind-name, body, name: none, emphasized: true) = figure(
  kind: kind,
  supplement: [#kind-name],
  numbering: n => _decode-num(n),
  outlined: false,
  block(above: 1em, below: 1em, width: 100%, {
    context {
      let n = counter(figure.where(kind: kind)).get().first()
      [*#kind-name #_decode-num(n)#if name != none { [ (#name)] }.*]
      [ ]
      if emphasized { emph(body) } else { body }
    }
  }),
)

#let definition(body, name: none) = _thm-env(
  "def",
  "Definition",
  body,
  name: name,
  emphasized: false,
)
#let theorem(body, name: none) = _thm-env("thm", "Theorem", body, name: name)
#let lemma(body, name: none) = _thm-env("lem", "Lemma", body, name: name)

// ---------------------------------------------------------------------------
// Appendix mode (LaTeX \appendix): "Appendix A" labels, A.1 numbering
// ---------------------------------------------------------------------------

#let appendix(body) = {
  set heading(numbering: "A.1")
  show heading.where(level: 1): set heading(supplement: [Appendix])
  counter(heading).update(0)
  _appendix-mode.update(true)
  body
}

// ---------------------------------------------------------------------------
// Bibliography hookup helper (optional; plain #bibliography(...) also works)
// ---------------------------------------------------------------------------

// LaTeX original: \nocite{*} \bibliographystyle{acm} \bibliography{Bibliography.bib}.
// Typst has no built-in ACM CSL style, so "ieee" (numeric) is the default here.
// `full: true` corresponds to \nocite{*}.
#let bibliography-page(
  path,
  title: "Bibliography",
  style: "ieee",
  full: false,
) = {
  set heading(numbering: none, supplement: [])
  show outline.entry: set text(weight: "regular")
  bibliography(path, title: title, style: style, full: full)
}

// ---------------------------------------------------------------------------
// Heading styles (LaTeX titlesec chapter format + report sectioning)
// ---------------------------------------------------------------------------

#let _heading-show(it) = {
  if it.level == 1 {
    pagebreak(weak: true) // report \chapter starts a new page
    v(30pt) // \titlespacing*{\chapter}{0pt}{30pt}{20pt}
    block(breakable: false, width: 100%, {
      set align(center)
      set text(weight: "bold")
      if it.numbering != none {
        text(size: 17.3pt, [#it.supplement #counter(heading).display(
            it.numbering,
          )])
        v(0pt)
      }
      text(size: 25pt, it.body)
    })
    v(20pt)
    // Counter resets are emitted after the title block so that their context
    // is positioned after this heading's own counter step.
    _chapter-counter-reset()
  } else if it.level == 2 {
    block(above: 1.6em, below: 1.1em, text(size: 17.3pt, weight: "bold", {
      if it.numbering != none {
        counter(heading).display(it.numbering)
        h(0.5em)
      }
      it.body
    }))
  } else if it.level == 3 {
    block(above: 1.5em, below: 0.7em, text(size: 14.4pt, weight: "bold", {
      if it.numbering != none {
        counter(heading).display(it.numbering)
        h(0.5em)
      }
      it.body
    }))
  } else {
    block(above: 1em, below: 0.5em, text(size: 12pt, weight: "bold", {
      if it.numbering != none {
        counter(heading).display(it.numbering)
        h(0.5em)
      }
      it.body
    }))
  }
}

// ---------------------------------------------------------------------------
// Running header / footer
// ---------------------------------------------------------------------------

#let _page-footer = align(center, context counter(page).display())

// Chapter-aware running header. The chapter is resolved page-wise
// (query instead of state) so the header is correct even on a chapter's
// first page.
#let _running-header(short-title) = context {
  let heads = query(heading.where(level: 1))
  let p = here().page()
  let cur = heads.filter(h => h.location().page() == p)
  let prev = heads.filter(h => h.location().page() < p)
  let ch = if cur.len() > 0 {
    cur.first().body
  } else if prev.len() > 0 {
    prev.last().body
  } else {
    none
  }
  grid(
    columns: (1fr, auto),
    text(size: 10pt, if short-title != none { short-title }),
    text(size: 10pt, style: "italic", ch),
  )
  v(-0.4em)
  line(stroke: 0.4pt, length: 100%)
}

// ---------------------------------------------------------------------------
// Main entry point
// ---------------------------------------------------------------------------

#let thesis(
  // --- metadata (cover.tex fields) ---
  title: none,
  title-ru: none,
  author: none,
  author-ru: none,
  department: none,
  department-ru: none,
  degree: none,
  degree-ru: none,
  degree-month: none, // kept for cover.tex compatibility (not printed, as in LaTeX)
  degree-month-ru: none,
  degree-year: none,
  thesis-date: none,
  thesis-date-ru: none,
  supervisors: (),
  co-supervisors: (),
  supervisors-ru: (),
  co-supervisors-ru: (),
  chairman: none, // kept for cover.tex compatibility (not printed, as in LaTeX)
  // --- wording ---
  program-label: "Master's Educational Program:",
  student-label: "Student:",
  document-type: "MASTER'S THESIS",
  document-type-ru: "МАГИСТЕРСКАЯ ДИССЕРТАЦИЯ",
  copyright-notice: default-copyright-notice,
  copyright-notice-ru: default-copyright-notice-ru,
  // --- layout ---
  logo: "images/sklogo-eps-converted-to.pdf",
  short-title: none,
  font: "CMU Serif",
  size: 12pt,
  lang: "en",
  chapter-supplement: [Chapter],
  // --- abstracts ---
  abstract: none,
  abstract-ru: none,
  // --- front-matter lists ---
  contents-title: "Contents",
  figures-title: "List of Figures",
  tables-title: "List of Tables",
  include-figures: true,
  include-tables: true,
  body,
) = {
  // ---- global setup (skthesis.cls) ----
  // NOTE: PDF document metadata is NOT set here. Typst requires
  // `set document(...)` before any content has been laid out, so it must be
  // a top-level rule of the entry file (see main.typ) instead of living in
  // this show-rule wrapper.
  set text(font: font, size: size, lang: lang)
  set par(
    justify: true,
    first-line-indent: (amount: 1.27cm, all: false),
    leading: 0.9em, // 1.4x \baselinestretch
    spacing: 1.2em,
  )
  set heading(numbering: "1.1")
  set math.equation(numbering: n => [(#_decode-num(n))])
  set figure(numbering: n => _decode-num(n))
  set bibliography(style: "ieee") // LaTeX used \bibliographystyle{acm}; Typst ships no ACM CSL

  show heading.where(level: 1): set heading(supplement: chapter-supplement)
  show heading: _heading-show

  // ---- front matter ----
  if title != none {
    title-page(
      logo: logo,
      program-label: program-label,
      student-label: student-label,
      document-type: document-type,
      title: title,
      department: department,
      degree: degree,
      author: author,
      date: thesis-date,
      supervisors: supervisors,
      co-supervisors: co-supervisors,
      city-year: if degree-year != none { "Moscow " + degree-year } else {
        "Moscow"
      },
      copyright-notice: copyright-notice,
    )
  }
  if title-ru != none {
    title-page-ru(
      logo: logo,
      document-type: document-type-ru,
      title: title-ru,
      department: department-ru,
      degree: degree-ru,
      author: author-ru,
      date: thesis-date-ru,
      supervisors: supervisors-ru,
      co-supervisors: co-supervisors-ru,
      city-year: if degree-year != none { "Москва " + degree-year } else {
        "Москва"
      },
      copyright-notice: copyright-notice-ru,
    )
  }
  if abstract != none {
    abstract-page(
      title: title,
      author: author,
      submission-line: [Submitted to the Skolkovo Institute of Science and Technology \ on #thesis-date],
      supervisors: supervisors,
      co-supervisors: co-supervisors,
      abstract,
    )
  }
  if abstract-ru != none {
    abstract-page-ru(
      title: title-ru,
      author: author-ru,
      submission-line: [Представлено в Сколковский институт науки и технологий \ #thesis-date-ru],
      supervisors: supervisors-ru,
      co-supervisors: co-supervisors-ru,
      abstract-ru,
    )
  }
  outline-page(
    contents-title: contents-title,
    figures-title: figures-title,
    tables-title: tables-title,
    include-figures: include-figures,
    include-tables: include-tables,
  )

  // ---- main matter ----
  set page(header: _running-header(short-title), footer: _page-footer)
  body
}
