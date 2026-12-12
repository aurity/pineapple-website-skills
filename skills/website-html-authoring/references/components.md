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
| Map | Street address plus a real directions link | Confirm destination and accessible directions |
| Gallery or carousel | Responsive figures with captions and links to the full images | Verify every image is reachable without a script, including the last slide |
| Marquee or logo strip | A single wrapping list in reading order | Avoid duplicate announcements. Respect reduced motion and provide pause or stop when motion continues |
| Tabs, video or modal | In-page sections, a playable video with controls or a direct resource link | Check keyboard use, playback, captions and an exit path |
| Commerce, search or account controls | Verified link to a supported service | Test the real integration separately with permission |

If a required workflow cannot function, mark it as a launch blocker. Do not simulate a successful submission. Avoid inserting a disabled copy next to an active native component.
