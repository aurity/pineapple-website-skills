# Pineapple Website Skills

Four reusable skills for AI assistants that build, check and import websites into [Pineapple Builder](https://www.pineapplebuilder.com/). Use them together for a new site or run a preflight on an existing export. The checker runs locally without a Pineapple account.

[Download the skills and example](https://github.com/aurity/pineapple-website-skills/archive/refs/heads/main.zip) · [Run the checker](#run-the-checker) · [MIT license](LICENSE)

| Skill | What it helps you do |
| --- | --- |
| [Website HTML authoring](skills/website-html-authoring/SKILL.md) | Reuse navigation, footers, typography and components. Create editable CMS templates, connect items and lists, and deliver responsive pages with complete SEO and media. |
| [Website color system](skills/website-color-system/SKILL.md) | Start with about eight named color roles, reconcile similar shades and verify site-wide theme edits. |
| [Website HTML preflight](skills/website-html-preflight/SKILL.md) | Audit every route, identify issues, fix shared sources and retest before importing. |
| [Pineapple HTML migration](skills/pineapple-html-migration/SKILL.md) | Plan an import, save drafts through MCP and check the results in Pineapple Builder. |

## Give your assistant the skills

Download and unzip this repository. Copy all four **folders inside** `skills/` into the location for your project. Keep their references and scripts alongside each `SKILL.md`. Review any existing folders with the same names before replacing them.

- [Codex](https://learn.chatgpt.com/docs/build-skills) uses `.agents/skills/` in the project.
- [Claude Code](https://code.claude.com/docs/en/skills) uses `.claude/skills/` in the project.
- For other assistants that accept files or pasted instructions, provide the relevant `SKILL.md` files and the [component guide](skills/website-html-authoring/references/components.md) and [export checklist](skills/website-html-authoring/references/export.md). If the assistant cannot run code, run the checker locally and share a redacted report.

### Build a site

> Use website-html-authoring and website-color-system to build the pages in my brief. Share the header, footer, type scale and palette. Export complete HTML and assets for each route. Run website-html-preflight, fix the issues you can verify and retest. Return the export and list anything that needs a decision or a connection. Stop before import or publication.

### Add or update one page

> Add a service page using our existing design. Show its search listing and social image at sharing size. Check links to and from the page, form validation and mobile layout. Keep it local and list any checks that need Pineapple or a published page.

Follow the [page checklist](skills/website-html-authoring/references/export.md#identity-of-every-page) for each changed route. Preflight's `--json` report includes a private `page_checks` inventory. After an authorized save, [compare Pineapple's SEO settings](skills/pineapple-html-migration/references/standalone-html.md#verify-page-seo) with that inventory. SEO changes can affect a published page independently of its HTML draft.

### Audit an existing export

> Use website-html-preflight on my exported folder. Check every page against the homepage and its own template. Show broken links and missing images first. Use website-color-system to propose which shades to merge, with their current uses. Keep my files unchanged and tell me what you could actually test.

### Import a site as drafts

For destination work, connect your assistant to Pineapple MCP with access to the intended site. The [migration guide](skills/pineapple-html-migration/references/standalone-html.md) covers partial imports and recovery. The skills work as a set. Installing them grants no account access.

> Use pineapple-html-migration to check my export against the target website. Start with a dry run. List new pages, replacements, missing media and conflicts. Leave the website unchanged.

> Import the agreed routes as drafts. Keep our shared header, footer and theme unchanged. Verify each saved page and report anything you could not check. Do not publish.

The Pineapple import commands below use [Playwright and Chromium](#browser-setup-for-import-checks). Run them in the environment where you installed Playwright.

## Make repeated pages editable

> Turn our project pages into one editable collection. Keep existing URLs and photos. Use a shared category design and show matching projects automatically. Check the whole export and show the planned folders before import.

Follow the [template and category example](skills/website-html-authoring/references/cms-templates.md). A detail template owns the design. Each real page holds the editable values. Category cards read those same items. Keep paid products in the existing catalogue. On a complete export like the example, check both layouts and the page lists.

```sh
python3 skills/website-html-preflight/scripts/check_site.py /path/to/export --editable-sections --browser --json \
  --expect-template /work/project-layout --expect-template /work/category-layout --expect-collection pages
```

Compare the `templates` counts with the planned records. Paths come from the export, so `work/project-layout/index.html` maps to `/work/project-layout` when it has no child pages. Folder homes with children keep a final `/index` in the saved path. Flat files keep their extensions. Confirm the saved paths and any template IDs on the destination. A partial export can reference existing layouts outside the folder. Omit `--expect-template` in that case and review the missing references manually.

## Prepare HTML with Pineapple CMS data

> Prepare the homepage with the two latest blog posts, live products, approved testimonials and links to published pages. Use the Pineapple CMS collections guide and our existing colors. Keep the HTML editable, include empty states and flag any missing records. Check the complete export and stop before import.

On a compatible Pineapple site, the dashboard owns the records and your HTML controls their design. See [automatic and hand-picked lists](skills/website-html-authoring/references/pineapple-cms.md). A standalone browser leaves the templates empty. Verify the rendered lists in an authorized Pineapple draft.

Generate a two-page CMS example in a **new** directory and check it locally.

```sh
python3 examples/build.py --cms foldroom-cms
python3 skills/website-html-preflight/scripts/check_site.py foldroom-cms --editable-sections --browser --origin https://foldroom.example --strict --json \
  --expect-collection posts --expect-collection pages --expect-collection products --expect-collection testimonials
```

Expect four entries in `collections` and no findings. Compare the file, line, source, mode, selected count and limit with the brief. The checker never fetches records or prints selected IDs in this inventory.

## Tracking and embedded forms

The [component guide](skills/website-html-authoring/references/components.md#tracking-and-embeds) covers event tags, page visits, forms and trusted embeds for compatible Pineapple HTML builds. Check the destination version before promising support. The example tags its main actions and shared email link. Use `--json` to inventory the events. Publishing, enabling analytics and saving goals are separate actions.

## Run the checker

From the repository root, try the included two-page site using Python 3.10 or newer. The static check uses only the standard library.

```sh
python3 skills/website-html-preflight/scripts/check_site.py examples/foldroom --origin https://foldroom.example --strict
```

Expected result is `2 pages, 0 findings`. Replace `examples/foldroom` with the folder containing your exported pages and assets. Replace the example origin with your own HTTPS origin or omit the flag if unknown. The checker reads files without changing them.

| Option | Effect |
| --- | --- |
| `--origin https://your-site.example` | Resolve absolute URLs on this origin against the local export. Verify any deliberately excluded routes separately. |
| `--json` | Return individual findings by file, level, code and detail. |
| `--editable-sections` | Flag loose content, nested sections and collection markers that prevent independent section editing in Pineapple. Pair with `--browser` to fail on inset or overhanging sections. Use `--strict` to fail on review items too. |
| `--expect-template /work/project-layout` | Require this layout and check all referenced templates are in the complete export. Repeat for each layout. |
| `--expect-collection posts` | Require a CMS source anywhere in the export. Repeat for each source. |
| `--expect-event explore_workshops` | Require a named click event. Repeat for each planned event. |
| `--strict` | Fail on review items as well as errors. |
| `--browser` | Also render every page in offline Chromium at 390, 1024 and 1440 pixels. |

For [Pineapple contact forms](skills/website-html-authoring/references/components.md#pineapple-contact-forms), confirm the destination supports Connect to Leads. Preflight checks the markup offline and leaves delivery for an authorized destination test.

Errors include broken local references and missing required page information. Review items include possible design drift and dependencies on scripts. Check each finding in context. Exit codes are 0 for a passing run, 1 for findings that fail the run and 2 for setup or usage errors.

### Pineapple import review

Check the complete export with `--editable-sections --browser`. Each visible section must span the canvas. Put shared width limits on an [inner wrapper](skills/website-html-authoring/SKILL.md#make-pineapple-page-sections-movable). A `section-width` error blocks import, even when the background matches the page. Compare font sources and packaged font files against Website Design before uploading anything. Review each page with shared navigation and confirm each movable section has its own boundary, including moving logo strips. Use CSS for simple motion with accessible controls and a reduced-motion layout.

The offline check disables page scripts. Review trusted code separately in isolated Preview and check the script-free experience in the editor and inspection tools. Keep form delivery and published behavior separate from these checks.

### Browser setup for import checks

For site migrations, add `--editable-sections --browser --source-host old.example --source-host www.old.example` for the previous hosts that should no longer receive navigation. The offline browser checks link destinations in each page and its collection templates without opening them. Check the original export and a local copy of the saved pages with shared navigation included.

These commands use a local Python environment on macOS or Linux. Installation needs internet access. Rendering uses local files with site scripts disabled and inline styles enabled.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install playwright
.venv/bin/python -m playwright install --only-shell chromium
.venv/bin/python skills/website-html-preflight/scripts/check_site.py examples/foldroom --origin https://foldroom.example --browser --editable-sections --strict
```

The browser pass checks for horizontal overflow, missing local images and empty content. It compares selected text styles and root color variables with the homepage. The checker does not merge colors or change a website.

**Before launch**, review keyboard and touch interactions, contrast, hosted media, integrations and actual theme edits on a draft. Verify the public page's own title, description, canonical URL and share image. Metadata inside an embedded document may be invisible to the outer page. A clean local report leaves these checks open.

## Try the example

![Foldroom example with shared navigation, a workshop link and geometric print artwork](examples/preview.png)

[Foldroom](examples/foldroom/index.html) is a fictional studio with a [workshops page](examples/foldroom/workshops/index.html). Both pages share [one template and palette](examples/build.py). Each has its own social image and metadata. Replace the reserved example domain and contact details before adapting it.

```sh
python3 -m http.server 8000 --bind 127.0.0.1 --directory examples/foldroom
```

Open [the local example](http://127.0.0.1:8000/) and follow the Workshops link. To practice, change the primary color in a copy of the template, regenerate both pages and verify the change on both routes.

## Google Maps

For a map on a Pineapple HTML page, use the [location link and import checklist](skills/website-html-authoring/references/components.md#google-maps-in-pineapple-html-pages). Supporting paid sites display the interactive map. The address link works independently. Never supply an API key in exported HTML.

## Contribute

Use fictional examples and original assets. Keep private exports and reports out of issues and pull requests. For a new component, describe its HTML, fallback when scripts are disabled, and what to verify after import. Add a regression test for new checker behavior.

```sh
python3 examples/build.py
python3 -m unittest discover -s tests -v
# Include the browser regression after the optional setup
RUN_BROWSER=1 .venv/bin/python -m unittest discover -s tests -v
```

Released under the [MIT license](LICENSE).
