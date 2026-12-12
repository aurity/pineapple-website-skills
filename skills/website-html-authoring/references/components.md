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

## Plan for a script-free page

For Pineapple standalone HTML, plan for scripts, nested frames and form submissions to be unavailable. A visual match alone cannot verify an integration. Confirm supported native alternatives in the target version. Do not add private editor attributes or promise automatic conversion.

| Component | Useful fallback | Check before launch |
| --- | --- | --- |
| Header and menus | Links that wrap or a native disclosure with visible destinations | Open, close, keyboard navigation and reachable inner links on a phone |
| Contact, newsletter or booking | Visible contact method or verified link to a hosted flow | Connect a supported form, verify labels, consent, validation, success, error and actual delivery using authorized test data |
| [Google Maps](#google-maps-in-pineapple-html-pages) | Verified address and location link | Check the pin, directions and plan support |
| Gallery or carousel | Responsive figures with captions and links to the full images | Verify every image is reachable without a script, including the last slide |
| Marquee or logo strip | A single wrapping list in reading order | Avoid duplicate announcements. Respect reduced motion and provide pause or stop when motion continues |
| [Video](#video-in-pineapple-html-pages) | Direct file with controls or a link to the player | Check playback and captions on mobile and desktop |
| Tabs or modal | In-page sections or a direct resource link | Check keyboard use and an exit path |
| Commerce, search or account controls | Verified link to a supported service | Test the real integration separately with permission |

If a required workflow cannot function, mark it as a launch blocker. Do not simulate a successful submission. Avoid inserting a disabled copy next to an active native component.

## Google Maps in Pineapple HTML pages

Use a map only for a verified public destination. Ask for a missing address. Keep an ordinary directions link when that is all the visitor needs. For an inline map on a Pineapple version that supports HTML maps, add this dedicated location link to the relevant section.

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
- In supported Pineapple HTML editors, select a container and choose **Components → Add video**. Select the video itself to change its direct HTTPS MP4, WebM or OGV URL, choose workspace media, set a poster, or adjust playback and size. Existing HTML needs no special attributes. Page chat can insert a supplied file or edit playback.
- Replacing a file replaces its alternative sources. Recheck the retained captions, poster, description and download link against the new content. Save and reopen the draft, then test playback in Preview. Publishing requires separate authorization.
