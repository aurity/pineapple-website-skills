# Components that remain useful after export

## Choose by behavior

| Intent | HTML | Example |
| --- | --- | --- |
| Navigate to another page, file, address or section | `a` with a real `href` | `<a href="/workshops/">Workshops</a>` |
| Make a destination visually prominent | A link styled with a shared button class | `<a class="btn btn-primary" href="/booking/">Book a visit</a>` |
| Perform an action | `button type="button"` with working behavior | Open a supported picker |
| Submit a connected form | `button type="submit"` inside the form | Send enquiry |
| Expand content without JavaScript | `details` with a meaningful `summary` | FAQ or compact navigation |
| Link an entire story or card | A descriptive link containing the card content, where valid | A linked article preview |

A button-shaped link still navigates. Keep text links in prose and ordinary menu links recognizable as links. Keep a card's title, copy and image together. Avoid button classes on entire cards, nested controls, fake links such as `href="#"`, clickable divs and unnecessary ARIA roles. If there is no supported action, supply an honest alternative or flag the gap.

Use one button component with shared filled, outlined and text variants. Define small, medium and large sizes through the same typography, padding and icon rules. Keep focus, hover, selected and disabled styling consistent. Confirm labels can wrap and actions remain easy to activate on phones.

## Shared buttons

Keep the shared button rule in the same stylesheet source across routes. Include that CSS in each exported HTML file. Use a stable class such as `.btn` on action links and action buttons. Use separate classes for variants and intentional exceptions. Leave menu toggles, gallery arrows, ordinary navigation and whole cards outside this group.

```css
:root {
  --button-radius: 6px;
  --button-padding: 12px 22px;
  --button-height: 48px;
}
.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: .5em;
  box-sizing: border-box;
  max-width: 100%;
  min-height: var(--button-height);
  padding: var(--button-padding);
  border: 1px solid transparent;
  border-radius: var(--button-radius);
  font: 600 1rem/1.4 var(--font-body, sans-serif);
  text-align: center;
  text-decoration: none;
  overflow-wrap: anywhere;
}
.btn-primary { background: var(--primary); color: var(--on-primary, var(--surface)); }
.btn-outline { background: transparent; color: var(--ink); border-color: currentColor; }
.btn:focus-visible { outline: 3px solid var(--ink); outline-offset: 3px; }
@media (hover: hover) and (prefers-reduced-motion: no-preference) {
  .btn:not(:where(:disabled, [aria-disabled="true"])):hover { transform: translateY(-1px); }
}
@media (max-width: 480px) {
  :root { --button-padding: 12px 16px; }
}
```

Use real palette variables and available font weights. The outline example assumes a light surface. Check contrasting foreground and focus colors separately on dark surfaces. Choose Clean for color-only feedback, Lift for subtle upward movement, or Bold for a raised edge that presses down. Keep outlines and keyboard focus independent of decorative shadows. Do not require motion to show feedback.

Keep exact custom values when presets would round them. Prefer symmetric padding and a minimum height when they fit the design. Leave complex artwork, asymmetric spacing and responsive overrides in the source. Keep the label, URL, event, icon and placement local. Avoid inline styles or `!important` for shared settings. Never generate importer metadata to force a match.

Where supported, a new website can infer defaults from a clear repeated homepage pattern. Verify support on the actual destination. Preserve existing themes, ambiguous patterns and deliberate exceptions. Check that changing only shape, spacing, interaction or label weight preserves the others. See [preflight](../../website-html-preflight/SKILL.md).

## Icons

Use one consistent icon family. React Feather is an option for React sources. Export its rendered inline SVG so the icon works without a React runtime. Plain SVG works too. Preserve the viewBox, use `currentColor` for monochrome strokes or fills, and align size and stroke weight across controls. Preserve brand artwork and check asset licenses.

Keep an optional leading or trailing icon beside a real text label. Hide decorative icons from assistive technology. Give icon-only actions an accessible name on the control. Avoid duplicate SVG IDs when repeating components.

```html
<a class="btn btn-primary" href="/workshops/">
  Browse workshops
  <svg aria-hidden="true" width="20" height="20" viewBox="0 0 20 20"
       fill="none" stroke="currentColor" stroke-width="1.6">
    <path d="M3 10h14m-6-6 6 6-6 6"/>
  </svg>
</a>
```

## Tracking and embeds

Check that the destination HTML editor has **Click tracking** and **Add embed**. Confirm that the destination serves HTML directly. Older builds can strip scripts and frames or keep them inert. Preserve useful links and describe any missing support.

| Intended measurement | What to export | What to set in Pineapple |
| --- | --- | --- |
| Visit to a pricing or confirmation page | A real public route. The site tracker handles visits. | Page visit goal using the final path, such as `/pricing` or `/`. Omit domain, query and fragment. |
| Call, email, booking link or linked image/card | Put `data-umami-event="book_demo"` on the actual `a href`, `button` or `summary`. | Click tracking → Event name. Add an Event goal with the identical name when this is a conversion. |
| Successful form, booking or purchase | Use a verified provider confirmation or a dedicated return page reached after success. | Verify delivery separately. A visit counts visits, including reloads. A submit click only records intent. |

```html
<a href="/booking/" class="btn" data-umami-event="book_demo">Book a demo</a>
<details><summary data-umami-event="pricing_details">Compare plans</summary>…</details>
```

Use short names like `book_demo` up to 50 characters. Start with an ASCII letter. Use letters, digits, underscores, dots, plus signs, dashes or spaces. Preserve literal plus signs in names like `AI+Generation`. Repeat the name for a shared outcome or use distinct names to compare placements. Keep the homepage header and footer authoritative. Omit tracking from routine navigation unless requested. Never attach field values, email addresses, URLs or extra event properties. Tagging records events on public pages with active Pineapple Umami analytics. Password-protected pages omit click tags and isolated widgets. It does not create saved goals. Use **Add goal** in Properties or **Analytics → Goals** once per desired goal, only when authorized.

For a hosted form or widget, prefer a direct HTTPS fallback link. For a trusted provider snippet that should run in its own sandbox, use Section → Add embed, or HTML-escape the complete snippet once in `data-pb-embed`. Set a descriptive title and a height of 1–5000 pixels (default 400). Keep the fallback visible.

```html
<div aria-label="Book a demo" data-pb-height="600"
     data-pb-embed="&lt;iframe title=&quot;Book a demo&quot; src=&quot;https://forms.example/demo&quot; width=&quot;100%&quot; height=&quot;600&quot;&gt;&lt;/iframe&gt;">
  <a href="https://forms.example/demo" data-umami-event="open_booking">Open booking separately</a>
</div>
```

Replace example addresses with verified provider URLs. This optional sandbox runs only on eligible published paid pages without password protection. Inline and HTTPS scripts, HTTPS form actions and nested HTTPS frames run in the widget's sandbox. Storage, popups, access to the parent page, third-party cookies and provider embedding policies can limit compatibility. Verify the actual integration. Site-wide scripts belong in website custom code settings. The page tracker cannot observe clicks or submissions inside a separate widget.

## Check scripts, forms and fallbacks

On Pineapple builds that publish HTML directly, trusted inline scripts, hosted scripts, ordinary form destinations and provider iframes can run in the published document. Keep editing and inspection usable without scripts. Review scripts before opening Preview. On supported builds, full Preview runs scripts in an isolated frame for verified, unprotected HTML drafts. Comment and SEO inspection, the editor canvas, protected pages and older builds can show the script-free version. Switching modes can reset page state. Preview blocks form submissions and restricts storage and network access. Verify these separately. On older imports, code can stay disabled until an owner reviews and republishes the page. Never republish just to test a script. Use HTTPS for external scripts. The media picker does not upload local JavaScript. Keep one analytics installation per site. Do not copy a previous tracker into the page or add a second listener for tagged clicks.

Use an ordinary form with a verified action when it should submit directly. Confirm success through the destination service. For widgets that need storage or access to the page, verify the provider's ordinary integration instructions and get approval before including trusted code. Review every script, form action and frame source before publishing. Test the real interaction on an authorized test site. Keep fallback content available without JavaScript.

| Component | Useful fallback | Check before launch |
| --- | --- | --- |
| Header and menus | Links that wrap or a native disclosure with visible destinations | Open, close, keyboard navigation and reachable inner links on a phone |
| Contact, newsletter or booking | Visible contact method or verified link to a hosted flow | Connect a supported form, verify labels, consent, validation, success, error and actual delivery using authorized test data |
| [Google Maps](#google-maps-in-pineapple-html-pages) | Verified address and location link | Check the pin, directions and plan support |
| Gallery or carousel | Responsive figures with captions and links to the full images | Verify every image is reachable without a script, including the last slide |
| Marquee or logo strip | One labelled section directly inside main, with a semantic list of logos and links. For continuous motion, use CSS keyframes on a single non-wrapping track. | Use one equal-width visual copy with aria-hidden="true" and remove its links from the tab order. Include the trailing gap in each group and translate the track by exactly half. No JavaScript timer, cloning on load or new block needed. |
| Motion controls | Provide a keyboard and touch accessible pause control and pause on hover. | On keyboard focus or reduced motion, stop the loop, hide the copy and let visitors scroll through the original list. Keep overflow inside the strip. Check all links. |
| [Video](#video-in-pineapple-html-pages) | Direct file with controls or a link to the player | Check playback and captions on mobile and desktop |
| Tabs or modal | In-page sections or a direct resource link | Check keyboard use and an exit path |
| Commerce, search or account controls | Verified link to a supported service | Test the real integration separately with permission |

If a required workflow cannot function, mark it as a launch blocker. Do not simulate a successful submission. Avoid inserting a disabled copy next to an active native component.

## Pineapple contact forms

Use this opt-in only when the owner wants enquiries sent to Pineapple Leads and you have verified that the destination HTML editor offers **Connect to Leads**. If support is absent or unverified, keep the existing working destination or show an ordinary contact link; do not display a new form that cannot send. Keep a visible alternative contact method. On older builds and in editor previews the form cannot send. Never switch an existing destination, newsletter, search, booking, login or payment form to contact collection implicitly.

```html
<form data-pb-form="contact" name="quote" method="post">
  <label>Your name <input name="name" autocomplete="name"></label>
  <label>Email (required) <input type="email" name="email" autocomplete="email" required></label>
  <label>Project details (required) <textarea name="message" maxlength="5000" required></textarea></label>
  <button type="submit">Request a quote</button>
</form>
```

- Keep the site's styling. Give each form a unique name. Use 1–8 named fields with unique names starting with a letter and containing up to 32 ASCII letters, digits, underscores or hyphens. Provide short visible labels (up to 80 characters). Use exactly one required email input.
- Other supported controls are text, tel, textarea, checkbox and single select with 2–8 distinct nonempty option values of up to 80 characters. Use an empty placeholder for a required choice. Leave consent unchecked. Limit each answer to 5,000 characters and all answers to 12,000 combined.
- Keep the submit button unnamed and inside the form. Omit action, submit overrides, custom scripts, hidden routing data and recipients. Never collect passwords, payment details or files. The published renderer supplies the destination. An exported HTML file on its own has no Pineapple delivery service.
- After import, select the form and check **Connect to Leads** or ask page chat to “Connect the existing quote form to Leads and preserve its styling.” Check the active plan, recipient and fallback before publishing. With separate permission, test invalid input, a synthetic enquiry and the success or failure response on the published destination. Verify the Lead and inbox separately, plus any configured webhook. Never submit during routine preflight.

## Google Maps in Pineapple HTML pages

Use a map only for a verified public destination. Ask for a missing address. Keep an ordinary directions link when that is all the visitor needs. Only use inline map markup after confirming **Components → Add Google Maps** is available in the destination HTML editor and the site is eligible. If either check fails or cannot be verified, keep the plain directions link and do not promise an interactive map. On supported destinations, use this dedicated location link:

```html
<a data-pb-map="Tower Bridge, London, UK"
   data-zoom="15" data-map-type="roadmap" data-map-height="360"
   href="https://www.google.com/maps/search/?api=1&amp;query=Tower+Bridge%2C+London%2C+UK">Tower Bridge, London, UK</a>
```

- Replace the example in both attributes and the visible text. HTML-escape the address and URL-encode the same value in the query. Use a plain text label. Keep other links, icons and headings outside this link.
- Set `data-pb-map` to a business name with locality, a complete address or verified coordinates. Zoom defaults to 14 and accepts 0–21. Use `roadmap` or `satellite`. Height defaults to 400 pixels and accepts 200–1600. Use responsive CSS for maximum width and corner radius. Leave at least 200 pixels of space in both dimensions.
- Pineapple loads the map with its own Maps Embed configuration on eligible paid pages. Never include an API key, a Maps script or an iframe in a new export. The link works in standalone HTML, with scripts disabled, on free sites and on older versions. Keep a visible address even if the map is blocked.
- For existing imports, Pineapple recognizes Google place embeds with a query, legacy query embeds with `output=embed` and some named Google Share embeds. Opaque views, routes and custom JavaScript maps need a verified destination. Never infer the pin from the viewport centre. Check the imported map and fallback separately.
- In the HTML editor, select a section, then **Components → Add Google Maps**. Select the Map layer to edit it. Page chat can add or update a map from a supplied address. With MCP, read the current HTML draft and revision, update this link in the complete document and use the existing reviewed replacement flow. Keep publishing separate.
- At the destination, reopen the saved draft, check the pin and link, check scrolling and selection on the canvas, then try map controls in preview at phone and desktop widths. Check the published custom domain only when authorized. Record missing checks.

## Video in Pineapple HTML pages

Use a standard HTML player for a verified, public video file. Replace the example URL and label with the actual asset and description. If only a YouTube or Vimeo page is available, link to it. Never paste a player page into `src` or rely on iframe or script embeds.

```html
<video controls playsinline preload="metadata" aria-label="Studio tour"
       style="display:block;width:100%;height:auto;aspect-ratio:16/9;object-fit:contain">
  <source src="https://media.example.org/tour.mp4" type="video/mp4">
  <a href="https://media.example.org/tour.mp4">Watch the studio tour</a>
</video>
```

- Use a matching aspect ratio, an optional poster and meaningful captions for speech. Host WebVTT captions on HTTPS and check cross-origin access. Confirm the track actually plays on the destination. Include a transcript when needed.
- Prefer user-initiated playback. For autoplay include `muted` and `playsinline`, provide a pause control and respect reduced motion. Never depend on autoplay for essential information.
- Use Pineapple’s native controls only if **Components → Add video** is visible in the destination HTML editor. If it is unavailable, keep the standard HTML player or fallback link and verify the saved preview; do not promise native editing. When the control is available, select a container and choose **Components → Add video**. Select the video itself to change its direct HTTPS MP4, WebM or OGV URL, choose workspace media, set a poster, or adjust playback and size. Existing HTML needs no special attributes. Page chat can insert a supplied file or edit playback.
- Replacing a file replaces its alternative sources. Recheck the retained captions, poster, description and download link against the new content. Save and reopen the draft, then test playback in Preview. Publishing requires separate authorization.
