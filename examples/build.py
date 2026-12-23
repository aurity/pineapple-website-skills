"""Regenerate the two standalone documents from one shell and one set of styles."""

import argparse
from html import escape
from pathlib import Path
from shutil import copytree

ROOT = Path(__file__).parent / "foldroom"
ORIGIN = "https://foldroom.example"
PAGES = [
    (
        "",
        "Studio",
        "Foldroom | A print studio in Bristol",
        "Explore Foldroom, a Bristol print studio offering small-group weekend workshops in printmaking and paper craft.",
        "Ink, paper and time.",
        "A neighbourhood print studio in Bristol. Join a small group, learn a process by hand and take your own prints home.",
        "Explore workshops",
        "/workshops/",
        "explore_workshops",
        "studio.png",
        "A set of overlapping orange and green paper folds",
    ),
    (
        "workshops/",
        "Workshops",
        "Weekend print workshops | Foldroom",
        "Choose a Saturday lino printing session or a Sunday paper folding workshop at Foldroom in Bristol. Materials are included.",
        "Make a weekend of it.",
        "Cut your first lino block on Saturday or fold a single sheet into a book on Sunday. We provide paper, tools and ink.",
        "Compare sessions",
        "#sessions",
        "compare_sessions",
        "sessions.png",
        "A geometric arrangement of folded green and orange sheets",
    ),
]
CSS = """
:root {
  --primary: #b4391b;
  --secondary: #185843;
  --ink: #201e19;
  --muted: #55534a;
  --paper: #f8f4ea;
  --surface: #ffffff;
  --dark: #122e25;
  --border: #86816f;
  --gutter: clamp(1rem, 5vw, 5rem);
  --gap: clamp(1.25rem, 3vw, 3rem);
}
* { box-sizing: border-box; }
body { min-height: 100vh; display: flex; flex-direction: column; margin: 0; background: var(--paper); color: var(--ink); font: 1rem/1.55 Arial, sans-serif; }
a { color: inherit; text-underline-offset: .35em; }
:focus-visible { outline: 3px solid currentColor; outline-offset: 5px; }
.skip { position: absolute; top: -10rem; background: var(--surface); padding: 1rem; }
.skip:focus { top: 0; }
.wrap { width: min(76rem, 100% - 2 * var(--gutter)); margin-inline: auto; }
.bar, nav { display: flex; flex-wrap: wrap; align-items: center; gap: 1rem; }
.bar { justify-content: space-between; padding-block: 1.4rem; }
.brand { font: bold 1.65rem Georgia, serif; letter-spacing: -.05em; text-decoration: none; }
header { border-bottom: 1px solid var(--border); }
nav a[aria-current] { color: var(--primary); text-decoration-thickness: .18em; }
.hero, .sessions { display: grid; grid-template-columns: 1fr 1fr; gap: var(--gap); }
.hero { padding-block: clamp(2rem, 6vw, 6rem); align-items: center; }
.hero > *, .sessions > * { min-width: 0; overflow-wrap: anywhere; }
h1, h2 { font-family: Georgia, serif; font-weight: normal; margin: 0; }
h1 { max-width: 10ch; font-size: clamp(3rem, 6.6vw, 6rem); line-height: .97; letter-spacing: -.06em; }
h2 { font-size: clamp(1.65rem, 3vw, 2.6rem); line-height: 1.1; letter-spacing: -.04em; }
p { max-width: 45ch; color: var(--muted); margin-block: 1.25rem; }
.kicker { font-weight: bold; font-size: .8rem; letter-spacing: .1em; color: var(--secondary); text-transform: uppercase; }
.btn { display: inline-flex; align-items: center; gap: 1em; background: var(--primary); color: var(--surface); padding: .85em 1.25em; text-decoration: none; font-weight: bold; }
.btn:focus-visible { outline-color: var(--ink); }
.btn:hover { background: var(--secondary); }
img { width: 100%; height: auto; display: block; }
.sessions { border-top: 1px solid var(--border); padding: 1rem 0 3rem; }
footer { margin-top: auto; color: var(--surface); background: var(--dark); }
@media (max-width: 46rem) { .hero, .sessions { grid-template-columns: 1fr; } }
"""


CMS_CSS = """
.collection { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 18rem), 1fr)); gap: var(--gap); margin-block: 1rem 3rem; }
.collection > * { margin: 0; padding: 1rem; background: var(--surface); border-top: 2px solid var(--secondary); overflow-wrap: anywhere; }
.collection a { color: var(--primary); }
.collection blockquote { margin: 0 0 1rem; }
.collection img { aspect-ratio: 3/2; object-fit: cover; }
"""


def build(cms=None):
    sections = ""
    if cms:
        cms.mkdir(parents=True)
        copytree(ROOT / "images", cms / "images")
        guide = ROOT.parents[1] / "skills/website-html-authoring/references/collections.html"
        sections = "\n" + guide.read_text(encoding="utf-8").rstrip()
    for (
        route,
        label,
        title,
        description,
        heading,
        intro,
        action,
        href,
        event,
        image,
        alt,
    ) in PAGES:
        links = []
        for slug, name, *_ in PAGES:
            current = ' aria-current="page"' if slug == route else ""
            links.append(f'<a href="/{slug}"{current}>{name}</a>')
        sessions = (
            """
    <section id="sessions" aria-label="Weekend sessions">
      <div class="wrap sessions">
        <article><p class="kicker">Saturday · 10 am</p><h2>Lino printing</h2><p>Carve a small block, mix ink and print a series of six cards in three hours.</p></article>
        <article><p class="kicker">Sunday · 2 pm</p><h2>Fold a book</h2><p>Learn two simple binding folds and make a pocket-sized sketchbook in two hours.</p></article>
      </div>
    </section>"""
            if route
            else ""
        )
        doc = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{escape(title)}</title>
  <meta name="description" content="{escape(description)}">
  <link rel="canonical" href="{ORIGIN}/{route}">
  <meta property="og:type" content="website">
  <meta property="og:title" content="{escape(title)}">
  <meta property="og:description" content="{escape(description)}">
  <meta property="og:url" content="{ORIGIN}/{route}">
  <meta property="og:image" content="{ORIGIN}/images/{image}">
  <meta property="og:image:alt" content="{alt}">
  <meta name="twitter:card" content="summary_large_image">
  <style>{CSS}{CMS_CSS if cms else ""}</style>
</head>
<body>
  <a class="skip" href="#main">Skip to content</a>
  <header><div class="wrap bar">
    <a class="brand" href="/">Foldroom</a>
    <nav aria-label="Main">{" ".join(links)}</nav>
  </div></header>
  <main id="main">
    <section id="intro">
      <div class="wrap hero">
        <div>
          <p class="kicker">Bristol / {label}</p>
          <h1>{heading}</h1>
          <p>{intro}</p>
          <a class="btn" href="{href}" data-umami-event="{event}">{action}
            <svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><path d="M3 10h14m-6-6 6 6-6 6"/></svg>
          </a>
        </div>
        <img src="/images/{image}" width="1200" height="630" alt="{alt}">
      </div>
    </section>{sessions if route else sections}
  </main>
  <footer><div class="wrap bar">Foldroom · Bristol <a data-umami-event="email_studio" href="mailto:studio@foldroom.example">Email the studio</a></div></footer>
</body>
</html>
"""
        folder = (cms or ROOT) / route
        folder.mkdir(exist_ok=True, parents=True)
        (folder / "index.html").write_text(doc, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cms", type=Path, help="Build the Pineapple example in a new folder")
    build(parser.parse_args().cms)
