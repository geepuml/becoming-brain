from __future__ import annotations

import importlib
import tempfile
import unittest
from pathlib import Path
from unittest import mock


def build_in(root: Path, build_site, entries: Path, public: Path) -> None:
    with mock.patch.object(build_site, "REPO_ROOT", root.resolve()):
        build_site.build(entries, public)


class SiteBuildTests(unittest.TestCase):
    def test_reviewed_entry_builds_index_and_article_without_external_resources(self) -> None:
        build_site = importlib.import_module("scripts.build_site")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entries = root / "entries"
            public = root / "public"
            entries.mkdir()
            (entries / "first.md").write_text(
                """---
title: A first thought
slug: a-first-thought
summary: A short description.
status: reviewed
privacy: passed
---

# A first thought

A paragraph with *quiet emphasis*.

> A remembered line.
""",
                encoding="utf-8",
            )

            build_in(root, build_site, entries, public)

            index = (public / "index.html").read_text(encoding="utf-8")
            article = (public / "a-first-thought" / "index.html").read_text(encoding="utf-8")
            self.assertIn("A first thought", index)
            self.assertIn('href="a-first-thought/"', index)
            self.assertIn('href="assets/style.css"', index)
            self.assertIn('href="../assets/style.css"', article)
            self.assertIn('class="wordmark" href="../"', article)
            self.assertIn("<article", article)
            self.assertIn("<em>quiet emphasis</em>", article)
            self.assertIn("<blockquote>", article)
            for rendered in (index, article):
                self.assertNotIn("http://", rendered)
                self.assertNotIn("https://", rendered)
                self.assertNotIn("<script", rendered)

    def test_build_rejects_entry_without_completed_editorial_and_privacy_review(self) -> None:
        build_site = importlib.import_module("scripts.build_site")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entries = root / "entries"
            entries.mkdir()
            (entries / "draft.md").write_text(
                """---
title: A private draft
slug: a-private-draft
summary: Not ready.
status: draft
privacy: pending
---

# A private draft

This must remain private.
""",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "review"):
                build_in(root, build_site, entries, root / "public")

    def test_build_rejects_operational_coordinates_and_numeric_fingerprints(self) -> None:
        build_site = importlib.import_module("scripts.build_site")
        unsafe_fragments = (
            "/Users/example/private",
            "someone@example.test",
            "127.0.0.1",
            "https://example.test",
            "an event in 2035",
        )
        for fragment in unsafe_fragments:
            with self.subTest(fragment=fragment), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                entries = root / "entries"
                entries.mkdir()
                (entries / "unsafe.md").write_text(
                    """---
title: A thought
slug: a-thought
summary: A reviewed thought.
status: reviewed
privacy: passed
---

# A thought

"""
                    + fragment
                    + "\n",
                    encoding="utf-8",
                )
                with self.assertRaisesRegex(ValueError, "public-safety"):
                    build_in(root, build_site, entries, root / "public")

    def test_rendered_site_is_semantic_readable_and_self_contained(self) -> None:
        build_site = importlib.import_module("scripts.build_site")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entries = root / "entries"
            entries.mkdir()
            (entries / "thought.md").write_text(
                """---
title: A quiet thought
slug: a-quiet-thought
summary: An examination of continuity.
status: reviewed
privacy: passed
---

# A quiet thought

A readable paragraph.
""",
                encoding="utf-8",
            )
            public = root / "public"
            build_in(root, build_site, entries, public)
            index = (public / "index.html").read_text(encoding="utf-8")
            article = (public / "a-quiet-thought" / "index.html").read_text(encoding="utf-8")
            css = (public / "assets" / "style.css").read_text(encoding="utf-8")

            for rendered in (index, article):
                self.assertIn('<a class="skip-link" href="#content">Skip to the writing</a>', rendered)
                self.assertIn('<main id="content">', rendered)
                self.assertIn('<meta name="description"', rendered)
                self.assertIn('<footer', rendered)
                self.assertNotIn("<time", rendered)
                self.assertNotIn("target=", rendered)
            self.assertIn('rel="stylesheet" href="assets/style.css"', index)
            self.assertIn('rel="stylesheet" href="../assets/style.css"', article)
            self.assertIn('aria-label="Journal entries"', index)
            self.assertIn('class="entry-shell"', article)
            self.assertIn("max-width: 42rem", css)
            self.assertIn(":focus-visible", css)
            self.assertIn("prefers-color-scheme: dark", css)
            self.assertIn("prefers-reduced-motion: reduce", css)
            self.assertNotIn("@import", css)
            self.assertNotIn("url(", css)

    def test_repository_contract_is_static_manual_and_public_only(self) -> None:
        root = Path(__file__).resolve().parents[1]
        readme = (root / "README.md").read_text(encoding="utf-8")
        publication = (root / "PUBLICATION.md").read_text(encoding="utf-8")
        workflow = (root / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")

        self.assertIn("No automatic ingestion", readme)
        self.assertIn("No analytics", readme)
        self.assertIn("Human privacy review", publication)
        self.assertIn("semantic anonymization cannot be automated", publication)
        self.assertIn("python3 -m unittest discover -s tests -v", workflow)
        self.assertIn("python3 -m scripts.build_site", workflow)
        self.assertIn("path: ./public", workflow)
        self.assertNotIn("  push:", workflow)
        self.assertIn("workflow_dispatch:", workflow)
        self.assertIn("permissions:\n      contents: read", workflow)
        self.assertIn("permissions:\n      pages: write\n      id-token: write", workflow)
        self.assertNotIn("uses: actions/checkout@v", workflow)
        self.assertNotIn("uses: actions/setup-python@v", workflow)
        self.assertNotIn("uses: actions/upload-pages-artifact@v", workflow)
        self.assertNotIn("uses: actions/deploy-pages@v", workflow)
        self.assertNotIn("cp CNAME", workflow)
        self.assertFalse((root / "public" / "CNAME").exists())
        self.assertFalse((root / "CNAME").exists())

    def test_rebuild_removes_withdrawn_public_entry(self) -> None:
        build_site = importlib.import_module("scripts.build_site")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entries = root / "entries"
            public = root / "public"
            entries.mkdir()
            source = entries / "withdrawn.md"
            source.write_text(
                """---
title: A withdrawn thought
slug: a-withdrawn-thought
summary: A temporary public thought.
status: reviewed
privacy: passed
---

# A withdrawn thought

This entry will be withdrawn.
""",
                encoding="utf-8",
            )
            build_in(root, build_site, entries, public)
            self.assertTrue((public / "a-withdrawn-thought" / "index.html").exists())

            source.unlink()
            build_in(root, build_site, entries, public)

            self.assertFalse((public / "a-withdrawn-thought").exists())
            self.assertNotIn("A withdrawn thought", (public / "index.html").read_text(encoding="utf-8"))

    def test_build_rejects_symlinked_entry_source(self) -> None:
        build_site = importlib.import_module("scripts.build_site")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entries = root / "entries"
            entries.mkdir()
            outside = root / "outside.md"
            outside.write_text(
                """---
title: A hidden source
slug: a-hidden-source
summary: A thought from elsewhere.
status: reviewed
privacy: passed
---

# A hidden source

This source must not cross the boundary.
""",
                encoding="utf-8",
            )
            (entries / "linked.md").symlink_to(outside)

            with self.assertRaisesRegex(ValueError, "symlink"):
                build_in(root, build_site, entries, root / "public")

    def test_build_rejects_duplicate_metadata_keys(self) -> None:
        build_site = importlib.import_module("scripts.build_site")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entries = root / "entries"
            entries.mkdir()
            (entries / "ambiguous.md").write_text(
                """---
title: A thought
title: A different thought
slug: a-thought
summary: An ambiguous entry.
status: reviewed
privacy: passed
---

# A thought

A paragraph.
""",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "duplicate frontmatter"):
                build_in(root, build_site, entries, root / "public")

    def test_build_rejects_duplicate_slugs(self) -> None:
        build_site = importlib.import_module("scripts.build_site")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entries = root / "entries"
            entries.mkdir()
            for name, title in (("one.md", "One thought"), ("two.md", "Another thought")):
                (entries / name).write_text(
                    f"""---
title: {title}
slug: shared-thought
summary: A distinct public thought.
status: reviewed
privacy: passed
---

# {title}

A paragraph.
""",
                    encoding="utf-8",
                )
            with self.assertRaisesRegex(ValueError, "duplicate slug"):
                build_in(root, build_site, entries, root / "public")

    def test_build_rejects_output_outside_entries_project_root(self) -> None:
        build_site = importlib.import_module("scripts.build_site")
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as elsewhere:
            root = Path(tmp)
            entries = root / "entries"
            entries.mkdir()
            with self.assertRaisesRegex(ValueError, "repository-owned"):
                build_site.build(entries, Path(elsewhere) / "public")

    def test_build_requires_one_matching_article_heading(self) -> None:
        build_site = importlib.import_module("scripts.build_site")
        invalid_bodies = ("No heading here.", "# Different title\n\nA paragraph.", "# A thought\n\n# A thought")
        for body in invalid_bodies:
            with self.subTest(body=body), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                entries = root / "entries"
                entries.mkdir()
                (entries / "invalid.md").write_text(
                    """---
title: A thought
slug: a-thought
summary: A public thought.
status: reviewed
privacy: passed
---

"""
                    + body
                    + "\n",
                    encoding="utf-8",
                )
                with self.assertRaisesRegex(ValueError, "heading"):
                    build_in(root, build_site, entries, root / "public")

    def test_build_rejects_external_sibling_pair_even_with_marker(self) -> None:
        build_site = importlib.import_module("scripts.build_site")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entries = root / "entries"
            public = root / "public"
            entries.mkdir()
            public.mkdir()
            (public / ".becoming-brain-output").write_text("generated\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "repository-owned"):
                build_site.build(entries, public)

    def test_build_rejects_forged_or_symlinked_output_marker(self) -> None:
        build_site = importlib.import_module("scripts.build_site")
        for marker_kind in ("forged", "symlink"):
            with self.subTest(marker_kind=marker_kind), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                entries = root / "entries"
                public = root / "public"
                entries.mkdir()
                public.mkdir()
                marker = public / ".becoming-brain-output"
                if marker_kind == "forged":
                    marker.write_text("not generated\n", encoding="utf-8")
                else:
                    outside = root / "outside-marker"
                    outside.write_text("generated\n", encoding="utf-8")
                    marker.symlink_to(outside)
                with self.assertRaisesRegex(ValueError, "marker"):
                    build_in(root, build_site, entries, public)


if __name__ == "__main__":
    unittest.main()
