#!/usr/bin/env python3
"""Local, read-only checks for a folder of exported HTML. Python 3.10+."""

import argparse
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
from urllib.parse import parse_qs, unquote, urljoin, urlsplit

from cms import FIELDS, CollectionChecks, check_templates

LOCAL = "https://export.invalid"
VOID = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "param",
    "source",
    "track",
    "wbr",
}


# HTMLParser leaves optional end tags open. Account for sibling text fields
# without treating arbitrary nested markup as editable plain text.
CLOSES_PARAGRAPH = set(
    "address article aside blockquote details div dl fieldset figcaption figure footer form "
    "h1 h2 h3 h4 h5 h6 header hgroup hr main menu nav ol p pre search section table ul".split()
)
# A new sibling closes the previous entry only within the same list/table.
DEFINITIONS = ({"dt", "dd"}, {"dl"})
CELLS = ({"th", "td"}, {"tr", "table"})
ROW_GROUP = ({"thead", "tbody", "tfoot", "tr"}, {"table"})
IMPLIED_END = {
    "thead": ROW_GROUP, "tbody": ROW_GROUP, "tfoot": ROW_GROUP,
    "li": ({"li"}, {"ul", "ol", "menu"}), "dt": DEFINITIONS, "dd": DEFINITIONS,
    "th": CELLS, "td": CELLS, "tr": ({"tr"}, {"table", "thead", "tbody", "tfoot"}),
}


def clean(value):
    return " ".join(value.split())


def page_path(file):
    name = PurePosixPath(file)
    if name.name in ("index.html", "index.htm"):
        return "/" if str(name.parent) == "." else f"/{name.parent}/"
    return "/" + file


def css_urls(css):
    # Ordinary CSS url() values. Complex escaped references still need browser checks.
    for match in re.finditer(
        r"""url\(\s*(?:"([^"]*)"|'([^']*)'|([^)]*?))\s*\)""",
        re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL),
        re.IGNORECASE,
    ):
        yield next(s for s in match.groups() if s is not None).strip()


class Page(HTMLParser):
    def inspect_url(self, value):
        try:
            return urlsplit(value)
        except ValueError:
            self.issue("invalid-url", "Invalid URL", "error")
            return urlsplit("")

    def __init__(self, file, editable_sections=False):
        super().__init__()
        self.file = file
        self.editable_sections = editable_sections
        self.main_sections = 0
        self.route = page_path(file)
        self.stack = []
        self.tags = Counter()
        self.meta = {}
        self.ids = set()
        self.refs = []
        self.events = []
        self.cms = CollectionChecks(self)
        self.landmarks = defaultdict(list)
        self.findings = []
        self.css = []
        self.font_source = False
        self.title = ""
        self.heading = ""
        self.lang = ""
        self.contact_forms = {}

    def issue(self, code, detail, level="review"):
        self.findings.append((self.file, level, code, detail))

    def page_check(self):
        """Only include fields needed to compare an export with its destination."""
        keys = ("description", "canonical", "robots", "og:title", "og:description",
                "og:url", "og:image", "og:image:alt", "twitter:card")
        return {
            "file": self.file,
            "route": self.route,
            "title": self.title,
            "h1": self.heading,
            **{key: self.meta.get(key, "") for key in keys},
            "contact_forms": sorted(self.contact_forms),
        }

    def check_section(self, tag, attrs, parents):
        if not parents or tag in ("script", "style", "template"):
            return
        parent = parents[-1]
        line = self.getpos()[0]
        if parent == "body":
            if tag in ("header", "main", "footer"):
                return
            if tag == "a" and attrs.get("href", "").startswith("#") and (
                "data-skip-link" in attrs or {"skip", "skip-link", "skip-to-content"}.intersection(attrs.get("class", "").split())
            ):
                return
            self.issue("editable-sections", f"Check <{tag}> on line {line} for page content outside main")
        elif parent == "main":
            if tag != "section":
                self.issue("editable-sections", f"Place <{tag}> on line {line} inside a section")
                return
            self.main_sections += 1
            if "data-pb-collection" in attrs:
                self.issue("editable-sections", f"Move the collection marker on line {line} inside the section")
        elif tag == "section" and "main" in parents:
            self.issue("editable-sections", f"Make the section on line {line} a direct child of main")

    def handle_starttag(self, tag, attrs):
        if tag in IMPLIED_END:
            siblings, boundaries = IMPLIED_END[tag]
            for parent, _, _ in reversed(self.stack):
                if parent in boundaries or parent == "template":
                    break
                if parent in siblings:
                    self.handle_endtag(parent)
                    if tag in ("thead", "tbody", "tfoot") and parent == "tr" and self.stack and self.stack[-1][0] in ("thead", "tbody", "tfoot"):
                        self.handle_endtag(self.stack[-1][0])
                    break
        if tag in CLOSES_PARAGRAPH and self.stack and self.stack[-1][0] == "p":
            self.handle_endtag("p")
        self.cms.start(tag, attrs)
        if tag in VOID:
            self.cms.close(len(self.stack))
        a = {key: (value or "").strip() for key, value in attrs}
        parents = [t for t, _, _ in self.stack]
        if "template" in parents:
            if tag not in VOID:
                self.stack.append((tag, a, []))
            return
        if self.editable_sections:
            self.check_section(tag, a, parents)
        self.cms.binding(tag, a, void=tag in VOID)
        self.tags[tag] += 1
        if "data-umami-event" in a:
            event = a["data-umami-event"]
            names = [value for key, value in attrs if key == "data-umami-event"]
            if len(names) > 1:
                self.issue("event-duplicate", "Set only one click event on a control", "error")
            elif tag not in ("a", "button", "summary") or (tag == "a" and not a.get("href")):
                self.issue("event-target", "Tag the link, button or summary that gets clicked", "error")
            elif not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.+ -]{0,49}", names[0] or ""):
                self.issue("event-name", "Use a static name starting with a letter, up to 50 characters", "error")
            elif names[0] != event:
                self.issue("event-whitespace", "Remove trailing spaces; the live tracker trims event names", "error")
            elif "data-pb-frame-only" in a or any("data-pb-frame-only" in props for _, props, _ in self.stack):
                self.issue("event-removed", "Import removes controls inside data-pb-frame-only", "error")
            elif any(t == "section" and "data-pb-draft" in attrs for t, attrs, _ in self.stack):
                self.issue("event-draft", "Draft sections cannot send published clicks")
            elif a.get("aria-disabled", "").lower() == "true" or (tag == "button" and "disabled" in a):
                self.issue("event-disabled", "Disabled controls cannot send clicks")
            else:
                self.events.append({"file": self.file, "line": self.getpos()[0], "event": event})
                if tag == "button" and ("form" in parents or "form" in a):
                    self.issue("event-intent", "A button click cannot confirm form delivery")
        if any(key.startswith("data-umami-event-") for key in a):
            self.issue("event-data", "Remove extra event properties before import", "error")
        if "data-pb-embed" in a:
            if tag != "div" or not a["data-pb-embed"]:
                self.issue("embed-code", "Use a div with an escaped provider snippet", "error")
            height = a.get("data-pb-height", "400")
            if not re.fullmatch(r"[0-9]{1,4}", height) or not 1 <= int(height) <= 5000:
                self.issue("embed-height", "Use an embed height from 1 to 5000 pixels", "error")
            if not a.get("aria-label"):
                self.issue("embed-title", "Give the embed a descriptive aria-label")
            self.issue("embed-review", "Review trusted code, provider compatibility and fallback before publishing")

        if tag == "input" and a.get("type", "").lower() == "image" and a.get("src"):
            self.refs.append(("asset", a["src"]))
        if tag == "html":
            self.lang = a.get("lang")
        if tag in ("header", "footer", "main") and not set(parents).intersection(
            {"main", "article", "section", "aside", "nav", "header", "footer"}
        ):
            self.landmarks[tag].append([])
        if tag == "meta":
            key = (a.get("name") or a.get("property", "")).lower()
            if key:
                if key in self.meta and key in ("description", "viewport", "og:url"):
                    self.issue("duplicate-meta", key)
                self.meta.setdefault(key, a.get("content", ""))
        if tag == "link":
            rel = a.get("rel", "").lower().split()
            href = a.get("href", "")
            if ("preload" in rel and a.get("as", "").lower() == "font") or (
                "stylesheet" in rel and self.inspect_url(href).hostname in ("fonts.googleapis.com", "use.typekit.net")
            ):
                self.font_source = True
            if "canonical" in rel:
                if "canonical" in self.meta:
                    self.issue("duplicate-canonical", "Use one canonical URL")
                self.meta["canonical"] = href
            if "stylesheet" in rel:
                if not href.startswith("https://"):
                    self.issue("stylesheet", "Inline local styles before import", "error")
                self.refs.append(("asset", href))
            if "icon" in rel:
                self.refs.append(("asset", href))
        if a.get("id"):
            if a["id"] in self.ids:
                self.issue("duplicate-id", a["id"], "error")
            self.ids.add(a["id"])
        if tag == "video":
            if "autoplay" in a:
                if "muted" not in a or "playsinline" not in a:
                    self.issue("video-autoplay", "Use muted inline autoplay or manual playback", "error")
            elif "controls" not in a:
                self.issue("video-controls", "Provide video controls for script-free playback", "error")
        if any("data-pb-map" in attrs for _, attrs, _ in self.stack):
            self.issue("map-label", "Keep only plain text in a map link", "error")
        if "data-pb-map" in a:
            location = a["data-pb-map"]
            if tag != "a" or not location or len(location) > 512:
                self.issue("map-location", "Use a map link with a verified address", "error")
            href = self.inspect_url(a.get("href", ""))
            params = parse_qs(href.query, keep_blank_values=True)
            if not (
                href.scheme == "https"
                and href.netloc == "www.google.com"
                and href.path.rstrip("/") == "/maps/search"
                and params.get("api") == ["1"]
                and params.get("query") == [location]
            ):
                self.issue("map-link", "Match the Google Maps search link to the map address", "error")
            if a.get("data-map-type", "roadmap") not in ("roadmap", "satellite"):
                self.issue("map-type", "Choose roadmap or satellite", "error")
            for field, lo, hi in (("data-zoom", 0, 21), ("data-map-height", 200, 1600)):
                value = a.get(field)
                if value is not None and not (
                    re.fullmatch(r"[0-9]{1,4}", value) and lo <= int(value) <= hi
                ):
                    self.issue("map-size", f"Use {lo}–{hi} for {field}", "error")
        for attr in ("href", "src"):
            url = a.get(attr, "")
            if re.search(r"google(?:apis)?\.com/maps", url, re.IGNORECASE) and "key" in parse_qs(
                url.partition("?")[2]
            ):
                self.issue("map-key", "Remove the Google Maps API key before export", "error")
        if tag in ("a", "area") and "href" in a:
            self.refs.append(("link", a["href"]))
        if tag == "a" and "href" not in a and not a.get("id"):
            self.issue("link", "Anchor without destination")
        if tag in ("a", "button") and set(parents).intersection({"a", "button"}):
            self.issue("nested-control", "Separate nested links and buttons", "error")
        if tag == "img":
            if "alt" not in a:
                self.issue("alt", "Image lacks an alt attribute", "error")
            if not a.get("src") and not a.get("srcset"):
                self.issue("image", "Image has no source", "error")
            if not (a.get("width") and a.get("height")):
                self.issue("image-size", "Check intrinsic dimensions or reserved space")
            if a.get("alt"):
                for _, _, text in self.stack:
                    text.append(a["alt"])
        if tag == "script" and self.inspect_url(a.get("src", "")).path.endswith("/webfont.js"):
            self.font_source = True
        self.media_refs(tag, a)
        if a.get("style"):
            self.css.append(a["style"])
        if (tag == "script" and a.get("type", "").lower() != "application/ld+json") or any(
            key.startswith("on") for key in a
        ):
            self.issue("script", "Review code before interactive Preview or publication and verify the fallback without scripts")
            if tag == "script" and ("data-website-id" in a or "analytics.pineapplebuilder.com/script.js" in a.get("src", "")):
                self.issue("duplicate-tracker", "Check for a second tracker before enabling Pineapple analytics")
        if tag == "form" and a.get("data-pb-form") == "contact":
            name = a.get("name") or "contact"
            if name in self.contact_forms or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,31}", name):
                self.issue("contact-name", "Give each contact form a unique simple name", "error")
            if a.get("action") not in (None, "", "#") or a.get("method", "").lower() != "post":
                self.issue("contact-target", "Use method=post without an action", "error")
            self.contact_forms[name] = []
            self.issue("contact-delivery", "Confirm Connect to Leads support and separately verify authorized delivery")
        elif tag in ("form", "iframe", "object", "embed"):
            self.issue("integration", f"Verify or replace <{tag}> for the destination")
        if tag in ("button", "input", "select", "textarea", "fieldset"):
            form = next((f for t, f, _ in reversed(self.stack) if t == "form"), {})
            if form.get("data-pb-form") == "contact":
                self.contact_control(form.get("name") or "contact", tag, a)
        if tag == "button" and "type" not in a:
            self.issue("button-type", "Specify the button type")
        if tag not in VOID:
            text = []
            self.cms.capture_caption(tag, a, text)
            self.stack.append((tag, a, text))

    def media_refs(self, tag, a):
        if tag in ("img", "audio", "video", "source", "track", "image", "use"):
            for attr in ("src", "poster", "href", "xlink:href"):
                if attr in a and not a[attr].startswith("#"):
                    self.refs.append(("asset", a[attr]))
            # A comma can be inside a URL. Only a trailing comma or a
            # descriptor separator terminates the current candidate.
            remaining = a.get("srcset", "")
            while remaining:
                field, *rest = remaining.split(maxsplit=1)
                self.refs.append(("asset", field.rstrip(",")))
                remaining = rest[0] if rest else ""
                if not field.endswith(","):
                    remaining = remaining.partition(",")[2].strip()

    def handle_data(self, data):
        if self.stack and self.stack[-1][0] == "script" and re.search(
            r"\b(?:new\s+FontFace|WebFont\.load)\s*\(|fonts\.googleapis\.com/css", data
        ):
            self.font_source = True
        if self.stack and self.stack[-1][0] == "style":
            self.css.append(data)
        if any(t in ("template", "script", "style") for t, _, _ in self.stack):
            return
        if self.editable_sections and self.stack and self.stack[-1][0] in ("main", "body") and data.strip():
            self.issue("editable-sections", f"Place loose text on line {self.getpos()[0]} inside a section")
        for tag, props, text in self.stack:
            if tag in ("a", "title", "button", "h1", "figcaption") or "data-pb-field" in props or "data-pb-caption" in props:
                text.append(data)

    def handle_endtag(self, tag):
        index = next(
            (i for i in range(len(self.stack) - 1, -1, -1) if self.stack[i][0] == tag),
            None,
        )
        if index is None:
            return
        _, a, parts = self.stack[index]
        if not any(t == "template" for t, _, _ in self.stack):
            for _, props, text in self.stack[index:]:
                if "data-pb-field" in props:
                    value = "".join(text).strip()
                    if self.cms.values.setdefault(props["data-pb-field"], value) != value:
                        self.issue("cms-value", "Keep repeated text fields consistent on this page", "error")
        if self.cms.depth is not None and any(
            t == "template" and ("data-pb-item" in attrs or "data-pb-empty" in attrs)
            for t, attrs, _ in self.stack[index + 1:]
        ):
            self.cms.error("unclosed", "Close each CMS template explicitly")
        self.cms.close(index)
        del self.stack[index:]
        if any(t == "template" for t, _, _ in self.stack):
            return
        text = clean("".join(parts))
        if tag == "title" and not any(t == "svg" for t, _, _ in self.stack):
            self.title = text
        if tag == "h1":
            self.heading = text
        if "data-pb-map" in a and not text:
            self.issue("map-label", "Keep the address visible as text", "error")
        if tag in ("a", "button"):
            label = a.get("aria-label") or text or a.get("aria-labelledby")
            if not label:
                self.issue("control-name", f"Check accessible name of <{tag}>")
            if tag == "button" and not any(t == "form" for t, _, _ in self.stack):
                self.issue("action", "Check button behavior without scripts")
            for t, _, _ in self.stack:
                if t in ("header", "footer") and self.landmarks[t]:
                    target = urljoin(LOCAL + self.route, a.get("href", "")) if tag == "a" else ""
                    self.landmarks[t][-1].append((label, target, a.get("data-umami-event")))

    def contact_control(self, name, tag, attrs):
        if tag == "fieldset":
            if "disabled" in attrs:
                self.issue("contact-fields", "Remove disabled fieldsets", "error")
            return
        overrides = {"form", "dirname", "formaction", "formmethod", "formenctype", "formtarget", "formnovalidate"}
        if overrides.intersection(attrs):
            self.issue("contact-target", "Keep controls and submission settings inside one form", "error")
        if "disabled" in attrs:
            return
        kind = tag
        if tag in ("button", "input"):
            kind = attrs.get("type", "").lower() or ("submit" if tag == "button" else "text")
            if kind in ("reset", "button"):
                return
            if kind != "submit" and (tag == "button" or kind not in ("text", "tel", "checkbox", "email")):
                self.issue("contact-fields", "Unsupported contact control", "error")
        if kind != "submit" and (
            "readonly" in attrs or "multiple" in attrs
            or re.search(r"(?:^|\s)(?:cc-|current-password|new-password|one-time-code)", attrs.get("autocomplete", ""), re.IGNORECASE)
        ):
            self.issue("contact-fields", "Use editable fields without sensitive data or multiple selection", "error")
        self.contact_forms[name].append((kind, attrs))

    def inspect(self):
        if self.editable_sections and not self.main_sections:
            self.issue("editable-sections", "Add at least one section directly inside main")
        if self.cms.depth is not None:
            self.cms.error("unclosed", "Close the collection wrapper")
            self.cms.close(0)
        for controls in self.contact_forms.values():
            fields = [(kind, a) for kind, a in controls if kind != "submit"]
            names = [a.get("name", "").lower() for _, a in fields]
            emails = [a for kind, a in fields if kind == "email"]
            if len(emails) != 1 or "required" not in emails[0]:
                self.issue("contact-email", "Include one required email field", "error")
            if not any(kind == "submit" for kind, _ in controls) or any(kind == "submit" and a.get("name") for kind, a in controls):
                self.issue("contact-submit", "Include an unnamed submit button", "error")
            if (
                len(fields) > 8 or len(set(names)) != len(names)
                or any(not re.fullmatch(r"[a-z][a-z0-9_-]{0,31}", key) for key in names)
                or {"constructor", "prototype"}.intersection(names)
            ):
                self.issue("contact-fields", "Use up to eight supported fields with unique simple names", "error")
        if self.tags["base"]:
            self.issue("base", "Resolve relative paths before removing the base element")
        if not self.lang:
            self.issue("language", "Set the document language")
        if not self.title or not self.meta.get("description"):
            self.issue("metadata", "Supply a title and meta description", "error")
        if "width=device-width" not in self.meta.get("viewport", "").replace(" ", "").lower():
            self.issue("viewport", "Check viewport width", "error")
        if self.tags["h1"] != 1 or not self.heading:
            self.issue("h1", "Check for one meaningful page heading")
        for tag in ("header", "main", "footer"):
            if len(self.landmarks[tag]) != 1:
                self.issue("landmark", f"Check site-level <{tag}> count and nesting")
        for key in ("canonical", "og:url", "og:image"):
            value = self.meta.get(key, "")
            try:
                url = urlsplit(value)
                valid = url.scheme == "https" and bool(url.hostname) and not re.search(r"\s", value)
            except ValueError:
                valid = False
            if not valid:
                self.issue("seo-url", f"Confirm absolute HTTPS {key}")
            elif url.hostname in (
                "localhost",
                "127.0.0.1",
                "::1",
            ) or url.hostname.endswith(".localhost"):
                self.issue("preview-host", f"Replace local {key} before launch", "error")
        for key in ("og:title", "og:description", "og:image:alt"):
            if not self.meta.get(key):
                self.issue("social", f"Supply {key}")
        if self.meta.get("og:url") and self.meta["og:url"] != self.meta.get("canonical"):
            self.issue("canonical", "Check canonical and og:url mismatch")
        if "noindex" in self.meta.get("robots", "").lower():
            self.issue("indexing", "Confirm noindex is intentional")
        if self.meta.get("og:image"):
            self.refs.append(("share", self.meta["og:image"]))
        embedded_font = False
        # A review signal only. Effects and embedded artwork can inflate this count.
        literals = set()
        for css in self.css:
            if re.search(r"@font-face\b|@import[^;]*(?:fonts\.googleapis\.com|use\.typekit\.net)", re.sub(r"/\*.*?\*/", "", css, flags=re.S), re.I):
                self.font_source = True
            for value in re.findall(r"#[a-fA-F0-9]{3,8}\b", css):
                value = value.lower()
                if len(value) in (4, 5):
                    value = "#" + "".join(c * 2 for c in value[1:])
                if len(value) in (7, 9):
                    literals.add(value)
            for url in css_urls(css):
                if not embedded_font and re.match(r"data:(?:font/woff2?|application/font-woff2?);base64,", url, re.I):
                    self.issue("embedded-font", "Use theme fonts when available. Verify any required custom font and avoid duplicate sources.")
                    embedded_font = True
                if not url.startswith("#"):
                    self.refs.append(("asset", url))
        if self.font_source:
            self.issue("font-source", "Check for duplicate font loading. Let Pineapple supply theme fonts and verify custom exceptions.")
        if len(literals) > 10:
            self.issue(
                "color-inventory",
                "Review repeated CSS hex values and their purposes before adding global swatches",
            )


def inventory(root):
    files = {}
    for path in root.rglob("*"):
        name = path.relative_to(root)
        if any(p.startswith(".") or p in ("node_modules", "__MACOSX") for p in name.parts):
            continue
        if path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(root):
            files[name.as_posix()] = path
    return files


def image_digest(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(65536), b""):
            digest.update(chunk)
    return digest.digest()


def check(root, origin="", browser=False, source_hosts=(), complete_cms=False, editable_sections=False):
    files = inventory(root)
    pages = {}
    for name in sorted(files):
        if name.lower().endswith((".html", ".htm")):
            p = Page(name, editable_sections=editable_sections)
            pages[name] = p
            try:
                p.feed(files[name].read_text(encoding="utf-8-sig"))
                p.close()
                p.inspect()
            except (UnicodeError, ValueError, AssertionError):
                p.issue("parse", "Check UTF-8 encoding and HTML syntax", "error")
    if not pages:
        raise ValueError("No HTML documents found. Supply the extracted site folder.")
    # Top-level 404 and sitemap pages are omitted from the ZIP import plan.
    cms_pages = [p for p in pages.values() if not re.fullmatch(r"(?:site-?map|404)(?:/index)?\.html?", p.file, re.I)]
    templates = check_templates(cms_pages, complete_cms)
    home = next((p for p in pages.values() if p.route == "/"), None)
    for name in sorted(files):
        if name.lower().endswith((".woff", ".woff2", ".ttf", ".otf", ".eot")):
            (home or next(iter(pages.values()))).issue("font-asset", f"Check {name} against the saved theme. Omit files for theme fonts.")
    if not home:
        next(iter(pages.values())).issue("homepage", "Confirm which page owns the shared layout")
    seen = {}
    media = defaultdict(set)
    share_images = defaultdict(list)
    digests = {}
    for p in pages.values():
        for key, value in (
            ("title", p.title),
            ("description", p.meta.get("description")),
            ("canonical", p.meta.get("canonical")),
            ("route", p.route),
        ):
            if not value:
                continue
            identity = (
                key,
                clean(value).casefold() if key in ("title", "description") else value,
            )
            if identity in seen:
                p.issue(
                    "duplicate-" + key,
                    f"Also used by {seen[identity]}",
                    "error" if key == "route" else "review",
                )
            seen[identity] = p.file
        if (
            origin
            and p.meta.get("canonical")
            and p.meta["canonical"].rstrip("/") != (origin + p.route).rstrip("/")
        ):
            p.issue("route-canonical", "Confirm canonical URL matches the intended route")
        if home:
            for tag in ("header", "footer"):
                if p.landmarks[tag] != home.landmarks[tag]:
                    p.issue(
                        "shared-" + tag,
                        "Link labels, order, targets or tracking differ from the homepage",
                    )
        for kind, ref in set(p.refs):
            if ref.startswith("data:") and kind == "asset":
                continue
            if not ref or ref == "#" or ref.lower().startswith(("javascript:", "file:")):
                p.issue("destination", f"Empty or unusable {kind} destination", "error")
                continue
            if kind == "link" and ref.lower().startswith(("mailto:", "tel:", "sms:")):
                continue
            try:
                u = urlsplit(urljoin(LOCAL + p.route, ref))
                if (
                    not u.hostname
                    or any(c.isspace() for c in u.netloc)
                    or u.scheme not in ("https", "http")
                ):
                    raise ValueError()
            except ValueError:
                p.issue("invalid-url", f"Invalid {kind} URL", "error")
                continue
            if u.scheme != "https":
                p.issue(
                    "insecure-url",
                    f"Check HTTP {kind}",
                    "error" if kind != "link" else "review",
                )
            if f"{u.scheme}://{u.netloc}" not in (LOCAL, origin):
                p.issue("external", f"Verify hosted {kind} separately")
                if kind == "share":
                    share_images[u._replace(fragment="").geturl()].append(p)
                continue
            path = unquote(u.path).lstrip("/")
            target = next(
                (
                    n
                    for n in (
                        path,
                        path.rstrip("/") + "/index.html" if path.strip("/") else "index.html",
                        path.rstrip("/") + "/index.htm" if path.strip("/") else "index.htm",
                    )
                    if n in files
                ),
                None,
            )
            if target is None:
                p.issue("missing-" + kind, f"Unresolved path /{path}", "error")
            elif kind in ("share", "asset") and (target in pages or not files[target].stat().st_size):
                p.issue("invalid-media", "Expected a non-empty media file at /" + path, "error")
            elif kind == "share":
                if target not in digests:
                    digests[target] = image_digest(files[target])
                share_images[digests[target]].append(p)
            elif (
                kind == "link"
                and target in pages
                and u.fragment
                and unquote(u.fragment) not in pages[target].ids
            ):
                p.issue("fragment", f"Missing target on {target}", "error")
            elif kind == "asset":
                media[PurePosixPath(target).name].add(target)
    for group in share_images.values():
        if len(group) > 1:
            for page in group:
                page.issue("reused-share-image", f"{len(group)} pages share this og:image. Confirm it fits each page.")
    if browser:
        from render import render

        render(files, pages, origin, source_hosts)
    findings = {f for p in pages.values() for f in p.findings}
    for name, paths in media.items():
        if len(paths) > 1:
            findings.add(("*", "review", "media-name", f"Several files are named {name}"))
    return {
        "pages": len(pages),
        "page_checks": [page.page_check() for page in pages.values()],
        "browser": browser,
        "templates": templates,
        "collections": [row for page in cms_pages for row in page.cms.rows],
        "events": [event for page in pages.values() for event in page.events],
        "findings": [
            dict(zip(("file", "level", "code", "detail"), entry)) for entry in sorted(findings)
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", type=Path, help="Folder of exported pages and assets")
    parser.add_argument("--origin", default="", help="Treat this HTTPS origin as the local export")
    parser.add_argument("--source-host", action="append", default=[],
                        help="With --browser, flag navigation to a previous hostname (repeatable)")
    parser.add_argument("--expect-event", action="append", default=[], help="Require this exact click event (repeatable)")
    parser.add_argument("--expect-collection", action="append", choices=FIELDS, default=[],
                        help="Require this CMS source in the export (repeatable)")
    parser.add_argument("--expect-template", action="append", default=[],
                        help="Require a CMS layout at this saved path (repeatable)")
    parser.add_argument("--editable-sections", action="store_true", help="Check Pineapple section structure and, with --browser, full canvas width")
    parser.add_argument("--json", action="store_true")
    parser.add_argument(
        "--browser",
        action="store_true",
        help="Also render offline using Playwright Chromium",
    )
    parser.add_argument("--strict", action="store_true", help="Fail on review items too")
    args = parser.parse_args()
    origin = args.origin.rstrip("/")
    if origin and not re.fullmatch(r"https://[A-Za-z0-9.-]+(?::\d+)?", origin):
        parser.error("Use an HTTPS origin without a path")
    if args.source_host and not args.browser:
        parser.error("Use --browser with --source-host to check actual URL resolution")
    if any(not re.fullmatch(r"[\w-]+(?:[.][\w-]+)*[.]?", host) for host in args.source_host):
        parser.error("Use a previous hostname without a scheme, port or path")
    try:
        report = check(args.site.resolve(), origin, args.browser, args.source_host,
                       complete_cms=bool(args.expect_template), editable_sections=args.editable_sections)
    except (OSError, ValueError, ImportError, RuntimeError) as exc:
        parser.error(str(exc))
    for path in sorted(set(args.expect_template) - report["templates"].keys()):
        report["findings"].append(
            {"file": "*", "level": "error", "code": "missing-template", "detail": f"Expected CMS template absent: {path}"}
        )
    sources = {row["source"] for row in report["collections"]}
    for source in sorted(set(args.expect_collection) - sources):
        report["findings"].append(
            {"file": "*", "level": "error", "code": "missing-collection", "detail": f"Expected CMS source absent: {source}"}
        )
    found = {row["event"] for row in report["events"]}
    for event in sorted(set(args.expect_event) - found):
        report["findings"].append(
            {"file": "*", "level": "error", "code": "missing-event", "detail": f"Expected click event absent: {event}"}
        )
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"{report['pages']} pages, {len(report['findings'])} findings")
        if sources:
            print("CMS markup only. Verify records in Pineapple for " + ", ".join(sorted(sources)))
        groups = defaultdict(list)
        for row in report["findings"]:
            groups[row["level"], row["code"], row["detail"]].append(row["file"])
        for (level, code, detail), names in sorted(groups.items()):
            where = names[0] if len(names) == 1 else f"{names[0]} and {len(names) - 1} more"
            line = f"{level}  {code}  {where}  {detail}"
            print("".join(ch if ch.isprintable() else " " for ch in line))
        if groups:
            print(
                "Use --json for individual findings. Review items require a human or destination check."
            )
    return int(any(args.strict or f["level"] == "error" for f in report["findings"]))


if __name__ == "__main__":
    sys.exit(main())
