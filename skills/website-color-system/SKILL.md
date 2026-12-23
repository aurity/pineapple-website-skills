---
name: website-color-system
description: Build, redesign, extend or audit a website, landing page or HTML export with consistent colors. Use when creating pages, styling components, setting up a theme, reconciling imported shades or testing a site-wide color change.
---

# Website color system

Give the site one editable palette. Changing a role once should update every intended use across pages, including shared navigation and footers. Keep unrelated roles independent.

## Start with the website

- Inspect the brand brief, existing theme, CSS variables, component styles and representative pages first. Respect explicit brand choices and the existing design system. On a small edit, reuse the site's tokens and stay within the requested scope.
- For a new site, choose colors from the brand and content. Look at the main action, recurring type, page backgrounds and panels. A photograph, illustration or rarely used effect is weak evidence for a brand color.
- Aim for about eight named roles. Use fewer when sufficient. Add a role when someone would reasonably want to change it separately. A status, chart or accessibility need can justify more. Avoid inventing shades just to fill slots.

| Role | Typical use | Example CSS name |
| --- | --- | --- |
| Primary | Main action and key brand emphasis | `--primary` |
| Secondary | Supporting brand color or alternate action | `--secondary` |
| Primary text | Headings and main reading text | `--ink` |
| Secondary text | Supporting copy, labels and captions | `--muted` |
| Background | Page canvas, also called paper | `--paper` |
| Surface | Cards, menus and raised panels | `--surface` |
| Dark background | Dark sections or shared navigation | `--dark` |
| Border | Dividers and outlines | `--border` |

Adapt roles to the site. A dark site may use dark paper and light primary text. If the header needs its own color, name it Header. Keep dark surfaces independent from text when they serve different purposes. Two roles can share today's value without losing their separate identities.

## Build once and reuse

Apply section background roles to the [full-width section](../website-html-authoring/SKILL.md#make-pineapple-page-sections-movable). Keep the inner wrapper transparent so the same colour reaches both edges. Give inset panels and cards their own surface role when needed.

Use the existing theme, design tokens, builder swatches or shared stylesheet. Define raw values once per theme. Bind components to roles. For multiple files or static exports, generate every page from the same source. Keep role names stable when colors change. Map light and dark modes to the same role names when both exist.

For plain HTML, this example shows the wiring. Choose values for the actual brand.

```css
:root {
  --primary: #146452;
  --secondary: #92432d;
  --ink: #192924;
  --muted: #50605c;
  --paper: #f8f7f2;
  --surface: #ffffff;
  --dark: #142e29;
  --border: #788680;
}
body { background: var(--paper); color: var(--ink); }
.card { background: var(--surface); border: 1px solid var(--border); }
.caption { color: var(--muted); }
.cta { background: var(--primary); color: var(--surface); }
.cta-secondary { background: var(--secondary); color: var(--surface); }
footer { background: var(--dark); color: var(--surface); }
```

Check roles that start with identical colors. A button label and a card surface may both start white and need to change independently. An importer can group them by the original color value even with different variable names. Change Surface in a test copy, inspect the actual label and hover colors, and flag any unintended link before handoff. Preserve the approved palette.

Use a separate foreground such as `--on-primary` when button text should remain independent of the surface color. Use `currentColor` for icons that follow text. Keep intentional logo and artwork colors intact. Define hover, focus and selected states centrally. Derive tints, overlays and shadows from existing roles when appropriate. Preserve visible keyboard focus and a non-color cue for links, errors and selection.

Keep button variants connected to the same palette. Check filled labels against their fill, outlined labels and edges against the surrounding surface, and keyboard focus against adjacent colors. Test a primary color change on a nested page and in the shared header. Spacing, corners, icons and motion should stay intact. Use the [button guidance](../website-html-authoring/references/components.md#shared-buttons) when available.

## Reconcile existing shades

1. Normalize equivalent hex, RGB and HSL values while preserving opacity. Group uses by purpose and state. Prefer an existing named role over creating a new swatch.
2. Merge exact matches with the same purpose. For very close opaque fills or borders, an optional conservative starting point is CIE76 ΔE ≤ 2. Compare each candidate directly with the chosen role. A percentage change in RGB is unreliable. Without a reliable comparison, leave near matches separate for review.
3. Keep distinct named purposes, text, interactive states, status colors, transparency, gradients and artwork out of automatic near-color merging. Preserve contrast and meaningful boundaries. Keep one-offs local. For ambiguous changes, show the proposed match, where it applies and the visible effect before applying it globally.
4. Preserve original values as fallbacks when migrating existing markup. If an export flattens two independent roles into one value, retain the original token mapping where possible and flag any lost editability.

For maps, reuse the site link and focus colors on the visible address. Leave Google map tiles, provider controls and attribution in the provider’s own palette. Exclude those colors when counting website swatches.

On mixed light and dark pages, test the primary button fill against its label separately from accent text on charcoal. If one color cannot meet both needs, keep a deeper fill for light labels and a brighter related accent for dark surfaces. Check normal text at 4.5:1, large text at 3:1 and essential control outlines at 3:1. Measure the rendered background including overlays and hover states.

## Verify before handoff

- Check the homepage and a different template when available, at mobile and desktop widths. Include navigation, cards, forms, buttons, borders, footer and supported modes. Inspect the actual rendered colors, including imagery behind text.
- Target [WCAG AA text contrast](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html) of 4.5:1 for normal text and 3:1 for large text. Check [essential control boundaries and graphics](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html) at 3:1 against adjacent colors.
- In a local preview or disposable copy, temporarily change each shared role in turn. Confirm expected uses change on every sampled page, unrelated roles stay fixed, and restoration returns the original appearance. Reopen the saved draft or export when in scope. Leave the intended final colors in place.
- Report the palette owner, any intentional exceptions and what you actually verified. If rendering or persistence was unavailable, distinguish code inspection from a tested result.
