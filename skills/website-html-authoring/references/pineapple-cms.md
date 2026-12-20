# Prepare a Pineapple site with CMS collections

Use this for an HTML import into a Pineapple build with collection support. Confirm the destination supports the feature before promising populated lists. For a standalone website, keep an approved static version separately. A plain browser displays neither the item nor the empty template. Keep navigation and essential content usable outside lists.

## Choose the source first

For editable project pages, services, case studies or category indexes, start with [CMS templates and connected pages](cms-templates.md). A list alone cannot create the records. The rules below describe ordinary lists. Template-bound page lists use the saved template path and support draft items in authenticated previews. Public lists use published records. Use one selection method per list.

## Plan the data

Map each requested list to a route, source, display count and selection mode. Preserve existing selections when restyling. Pineapple reads eligible records for the current site. HTML controls layout and CSS. Never invent records, document IDs, prices, testimonials or links. Keep private data, credentials, queries, external database clients and loading scripts out of the export. Preparing HTML does not create CMS records, enable checkout or publish a site.

| Source | Eligible records | Text fields |
| --- | --- | --- |
| pages | Published, searchable regular pages without direct or inherited password protection | title, description, date |
| posts | Published blog posts, most recent blog date first, excluding protected and future posts | title, description, date, category, author |
| products | Live products or services | title, description, category, price |
| testimonials | Approved, consented entries assigned to this site, subject to plan access | title (name), description (quote), company, role, rating |

## Write the template

Adapt [the four working examples](collections.html) inside the page body. Match the site's palette, spacing and typography. For example, a list of the two latest posts can use this structure.

```html
<div data-pb-collection="posts" data-pb-limit="2">
  <template data-pb-item>
    <article>
      <h3><a data-pb-href="url" data-pb-text="title"></a></h3>
      <p data-pb-text="description"></p>
    </article>
  </template>
  <template data-pb-empty><p>No posts yet.</p></template>
</div>
```

- Give each wrapper exactly one direct item template and optionally one direct empty template. Each template needs one root element. Keep lists separate, headings outside the wrapper and connected forms outside templates. Avoid nested lists, scripts and editor-generated copies. Use classes for repeating styles and allow long text to wrap.
- Put `data-pb-text` on the innermost text element. It replaces all children. A price includes its currency. A date uses UTC and sets the datetime on a time element. Translate static labels separately. Pages and posts use the active locale. Product and testimonial content retains its original language.
- Use `<a data-pb-href="url">` for a record destination. Missing or invalid destinations leave the label without an href. For images use `<img data-pb-src="image" alt="">` when decorative, or omit alt to inherit the record title. Missing images disappear. Keep essential information in text.
- Keep a useful empty state. The wrapper's ordinary children stay visible even when there are records, so never paste sample cards there.

## Select records

- **Automatic** is the default for ordinary lists. Omit `data-pb-ids`. Set `data-pb-limit` to 1–12, default 3. A list can be shorter when few records qualify. See [category and folder lists](cms-templates.md#3-connect-the-category-homes) for pagination and filters.
- **Hand-picked** uses `data-pb-ids` on the wrapper. Use only verified destination document IDs in display order, separated by commas. Each ID has 1–64 letters (ASCII), digits, underscores or hyphens. Select up to 12 unique IDs per list and 48 distinct IDs per source across the page, header and footer. Missing or ineligible picks are skipped before applying the display limit. Automatic records never fill gaps.
- **Intentionally empty** uses `data-pb-ids=""`. If specific records are requested but their IDs are unknown, keep the selection empty on a new list and flag it for selection. Preserve an existing selection until the replacements are verified. Never substitute automatic recommendations for a curated list.

## Verify the result

1. Run the complete export through website-html-preflight with one `--expect-collection` per requested source. Compare each JSON entry with the planned route, count and mode. Review the template markup and empty state. Offline checks cannot verify records, permissions or layout after expansion.
2. For an authorized HTML draft, preserve wrappers and templates through import. Select the list and choose **Manage items** in the toolbar or Layers menu. Search, load more if needed, choose records, reorder and apply. **Edit** opens Properties for Automatic, Hand-picked and Items to show. Removing a pick changes only this list. Check undo, save and reopen. The saved HTML should still contain templates without generated cards.
3. In editor and preview verify order, links, prices, long text, missing images and empty lists on phone and desktop. Check inherited regions on a second route. Confirm protected pages and unavailable records stay out. Edit source records in the dashboard. Report any unavailable checks and pending selections. Verify published HTML separately when authorized and allow for cached results.
