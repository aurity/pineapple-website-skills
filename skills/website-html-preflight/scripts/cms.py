"""Offline checks for Pineapple HTML collections and layouts. Never resolve or report record IDs."""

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
FIELD_TAGS = set("h1 h2 h3 h4 h5 h6 p li dd dt span strong em b small figcaption blockquote td th time a".split())
OPTIONS = {
    "data-pb-limit", "data-pb-ids", "data-pb-folder", "data-pb-page-size",
    "data-pb-category", "data-pb-category-field",
}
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
        self.body = {}
        self.fields = {}
        self.values = {}
        self.parts = set()
        self.filters = []
        self.choices = {}

    def error(self, code, message):
        self.page.issue("cms-" + code, f"Line {self.line}. {message}", "error")

    def binding(self, tag, a):
        stack = self.page.stack
        if tag == "body":
            self.body = a
        if stack and "data-pb-field" in stack[-1][1]:
            self.page.issue("cms-leaf", "Connect a plain text leaf or a single image", "error")
        if "data-pb-part" in a:
            self.parts.add(a["data-pb-part"])
        for key in ("data-pb-field", "data-pb-gallery"):
            if key not in a:
                continue
            name = a[key]
            if not valid_name(name) or not any(t == "main" for t, _, _ in stack) or any(
                t in ("form", "svg", "script", "style")
                or {"data-pb-collection", "data-pb-shared-region", "data-pb-frame-only"}.intersection(props)
                for t, props, _ in stack + [(tag, a, [])]
            ):
                self.page.issue("cms-field", "Use a valid field name in the editable main region", "error")
            if key == "data-pb-gallery":
                kind = "gallery"
            elif tag == "img":
                kind = "image"
            else:
                if tag not in FIELD_TAGS:
                    self.page.issue("cms-field", "Use a supported text leaf for a connected field", "error")
                kind = "number" if a.get("data-pb-field-type") == "number" else "text"
            if a.get("data-pb-input") == "choice":
                self.choices[name] = [entry.strip() for entry in a.get("data-pb-options", "").split("|") if entry.strip()]
            if self.fields.setdefault(name, kind) != kind:
                self.page.issue("cms-type", "A repeated field must keep its type", "error")

    def start(self, tag, attrs):
        stack = self.page.stack
        if tag != "body" and any(k == "data-pb-template-path" for k, _ in attrs) and not any(
            k == "data-pb-collection" for k, _ in attrs
        ):
            self.page.issue("cms-path", "Put template paths on item bodies or pages lists", "error")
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
        path = a.get("data-pb-template-path")
        folder = a.get("data-pb-folder")
        if sum(key in a for key in ("data-pb-template-path", "data-pb-folder", "data-pb-ids")) > 1:
            self.error("scope", "Use just one template path, folder or hand-picked selection")
        if path is not None and (self.source != "pages" or not path.startswith("/") or path.endswith("/")):
            self.error("path", "Use a saved template pathname on a pages list")
        if folder is not None and (self.source not in ("pages", "posts") or not folder.startswith("/")):
            self.error("folder", "Use a folder path on a pages or posts list")
        if ("data-pb-category" in a or "data-pb-category-field" in a) and not path:
            self.error("category", "A category filter needs the item template path")
        if "data-pb-category-field" in a:
            if not any(t == "main" for t, _, _ in stack):
                self.error("category", "Put the connected category list inside main")
            self.filters.append(a)
        size = a.get("data-pb-page-size")
        if size is not None and (size not in ("6", "12", "24") or not (path or folder) or "data-pb-limit" in a):
            self.error("pagination", "Use 6, 12 or 24 on a template or folder list without a fixed limit")
        paginated = (path or (folder and size)) and "data-pb-limit" not in a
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
                    "limit": int(limit) if limit and not paginated else None,
                    **({"template": path} if path else {}),
                    **({"folder": folder} if folder else {}),
                    **({"pageSize": int(size) if size in ("6", "12", "24") else 12} if paginated else {}),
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


def valid_name(value):
    return bool(value and len(value) <= 48 and value[0].isalnum()
                and all(c.isalnum() or c in " _-" for c in value))


def check_templates(pages, complete=False):
    """Compare portable paths, never infer destination identity from an exported ID."""
    missing = "error" if complete else "review"
    layouts = {}
    items = defaultdict(list)
    category_homes = defaultdict(set)
    for page in pages:
        cms = page.cms
        body = cms.body
        layout = "data-pb-cms-layout" in body
        path = body.get("data-pb-template-path")
        connected = "data-pb-template-path" in body or "data-pb-template-id" in body
        if layout or connected or cms.fields or "data-pb-model" in body:
            if not valid_name((body.get("data-pb-model") or "").strip()) or page.tags["main"] != 1:
                page.issue("cms-model", "Use a valid model on body and exactly one main", "error")
            if layout and connected:
                page.issue("cms-layout", "Remove item connections from the layout body", "error")
            elif layout:
                route = re.sub(r"\.html?$", "", page.route.rstrip("/"))
                if not route or route in layouts:
                    page.issue("cms-layout", "Give each layout a unique saved page path", "error")
                if not cms.fields:
                    page.issue("cms-fields", "Connect the fields that the owner should edit", "error")
                layouts[route] = page
            elif connected:
                if not path:
                    page.issue("cms-path", "Include the template path for cards and portable imports", "error")
                else:
                    items[path].append(page)
                if body.get("data-pb-template-id"):
                    page.issue("cms-id", "Verify the template ID belongs to this destination or export by path only")
            else:
                page.issue("cms-example", "Confirm this legacy example should be a row or mark a separate layout")
        if cms.parts - cms.fields.keys():
            page.issue("cms-part", "Match every optional part to a field or gallery", "error")
        for attrs in cms.filters:
            field = attrs["data-pb-category-field"]
            if cms.fields.get(field) != "text" or attrs.get("data-pb-category") != cms.values.get(field):
                page.issue("cms-filter", "Match the category field name and current filter to its text value", "error")

    for page in pages:
        for row in page.cms.rows:
            if "template" in row and row["template"] not in layouts:
                page.issue("cms-list-path", "Verify the list template exists at this exact path on the destination", missing)
    for path, records in items.items():
        layout = layouts.get(path)
        for page in records:
            if layout is None:
                page.issue("cms-item-path", "Include the connected layout or verify this template path on the destination", missing)
                continue
            if page.cms.body.get("data-pb-model") != layout.cms.body.get("data-pb-model"):
                page.issue("cms-model", "Use the same model name on the item and layout", "error")
            for listing in layout.cms.filters:
                field = listing["data-pb-category-field"]
                if not any(a["data-pb-category-field"] == field
                           and a.get("data-pb-template-path") == listing.get("data-pb-template-path")
                           for a in page.cms.filters):
                    page.issue("cms-list-binding", "Keep the template’s category field and item list path on the index", "error")
                options = layout.cms.choices.get(field)
                value = page.cms.values.get(field)
                if not options:
                    page.issue("cms-choice", "For automatic folders use a choice field with pipe-separated options")
                elif value and value not in options:
                    page.issue("cms-choice", "Use a category from the template’s choice options", "error")
                elif value:
                    target = listing.get("data-pb-template-path")
                    category_homes[target, value.lower()].add(page)
                    if target in layouts and not any(
                        name.lower() in ("category", "categories") and kind == "text"
                        for name, kind in layouts[target].cms.fields.items()
                    ):
                        page.issue("cms-tags", "Check the target template has a Category or Categories tags field")
            if page.cms.fields.items() - layout.cms.fields.items():
                page.issue("cms-schema", "Restore missing or changed item fields on the layout", "error")
            if layout.cms.fields.keys() - page.cms.fields.keys():
                page.issue("cms-incomplete", "Confirm omitted template fields are intentional on this item")
    for candidates in category_homes.values():
        if len(candidates) > 1:
            for page in candidates:
                page.issue("cms-ambiguous", "Check that only one matching category is a folder home on the destination")
    return {path: {"file": page.file, "items": len(items[path])} for path, page in layouts.items()}
