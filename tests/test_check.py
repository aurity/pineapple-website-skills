"""Run python3 -m unittest discover -s tests from the repository root."""

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "website-html-preflight" / "scripts" / "check_site.py"
EXAMPLE = ROOT / "examples" / "foldroom"


class ExportChecks(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.site = Path(temp.name) / "copy"
        copytree(EXAMPLE, self.site)
        self.inner = self.site / "workshops" / "index.html"

    def change(self, old, new):
        source = self.inner.read_text(encoding="utf-8")
        self.assertIn(old, source)
        self.inner.write_text(source.replace(old, new), encoding="utf-8")

    def findings(self, *flags, expected=1):
        result = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                str(self.site),
                "--origin",
                "https://foldroom.example",
                "--json",
                *flags,
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
        self.assertEqual(result.returncode, expected, result.stderr + result.stdout[:600])
        report = json.loads(result.stdout)
        self.assertEqual(report["pages"], 2)
        self.events = report["events"]
        return {row["code"] for row in report["findings"]}

    def test_documented_contact_form(self):
        guide = ROOT / "skills/website-html-authoring/references/components.md"
        example = guide.read_text().split("## Pineapple contact forms")[1].split("```html")[1].split("```")[0]
        self.change("</main>", example + "</main>")
        self.assertEqual(self.findings(expected=0), {"contact-delivery"})
        self.change('method="post"', 'action="/elsewhere"')
        self.change('type="email"', 'type="password"')
        self.change('type="submit"', 'type="button"')
        self.assertTrue({"contact-target", "contact-fields", "contact-email", "contact-submit"} <= self.findings())

    def test_contact_fields_match_the_destination(self):
        self.change("</main>", """
          <form data-pb-form="contact" method="post">
            <input type="email" name="email" required>
            <input name="email" disabled>
            <button type="submit">Send</button>
          </form></main>""")
        self.assertEqual(self.findings(expected=0), {"contact-delivery"})
        self.change('name="email" disabled', 'name="card" autocomplete="billing cc-number"')
        self.assertIn("contact-fields", self.findings())
        self.change('name="card" autocomplete="billing cc-number"', 'name="constructor"')
        self.assertIn("contact-fields", self.findings())
        self.change('name="constructor"', 'name="note" readonly')
        self.assertIn("contact-fields", self.findings())

    def test_video_controls(self):
        self.change("</main>", '<video controls src="https://media.example.org/tour.mp4"></video></main>')
        self.assertEqual(self.findings(expected=0), {"external"})
        self.change("<video controls", "<video")
        self.assertIn("video-controls", self.findings())
        self.change("<video ", "<video autoplay ")
        self.assertIn("video-autoplay", self.findings())
        self.change("<video autoplay", "<video autoplay muted playsinline controls")
        self.assertEqual(self.findings(expected=0), {"external"})

    def test_map_link(self):
        self.change(
            "</main>",
            '<a data-pb-map="Bristol" data-zoom="0" '
            'href="https://www.google.com/maps/search/?api=1&amp;query=Bristol">Bristol</a></main>',
        )
        self.assertEqual(self.findings(expected=0), {"external"})
        self.change('data-zoom="0"', 'data-zoom="22" data-map-type="invalid"')
        self.change('query=Bristol', 'query=Paris&amp;key=unsafe')
        self.assertTrue({"map-link", "map-type", "map-size", "map-key"} <= self.findings())

    def test_map_invalid_link_and_label(self):
        self.change("</main>", '<a data-pb-map="Oslo" href="https://[broken"></a></main>')
        self.assertTrue({"map-link", "map-label", "invalid-url"} <= self.findings())

    def test_clean_export(self):
        self.assertFalse(self.findings("--strict", expected=0))

    def test_tracking_and_embed_review(self):
        self.findings("--strict", expected=0)
        self.assertCountEqual(
            [event["event"] for event in self.events],
            ["explore_workshops", "compare_sessions", "email_studio", "email_studio"],
        )
        self.change('data-umami-event="email_studio"', 'data-umami-event="different"')
        self.change("</main>", """
            <form data-umami-event="submitted"><button type="submit" data-umami-event="submit">Send</button></form>
            <a href="/" data-umami-event="user@example.org" data-umami-event-email="personal">Home</a>
            <div data-pb-embed="&lt;script&gt;widget()&lt;/script&gt;" data-pb-height="0"></div></main>""")
        self.assertTrue({"shared-footer", "event-target", "event-intent", "event-data", "event-name",
                         "embed-review", "embed-height", "embed-title"} <= self.findings())
        self.assertNotIn("user@example.org", str(self.events))

    def test_required_clicks_match_case_and_literal_plus(self):
        self.change('data-umami-event="compare_sessions"', 'data-umami-event="AI+Generation"')
        self.assertFalse(self.findings("--strict", "--expect-event", "AI+Generation",
                                      "--expect-event", "email_studio", expected=0))
        self.assertIn("missing-event", self.findings("--expect-event", "AI Generation"))
        self.change("</main>", '<section data-pb-draft><a href="/" data-umami-event="draft">Home</a></section>'
                    '<button disabled type="button" data-umami-event="off">Later</button></main>')
        self.assertTrue({"missing-event", "event-draft", "event-disabled"} <= self.findings("--expect-event", "draft"))
        self.assertFalse({"draft", "off"}.intersection(row["event"] for row in self.events))

    def test_trailing_space_cannot_satisfy_an_exact_runtime_event_name(self):
        self.change('data-umami-event="compare_sessions"', 'data-umami-event="compare_sessions "')
        codes = self.findings("--expect-event", "compare_sessions ", "--expect-event", "compare_sessions")
        self.assertTrue({"event-whitespace", "missing-event"} <= codes)
        self.assertFalse(any(row["event"].startswith("compare_sessions") for row in self.events))

    def test_ambiguous_or_removed_controls_cannot_satisfy_required_events(self):
        self.change(
            "</main>",
            '<a href="/" data-umami-event="first" DATA-UMAMI-EVENT="last">Home</a>'
            '<div data-pb-frame-only><button type="button" data-umami-event="removed">Menu</button></div></main>',
        )
        codes = self.findings("--expect-event", "last", "--expect-event", "removed")
        self.assertTrue({"event-duplicate", "event-removed", "missing-event"} <= codes)
        self.assertFalse({"first", "last", "removed"}.intersection(row["event"] for row in self.events))

    def test_detects_duplicate_tracker_without_running_it(self):
        self.change("</main>", '<script data-website-id="old" src="https://analytics.pineapplebuilder.com/script.js"></script></main>')
        self.assertIn("duplicate-tracker", self.findings(expected=0))

    def test_missing_metadata_and_media(self):
        self.change('name="description"', 'name="removed"')
        self.change('alt="A geometric', 'data-old="A geometric')
        (self.site / "images" / "sessions.png").unlink()
        self.assertTrue({"metadata", "missing-asset", "missing-share", "alt"} <= self.findings())

    def test_shared_links_and_nested_paths(self):
        self.change('href="/">Studio', 'href="../other/">Home')
        self.change('href="#sessions"', 'href="../#absent"')
        self.assertTrue({"shared-header", "missing-link", "fragment"} <= self.findings())

    def test_no_false_positive_for_local_fragments_or_data_images(self):
        self.change(
            "</main>",
            '<img src="data:image/png;base64,AA==" width="1" height="1" alt="" srcset="data:image/png;base64,AA== 1x, ../images/studio.png 2x"></main>',
        )
        self.assertFalse(self.findings("--strict", expected=0))
        self.change("../images/studio.png 2x", "../images/missing.png 2x")
        self.assertIn("missing-asset", self.findings())

    def test_dependency_and_semantics_review(self):
        self.change(
            "</main>",
            "<form><button>Join</button></form><iframe></iframe><script>void 0</script></main>",
        )
        self.assertTrue({"integration", "script", "button-type"} <= self.findings(expected=0))
        self.assertIn("integration", self.findings("--strict"))
        self.change("Join</button>", '<a href="/">Join</a></button>')
        self.assertIn("nested-control", self.findings())

    def test_broken_css_url_and_duplicate_id(self):
        self.change("</style>", '.test { background: url("../images/missing.webp") }</style>')
        self.change("</main>", '<p id="main">Two</p></main>')
        self.assertTrue({"duplicate-id", "missing-asset"} <= self.findings())

    def test_duplicate_basename_and_ignored_symlink(self):
        (self.site / "studio.png").write_bytes(b"test")
        self.change("</main>", '<img src="/studio.png" width="1" height="1" alt=""></main>')
        self.assertIn("media-name", self.findings(expected=0))
        (self.site / "studio.png").unlink()
        (self.site / "studio.png").symlink_to(EXAMPLE / "images" / "studio.png")
        self.assertIn("missing-asset", self.findings())

    def test_duplicate_metadata_and_missing_social_image(self):
        self.change("Weekend print workshops | Foldroom", "Foldroom | A print studio in Bristol")
        self.change(
            "https://foldroom.example/images/sessions.png", "https://foldroom.example/workshops/"
        )
        self.assertTrue({"duplicate-title", "invalid-media"} <= self.findings())

    def test_extra_shades_are_a_review_item(self):
        shades = "".join(f".test{i}{{color:#{i:06x}}}" for i in range(15))
        self.change("</style>", shades + "</style>")
        self.assertIn("color-inventory", self.findings(expected=0))

    @unittest.skipUnless(os.environ.get("RUN_BROWSER") == "1", "optional Chromium checks")
    def test_script_free_rendering(self):
        self.assertFalse(self.findings("--browser", "--strict", expected=0))
        self.change("--primary: #b4391b", "--primary: #123456")
        self.change("</body>", "<script>document.body.remove()</script></body>")
        self.change(
            "</style>",
            "@media(max-width:420px){main{min-width:700px}}h1{font-size:30px}</style>",
        )
        findings = self.findings("--browser")
        self.assertTrue({"script", "overflow", "palette-drift", "type-drift"} <= findings)
        self.assertNotIn("empty", findings)


if __name__ == "__main__":
    unittest.main()
