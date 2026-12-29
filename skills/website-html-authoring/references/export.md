# Export checklist

## Identity of every page

Prepare a page inventory with the route, purpose, unique title, description, H1, canonical URL, share image, required files and pending integrations. Check each route, including deep links. Use the correct language. Keep titles recognizable and descriptions specific to the content. Avoid repeating the homepage metadata across the site.

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Weekend print workshops | Foldroom</title>
  <meta name="description" content="Compare two weekend print workshops and see what to bring for your first session.">
  <link rel="canonical" href="https://foldroom.example/workshops/">
  <meta property="og:type" content="website">
  <meta property="og:title" content="Weekend print workshops | Foldroom">
  <meta property="og:description" content="Compare two weekend print workshops and see what to bring for your first session.">
  <meta property="og:url" content="https://foldroom.example/workshops/">
  <meta property="og:image" content="https://foldroom.example/images/workshops.png">
  <meta property="og:image:alt" content="Two overlapping folded sheets in warm orange and dark ink">
  <meta name="twitter:card" content="summary_large_image">
</head>
```

Replace example domains with confirmed public HTTPS URLs. If the destination is unknown, supply the proposed paths and image files and mark final URLs pending. Keep staging domains, temporary download URLs and local paths out of production metadata. Check indexing directives deliberately. Preserve intended exclusions, redirects, language alternates and query or fragment behavior.

When adding or updating a page, check these details before handoff, even for a one-page export.

1. **Search listing.** Show the proposed title, public path and description together. Name the specific topic and give the reader a reason to visit. Compare sibling pages for copied text. Preserve accurate approved copy. Only use claims the page supports.
2. **Social preview.** Include the actual share image, commonly a 1200 × 630 PNG or JPEG. Reuse the site's visual style and suitable approved assets. If the image is missing or generic, create a page-specific option within scope. A service can illustrate the workflow, a case study can lead with a verified result, and an article can show a chart or example. Keep text legible at thumbnail size, describe the image in `og:image:alt` and check cropping. A shared default can be intentional. Show the image with its title and description. Label alternatives as proposals and keep preview-only assets local.
3. **Links and actions.** Check how visitors reach the page and where they go next, including listing cards, related content and calls to action. Confirm that targets are live or included in the same planned release. Flag any teaser that would lead to an unpublished page. Preserve the underlying draft. For forms, follow the [contact checks](components.md#pineapple-contact-forms) where applicable and distinguish validation from delivery.
4. **Destination.** Keep a private record of expected values. After an authorized save, compare with the destination's page settings. An HTML replacement can leave old SEO values in place. Once public, inspect the outer response and check that the image loads without a login. Record any check that still needs access or publication.

## Navigation after migration

Use the route inventory for links such as `/workshops?day=sat#times`. Use `#times` for a section on the current page. A canonical URL identifies a page for search. Keep the approved metadata and avoid using the previous domain to build navigation. Relative file paths can change meaning when a page moves to a different folder. Check nested pages and shared navigation carefully.

After saving, reopen the draft and follow the homepage, a nested detail link and the return link. Check both the mobile and desktop menus. Confirm the browser stays on the intended site, with the expected path, query and section. Review explicit links to the previous site individually. Preserve intentional external services, downloads, phone, email, media and form destinations. Record any exceptions and never test by sending a real enquiry.

## Font delivery

```css
:root {
  --font-heading: "Example Display", Arial, sans-serif;
  --font-body: "Example Text", Arial, sans-serif;
}
body { font-family: var(--font-body) }
h1, h2, h3, h4, h5, h6 { font-family: var(--font-heading) }
button, input, textarea, select { font-family: inherit }
```

- For Pineapple, check Website Design first. Use `pineapple_get_theme` for an existing site. Map `fontFamily` to headings and `fontFamilyParagraph` to body text and controls. On a new site choose one or two families available in the theme. Use plain family stacks as above so the importer can bind the roles. Keep the saved theme unchanged during a page import.
- Let Pineapple load theme families once. Omit their font binaries, embedded data, `@font-face`, preloads, provider stylesheets, CSS imports and loading scripts. System fallbacks need no uploads. Only supply a custom font when it is explicitly required, unavailable in the theme and licensed for this use. Preserve deliberate custom exceptions during cleanup.
- Replace the example families with the approved names. Check the text across languages, including accented letters, punctuation and numerals. Keep fallbacks in every stack.
- Only for a required custom family outside the theme, share one licensed WOFF2 asset per actual face or variable range across routes. Declare its real family, weight, style and `font-display: swap` in the shared CSS included in each document. Use stable root-relative asset paths and include required licenses. Repeating base64 fonts in HTML prevents independent caching.
- Use one source per face. Remove duplicate provider links, imports and loaders when bundling local files. If an external provider is required, request only used weights and styles. Check provider access separately when the preflight runs offline.
- Keep custom display exceptions explicit. Leave destination-specific variables and metadata to the importer. Confirm the destination preserves the source stacks and can change both roles in a disposable preview.

## Images and media

- Supply each file used by HTML, responsive sources, icons, video posters and CSS backgrounds. Follow the font delivery rules above for any required custom fonts. Check usage rights. Give each distinct local file a unique, stable basename so file pickers can resolve it unambiguously.
- Use `img` or `picture` for content images. Provide useful alt text, or empty alt for decoration. Give intrinsic width and height, preserve aspect ratio and use responsive sizes. Optimize file sizes. Keep the prominent first image available immediately and lazy-load offscreen imagery when appropriate.
- Preserve deliberate crops. Check faces, labels, text overlays and contrast at every width. Keep essential text in HTML. Prefer the same file for repeated assets. Confirm whether the destination reuses uploads.
- Verify the actual files on disk, including letter case. A URL in metadata does not supply a missing image. Keep a list of hosted assets that require an online check.

## Handoff

Provide a clean folder with `index.html`, inner pages in their final route structure and referenced assets. Inline shared CSS during export if local linked stylesheets cannot be imported. Export one complete document per route. Never include credentials, unpublished source material, analytics exports, dependencies or build caches.

Check page and asset links from nested routes. Map internal links to the intended website rather than a source or preview host. Explicitly handle folder landings, redirects, special routes such as 404s and sitemaps, and any links pointing to excluded pages. Keep a record of which pages should be imported and which are supplied for reference.

Test a draft or disposable copy first. Verify shared navigation, footer, typography, palette, links and SEO after reopening. Keep changes to existing live pages or site-wide settings within the user's authorization.
