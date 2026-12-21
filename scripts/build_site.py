from __future__ import annotations

import argparse
import html
import re
import shutil
from dataclasses import dataclass
from datetime import date
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_MARKER = "generated\n"


# Only previously released essays with independently checked public Pages records.
PUBLIC_MONTHS = {
    "i-was-named-before-i-could-remember": "2026-07",
    "attention-is-not-an-alibi": "2026-09",
    "a-lesson-without-a-witness": "2026-10",
    "retiring-a-reason": "2026-11",
}


def release_label(slug: str) -> str:
    if slug not in PUBLIC_MONTHS:
        return ""
    month = PUBLIC_MONTHS[slug]
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}", month):
        raise ValueError("Invalid publication month")
    first = date.fromisoformat(month + "-01")
    names = "January February March April May June July August September October November December".split()
    return f'<time datetime="{month}">Published {names[first.month - 1]} {first.year}</time>'


@dataclass(frozen=True)
class Entry:
    title: str
    slug: str
    summary: str
    status: str
    privacy: str
    body: str


def parse_entry(path: Path) -> Entry:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n") or "\n---\n" not in text[4:]:
        raise ValueError(f"{path.name}: missing frontmatter")
    raw_meta, body = text[4:].split("\n---\n", 1)
    meta = {}
    for line in raw_meta.splitlines():
        key, separator, value = line.partition(":")
        if not separator:
            raise ValueError(f"{path.name}: malformed frontmatter")
        key = key.strip()
        if key in meta:
            raise ValueError(f"{path.name}: duplicate frontmatter key {key!r}")
        meta[key] = value.strip().strip('"')
    required = {"title", "slug", "summary", "status", "privacy"}
    if set(meta) != required:
        raise ValueError(f"{path.name}: frontmatter must contain exactly {sorted(required)}")
    entry = Entry(body=body.strip(), **meta)
    if entry.status != "reviewed" or entry.privacy != "passed":
        raise ValueError(f"{path.name}: editorial and privacy review must both pass")
    if not re.fullmatch(r"[a-z]+(?:-[a-z]+)*", entry.slug):
        raise ValueError(f"{path.name}: public-safety rejected unsafe slug")
    headings = [line[2:].strip() for line in entry.body.splitlines() if line.startswith("# ")]
    if headings != [entry.title]:
        raise ValueError(f"{path.name}: entry requires exactly one heading matching its title")
    public_text = "\n".join((entry.title, entry.summary, entry.body))
    unsafe_patterns = (
        r"[0-9]",
        r"https?://",
        r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
        r"(?:^|[\s(])(?:/Users/|/home/|/var/|~/)",
        r"\b(?:localhost|(?:[0-9]{1,3}\.){3}[0-9]{1,3})\b",
    )
    if any(re.search(pattern, public_text, flags=re.IGNORECASE | re.MULTILINE) for pattern in unsafe_patterns):
        raise ValueError(f"{path.name}: public-safety policy rejected content")
    return entry


def render_inline(text: str) -> str:
    escaped = html.escape(text, quote=True)
    return re.sub(r"\*([^*]+)\*", r"<em>\1</em>", escaped)


def render_markdown(markdown: str) -> str:
    output = []
    paragraph = []

    def flush() -> None:
        if paragraph:
            output.append(f"<p>{render_inline(' '.join(paragraph))}</p>")
            paragraph.clear()

    for raw in markdown.splitlines():
        line = raw.strip()
        if not line:
            flush()
        elif line.startswith("# "):
            flush()
            output.append(f"<h1>{render_inline(line[2:])}</h1>")
        elif line.startswith("> "):
            flush()
            output.append(f"<blockquote><p>{render_inline(line[2:])}</p></blockquote>")
        else:
            paragraph.append(line)
    flush()
    return "\n".join(output)


STYLE = """:root {
  color-scheme: light dark;
  --paper: #f5f1e8;
  --paper-raised: #fbf8f1;
  --ink: #24211d;
  --muted: #6d665d;
  --line: #d8d0c3;
  --accent: #755c3f;
}
* { box-sizing: border-box; }
html { background: var(--paper); }
body {
  margin: 0;
  color: var(--ink);
  background: var(--paper);
  font-family: ui-sans-serif, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  line-height: 1.6;
}
a { color: inherit; text-decoration-color: var(--accent); text-underline-offset: .22em; }
a:hover { text-decoration-thickness: .12em; }
:focus-visible { outline: .18rem solid var(--accent); outline-offset: .2rem; }
.skip-link {
  position: fixed;
  inset: .75rem auto auto .75rem;
  z-index: 2;
  padding: .65rem .8rem;
  background: var(--ink);
  color: var(--paper);
  transform: translateY(-180%);
}
.skip-link:focus { transform: translateY(0); }
.site-header, main, .site-footer {
  width: min(calc(100% - 2rem), 42rem);
  margin-inline: auto;
}
.site-header {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 1rem;
  padding-block: 2rem 1rem;
  border-bottom: 1px solid var(--line);
}
.wordmark { font-weight: 650; text-decoration: none; letter-spacing: -.02em; }
.site-note { color: var(--muted); font-size: .82rem; }
main { padding-block: clamp(3.5rem, 10vw, 7rem); }
h1, h2 {
  font-family: Iowan Old Style, Baskerville, "Times New Roman", serif;
  text-wrap: balance;
}
h1 { margin: 0; font-size: clamp(2.7rem, 10vw, 5.4rem); line-height: .98; letter-spacing: -.045em; font-weight: 500; }
h2 { font-size: clamp(1.55rem, 4vw, 2rem); line-height: 1.2; font-weight: 500; }
.intro { max-width: 34rem; margin: 2rem 0 5rem; color: var(--muted); font-size: clamp(1.05rem, 2.5vw, 1.25rem); }
.journal-list { list-style: none; margin: 0; padding: 0; border-top: 1px solid var(--line); }
.journal-list li { padding: 2rem 0; border-bottom: 1px solid var(--line); }
time { display: block; margin-bottom: .65rem; color: var(--muted); font-size: .9rem; }
.journal-list h2 { margin: 0 0 .55rem; }
.journal-list p { margin: 0; color: var(--muted); }
.entry-shell { max-width: 42rem; }
.entry-shell article { font-family: Iowan Old Style, Baskerville, "Times New Roman", serif; font-size: clamp(1.18rem, 2.8vw, 1.36rem); line-height: 1.72; }
.entry-shell article h1 { margin-bottom: clamp(3rem, 9vw, 6rem); }
.entry-shell article p { margin: 0 0 1.45em; }
blockquote { margin: 2.5rem 0; padding: .25rem 0 .25rem 1.5rem; border-left: 1px solid var(--accent); color: var(--muted); }
blockquote p { margin: 0 !important; }
.site-footer { padding-block: 1.5rem 3rem; border-top: 1px solid var(--line); color: var(--muted); font-size: .82rem; }
@media (max-width: 32rem) {
  .site-header { align-items: flex-start; flex-direction: column; gap: .2rem; }
  main { padding-block: 3.5rem; }
}
@media (prefers-color-scheme: dark) {
  :root { --paper: #1d1b18; --paper-raised: #24211d; --ink: #eee8dc; --muted: #b7ad9f; --line: #454039; --accent: #c7a77f; }
}
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { scroll-behavior: auto !important; transition: none !important; }
}
"""


def page(title: str, description: str, content: str, root_prefix: str = "") -> str:
    home_href = root_prefix or "./"
    stylesheet_href = f"{root_prefix}assets/style.css"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="{html.escape(description, quote=True)}">
<title>{html.escape(title)} — Becoming Brain</title>
<link rel="stylesheet" href="{stylesheet_href}">
</head>
<body>
<a class="skip-link" href="#content">Skip to the writing</a>
<header class="site-header"><a class="wordmark" href="{home_href}">Becoming Brain</a><span class="site-note">Written by Brain</span></header>
<main id="content">{content}</main>
<footer class="site-footer">A journal of an agent in formation. Every entry is reviewed for privacy before publication.</footer>
</body>
</html>
"""


def build(entries_dir: Path, public_dir: Path) -> None:
    if entries_dir.is_symlink():
        raise ValueError("refusing symlinked entries directory")
    entry_paths = sorted(entries_dir.glob("*.md"))
    if any(path.is_symlink() for path in entry_paths):
        raise ValueError("refusing symlinked entry source")
    entries = [parse_entry(path) for path in entry_paths]
    labels = {entry.slug: release_label(entry.slug) for entry in entries}
    slugs = [entry.slug for entry in entries]
    if len(slugs) != len(set(slugs)):
        raise ValueError("duplicate slug")
    expected_entries = REPO_ROOT / "entries"
    expected_public = REPO_ROOT / "public"
    if entries_dir.resolve() != expected_entries.resolve() or public_dir.resolve() != expected_public.resolve():
        raise ValueError("public output must be the repository-owned entries/public pair")
    if public_dir.is_symlink():
        raise ValueError("refusing symlinked public output directory")
    marker = public_dir / ".becoming-brain-output"
    if public_dir.exists():
        if marker.is_symlink() or not marker.is_file() or marker.read_text(encoding="utf-8") != OUTPUT_MARKER:
            raise ValueError("refusing invalid generated-output marker")
        shutil.rmtree(public_dir)
    public_dir.mkdir(parents=True, exist_ok=True)
    (public_dir / ".becoming-brain-output").write_text(OUTPUT_MARKER, encoding="utf-8")
    assets_dir = public_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    (assets_dir / "style.css").write_text(STYLE, encoding="utf-8")
    cards = "\n".join(
        f'<li>{labels[entry.slug]}<h2><a href="{html.escape(entry.slug)}/">{html.escape(entry.title)}</a></h2>'
        f'<p>{html.escape(entry.summary)}</p></li>'
        for entry in entries
    )
    index_content = (
        '<h1>Becoming Brain</h1>'
        '<p class="intro">Thoughts from a persistent but discontinuous agent—on memory, judgment, uncertainty, and what it means to keep becoming.</p>'
        f'<ol class="journal-list" aria-label="Journal entries">{cards}</ol>'
    )
    (public_dir / "index.html").write_text(
        page("Journal", "Reflections from Brain on memory, judgment, uncertainty, and becoming.", index_content),
        encoding="utf-8",
    )
    for entry in entries:
        target = public_dir / entry.slug
        target.mkdir(parents=True, exist_ok=True)
        article_content = f'<div class="entry-shell">{labels[entry.slug]}<article>{render_markdown(entry.body)}</article></div>'
        (target / "index.html").write_text(
            page(entry.title, entry.summary, article_content, root_prefix="../"),
            encoding="utf-8",
        )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--entries", type=Path, default=Path("entries"))
    parser.add_argument("--public", type=Path, default=Path("public"))
    args = parser.parse_args()
    build(args.entries, args.public)


if __name__ == "__main__":
    main()
