"""Exercise the actual guide fragments as a complete portable export."""

import json
import re
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1] / "skills"
SCRIPT = ROOT / "website-html-preflight/scripts/check_site.py"
GUIDE = ROOT / "website-html-authoring/references/cms-templates.md"


class TemplateChecks(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.site = Path(temp.name)
        project, item, category, home = re.findall(r"```html\n(.*?)\n```", GUIDE.read_text(), re.S)
        project = project.replace("gate.jpg", "studio.png")
        self.write("", "<body><main><section><h1>Work</h1></section></main></body>")
        self.write("work/project-layout", project)
        self.write("work/category-layout", category)
        self.project = project.replace(project.splitlines()[0], item)
        self.category = category.replace(category.splitlines()[0], home)
        self.write("work/gates/garden-gate", self.project)
        self.write("work/gates", self.category)
        (self.site / "images").mkdir()
        sample = ROOT.parent / "examples/foldroom/images/studio.png"
        (self.site / "images/studio.png").write_bytes(sample.read_bytes())

    def write(self, path, body):
        folder = self.site / path
        folder.mkdir(parents=True, exist_ok=True)
        page = (f'<!doctype html><html lang="en"><head><title>{path or "Work"}</title>'
                f'<meta name="description" content="Overview of {path or "Work"}">'
                f'<meta name="viewport" content="width=device-width, initial-scale=1"></head>{body}</html>')
        (folder / "index.html").write_text(page)

    def check(self, *flags, expected=0, complete=True):
        layouts = ["--expect-template", "/work/project-layout", "--expect-template", "/work/category-layout"]
        run = subprocess.run(
            [sys.executable, SCRIPT, self.site, "--json", "--expect-collection", "pages",
             *(layouts if complete else []), *flags],
            capture_output=True, text=True, timeout=15,
        )
        self.assertEqual(run.returncode, expected, run.stderr + run.stdout[:1500])
        self.report = json.loads(run.stdout)
        return {row["code"] for row in self.report["findings"]}

    def test_guide(self):
        self.write("work/railings", self.category.replace(">Gates<", ">Railings<").replace('="Gates"', '="Railings"'))
        self.write("work/railings/balcony", self.project.replace(">Gates<", ">Railings<"))
        codes = self.check("--editable-sections")
        self.assertNotIn("editable-sections", codes)
        self.assertFalse([code for code in codes if code.startswith("cms-")])
        self.assertEqual({path: row["items"] for path, row in self.report["templates"].items()},
                         {"/work/project-layout": 2, "/work/category-layout": 2})
        self.assertEqual(len(self.report["collections"]), 3)
        for row in self.report["collections"]:
            self.assertEqual(row["template"], "/work/project-layout")
            self.assertIsNone(row["limit"])
            self.assertEqual(row["pageSize"], 12)

    def test_wrong_template_and_stale_id(self):
        self.write("work/gates/garden-gate", self.project.replace(
            'data-pb-model="Projects"', 'data-pb-model="Other" data-pb-template-id="private-id"'
        ).replace('data-pb-field="Summary"', 'data-pb-field="Missing"'))
        codes = self.check("--expect-template", "/missing", expected=1)
        self.assertTrue({"missing-template", "cms-model", "cms-schema", "cms-id", "cms-part"} <= codes)
        self.assertNotIn("private-id", json.dumps(self.report))

    def test_broken_filter_and_wrong_card_target(self):
        self.write("work/gates", self.category.replace("project-layout", "other").replace(">Gates<", ">Doors<"))
        codes = self.check(expected=1)
        self.assertTrue({"cms-choice", "cms-list-binding", "cms-filter", "cms-list-path"} <= codes)

    def test_broken_item_path_and_invalid_layout(self):
        self.write("work/gates/garden-gate", self.project.replace("project-layout", "other"))
        self.write("work/gates", self.category.replace("<body ", "<body data-pb-cms-layout "))
        self.assertTrue({"cms-layout", "cms-item-path"} <= self.check(expected=1))

    def test_conflicting_scopes_and_invalid_fields(self):
        self.write("work/gates", self.category.replace('data-pb-page-size="12"',
                   'data-pb-page-size="3" data-pb-folder="/work"').replace("Handmade gates", "<b>Gates</b>"))
        self.assertTrue({"cms-pagination", "cms-scope", "cms-leaf"} <= self.check(expected=1))

    def test_partial_export_and_ambiguous_destination(self):
        self.write("work/second", self.category)
        self.write("work/second/child", "<body><main><h1>Another project</h1></main></body>")
        (self.site / "work/project-layout/index.html").unlink()
        codes = self.check(complete=False)
        self.assertTrue({"cms-ambiguous", "cms-list-path", "cms-item-path"} <= codes)
        self.assertIn("missing-template", self.check(expected=1))

    def test_folder_pagination_and_fixed_limit(self):
        self.write("", """<body><main><h1>Guide</h1>
            <section data-pb-collection="pages" data-pb-folder="/guide" data-pb-page-size="6">
              <template data-pb-item><a data-pb-href="url" data-pb-text="title"></a></template>
            </section>
            <section data-pb-collection="pages" data-pb-template-path="/work/project-layout" data-pb-limit="4">
              <template data-pb-item><a data-pb-href="url" data-pb-text="title"></a></template>
            </section></main></body>""")
        self.check()
        folder, fixed = self.report["collections"][:2]
        self.assertEqual((folder["folder"], folder["pageSize"], folder["limit"]), ("/guide", 6, None))
        self.assertEqual(fixed["limit"], 4)
        self.assertNotIn("pageSize", fixed)

    def test_import_routes_keep_flat_extensions_and_nested_indexes(self):
        # The ZIP importer preserves a flat filename, including its extension.
        (self.site / "work/project-layout/index.html").rename(self.site / "work/project-layout.html")
        codes = self.check(expected=1)
        self.assertTrue({"missing-template", "cms-item-path", "cms-list-path"} <= codes)
        self.assertIn("/work/project-layout.html", self.report["templates"])
        self.write("work/category-layout/child", "<body><main><h1>Notes</h1></main></body>")
        self.check(expected=1)
        self.assertIn("/work/category-layout/index", self.report["templates"])

    def test_missing_category_home_for_automatic_placement(self):
        self.write("work/railings", self.category.replace("Gates", "Railings"))
        self.assertIn("cms-folder-home", self.check())

    def test_duplicate_keys_and_malformed_paths(self):
        self.write("work/gates/garden-gate", self.project.replace(
            'data-pb-template-path=', 'data-pb-template-path="/wrong" data-pb-template-path='))
        self.write("", """<body><main><h1>Guides</h1>
            <section data-pb-collection="pages" data-pb-folder="/guide?bad">
              <template data-pb-item><a data-pb-href="url" data-pb-text="title"></a></template>
            </section></main></body>""")
        self.assertTrue({"cms-folder", "cms-duplicate"} <= self.check(expected=1))

    def test_draft_list_path_is_checked_without_counting_it_as_public(self):
        self.write("", """<body><main><h1>Catalogue</h1>
            <section data-pb-draft data-pb-collection="pages" data-pb-template-path="/unknown">
              <template data-pb-item><a data-pb-href="url" data-pb-text="title"></a></template>
            </section></main></body>""")
        self.assertTrue({"cms-draft", "cms-list-path"} <= self.check(expected=1))
        self.assertEqual(len(self.report["collections"]), 2)

    def test_duplicate_list_target(self):
        self.write("work/gates", self.category.replace(
            'data-pb-collection="pages"', 'data-pb-collection="pages" data-pb-template-path="/wrong"'))
        self.assertIn("cms-duplicate", self.check(expected=1))

    def test_category_input_matches_dashboard_inference(self):
        layout = self.site / "work/project-layout/index.html"
        source = layout.read_text()
        for mode in ("", 'data-pb-input="text"', 'data-pb-input="tags"'):
            layout.write_text(source.replace('data-pb-input="tags"', mode))
            self.assertNotIn("cms-tags", self.check())
        layout.write_text(source.replace('data-pb-input="tags"', 'data-pb-input="paragraph"'))
        self.assertIn("cms-tags", self.check())

    def test_skipped_site_route_cannot_supply_a_layout(self):
        (self.site / "work/project-layout/index.html").rename(self.site / "404.html")
        codes = self.check(expected=1)
        self.assertIn("missing-template", codes)
        self.assertNotIn("/404.html", self.report["templates"])

    def test_missing_choice_only_warns_for_complete_export(self):
        self.assertIn("cms-missing-home", self.check())
        self.assertNotIn("cms-missing-home", self.check(complete=False))

    def test_fixed_category_requires_a_card_category(self):
        self.write("", """<body><main><h1>Gates</h1>
            <section data-pb-collection="pages" data-pb-template-path="/simple" data-pb-category="Gates">
              <template data-pb-item><a data-pb-href="url" data-pb-text="title"></a></template>
            </section></main></body>""")
        simple = '<body data-pb-cms-layout data-pb-model="Simple"><main><h1 data-pb-field="Title">Work</h1></main></body>'
        self.write("simple", simple)
        self.assertIn("cms-tags", self.check())
        self.write("simple", simple.replace("</main>", '<p data-pb-field="Tags">Gates</p></main>'))
        self.assertNotIn("cms-tags", self.check())

    def test_skipped_routes_do_not_satisfy_expected_collection(self):
        self.write("sitemap", """<body><main><h1>Posts</h1><section data-pb-collection="posts">
            <template data-pb-item><a data-pb-href="url" data-pb-text="title"></a></template>
            </section></main></body>""")
        self.assertIn("missing-collection", self.check("--expect-collection", "posts", expected=1))
        self.assertNotIn("posts", {row["source"] for row in self.report["collections"]})

    def test_saved_paths_must_be_unique_across_all_pages(self):
        self.write("work/index", "<body><main><h1>Another home</h1></main></body>")
        self.write("work", "<body><main><h1>Overview</h1></main></body>")
        self.assertIn("cms-route", self.check(expected=1))

    def test_duplicate_bindings_must_agree(self):
        repeat = '<span data-pb-field="Project name">Garden gate</span>'
        self.write("work/gates/garden-gate", self.project.replace("</main>", repeat + "</main>"))
        self.assertNotIn("cms-value", self.check())
        self.write("work/gates/garden-gate", self.project.replace(
            "</main>", repeat.replace("Garden gate", "Sample name") + "</main>"))
        self.assertIn("cms-value", self.check(expected=1))

    def test_repeated_images_keep_the_same_alt_text(self):
        image = '<img data-pb-field="Cover" src="/images/studio.png" width="100" height="100" alt="Gate">'
        self.write("work/gates/garden-gate", self.project.replace(
            "</main>", image + image.replace('alt="Gate"', 'alt="Sample"') + "</main>"))
        self.assertIn("cms-value", self.check(expected=1))

    def test_project_tags_use_linked_choices_only_on_complete_exports(self):
        path = "work/gates/garden-gate"
        self.write(path, self.project.replace(">Gates<", ">Gates, Gtaes<"))
        self.assertIn("cms-unknown-tag", self.check())
        self.assertNotIn("cms-unknown-tag", self.check(complete=False))
        self.write(path, self.project.replace(">Gates<", ">GATES, railings<"))
        self.assertNotIn("cms-unknown-tag", self.check())
        self.write(path, self.project.replace(">Gates<", ">Bespoke<"))
        for file in ("work/category-layout", "work/gates"):
            page = self.site / file / "index.html"
            page.write_text(page.read_text().replace('data-pb-category-field="Project category"', ""))
        self.assertNotIn("cms-unknown-tag", self.check())

    def test_empty_choice_cannot_route_new_items(self):
        self.write("work/gates", self.category.replace(">Gates<", "><").replace('="Gates"', '=""'))
        self.assertIn("cms-choice", self.check(expected=1))

    def test_hidden_list_cannot_satisfy_category_binding(self):
        self.write("work/gates", self.category.replace('<section id="projects"', '<section data-pb-draft id="projects"'))
        codes = self.check(expected=1)
        self.assertTrue({"cms-draft", "cms-list-binding", "cms-missing-home"} <= codes)

    def test_optional_end_tags_on_text_fields(self):
        for route in ("work/category-layout", "work/gates"):
            file = self.site / route / "index.html"
            file.write_text(file.read_text().replace("<span ", "<p ").replace("</span>", "").replace("</p>", ""))
        self.assertNotIn("cms-filter", self.check())
        for route in ("work/project-layout", "work/gates/garden-gate"):
            file = self.site / route / "index.html"
            file.write_text(file.read_text().replace("</dt>", "").replace("</dd>", "").replace(
                "</main>", '<ul><li data-pb-field="A">First<li data-pb-field="B">Second</ul></main>'))
        self.assertNotIn("cms-leaf", self.check())

    def test_fixed_category_uses_controlled_options(self):
        for value in ("Gtaes", "GATES", ""):
            self.write("", f"""<body><main><h1>Collection</h1>
                <section data-pb-collection="pages" data-pb-template-path="/work/project-layout" data-pb-category="{value}">
                  <template data-pb-item><a data-pb-href="url" data-pb-text="title"></a></template>
                </section></main></body>""")
            self.assertEqual("cms-unknown-tag" in self.check(), value == "Gtaes")

    def test_template_choice_must_match_its_options(self):
        file = self.site / "work/category-layout/index.html"
        file.write_text(file.read_text().replace(">Gates<", ">Doors<").replace('="Gates"', '="Doors"'))
        self.assertIn("cms-choice", self.check(expected=1))

    def test_non_category_choice_uses_template_options(self):
        field = '<span data-pb-field="Wood" data-pb-input="choice" data-pb-options="Oak|Ash">Oak</span>'
        file = self.site / "work/project-layout/index.html"
        file.write_text(file.read_text().replace("</main>", field + "</main>"))
        for variant in (field.replace("Oak", "Beech"), '<span data-pb-field="Wood">Beech</span>'):
            self.write("work/gates/garden-gate", self.project.replace("</main>", variant + "</main>"))
            self.assertIn("cms-choice", self.check(expected=1))
        self.write("work/gates/garden-gate", self.project.replace("</main>", field.replace(">Oak<", "><") + "</main>"))
        self.assertNotIn("cms-choice", self.check())

    def test_hidden_category_list_or_parent_does_not_count(self):
        for tag in ("<div", "<section", "<main"):
            self.write("work/gates", self.category.replace(tag, tag + " hidden"))
            self.assertTrue({"cms-hidden", "cms-list-binding"} <= self.check(expected=1))
            self.assertEqual(len(self.report["collections"]), 1)

    def test_repeated_modes_and_choices_are_checked_in_either_order(self):
        plain = '<span data-pb-field="Wood">Beech</span>'
        choice = '<span data-pb-field="Wood" data-pb-input="choice" data-pb-options="Oak|Ash">Beech</span>'
        for other, finding in ((plain, "cms-input"), (choice.replace("Oak", "Beech"), "cms-options")):
            for fields in (other + choice, choice + other):
                self.write("work/simple", f'<body data-pb-model="Table" data-pb-cms-layout><main><h1>Wood</h1>{fields}</main></body>')
                self.assertIn(finding, self.check(expected=1))

    def test_implied_siblings_close_nested_paragraphs_in_scope(self):
        for route in ("work/project-layout", "work/gates/garden-gate"):
            file = self.site / route / "index.html"
            file.write_text(file.read_text().replace("</main>", """
                <ul><li><p data-pb-field="A">First<li><p data-pb-field="B">Second</ul>
                <dl><dt><p data-pb-field="A">First<dd><p data-pb-field="B">Second</dl>
                <table><tr><td><p data-pb-field="A">First<td><p data-pb-field="B">Second</table>
                <ul><li><ul><li><p data-pb-field="A">First</ul><li>End</ul></main>"""))
        self.assertNotIn("cms-leaf", self.check())

    def test_rich_content_must_survive_layout_refresh(self):
        section = '<div data-pb-index-content="intro"><p>Unique text</p></div>'
        self.write("work/gates", self.category.replace("</main>", section + "</main>"))
        self.assertIn("cms-content", self.check(expected=1))
        file = self.site / "work/category-layout/index.html"
        file.write_text(file.read_text().replace("</main>", section + "</main>"))
        self.assertNotIn("cms-content", self.check())
        self.write("work/gates", self.category.replace("</main>", section.replace(
            "<p>", '<p data-pb-field="Intro">') + "</main>"))
        self.assertIn("cms-content", self.check(expected=1))

    def test_preserved_lists_require_a_matching_key(self):
        self.write("work/gates", self.category.replace("<div ", '<div data-pb-index-list="projects" '))
        self.assertIn("cms-index-list", self.check(expected=1))

    def test_rich_container_cannot_itself_be_a_list(self):
        self.write("work/gates", self.category.replace("<div ", '<div data-pb-index-content="intro" '))
        self.assertIn("cms-content", self.check(expected=1))

    def test_optional_table_group_end_tags(self):
        table = """<table><thead><tr><th data-pb-field="A">Name<tbody><tr><td data-pb-field="B">Value
            <tfoot><tr><td data-pb-field="A">Name</table>"""
        for route in ("work/project-layout", "work/gates/garden-gate"):
            file = self.site / route / "index.html"
            file.write_text(file.read_text().replace("</main>", table + "</main>"))
        self.assertNotIn("cms-leaf", self.check())

    def test_repeated_galleries_use_real_photo_sequence(self):
        gallery = re.search(r'<div data-pb-gallery=.*?</div>', self.project, re.S).group()
        path = "work/gates/garden-gate"
        self.write(path, self.project.replace("</main>", gallery.replace('alt="Oak', 'alt="Another') + "</main>"))
        self.assertIn("cms-value", self.check(expected=1))
        designed = gallery.replace("<figure>", "<figure data-pb-photo-source>").replace(
            "</figure>", '</figure><img src="/images/studio.png" alt="Thumbnail" width="50" height="50">')
        self.write(path, self.project.replace("</main>", designed + "</main>"))
        self.assertNotIn("cms-value", self.check())

    def test_preserved_copy_rejects_handlers_on_container_or_child(self):
        for content in ('<div data-pb-index-content="intro" onclick="demo()">Text</div>',
                        '<div data-pb-index-content="intro"><button onclick="demo()">More</button></div>'):
            self.write("work/gates", self.category.replace("</main>", content + "</main>"))
            file = self.site / "work/category-layout/index.html"
            if "data-pb-index-content" not in file.read_text():
                file.write_text(file.read_text().replace("</main>", '<div data-pb-index-content="intro"></div></main>'))
            self.assertIn("cms-content", self.check(expected=1))

    def test_card_cannot_define_editable_fields(self):
        for key in ("data-pb-field", "data-pb-gallery"):
            self.write("work/gates", self.category.replace("<article>", f'<article {key}="Example">'))
            self.assertIn("cms-card-field", self.check(expected=1))

    def test_dynamic_list_keys_keep_their_target(self):
        layout = self.site / "work/category-layout/index.html"
        self.write("work/other",
                   '<body data-pb-cms-layout data-pb-model="Other"><main><h1 data-pb-field="Name">Other</h1>'
                   '<span data-pb-field="Category">Gates</span></main></body>')

        def add_lists(source, first, second):
            original = re.search(r"<div data-pb-collection=.*?</div>", source, re.S).group()
            lists = original.replace("<div ", f'<div data-pb-index-list="{first}" ')
            lists += original.replace("<div ", f'<div data-pb-index-list="{second}" ').replace(
                "/work/project-layout", "/work/other")
            return source.replace(original, lists)

        layout.write_text(add_lists(layout.read_text(), "projects", "other"))
        self.write("work/gates", add_lists(self.category, "other", "projects"))
        self.assertIn("cms-index-list", self.check(expected=1))

    def test_caption_and_gallery_name_survive_refresh(self):
        path = "work/gates/garden-gate"
        self.write(path, self.project.replace('data-pb-gallery="Photos"', 'data-pb-gallery=" Photos "'))
        self.assertIn("cms-whitespace", self.check(expected=1))
        gallery = re.search(r'<div data-pb-gallery=.*?</div>', self.project, re.S).group()
        for captioned in (
            gallery.replace("</figure>", "<figcaption>Side <b>view</b></figcaption></figure>"),
            gallery.replace("<figure>", '<figure data-pb-photo-row="1"><span data-pb-caption>Side view</span>'),
        ):
            self.write(path, self.project.replace(gallery, captioned * 2))
            self.assertNotIn("cms-value", self.check())
            self.write(path, self.project.replace(gallery, gallery + captioned))
            self.assertIn("cms-value", self.check(expected=1))

    def test_hidden_templates_still_supply_dashboard_choices(self):
        category = self.site / "work/category-layout/index.html"
        hidden = category.read_text().replace("<div ", "<div hidden ")
        hidden = hidden.replace("Gates|Railings", "Doors").replace(">Gates<", ">Doors<").replace('="Gates"', '="Doors"')
        other = self.site / "work/hidden-layout"
        other.mkdir()
        (other / "index.html").write_text(hidden)
        self.write("work/gates/garden-gate", self.project.replace(">Gates<", ">Doors<"))
        self.assertNotIn("cms-unknown-tag", self.check())
        self.assertEqual(len(self.report["collections"]), 2)

    def test_template_id_is_not_a_list_scope(self):
        self.write("", """<body><main><h1>List</h1>
            <section data-pb-collection="pages" data-pb-template-id="private-id">
              <template data-pb-item><a data-pb-href="url" data-pb-text="title"></a></template>
            </section></main></body>""")
        self.assertIn("cms-body", self.check(expected=1))
        self.assertNotIn("private-id", json.dumps(self.report))

    def test_wrapped_photos_preserve_caption_conflict_check(self):
        gallery = re.search(r'<div data-pb-gallery=.*?</div>', self.project, re.S).group()
        for wrapper in ("picture", "a"):
            wrapped = gallery.replace("<img", f"<{wrapper}><img").replace(
                "</figure>", f"</{wrapper}><figcaption>Front</figcaption></figure>")
            self.write("work/gates/garden-gate", self.project.replace(gallery, wrapped + wrapped.replace("Front", "Side")))
            self.assertTrue({"cms-caption", "cms-value"} <= self.check(expected=1))

    def test_figure_can_own_both_gallery_and_caption(self):
        gallery = re.search(r'<div data-pb-gallery=.*?</div>', self.project, re.S).group()
        figure = gallery.replace('<div data-pb-gallery="Photos" data-pb-part="Photos">', '').replace(
            "<figure>", '<figure data-pb-gallery="Photos">').replace(
            "</figure>", "<figcaption>Front</figcaption></figure>").replace("</div>", "")
        path = "work/gates/garden-gate"
        self.write(path, self.project.replace(gallery, figure * 2))
        self.assertNotIn("cms-value", self.check())
        self.write(path, self.project.replace(gallery, figure + figure.replace("Front", "Rear")))
        self.assertIn("cms-value", self.check(expected=1))

    def test_invalid_nested_gallery_still_returns_the_complete_report(self):
        nested = """<div data-pb-gallery="Photos"><div data-pb-photo-source>
            <div data-pb-gallery="Photos"></div><img src="/images/studio.png" alt="Gate" width="100" height="100">
            </div></div><p data-pb-part="Missing">More</p>"""
        self.write("work/gates/garden-gate", self.project.replace("</main>", nested + "</main>"))
        self.assertTrue({"cms-gallery", "cms-part"} <= self.check(expected=1))

    def test_gallery_captions_ignore_indentation_and_optional_end_tags(self):
        gallery = re.search(r'<div data-pb-gallery=.*?</div>', self.project, re.S).group()
        path = "work/gates/garden-gate"
        figure = gallery.replace("</figure>", "<figcaption>Front</figcaption></figure>")
        self.write(path, self.project.replace(gallery, figure + figure.replace("Front", "\n  Front\n")))
        self.assertNotIn("cms-value", self.check())
        row = gallery.replace("<figure>", '<div data-pb-photo-row="1">').replace(
            "</figure>", "<p data-pb-caption>Front</div>")
        self.write(path, self.project.replace(gallery, row + row.replace("Front", "Rear")))
        self.assertIn("cms-value", self.check(expected=1))

    def test_item_only_category_filter_is_lost_on_refresh(self):
        file = self.site / "work/category-layout/index.html"
        file.write_text(file.read_text().replace('data-pb-category-field="Project category"', ""))
        self.assertIn("cms-list-binding", self.check(expected=1))

    def test_invalid_gallery_containers_cannot_supply_fields(self):
        self.write("work/invalid", """<body data-pb-model="Invalid" data-pb-cms-layout><main>
            <h1>Invalid</h1><p data-pb-field="Label" data-pb-gallery="Photos">Example</p>
            <hr data-pb-gallery="Gallery"><wbr data-pb-gallery="Thumbnails"></main></body>""")
        self.assertTrue({"cms-gallery", "cms-fields"} <= self.check(expected=1))
