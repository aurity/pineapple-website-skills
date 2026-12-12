# Pineapple HTML collections

Use only on a Pineapple build that supports HTML collections. This is an internal feature under review. A plain browser leaves the templates inert. For standalone delivery, use an approved static export instead or provide an explicit fallback outside the collection. Never copy unapproved customer data into examples.

Pineapple owns records, access and publishing. The author owns semantic HTML and responsive CSS. No script, Supabase connection, credential, website ID or network request belongs in the document. Use the HTML page import or HTML draft tools. Keep the wrappers and template attributes intact when editing.

| Collection | Public records | Text fields |
| --- | --- | --- |
| pages | Published, searchable regular pages, newest first | title, description, date |
| posts | Published blog posts, most recent blog date first | title, description, date, category, author |
| products | Live products or services, most recently updated first | title, description, category, price |
| testimonials | Approved, consented entries assigned to this site, subject to plan access | title (name), description (quote), company, role, rating |

Each wrapper gets one direct child template with one root element. The optional empty template follows the same rule. Use a limit from 1 to 12. The default is 3. Keep collections separate and avoid repeated IDs. Put the heading outside the wrapper. Style the item class directly so templates do not affect first-child selectors.

```html
<section aria-labelledby="journal">
  <h2 id="journal">Journal</h2>
  <div class="stories" data-pb-collection="posts" data-pb-limit="3">
    <template data-pb-item>
      <article class="story">
        <img data-pb-src="image" alt="" width="480" height="320">
        <h3><a data-pb-href="url" data-pb-text="title"></a></h3>
        <time data-pb-text="date"></time>
        <p data-pb-text="description"></p>
      </article>
    </template>
    <template data-pb-empty><p>Our first story is coming soon.</p></template>
  </div>
</section>
```

Reuse this pattern for other layouts. CSS is entirely yours.

```html
<nav aria-label="Explore" data-pb-collection="pages">
  <template data-pb-item><a data-pb-href="url" data-pb-text="title"></a></template>
</nav>
<div class="offers" data-pb-collection="products">
  <template data-pb-item>
    <article>
      <h3><a data-pb-href="url" data-pb-text="title"></a></h3>
      <span data-pb-text="price"></span>
    </article>
  </template>
</div>
<div class="reviews" data-pb-collection="testimonials">
  <template data-pb-item>
    <figure>
      <blockquote data-pb-text="description"></blockquote>
      <figcaption><strong data-pb-text="title"></strong> <span data-pb-text="company"></span></figcaption>
    </figure>
  </template>
</div>
```

Put text bindings on the innermost element. Each replaces its whole text. Price includes the currency and date uses a UTC calendar date. Empty values can occur. Use a real anchor for a destination. The URL can be a page path, product destination, booking link or testimonial source. Without a valid destination the anchor loses its href. A bound image requires HTTPS and disappears if missing. Give decorative images empty alt text. Omit alt to use the record title. Do not promise checkout, forms, filtering, pagination or record writes through this markup.

Verify the imported draft in Pineapple. Select the collection, adjust its count, undo, save and reload. Check the empty state, phone and desktop layouts, long text, missing images, links and inherited header and footer. Verify protected pages and future posts stay out. Review public rendering separately with permission. A successful static preflight alone cannot prove that Pineapple populated the lists.
