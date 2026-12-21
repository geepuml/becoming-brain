import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import build_site


class PublicReleaseTests(unittest.TestCase):
    def test_release_month_only_on_reviewed_public_pages(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            source = root / 'entries'
            source.mkdir()
            text = "---\ntitle: Note\nslug: note\nsummary: A thought.\nstatus: reviewed\nprivacy: passed\n---\n\n# Note\n\nA thought.\n"
            (source / 'note.md').write_text(text)
            with patch.object(build_site, 'REPO_ROOT', root):
                out = root / 'public'
                build_site.build(source, out)
                self.assertNotIn('<time', (out/'note/index.html').read_text())
                with patch.object(build_site, 'PUBLIC_MONTHS', {'note':'2026-07'}, create=True):
                    build_site.build(source, out)
                    for page in (out/'index.html',out/'note/index.html'):
                        html = page.read_text()
                        self.assertEqual(html.count('<time datetime="2026-07">Published July 2026</time>'),1)
                        self.assertNotIn('2026-07-',html)
                    (source/'note.md').write_text(text+'\nOn April 9 in 2099.\n')
                    with self.assertRaisesRegex(ValueError, 'public-safety'):
                        build_site.build(source, out)

    def test_rejects_invalid_or_more_precise_public_dates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            source = root / 'entries'
            source.mkdir()
            (source/'note.md').write_text('---\ntitle: Note\nslug: note\nsummary: A thought.\nstatus: reviewed\nprivacy: passed\n---\n\n# Note\n')
            with patch.object(build_site, 'REPO_ROOT', root):
                for value in ('2026-13','2026-00','0000-01','2099-04-09','2099-04T10:00','2026-07<script>'):
                    with patch.object(build_site, 'PUBLIC_MONTHS', {'note':value}, create=True):
                        with self.assertRaises(ValueError):
                            build_site.build(source,root/'public')
