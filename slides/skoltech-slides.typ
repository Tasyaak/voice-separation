// skoltech-slides.typ
//
// Skoltech "15 Years of Science and Technologies" slide template for
// Typst 0.15.1.
//
// Structural starting point: daskol/typst-templates `skoltech/slides`
// (https://github.com/daskol/typst-templates), adapted to a function-based
// slide API and re-skinned with the visual identity of
// `prp/Skoltech_presentation_template_15 years_ENGLISH.pptx`:
//
//   * slide geometry   ppt/presentation.xml  16256000 x 9144000 EMU
//                      = exactly 1280pt x 720pt (16:9)
//   * typeface         ppt/theme/theme1.xml  Arial (proprietary!) ->
//                      Liberation Sans (metric-compatible free font)
//   * palette          ppt/theme/theme1.xml  "Custom 3":
//                        dk2 #3030F0  headlines / section backgrounds
//                        lt2 #6488F3  secondary text on blue
//                        accent1 #D2DE26  sparing accent
//   * logo             ppt/media/image2/5/6.png ("Skoltech 15 Years" mark,
//                      blue / white / gray variants)
//   * backgrounds      ppt/media/image1.png (faded campus, title slide),
//                      ppt/media/image3.jpg (campus photo, optional)
//
// Compile with:  typst compile --font-path fonts <file>.typ
// (see README.md).
//
// Adopted (unchanged API) by the voice-separation course project
// (Numerical Linear Algebra, Skoltech); the defaults below point at
// that project instead of the original mini-project.

// ---------------------------------------------------------------- palette --

#let skoltech-blue = rgb("#3030F0")   // theme dk2: headline / brand blue
#let skoltech-navy = rgb("#6488F3")   // theme lt2: secondary blue
#let skoltech-lime = rgb("#D2DE26")   // theme accent1: sparing accent
#let ink = rgb("#1B1B1B")   // body text on white
#let gray = rgb("#8C8C8C")   // footer / captions
#let paper = rgb("#FFFFFF")
#let note-red = rgb("#C00000")   // reviewer-note red of the pptx

// --------------------------------------------------------------- geometry --
// 16256000 x 9144000 EMU; 1 pt = 12700 EMU -> 1280pt x 720pt exactly.

#let slide-width = 1280pt
#let slide-height = 720pt
#let margin-x = 40pt
#let margin-top = 32pt
#let margin-bottom = 46pt

// ----------------------------------------------------------------- fonts ---
// Arial replacement: Liberation Sans is metric-compatible with Arial.
// TeX Gyre Heros / Arial are listed as graceful fallbacks.

#let font-sans = ("Liberation Sans", "TeX Gyre Heros")
#let font-mono = ("Liberation Mono", "DejaVu Sans Mono")

// ---------------------------------------------------------------- assets ---
// Paths resolve relative to this file.

#let logo-blue = "assets/logo-15-blue.png"   // title slide (on white/photo)
#let logo-white = "assets/logo-15-white.png"  // corner mark on blue slides
#let logo-gray = "assets/logo-15-gray.png"   // corner mark on white slides
#let bg-title = "assets/bg-title.png"       // faded campus photo
#let bg-campus = "assets/bg-campus.jpg"      // full campus photo

// ----------------------------------------------------------- configuration --
// Set once via `#show: skoltech-slides.with(...)`; slide helpers read it
// through a state so every helper can default to it.

#let _cfg = state("skoltech-slides.cfg", (
  project-short: "SVS-RPCA",
  project-long: "Singing Voice Separation via Robust PCA",
  course: "Numerical Linear Algebra",
  affiliation: "Skoltech",
  author: none,
  date: none,
))

#let _merge-cfg(cfg, new) = {
  let out = cfg
  for (k, v) in new {
    if v != none {
      out.insert(k, v)
    }
  }
  out
}

/// Main show-rule configuration. Usage:
/// `#show: skoltech-slides.with(project-short: [..], course: [..], ..)`
#let skoltech-slides(
  project-short: "SVS-RPCA",
  project-long: none,
  course: none,
  affiliation: none,
  author: none,
  date: none,
  body,
) = {
  _cfg.update(cfg => _merge-cfg(cfg, (
    project-short: project-short,
    project-long: project-long,
    course: course,
    affiliation: affiliation,
    author: author,
    date: date,
  )))
  set document(
    title: if project-long != none { project-long } else { project-short },
    author: if type(author) == str { author } else { project-short },
    date: if type(date) == datetime { date } else { none },
  )
  set text(font: font-sans, size: 24pt, fill: ink)
  body
}

// ------------------------------------------------------------- primitives --

#let _bullet-marker = box(
  width: 0.42em,
  height: 0.42em,
  baseline: 0.16em,
  fill: skoltech-blue,
)

#let _bullet-marker-light = box(
  width: 0.42em,
  height: 0.42em,
  baseline: 0.16em,
  fill: paper,
)

// Footer: project short name + course + slide number, bottom-left
// (matches the slide-number placeholder of the pptx layouts).
#let _footer(light: true, project-short: "SVS-RPCA", course: none) = context {
  let num = counter(page).display("1")
  set text(size: 11pt, font: font-sans)
  if light {
    text(fill: skoltech-blue, weight: "bold", project-short)
    h(0.35em)
    text(fill: rgb("#4A4A4A"))[#sym.dot.c]
    h(0.35em)
    text(fill: rgb("#4A4A4A"), [#course #h(0.35em) #sym.dot.c #h(0.35em) #num])
  } else {
    text(fill: paper, weight: "bold", project-short)
    h(0.35em)
    text(fill: skoltech-lime)[#sym.dot.c]
    h(0.35em)
    text(fill: rgb("#D8D8FF"), [#course #h(0.35em) #sym.dot.c #h(0.35em) #num])
  }
}

// Corner "15 years" logo, bottom-right (pptx layout geometry ~102x144pt at
// 37pt/29pt from the corner).
#let _corner-logo(path, height: 104pt) = place(
  bottom + right,
  dx: -30pt,
  dy: -16pt,
  image(path, height: height),
)

#let _background(light: true) = {
  if light {
    block(width: 100%, height: 100%, _corner-logo(logo-gray))
  } else {
    block(width: 100%, height: 100%, fill: skoltech-blue, {
      _corner-logo(logo-white)
    })
  }
}

// ------------------------------------------------------------- slide frame --

#let _frame(light: true, title: none, title-fill: auto, body) = context {
  let cfg = _cfg.get()
  set page(
    width: slide-width,
    height: slide-height,
    margin: (x: margin-x, top: margin-top, bottom: margin-bottom),
    background: _background(light: light),
    footer: _footer(
      light: light,
      project-short: cfg.project-short,
      course: cfg.course,
    ),
  )
  pagebreak(weak: true)
  set text(
    font: font-sans,
    size: 24pt, // body text: projector-legible from the back row
    fill: if light { ink } else { paper },
  )
  set par(leading: 0.66em, spacing: 0.95em)
  set list(
    marker: if light { _bullet-marker } else { _bullet-marker-light },
    indent: 1.1em,
    body-indent: 0.6em,
    spacing: 1.0em,
  )
  set enum(indent: 1.1em, body-indent: 0.55em, spacing: 1.0em)
  // One display-math size everywhere, matching formula() below.
  show math.equation.where(block: true): set text(size: 40pt)
  if title != none {
    let fill = if title-fill != auto { title-fill } else if light {
      skoltech-blue
    } else {
      paper
    }
    text(size: 42pt, weight: "bold", fill: fill, title)
    v(6pt)
    line(
      length: 14%,
      stroke: 2.4pt
        + if light { skoltech-blue } else {
          skoltech-lime
        },
    )
    v(10pt)
  }
  body
}

// ------------------------------------------------------------- public API --

/// Content slide: blue headline top-left, body below, footer + corner logo.
#let slide(title: none, body) = _frame(title: title, body)

/// Two-column content slide. `ratio` gives the column widths.
/// `lead` is an optional single line of framing text under the title.
#let two-column-slide(
  title: none,
  lead: none,
  left,
  right,
  left-title: none,
  right-title: none,
  ratio: (1fr, 1fr),
) = _frame(title: title, {
  let head(t) = text(size: 27pt, weight: "bold", fill: skoltech-blue, t)
  if lead != none {
    text(size: 24pt, fill: rgb("#444444"), lead)
    v(12pt)
  }
  grid(
    columns: ratio,
    column-gutter: 44pt,
    align: top,
    {
      if left-title != none {
        head(left-title)
        v(8pt)
      }
      left
    },
    {
      if right-title != none {
        head(right-title)
        v(8pt)
      }
      right
    },
  )
})

/// Figure slide: optional short body text, then a large centered figure with
/// caption. `figure` may be content or an image path string.
#let figure-slide(
  title: none,
  figure,
  caption: none,
  body: none,
  width: 62%,
) = _frame(title: title, {
  if body != none {
    body
    v(12pt)
  }
  align(center, {
    let fig = if type(figure) == str { image(figure, width: width) } else {
      box(width: width, figure)
    }
    fig
    if caption != none {
      v(6pt)
      text(size: 18pt, fill: skoltech-blue, caption)
    }
  })
})

/// Section divider slide: solid brand blue, big number + title.
#let section-slide(title, number: none, subtitle: none, note: none) = _frame(
  light: false,
  {
    v(1fr)
    if number != none {
      text(size: 88pt, weight: "bold", fill: skoltech-lime, number)
      v(-14pt)
    }
    text(size: 44pt, weight: "bold", fill: paper, title)
    if subtitle != none {
      v(8pt)
      text(size: 24pt, fill: rgb("#D8D8FF"), subtitle)
    }
    if note != none {
      v(18pt)
      text(size: 18pt, fill: rgb("#D8D8FF"), note)
    }
    v(1fr)
  },
)

/// Title slide: faded campus photo background, big blue title top-left,
/// "15 years" logo right, meta block bottom-left (pptx layout1).
#let title-slide(
  title: [],
  subtitle: none,
  author: auto,
  affiliation: auto,
  course: auto,
  date: auto,
  logo: auto,
) = context {
  let cfg = _cfg.get()
  let author = if author == auto { cfg.author } else { author }
  let affiliation = if affiliation == auto { cfg.affiliation } else {
    affiliation
  }
  let course = if course == auto { cfg.course } else { course }
  let date = if date == auto { cfg.date } else { date }
  let logo = if logo == auto { logo-blue } else { logo }

  set page(
    width: slide-width,
    height: slide-height,
    margin: (x: margin-x, top: margin-top, bottom: margin-bottom),
    background: {
      image(bg-title, width: 100%, height: 100%, fit: "cover")
      place(top + right, dx: -36pt, dy: 26pt, image(logo, height: 330pt))
    },
    footer: none,
  )
  pagebreak(weak: true)
  set text(font: font-sans, fill: ink)
  set par(leading: 0.66em, spacing: 0.95em)

  v(2pt)
  box(
    width: 58%,
    text(size: 44pt, weight: "bold", fill: skoltech-blue, title),
  )
  if subtitle != none {
    v(14pt)
    text(size: 24pt, fill: skoltech-navy, subtitle)
  }
  v(1fr)
  {
    set text(size: 20pt)
    if author != none {
      text(size: 24pt, weight: "bold", fill: skoltech-blue, author)
      linebreak()
    }
    if affiliation != none {
      [#affiliation#linebreak()]
    }
    if course != none {
      [#course#linebreak()]
    }
    if date != none {
      text(fill: rgb("#4A4A4A"), date)
    }
  }
  v(24pt)
}

/// Visible corner tag for backup material (not part of the timed talk).
#let backup-tag = box(
  fill: skoltech-lime,
  inset: (x: 10pt, y: 4pt),
  radius: 5pt,
  text(size: 14pt, weight: "bold", fill: ink, "BACKUP"),
)

/// Backup slide: same frame as a content slide, plus a visible corner tag.
#let backup-slide(title: none, body) = _frame(title: title, {
  place(top + right, dx: 0pt, dy: -24pt, backup-tag)
  body
})

/// Small inline note in reviewer-red (for TODO / draft markers).
#let note(it) = text(fill: note-red, style: "italic", size: 19pt, it)

/// Monospace inline code in the template's mono stack.
#let code(it) = text(
  font: font-mono,
  size: 0.82em,
  fill: skoltech-blue,
  if type(it) == str { raw(it) } else { it },
)

/// Display formula: centered, >= 28 pt (requirement for projector maths).
#let formula(eq) = align(center, text(size: 40pt, eq))

/// Multi-line code snippet on a tinted panel, big monospace (>= 18 pt).
#let codeblock(body) = block(
  width: 100%,
  fill: rgb("#EEF1FF"),
  stroke: 1.4pt + rgb("#C6CDF7"),
  radius: 8pt,
  inset: 14pt,
  {
    set text(font: font-mono, size: 20pt, fill: rgb("#191970"))
    set par(leading: 0.55em)
    show raw: set text(font: font-mono, size: 20pt)
    body
  },
)

/// Highlighted conclusion / key-number box (big text, accent border).
#let keybox(
  title: none,
  accent: skoltech-blue,
  fill: rgb("#F2F4FF"),
  body,
) = block(
  width: 100%,
  fill: fill,
  stroke: 2.2pt + accent,
  radius: 10pt,
  inset: 16pt,
  {
    set text(size: 25pt)
    if title != none {
      text(size: 25pt, weight: "bold", fill: accent, title)
      v(4pt)
    }
    body
  },
)
