# Turn repeated HTML pages into editable collections

Use this workflow on a Pineapple destination with dashboard CMS and HTML import enabled. The editor should be able to add one record, change its photos and see its card on the right page without touching HTML.

## Decide what the owner will maintain

- Keep one-off pages and shared site navigation in their existing owners. A repeated design alone does not require a new collection.
- Use one collection per shared set of fields and detail layout. Examples include projects, legal case studies, locations and editorial services. A card and its detail page represent the **same item**. Replace the repeated cards with a bound list. Avoid a collection per category.
- Use the existing Products catalogue for prices, checkout and bookings, Posts for blog entries and Testimonials for reviews. Use [source lists](pineapple-cms.md) to display them. Never duplicate those records as custom items.
- For tags alone, use one category field and filtered lists. Add a **second template** only when category landing pages need their own editable title, introduction, content or shared layout. For a simple guide archive of ordinary child pages, use a folder list instead.

Inventory the source first. Record each template path, model name, field names and types, each item's source and destination, its category tags and every list that should show it. Reuse existing templates and fields. Preserve URLs, media, metadata, translations and owner edits. Resolve collisions or missing content before overwriting anything.

## Example with two shared layouts

These examples use sample content. Substitute the real names and paths. Keep the site's head, header, footer, CSS and navigation on each complete HTML page. Only the body connections and relevant main content are shown.

| Saved Pineapple path | Role | Connection |
| --- | --- | --- |
| `/work/project-layout` | Projects template | Owns the detail design |
| `/work/category-layout` | Categories template | Owns the category design and project card |
| `/work/gates/index` | Category item, public link `/work/gates/` | Uses Categories, lists Projects tagged Gates |
| `/work/gates/garden-gate` | Project item | Uses Projects, tagged Gates |
| `/work/index` | Overview | Can list all projects or link to category homes |

### 1. Design the detail template once

Save a separate HTML document at `/work/project-layout`. Keep template examples out of the public navigation, sitemap and item count.

```html
<body data-pb-model="Projects" data-pb-cms-layout>
  <main>
    <section id="project">
      <h1 data-pb-field="Project name">Garden gate</h1>
      <span data-pb-field="Category" data-pb-input="tags">Gates</span>
      <p data-pb-field="Summary" data-pb-part="Summary">An oak gate with forged hinges.</p>
      <div data-pb-gallery="Photos" data-pb-part="Photos">
        <figure><img src="/images/gate.jpg" width="960" height="640" alt="Oak gate with forged hinges"></figure>
      </div>
    </section>
    <section id="details" aria-label="Project details">
      <p data-pb-field="Description" data-pb-input="paragraph" data-pb-part="Description">The hinges follow the curve of the arch.</p>
      <dl>
        <div data-pb-part="Label 1"><dt data-pb-field="Label 1">Finish</dt><dd data-pb-field="Detail 1">Oiled oak</dd></div>
      </dl>
      <details data-pb-part="Question 1">
        <summary><span data-pb-field="Question 1">How wide is the opening?</span></summary>
        <p data-pb-field="Answer 1" data-pb-input="paragraph">Two metres.</p>
      </details>
    </section>
  </main>
</body>
```

- Use one `main`. Bind plain text leaves or individual images within it. Keep nested formatting, forms, shared regions and lists outside fields. Names start with a letter or digit and use up to 48 letters, digits, spaces, underscores or hyphens. Repeated names share a value. Keep names and types stable across all copies.
- Bind the H1 for the card title. Use `Summary` for its description, with `Description` as fallback. The first connected image or gallery cover supplies the photo. For a single image use `<img data-pb-field="Cover" ...>`. For multiple photos keep one named gallery with ordered images, meaningful alt text and optional figure captions. Avoid separate fields for every thumbnail.
- Use `Category` or `Categories` with `data-pb-input="tags"` and comma-separated labels. Keep the category vocabulary identical to the category template. The field names are connection keys. Visible text can be in the customer's language.
- `data-pb-part` names the field or gallery that controls visibility. Keep incomplete pairs inside one marked wrapper as above. For a story use adjacent section children, a heading and paragraph, with both field and part named `Story heading` and `Story` respectively. Keep blank bindings editable, hide empty group headings and gaps, and ensure CSS respects `hidden`. Test both sparse and full records.

### 2. Export each real item as a filled page

Generate one complete copy per record from the same design. **Replace** the template's opening body tag with this item tag and fill the same connected elements with the item's actual values. Clear optional sample values and repeated copies. Do not leave the layout marker on items.

```html
<body data-pb-model="Projects" data-pb-template-path="/work/project-layout">
```

Use the exact saved template pathname, including its leading slash. Never use a preview URL or an invented ID. The ZIP importer keeps the extension for a flat file like `work/layout.html`. For an extensionless layout at `/work/project-layout` export `work/project-layout/index.html` without nested pages. For portable exports omit `data-pb-template-id`. An existing ID takes priority for editing and publishing, while lists still use the path. On the same site preserve a verified matching ID. Across sites remove stale IDs or remap them to verified destination templates in the import copy.

### 3. Connect the category homes

Save this second design at `/work/category-layout`. The choice field supplies the filter. The list points to the **project** layout. Give every option one matching folder home when using automatic placement.

```html
<body data-pb-model="Categories" data-pb-cms-layout>
  <main>
    <section id="category">
      <h1 data-pb-field="Page title">Handmade gates</h1>
      <span data-pb-field="Project category" data-pb-input="choice" data-pb-options="Gates|Railings">Gates</span>
      <p data-pb-field="Introduction" data-pb-input="paragraph">Explore completed gates.</p>
    </section>
    <section id="projects" aria-label="Projects">
      <div data-pb-collection="pages" data-pb-template-path="/work/project-layout"
               data-pb-category-field="Project category" data-pb-category="Gates" data-pb-page-size="12">
        <template data-pb-item>
          <article>
            <a data-pb-href="url"><img data-pb-src="image"><h2 data-pb-text="title"></h2></a>
            <p data-pb-text="description"></p>
          </article>
        </template>
        <template data-pb-empty><p>No projects in this category yet.</p></template>
      </div>
    </section>
  </main>
</body>
```

For each category copy the full design into that folder's home. Replace its opening body tag with the following one. Fill the fields and set the list's `data-pb-category` to the same choice. Keep the project's template path on the list. For unique rich text put matching `data-pb-index-content="article"` containers on both layouts and items of that category collection. Keep fields and lists outside those containers.

```html
<body data-pb-model="Categories" data-pb-template-path="/work/category-layout">
```

- Filenames alone do not determine a Pineapple folder. Map each category to a real non-root folder with a saved `/index` home. The ZIP importer gives a directory index its `/index` suffix when the directory has child pages. For an empty category, explicitly create or map the folder and its home in the destination. Put imported projects at their intended paths explicitly. On builds with automatic category folders, a **new or duplicated dashboard item** uses its first selected category when exactly one linked folder home matches. Otherwise it starts beside its template. Changing tags on a saved item changes list membership and keeps its URL.
- A project can appear under multiple tags with one URL. For a fixed category list keep just `data-pb-category="Gates"` and the project template path. For all projects omit both category attributes. An explicitly empty category matches nothing. For a simple archive use `data-pb-collection="pages" data-pb-folder="/guide" data-pb-page-size="12"` with the same card templates. This lists eligible direct children and excludes folder homes.
- Template lists default to 12 per page. Choose 6, 12 or 24 with `data-pb-page-size`. A fixed `data-pb-limit` caps the total. Keep template, folder and hand-picked selectors separate. Do not export rendered copies of cards.

## Import and check

1. Run website-html-preflight on the complete export with `--expect-template /work/project-layout --expect-template /work/category-layout --expect-collection pages --json`. Compare the template and item counts to your inventory. Check the two saved paths on every category page separately. A standalone browser leaves the card templates inert.
2. In an authorized draft set up the shared site and folders, save the detail and category templates first, then the connected homes, items and remaining lists. Import each annotated page into its planned destination. Check CMS shows two collections with the right fields, one row per real item and no example rows. Verify the linked template for each record. Do not create a second collection manually if the imported layout is already present.
3. In a disposable copy add or duplicate a project, choose a category, add and reorder photos, save the draft and reopen it. Verify the URL and card image, title, summary and link in the authenticated preview. Change categories, confirm the old card disappears, check the URL stays fixed and check an empty category. Inspect one full and one sparse item on desktop and phone. Restore test data.
4. Preview a template edit against several records. Saving a design draft leaves the live site unchanged. Only when release is authorized, review the affected count and publish the template before the first item. Later template releases update connected live pages with their last published values. Draft-only records and unpublished item edits stay private. Publish category homes and items separately when approved.
