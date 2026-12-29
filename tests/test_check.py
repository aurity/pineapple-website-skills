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
        self.rows = report["findings"]
        self.page_checks = report["page_checks"]
        self.events = report["events"]
        self.collections = report["collections"]
        return {row["code"] for row in report["findings"]}

    def test_pineapple_section_check_is_opt_in(self):
        strip = '<div role="group" aria-label="Selected projects">Logos</div>'
        self.change("</main>", strip + "</main>")
        self.assertNotIn("editable-sections", self.findings("--strict", expected=0))
        self.assertIn("editable-sections", self.findings("--editable-sections", "--strict"))
        self.change(strip, '<!-- logos --><section aria-label="Selected projects">' + strip + '</section>')
        self.assertNotIn("editable-sections", self.findings("--editable-sections", "--strict", expected=0))

    def test_pineapple_nested_sections_and_loose_text(self):
        for content in ("Loose text", "<section><div><section>Nested</section></div></section>"):
            with self.subTest(content=content):
                self.change("</main>", content + "</main>")
                self.assertIn("editable-sections", self.findings("--editable-sections", expected=0))
                self.change(content + "</main>", "</main>")

    def test_pineapple_body_allows_skip_links_but_flags_stray_page_content(self):
        self.change("</main>", '</main><div role="group">Selected projects</div>')
        self.assertIn("editable-sections", self.findings("--editable-sections", "--strict"))
        self.change('<div role="group">Selected projects</div>', 'Loose text')
        self.assertIn("editable-sections", self.findings("--editable-sections", "--strict"))
        self.change("Loose text", '<!-- end --><template><div>Inert</div></template>')
        self.assertNotIn("editable-sections", self.findings("--editable-sections", "--strict", expected=0))

    @unittest.skipUnless(os.environ.get("RUN_BROWSER") == "1", "optional Chromium checks")
    def test_section_width_checks_the_canvas_even_when_main_is_narrow(self):
        self.change('<main id="main">', '<main id="main" class="wrap">')
        self.assertNotIn("section-width", self.findings("--browser", expected=0))
        self.assertIn("section-width", self.findings("--browser", "--editable-sections"))
        issues = [r for r in self.rows if r["code"] == "section-width"]
        self.assertEqual(len(issues), 6)
        self.assertTrue(all(r["level"] == "error" and r["file"] == "workshops/index.html" for r in issues))
        for section in ("#intro", "#sessions"):
            for width in (390, 1024, 1440):
                self.assertTrue(any(f"{section} at {width}px" in r["detail"] for r in issues))

    @unittest.skipUnless(os.environ.get("RUN_BROWSER") == "1", "optional Chromium checks")
    def test_section_width_handles_breakpoints_and_inner_gutters(self):
        self.change("</main>", '<section hidden style="width:70%">Hidden</section></main>')
        self.assertFalse(self.findings("--browser", "--editable-sections", "--strict", expected=0))
        self.change("</style>", "@media(max-width:420px){#sessions{margin-left:16px}}</style>")
        self.assertIn("section-width", self.findings("--browser", "--editable-sections"))
        issues = [r for r in self.rows if r["code"] == "section-width"]
        self.assertEqual(len(issues), 1)
        self.assertIn("#sessions at 390px spans 16–390px", issues[0]["detail"])

    def test_migration_requires_browser_url_resolution(self):
        result = subprocess.run([sys.executable, str(SCRIPT), str(self.site), "--source-host", "old.example"],
                                capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 2)
        self.assertIn("--browser", result.stderr)

    @unittest.skipUnless(os.environ.get("RUN_BROWSER") == "1", "optional Chromium checks")
    def test_migration_rejects_invalid_browser_hostname(self):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), str(self.site), "--browser", "--source-host", "999.999.999.999"],
            capture_output=True, text=True, check=False, timeout=60,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("Invalid --source-host", result.stderr)

    @unittest.skipUnless(os.environ.get("RUN_BROWSER") == "1", "optional Chromium checks")
    def test_migration_host_checks_navigation_only(self):
        flags = ("--browser", "--source-host", "OLD.example", "--source-host", "www.old.example")
        self.change("</main>", """
          <a href="/?next=old.example">Home</a><a href="mailto:a@old.example">Email</a>
          <a href="https://old.example.other/">External</a><img alt="Logo" src="https://old.example/a.jpg">
          </main>""")
        self.assertNotIn("source-host", self.findings(*flags, expected=0))
        for href in ("//old.example/a", "http://www.old.example:80/", "https://OLD.example./?q=private",
                     "https:///old.example/work", "https://faß.de/"):
            with self.subTest(href=href):
                self.change("</main>", f'<a href="{href}">Archive</a></main>')
                self.assertIn("source-host", self.findings(*flags, "--source-host", "xn--fa-hia.de"))
                self.change(f'<a href="{href}">Archive</a>', "")

    @unittest.skipUnless(os.environ.get("RUN_BROWSER") == "1", "optional Chromium checks")
    def test_migration_malformed_url_and_svg(self):
        self.change("</main>", """
        <a href="https://old.example:bad/">Broken</a>
        <svg xmlns:xlink="http://www.w3.org/1999/xlink"><a xlink:href="//old.example/"><text>Logo</text></a></svg>
        </main>""")
        codes = self.findings("--browser", "--source-host", "old.example")
        self.assertTrue({"invalid-url", "source-host"} <= codes)
        self.assertNotIn("render", codes)

    @unittest.skipUnless(os.environ.get("RUN_BROWSER") == "1", "optional Chromium checks")
    def test_migration_collection_navigation(self):
        guide = ROOT / "skills/website-html-authoring/references/pineapple-cms.md"
        posts = guide.read_text().split("```html")[1].split("```")[0]
        image_map = '<map name="fallback"><area href="//old.example/work" alt="Work"></map>'
        self.change("</main>", posts.replace("No posts yet.", image_map) + "</main>")
        self.assertIn("source-host", self.findings("--browser", "--source-host", "old.example"))
        self.change(image_map, '<a href="#contact">Contact</a>')
        self.change("<head>", '<head><base href="https://old.example/"><base href="/">')
        self.assertIn("source-host", self.findings("--browser", "--source-host", "old.example"))

    def test_invalid_loader_url_reports_a_finding(self):
        self.change("</head>", '<script src="https://[bad/webfont.js"></script></head>')
        self.assertIn("invalid-url", self.findings())

    def test_theme_families_need_no_files(self):
        self.change("</style>", ":root{--font-heading:Manrope, sans-serif;--font-body:'DM Sans', sans-serif} /* @font-face {} */</style>")
        self.assertNotIn("font-source", self.findings("--strict", expected=0))
        (self.site / "unused.WOFF2").write_bytes(b"sample")
        self.assertIn("font-asset", self.findings(expected=0))

    def test_font_delivery_review(self):
        original = self.inner.read_text()
        for loader in (
            '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Manrope">',
            '<link rel="preload" as="font" href="https://fonts.example/test.woff2">',
            '<script src="https://ajax.googleapis.com/ajax/libs/webfont/1/webfont.js"></script>',
            '<script>WebFont.load({})</script>',
            '<script>new FontFace("Manrope", "url(test.woff2)")</script>',
            '<style>@font-face{font-family:Manrope;src:local(Manrope)}</style>',
            '<style>@import "https://fonts.googleapis.com/css2?family=Manrope";</style>',
        ):
            with self.subTest(loader=loader):
                self.inner.write_text(original)
                self.change("</head>", loader + "</head>")
                self.assertIn("font-source", self.findings(expected=0))

    def test_embedded_woff2_review(self):
        self.change("</style>", "/* @font-face{src:url(data:font/woff2;base64,d09GMg==)} */</style>")
        self.assertNotIn("embedded-font", self.findings("--strict", expected=0))
        self.change("</style>", "@font-face{font-family:Demo;src:url(data:font/woff2;base64,d09GMg==)}</style>")
        self.assertIn("embedded-font", self.findings(expected=0))

    def test_prepare_cms_example(self):
        self.site = self.site.parent / "cms"
        subprocess.run([sys.executable, str(ROOT / "examples/build.py"), "--cms", str(self.site)], check=True)
        planned = {"pages", "posts", "products", "testimonials"}
        flags = [f"--expect-collection={source}" for source in planned]
        self.assertFalse(self.findings("--strict", *flags, expected=0))
        self.assertEqual(len(self.collections), 4)
        self.assertEqual({row["source"] for row in self.collections}, planned)
        for row in self.collections:
            self.assertEqual(row["file"], "index.html")
            self.assertEqual(row["mode"], "automatic")
            self.assertEqual(row["limit"], 2 if row["source"] == "posts" else 3)

    def test_cms_picks_and_explicit_empty_selection(self):
        guide = ROOT / "skills/website-html-authoring/references/pineapple-cms.md"
        posts = guide.read_text().split("```html")[1].split("```")[0]
        ordered = posts.replace("<div ", '<div data-pb-ids="private_2, private-1" ')
        empty = posts.replace("<div ", '<div data-pb-ids="" ')
        self.change("</main>", ordered + empty + posts + "</main>")
        self.assertFalse(self.findings("--strict", "--expect-collection", "posts", expected=0))
        self.assertEqual(
            [(r["mode"], r["selected"]) for r in self.collections],
            [("hand-picked", 2), ("hand-picked", 0), ("automatic", 0)],
        )
        self.assertNotIn("private", json.dumps(self.collections))

    def test_cms_missing_and_draft_only(self):
        self.change("</main>", """
            <!-- <div data-pb-collection="pages"></div> -->
            <section data-pb-draft data-pb-collection="pages">
              <template data-pb-item><span data-pb-text="title"></span></template>
            </section></main>""")
        self.assertTrue({"missing-collection", "cms-draft"} <= self.findings("--expect-collection", "pages"))
        self.assertEqual(self.collections, [])

    def test_cms_bad_templates(self):
        self.change("</main>", """
            <div data-pb-collection="users"><div><template data-pb-item></template></div></div>
            <div data-pb-collection="pages">
              <template data-pb-item><span>Static</span></template>
              <template data-pb-empty><div></div><div></div></template>
            </div>
            <div data-pb-collection="posts"><template data-pb-item><p>Static</p></template></div>
            <div data-pb-collection="products">
              <template data-pb-item><div data-pb-collection="posts"></div></template>
            </div>
            <p data-pb-text="title"></p></main>""")
        self.assertTrue({"cms-source", "cms-template", "cms-root", "cms-static", "cms-nested", "cms-orphan"} <= self.findings())

    def test_cms_rejects_lost_bindings_and_checks_template_assets(self):
        self.change("</main>", """
            <div data-pb-collection="posts" data-pb-limit="13" data-pb-ids="a,a,bad id">
              <template data-pb-item>
                <article>
                  <p data-pb-text="price"><a data-pb-href="link">Read</a></p>
                  <span data-pb-src="image"></span>
                  <script>void 0</script>
                  <form data-pb-form="contact"></form>
                </article>
              </template>
              <template data-pb-empty><div><img src="missing.png"><span data-pb-text="title"></span></div></template>
            </div></main>""")
        self.assertTrue({
            "cms-limit", "cms-ids", "cms-text", "cms-overwrite", "cms-link", "cms-image",
            "cms-active", "cms-form", "cms-binding", "missing-asset",
        } <= self.findings())

    def test_cms_picture_sources_follow_the_record_image(self):
        self.change("</main>", """
            <div data-pb-collection="products">
              <template data-pb-item>
                <picture><source srcset="placeholder.jpg"><img data-pb-src="image"></picture>
              </template>
            </div></main>""")
        self.assertFalse(self.findings("--strict", expected=0))
        self.change('data-pb-src="image"', 'src="/images/studio.png"')
        self.assertIn("missing-asset", self.findings())

    def test_cms_unclosed_or_duplicate_templates(self):
        self.change("</main>", """
            <div data-pb-collection="pages">
              <template data-pb-item><span data-pb-text="title"></span></template>
              <template data-pb-item><span data-pb-text="title"></span>
            </div></main>""")
        self.assertTrue({"cms-unclosed", "cms-template"} <= self.findings())

    def test_cms_per_page_and_per_list_limits(self):
        def selected(start, count, source="pages"):
            ids = ",".join(str(i) for i in range(start, start + count))
            return (
                f'<div data-pb-collection="{source}" data-pb-ids="{ids}" data-pb-limit="12">'
                '<template data-pb-item><span data-pb-text="title"></span></template></div>'
            )

        self.change("</main>", "".join(selected(i, 12) for i in range(0, 48, 12)) + selected(0, 12) + selected(48, 12, "posts") + "</main>")
        self.assertFalse(self.findings("--strict", expected=0))
        self.change("</main>", selected(48, 1) + selected(0, 13, "posts") + "</main>")
        self.assertTrue({"cms-budget", "cms-ids"} <= self.findings())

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

    def test_page_checks_keep_metadata_and_contact_names_separate_by_route(self):
        self.change("</head>", '<meta name="robots" content="noindex,follow">'
                    '<meta name="private-token" content="not-for-report"></head>')
        self.change("</main>", '''<form data-pb-form="contact" name="enquiry" method="post">
            <label>Email<input type="email" name="email" value="user@example.org" required></label>
            <button type="submit">Send</button></form></main>''')
        self.assertIn("contact-delivery", self.findings(expected=0))
        pages = {row["route"]: row for row in self.page_checks}
        self.assertEqual(set(pages), {"/", "/workshops/"})
        self.assertEqual(pages["/"]["contact_forms"], [])
        page = pages["/workshops/"]
        self.assertEqual(page["contact_forms"], ["enquiry"])
        self.assertEqual(page["title"], "Weekend print workshops | Foldroom")
        self.assertEqual(page["description"], page["og:description"])
        self.assertEqual(page["canonical"], "https://foldroom.example/workshops/")
        self.assertEqual(page["robots"], "noindex,follow")
        self.assertEqual(page["og:image"], "https://foldroom.example/images/sessions.png")
        self.assertNotIn("user@example.org", str(page))
        self.assertNotIn("not-for-report", str(page))

    def test_identical_share_images_with_different_names_need_review(self):
        images = self.site / "images"
        (images / "sessions.png").write_bytes((images / "studio.png").read_bytes())
        self.assertIn("reused-share-image", self.findings(expected=0))
        self.assertCountEqual(
            [f["file"] for f in self.rows if f["code"] == "reused-share-image"],
            ["index.html", "workshops/index.html"],
        )

    def test_repeated_hosted_share_image_keeps_distinct_query_variants(self):
        url = "https://media.example/card.png?topic=print"
        home = self.site / "index.html"
        home.write_text(home.read_text().replace("https://foldroom.example/images/studio.png", url))
        self.change("https://foldroom.example/images/sessions.png", url + "#preview")
        self.assertIn("reused-share-image", self.findings(expected=0))
        self.change("topic=print", "topic=paper")
        self.assertNotIn("reused-share-image", self.findings(expected=0))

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
    def test_responsive_transition_at_rest(self):
        css = "@media(min-width:800px){.btn{border-radius:30px}}"
        self.change("</style>", "@keyframes enter{from{color:lime}}main{animation:enter auto;animation-timeline:view()}.btn{animation:enter 30s;transition:border-radius 10s}" + css + "</style>")
        home = self.site / "index.html"
        home.write_text(home.read_text().replace("</style>", css + "</style>"))
        self.assertNotIn("button-drift", self.findings("--browser", expected=0))

    @unittest.skipUnless(os.environ.get("RUN_BROWSER") == "1", "optional Chromium checks")
    def test_named_native_buttons(self):
        home = self.site / "index.html"
        action = '<button type="button" class="signup">Join</button>'
        home.write_text(home.read_text().replace("</main>", action + "</main>"))
        self.change("</main>", action.replace('type=', 'style="padding:20px" type=') + "</main>")
        self.assertIn("button-drift", self.findings("--browser", expected=0))

    @unittest.skipUnless(os.environ.get("RUN_BROWSER") == "1", "optional Chromium checks")
    def test_button_variants_at_matching_widths(self):
        self.change("</style>", "@media(max-width:420px){.btn{border-radius:32px}}</style>")
        self.assertIn("button-drift", self.findings("--browser", expected=0))
        self.change('class="btn"', 'class="btn btn-featured"')
        self.assertNotIn("button-drift", self.findings("--browser", expected=0))

    @unittest.skipUnless(os.environ.get("RUN_BROWSER") == "1", "optional Chromium checks")
    def test_button_geometry_and_hidden_duplicates(self):
        self.change("</main>", '<svg width="80" height="40"><a href="/"><text y="20">Back</text></a></svg></main>')
        self.change("</main>", '<button type="button" class="btn" style="padding:0"><svg><title>Next</title></svg></button></main>')
        self.change("</main>", '<div style="opacity:0"><a href="/" class="btn" style="padding:0">Copy</a></div></main>')
        self.assertNotIn("button-drift", self.findings("--browser", expected=0))
        for css in [
            "height:96px", "font-style:italic", "text-decoration:underline", "width:100%", "max-width:230px", "box-sizing:content-box", "display:inline", "align-items:flex-start", "gap:5px", "border-bottom:12px solid blue", "letter-spacing:5px",
            "text-transform:uppercase", "background-image:linear-gradient(red,blue)",
        ]:
            with self.subTest(css=css):
                rule = ".btn{" + css + "}</style>"
                self.change("</style>", rule)
                self.assertIn("button-drift", self.findings("--browser", expected=0))
                self.change(rule, "</style>")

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
