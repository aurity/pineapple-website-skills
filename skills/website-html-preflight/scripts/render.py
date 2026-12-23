"""Optional script-free Chromium pass over local files only."""

from urllib.parse import quote, unquote, urlsplit

WIDTHS = (390, 1024, 1440)
HOST = "https://export.invalid"
POLICY = (
    "default-src 'none'; script-src 'none'; style-src 'unsafe-inline'; "
    "img-src https: data:; font-src https: data:; media-src https: data:; "
    "base-uri 'none'; form-action 'none'; frame-src 'none'"
)

MEASURE = """async editableSections => {
  const all = [...document.images]
  await Promise.all(all.map(img => {
    img.loading = 'eager'
    return img.decode().catch(() => {})
  }))
  // Measure after entrances, at a reproducible point for decorative loops.
  for (const animation of document.getAnimations()) {
    if (animation.timeline !== document.timeline || animation.playState !== 'running') continue
    const end = animation.effect?.getComputedTiming().endTime
    animation.pause()
    animation.currentTime = Number.isFinite(end) ? end : 0
  }
  const root = document.documentElement
  // Force layout so text revealed by an entrance requests its webfont before measuring.
  void root.offsetHeight
  await document.fonts.ready
  const visible = e => e && e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden'
  const sectionWidths = []
  if (editableSections) {
    // A constrained main can make every section match its parent but miss the canvas.
    const sections = document.querySelectorAll('main > section')
    sections.forEach((el, index) => {
      if (!visible(el)) return
      const {left, right} = el.getBoundingClientRect()
      if (Math.abs(left) <= 1 && Math.abs(right - root.clientWidth) <= 1) return
      const label = el.id ? '#' + el.id : 'section ' + (index + 1)
      sectionWidths.push({label, left: Math.round(left), right: Math.round(right), canvas: root.clientWidth})
    })
  }
  const style = getComputedStyle(root)
  const colors = Object.fromEntries([...style].filter(k => k.startsWith('--'))
      .map(k => [k, style.getPropertyValue(k).trim()])
      .filter(([,v]) => CSS.supports('color', v)))
  const type = {}
  for (const key of ['body', 'h1', 'main p', 'header nav a', 'footer']) {
    const e = [...document.querySelectorAll(key)].find(visible)
    if (!e) continue
    const s = getComputedStyle(e)
    type[key] = [s.fontFamily, s.fontSize, s.fontWeight, s.lineHeight]
  }
  // Compare like variants within a region. Allow a hero and a regular action
  // to share classes but have different heights on the reference page.
  const buttons = new Map()
  const actions = 'a[href], button'
  for (const el of document.querySelectorAll(actions)) {
    if (!(el instanceof HTMLElement) || !visible(el) || !el.checkVisibility({opacityProperty: true, visibilityProperty: true}) ||
        !el.innerText.trim() ||
        el.matches(':disabled,[aria-controls],[aria-expanded],[aria-haspopup],[aria-pressed],[role="switch"],[role="tab"],[role="menuitem"],[type="reset"],[aria-disabled="true"]')) continue
    const names = [...el.classList].sort()
    if (!names.length) continue
    // Native buttons have their own semantics. Links need an explicit action cue.
    if (el.localName === 'a' && !el.matches('[role="button"],[data-pb-button]') &&
        !names.some(name => /(^|[-_])(btn|button|cta|action)([-_]|$)/i.test(name))) continue
    const region = el.closest('header,footer,main')?.localName || 'body'
    const key = region + ' .' + names.join('.')
    const s = getComputedStyle(el)
    // Typed OM preserves auto and percentages, independent of each label's length.
    const computed = el.computedStyleMap()
    const dimensions = ['width','min-width','max-width','height','min-height','max-height']
      .map(property => String(computed.get(property)))
    const appearance = [...dimensions, s.fontFamily, s.fontSize, s.fontWeight, s.lineHeight, s.fontStyle,
      s.textDecoration, s.textShadow, s.wordSpacing, s.fontVariationSettings,
      s.letterSpacing, s.textTransform, s.backgroundImage,
      s.display, s.alignItems, s.justifyContent, s.flexDirection, s.textAlign,
      s.boxSizing, s.padding, s.gap, s.whiteSpace, s.flex, s.flexWrap,
      s.borderRadius, s.borderTop, s.borderRight, s.borderBottom, s.borderLeft,
      s.boxShadow, s.color, s.backgroundColor]
    if (!buttons.has(key)) buttons.set(key, [])
    buttons.get(key).push(appearance)
  }
  return {
    buttons: Object.fromEntries(buttons),
    failedFonts: [...document.fonts].filter(f => f.status === 'error').length,
    overflow: root.scrollWidth - root.clientWidth,
    broken: all.filter(img => !img.naturalWidth && !/^(https?:)?\\/\\//i.test(img.getAttribute('src') || '')).length,
    empty: !document.body.innerText.trim(),
    hiddenHeading: document.querySelector('h1') && ![...document.querySelectorAll('h1')].some(visible),
    colors, type, sectionWidths
  }
}"""


# The offline CSP disables base URLs. Resolve the authored base explicitly without visiting any links.
SOURCE_LINKS = """
hosts => {
  const key = url => url.hostname.replace(/[.]$/, "")
  const previous = new Set(hosts)
  let invalid = 0
  let count = 0
  const parse = (href, base) => {
    try { return new URL(href, base) }
    catch { invalid++; return null }
  }
  const base = parse(document.querySelector("base[href]")?.getAttribute("href") ?? "", location.href) || location.href
  const roots = [document, ...Array.from(document.querySelectorAll("template[data-pb-item],template[data-pb-empty]"), t => t.content)]
  for (const root of roots) {
    for (const link of root.querySelectorAll("a,area[href]")) {
      if (root !== document && link.hasAttribute("data-pb-href")) continue
      const href = link.getAttribute("href") ?? link.getAttributeNS("http://www.w3.org/1999/xlink", "href")
      if (href == null) continue
      const target = parse(href, base)
      if (target && ["http:", "https:"].includes(target.protocol) && previous.has(key(target))) count++
    }
  }
  return { count, invalid }
}
"""


def render(files, pages, origin, source_hosts=()):
    try:
        from playwright.sync_api import Error, sync_playwright
    except ImportError as exc:
        raise RuntimeError("Browser checks require Playwright for Python and Chromium") from exc

    def serve(route):
        u = urlsplit(route.request.url)
        key = unquote(u.path).lstrip("/")
        if f"{u.scheme}://{u.netloc}" not in (HOST, origin) or key not in files:
            return route.abort()
        path = files[key]
        if route.request.resource_type == "document":
            if key not in pages or route.request.frame.parent_frame:
                return route.abort()
            return route.fulfill(
                path=path,
                content_type="text/html; charset=utf-8",
                headers={
                    "Content-Security-Policy": POLICY,
                    "X-DNS-Prefetch-Control": "off",
                },
            )
        if route.request.resource_type in ("image", "media", "font"):
            return route.fulfill(path=path, headers={"Access-Control-Allow-Origin": "*"})
        route.abort()

    base = {}
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            context = browser.new_context(
                java_script_enabled=False, service_workers="block", offline=True
            )
            context.route("**/*", serve)
            if source_hosts:
                validator = context.new_page()
                try:
                    source_hosts = validator.evaluate(
                        r'hosts => hosts.map(h => new URL("https://" + h).hostname.replace(/[.]$/, ""))',
                        source_hosts,
                    )
                except Error as exc:
                    raise ValueError("Invalid --source-host hostname") from exc
                finally:
                    validator.close()
            for item in sorted(pages.values(), key=lambda p: p.route != "/"):
                page = context.new_page()
                page.set_default_timeout(10000)
                try:
                    for width in WIDTHS:
                        page.set_viewport_size({"width": width, "height": 900})
                        # Start at the target width so a resize transition cannot skew computed styles.
                        page.goto(HOST + "/" + quote(item.file), wait_until="load")
                        if width == WIDTHS[0] and source_hosts:
                            links = page.evaluate(SOURCE_LINKS, source_hosts)
                            if links["invalid"]:
                                item.issue("invalid-url", "Check invalid link or base URL", "error")
                            count = links["count"]
                            if count:
                                item.issue("source-host", f"{count} link(s) still point to a previous site host", "error")
                        result = page.evaluate(MEASURE, item.editable_sections)
                        for section in result["sectionWidths"]:
                            item.issue(
                                "section-width",
                                f"{section['label']} at {width}px spans {section['left']}–{section['right']}px. "
                                f"Expected 0–{section['canvas']}px. Move width limits and gutters inside the section.",
                                "error",
                            )
                        if result["overflow"] > 1:
                            item.issue("overflow", f"Horizontal overflow at {width}px", "error")
                        if result["failedFonts"]:
                            item.issue("font-load", f"Check {result['failedFonts']} failed font face(s) offline at {width}px")
                        if result["broken"]:
                            item.issue(
                                "image-decode",
                                f"Check {result['broken']} local image(s) at {width}px",
                                "error",
                            )
                        if result["empty"]:
                            item.issue("empty", f"No visible body text at {width}px", "error")
                        if result["hiddenHeading"]:
                            item.issue("heading-hidden", f"Check hidden H1 at {width}px")
                        if item.route == "/":
                            base[width] = result
                        elif width in base:
                            if result["colors"] != base[width]["colors"]:
                                item.issue(
                                    "palette-drift",
                                    "Root color variables differ from the homepage",
                                )
                            for key, styles in result["buttons"].items():
                                reference = base[width]["buttons"].get(key)
                                if reference and any(style not in reference for style in styles):
                                    item.issue(
                                        "button-drift",
                                        f"Compare {key} with the homepage at {width}px",
                                    )
                            for selector, values in result["type"].items():
                                if (
                                    selector in base[width]["type"]
                                    and base[width]["type"][selector] != values
                                ):
                                    item.issue(
                                        "type-drift",
                                        f"Compare {selector} with the homepage at {width}px",
                                    )
                except Error:
                    item.issue("render", "Could not complete browser checks", "error")
                finally:
                    page.close()
            browser.close()
    except Error as exc:
        raise RuntimeError("Chromium unavailable. Install the Playwright Chromium browser.") from exc
