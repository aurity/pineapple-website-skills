"""Offline checks for Pineapple HTML lists. Never resolve or report record IDs."""

import re
from collections import defaultdict

FIELDS = {
    "pages": {"title", "description", "date"},
    "posts": {"title", "description", "date", "category", "author"},
    "products": {"title", "description", "category", "price"},
    "testimonials": {"title", "description", "company", "role", "rating"},
}
TEXT_TAGS = {
    "a",
    "b",
    "bdi",
    "blockquote",
    "button",
    "cite",
    "code",
    "dd",
    "div",
    "dt",
    "em",
    "figcaption",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "i",
    "label",
    "li",
    "mark",
    "p",
    "q",
    "s",
    "small",
    "span",
    "strong",
    "td",
    "th",
    "time",
    "u",
}
OPTIONS = {"data-pb-limit", "data-pb-ids"}
MARKERS = {"data-pb-item", "data-pb-empty"}
BINDINGS = {"data-pb-text", "data-pb-src", "data-pb-href"}
ATTRIBUTES = OPTIONS | MARKERS | BINDINGS | {"data-pb-collection"}


class CollectionChecks:
    def __init__(self, page):
        self.page = page
        self.rows = []
        self.picks = defaultdict(set)
        self.depth = None
        self.picture_sources = {}

    def error(self, code, message):
        self.page.issue("cms-" + code, f"Line {self.line}. {message}", "error")

    def start(self, tag, attrs):
        stack = self.page.stack
        if self.depth is None and not any(key in ATTRIBUTES for key, _ in attrs):
            return
        a = {key: value or "" for key, value in attrs}
        if self.depth is None:
            self.line = self.page.getpos()[0]
            if "data-pb-collection" not in a:
                self.error(
                    "orphan", "Place CMS options and templates on a collection and bindings inside its item"
                )
                return
            self.wrapper(tag, a)
        else:
            self.child(tag, a)
        if "data-pb-frame-only" in a or any("data-pb-frame-only" in props for _, props, _ in stack):
            self.error("removed", "Remove editor preview copies from the export")
        keys = [key for key, _ in attrs if key in ATTRIBUTES]
        if len(keys) != len(set(keys)):
            self.error("duplicate", "Specify each CMS attribute once")

    def wrapper(self, tag, a):
        stack = self.page.stack
        self.depth = len(stack)
        self.source = a["data-pb-collection"]
        self.roots = {}
        self.bound = False
        if self.source not in FIELDS:
            self.error("source", "Choose pages, posts, products or testimonials")
        if tag in ("template", "noscript", "body", "html") or any(
            t in ("template", "noscript", "head") for t, _, _ in stack
        ):
            self.error("placement", "Use a visible wrapper inside the page body")
        draft = (tag == "section" and "data-pb-draft" in a) or any(
            t == "section" and "data-pb-draft" in props for t, props, _ in stack
        )
        if draft:
            self.page.issue("cms-draft", f"Line {self.line}. Draft lists are omitted from public pages")
        if (MARKERS | BINDINGS).intersection(a):
            self.error("wrapper", "Keep templates and bindings inside the wrapper")
        limit = a.get("data-pb-limit", "3")
        if not re.fullmatch(r"(?:[1-9]|1[0-2])", limit):
            self.error("limit", "Use a whole display limit from 1 to 12")
            limit = None
        ids = a.get("data-pb-ids", "")
        picks = [part.strip() for part in ids.split(",")] if ids else []
        if (
            len(picks) > 12
            or len(set(picks)) != len(picks)
            or any(not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", value) for value in picks)
        ):
            self.error("ids", "Use up to 12 unique comma-separated document IDs or an empty selection")
        self.picks[self.source].update(picks)
        if len(self.picks[self.source]) > 48:
            self.error("budget", "Use at most 48 distinct IDs per source including shared regions")
        if self.source in FIELDS and not draft:
            self.rows.append(
                {
                    "file": self.page.file,
                    "line": self.line,
                    "source": self.source,
                    "mode": "hand-picked" if "data-pb-ids" in a else "automatic",
                    "selected": len(picks),
                    "limit": int(limit) if limit else None,
                }
            )

    def child(self, tag, a):
        stack = self.page.stack
        if "data-pb-collection" in a or OPTIONS.intersection(a):
            self.error("nested", "Keep lists separate and set options only on the wrapper")
        markers = MARKERS.intersection(a)
        if markers:
            if tag != "template" or len(stack) != self.depth + 1 or len(markers) != 1:
                self.error("template", "Use separate direct child templates for item and empty")
            else:
                marker = markers.pop()
                if marker in self.roots:
                    self.error("template", "Use only one template of each kind")
                self.roots[marker] = 0
        template = stack[self.depth + 1] if len(stack) > self.depth + 1 else None
        kind = next((key for key in self.roots if template and key in template[1]), None)
        if kind:
            if len(stack) == self.depth + 2:
                self.roots[kind] += 1
            if tag in ("a", "area") and a.get("href") and "data-pb-href" not in a and not a["href"].startswith("#"):
                self.page.refs.append(("link", a["href"].strip()))
            # A bound picture replaces every placeholder source during import.
            if tag == "source" and stack[-1][0] == "picture":
                self.picture_sources.setdefault(len(stack) - 1, []).append(a)
            elif tag == "img" and a.get("data-pb-src") == "image":
                self.picture_sources.pop(len(stack) - 1, None)
            else:
                self.page.media_refs(tag, {key: value.strip() for key, value in a.items()})
            if tag in ("script", "template") or any(k.startswith("on") for k in a):
                self.error("active", "Keep scripts, handlers and nested templates out of CMS templates")
            if a.get("data-pb-form") == "contact":
                self.error("form", "Keep connected contact forms outside CMS templates")
            if "data-pb-text" in stack[-1][1]:
                self.error("overwrite", "A text binding replaces all child elements")
        if BINDINGS.intersection(a):
            if kind != "data-pb-item":
                self.error("binding", "Use record fields only inside the item template")
            self.bound = True
            if "data-pb-text" in a and (
                tag not in TEXT_TAGS
                or a["data-pb-text"] not in FIELDS.get(self.source, ())
                or any(t in ("svg", "math") for t, _, _ in stack)
            ):
                self.error("text", "Use a supported text element and a field from this collection")
            if "data-pb-href" in a and (tag != "a" or a["data-pb-href"] != "url"):
                self.error("link", 'Use data-pb-href="url" on an anchor')
            if "data-pb-src" in a and (tag != "img" or a["data-pb-src"] != "image"):
                self.error("image", 'Use data-pb-src="image" on an img')

    def close(self, depth):
        for index in list(self.picture_sources):
            if index >= depth:
                for attrs in self.picture_sources.pop(index):
                    self.page.media_refs("source", {key: value.strip() for key, value in attrs.items()})
        if self.depth is None or depth > self.depth:
            return
        if "data-pb-item" not in self.roots or any(count != 1 for count in self.roots.values()):
            self.error("root", "Provide one item template and one root element per template")
        elif not self.bound:
            self.error("static", "Bind the item to a CMS record field")
        self.depth = None
