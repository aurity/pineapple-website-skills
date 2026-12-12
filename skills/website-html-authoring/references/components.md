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

For Pineapple standalone HTML, assume imported scripts and frames are disabled. Only explicitly connected contact forms on supported builds can submit. A visual match alone cannot verify an integration. Confirm supported native alternatives in the target version. Do not add private editor attributes or promise automatic conversion.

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

## Pineapple contact forms

Use this opt-in only when the owner wants enquiries sent to Pineapple Leads and the destination supports **Connect to Leads**. Keep a visible alternative contact method. On older builds and in editor previews the form cannot send. Never switch an existing destination, newsletter, search, booking, login or payment form to contact collection implicitly.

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
