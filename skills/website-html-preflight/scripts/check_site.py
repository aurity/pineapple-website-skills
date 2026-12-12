#!/usr/bin/env python3
"""Local, read-only checks for a folder of exported HTML. Python 3.10+."""

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urljoin, urlsplit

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
    def __init__(self, file):
        super().__init__()
        self.file = file
        self.route = page_path(file)
        self.stack = []
        self.tags = Counter()
        self.meta = {}
        self.ids = set()
        self.refs = []
        self.landmarks = defaultdict(list)
        self.findings = []
        self.css = []
        self.title = ""
        self.heading = ""
        self.lang = ""
        self.contact_forms = {}

    def issue(self, code, detail, level="review"):
        self.findings.append((self.file, level, code, detail))

    def handle_starttag(self, tag, attrs):
        a = {key: (value or "").strip() for key, value in attrs}
        parents = [t for t, _, _ in self.stack]
        if "template" in parents:
            if tag not in VOID:
                self.stack.append((tag, {}, []))
            return
        self.tags[tag] += 1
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
        if tag == "a" and "href" in a:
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
        if a.get("style"):
            self.css.append(a["style"])
        if (tag == "script" and a.get("type", "").lower() != "application/ld+json") or any(
            key.startswith("on") for key in a
        ):
            self.issue("script", "Check the export without scripts")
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
            self.stack.append((tag, a, []))

    def handle_data(self, data):
        if self.stack and self.stack[-1][0] == "style":
            self.css.append(data)
        if any(t in ("template", "script", "style") for t, _, _ in self.stack):
            return
        for tag, _, text in self.stack:
            if tag in ("a", "title", "button", "h1"):
                text.append(data)

    def handle_endtag(self, tag):
        index = next(
            (i for i in range(len(self.stack) - 1, -1, -1) if self.stack[i][0] == tag),
            None,
        )
        if index is None:
            return
        _, a, parts = self.stack[index]
        del self.stack[index:]
        if any(t == "template" for t, _, _ in self.stack):
            return
        text = clean("".join(parts))
        if tag == "title" and not any(t == "svg" for t, _, _ in self.stack):
            self.title = text
        if tag == "h1":
            self.heading = text
        if tag in ("a", "button"):
            label = a.get("aria-label") or text or a.get("aria-labelledby")
            if not label:
                self.issue("control-name", f"Check accessible name of <{tag}>")
            if tag == "button" and not any(t == "form" for t, _, _ in self.stack):
                self.issue("action", "Check button behavior without scripts")
            for t, _, _ in self.stack:
                if t in ("header", "footer") and self.landmarks[t]:
                    target = urljoin(LOCAL + self.route, a.get("href", "")) if tag == "a" else ""
                    self.landmarks[t][-1].append((label, target))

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
            or re.search(r"(?:^|\s)(?:cc-|current-password|new-password|one-time-code)", attrs.get("autocomplete", ""), re.I)
        ):
            self.issue("contact-fields", "Use editable fields without sensitive data or multiple selection", "error")
        self.contact_forms[name].append((kind, attrs))

    def inspect(self):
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
        # A review signal only. Effects and embedded artwork can inflate this count.
        literals = set()
        for css in self.css:
            for value in re.findall(r"#[a-fA-F0-9]{3,8}\b", css):
                value = value.lower()
                if len(value) in (4, 5):
                    value = "#" + "".join(c * 2 for c in value[1:])
                if len(value) in (7, 9):
                    literals.add(value)
            for url in css_urls(css):
                if not url.startswith("#"):
                    self.refs.append(("asset", url))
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


def check(root, origin="", browser=False):
    files = inventory(root)
    pages = {}
    for name in sorted(files):
        if name.lower().endswith((".html", ".htm")):
            p = Page(name)
            pages[name] = p
            try:
                p.feed(files[name].read_text(encoding="utf-8-sig"))
                p.close()
                p.inspect()
            except (UnicodeError, ValueError, AssertionError):
                p.issue("parse", "Check UTF-8 encoding and HTML syntax", "error")
    if not pages:
        raise ValueError("No HTML documents found. Supply the extracted site folder.")
    home = next((p for p in pages.values() if p.route == "/"), None)
    if not home:
        next(iter(pages.values())).issue("homepage", "Confirm which page owns the shared layout")
    seen = {}
    media = defaultdict(set)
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
                        "Link labels, order or targets differ from the homepage",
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
            elif (
                kind == "link"
                and target in pages
                and u.fragment
                and unquote(u.fragment) not in pages[target].ids
            ):
                p.issue("fragment", f"Missing target on {target}", "error")
            elif kind == "asset":
                media[PurePosixPath(target).name].add(target)
    if browser:
        from render import render

        render(files, pages, origin)
    findings = {f for p in pages.values() for f in p.findings}
    for name, paths in media.items():
        if len(paths) > 1:
            findings.add(("*", "review", "media-name", f"Several files are named {name}"))
    return {
        "pages": len(pages),
        "browser": browser,
        "findings": [
            dict(zip(("file", "level", "code", "detail"), entry)) for entry in sorted(findings)
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", type=Path, help="Folder of exported pages and assets")
    parser.add_argument("--origin", default="", help="Treat this HTTPS origin as the local export")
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
    try:
        report = check(args.site.resolve(), origin, args.browser)
    except (OSError, ValueError, ImportError, RuntimeError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"{report['pages']} pages, {len(report['findings'])} findings")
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
