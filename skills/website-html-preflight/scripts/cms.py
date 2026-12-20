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
CONNECTIONS = {
    "data-pb-index-content", "data-pb-index-list",
    "data-pb-template-path", "data-pb-template-id", "data-pb-cms-layout", "data-pb-model",
    "data-pb-field", "data-pb-field-type", "data-pb-input", "data-pb-options", "data-pb-gallery", "data-pb-part",
}


def valid_path(value):
    return value.startswith("/") and len(value) <= 512 and not any(c < " " or c in "?#\\" for c in value)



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
        self.images = {}
        self.galleries = defaultdict(list)
        self.gallery_at_depth = {}
        self.caption_slots = {}
        self.index_content = set()
        self.index_lists = {}
        self.parts = set()
        self.filters = []
        self.visible_filters = set()
        self.choices = {}
        self.inputs = {}
        self.heading = None
        self.template_paths = set()
        self.fixed_categories = set()

    def error(self, code, message):
        self.page.issue("cms-" + code, f"Line {self.line}. {message}", "error")

    def caption_owner(self, *, row):
        for depth in range(len(self.page.stack) - 1, -1, -1):
            tag, props, _ = self.page.stack[depth]
            if ("data-pb-photo-row" in props if row else tag == "figure"):
                return self.caption_slots.get(depth)
            if "data-pb-gallery" in props:
                break
        return None

    def capture_caption(self, tag, props, text):
        # Keep the parser's text buffer even if the closing tag is implicit.
        if "data-pb-caption" in props or tag == "figcaption":
            for row in (True, False):
                if ("data-pb-caption" in props if row else tag == "figcaption"):
                    owner = self.caption_owner(row=row)
                    if owner is not None:
                        owner.setdefault("row" if row else "figure", text)

    def binding(self, tag, a, *, void):
        stack = self.page.stack
        if tag == "body":
            self.body = a
        if stack and "data-pb-field" in stack[-1][1]:
            self.page.issue("cms-leaf", "Connect a plain text leaf or a single image", "error")
        if "data-pb-index-content" in a:
            key = a["data-pb-index-content"]
            if (not key or key in self.index_content or tag not in ("div", "section", "article", "nav", "aside")
                    or not any(t == "main" for t, _, _ in stack)
                    or {"data-pb-collection", "data-pb-field", "data-pb-gallery", "data-pb-part"}.intersection(a)
                    or any({"data-pb-collection", "data-pb-gallery"}.intersection(props) for _, props, _ in stack)):
                self.page.issue("cms-content", "Use a unique content key on a separate main section", "error")
            self.index_content.add(key)
        rich_parent = any("data-pb-index-content" in props for _, props, _ in stack)
        if (rich_parent or "data-pb-index-content" in a) and any(key.startswith("on") for key in a):
            self.page.issue("cms-content", "Keep event handlers outside preserved rich copy", "error")
        if rich_parent and (
            tag in ("script", "style", "iframe", "object", "embed")
            or {"data-pb-index-content", "data-pb-collection", "data-pb-part", "data-pb-field", "data-pb-gallery"}.intersection(a)
        ):
            self.page.issue("cms-content", "Keep fields, lists and active content outside rich copy", "error")
        if "data-pb-index-list" in a:
            key = a["data-pb-index-list"]
            if (not key or key in self.index_lists or a.get("data-pb-collection") not in ("pages", "posts")
                    or not any(t == "main" for t, _, _ in stack)):
                self.page.issue("cms-index-list", "Use a unique index list key on a page or post list", "error")
            # Fixed lists keep each item's scope. Field-driven lists share the layout's binding.
            field = a.get("data-pb-category-field")
            self.index_lists[key] = (a.get("data-pb-collection"), field, a.get("data-pb-template-path") if field else None)
        if tag == "figure" or "data-pb-photo-row" in a:
            self.caption_slots[len(stack)] = {}
        if tag == "img" or "data-pb-photo-source" in a:
            # A designed gallery can repeat the same photos in thumbnails and slides.
            in_source = False
            for depth in range(len(stack) - 1, -1, -1):
                props = stack[depth][1]
                if "data-pb-gallery" in props:
                    gallery = self.gallery_at_depth[depth]
                    if "data-pb-photo-source" in a:
                        if gallery["source"] is not None:
                            self.page.issue("cms-gallery", "Use one photo source per gallery", "error")
                        gallery["source"] = []
                    elif a.get("src"):
                        photos = gallery["source"] if in_source else gallery["images"]
                        row = self.caption_owner(row=True)
                        figure = self.caption_owner(row=False)
                        photos.append((a["src"], a.get("alt", ""), a.get("data-pb-crop", ""),
                                       row, figure, stack[-1][0] == "figure"))
                    break
                in_source |= "data-pb-photo-source" in props
        if "data-pb-part" in a:
            self.parts.add(a["data-pb-part"])
        if "data-pb-gallery" in a and (void or "data-pb-field" in a):
            self.page.issue("cms-gallery", "Give each gallery its own non-void container without a field binding", "error")
            # Do not let an invalid container own later photos or register as a field.
            a.pop("data-pb-gallery")
            a.pop("data-pb-field", None)
            return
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
                gallery = {"images": [], "source": None}
                self.gallery_at_depth[len(stack)] = gallery
                self.galleries[name].append(gallery)
                if any("data-pb-gallery" in props for _, props, _ in stack):
                    self.page.issue("cms-gallery", "Use a separate container for each gallery", "error")
            elif tag == "img":
                kind = "image"
                image = (a.get("src", ""), a.get("alt", ""))
                if self.images.setdefault(name, image) != image:
                    self.page.issue("cms-value", "Keep repeated image sources and alt text consistent", "error")
            else:
                if tag not in FIELD_TAGS:
                    self.page.issue("cms-field", "Use a supported text leaf for a connected field", "error")
                kind = "number" if a.get("data-pb-field-type") == "number" else "text"
            if tag == "h1" and key == "data-pb-field" and not self.heading:
                self.heading = name
            mode = a.get("data-pb-input") or "text"
            if self.inputs.setdefault(name, mode) != mode:
                self.page.issue("cms-input", "Use one input mode for repeated fields", "error")
            if mode == "choice":
                options = [entry.strip().lower() for entry in a.get("data-pb-options", "").split("|")]
                if "" in options or len(set(options)) != len(options):
                    self.page.issue("cms-options", "Use distinct non-empty choice labels")
                choices = set(options) - {""}
                if self.choices.setdefault(name, choices) != choices:
                    self.page.issue("cms-options", "Keep repeated choice options consistent", "error")
            if self.fields.setdefault(name, kind) != kind:
                self.page.issue("cms-type", "A repeated field must keep its type", "error")

    def primary_text(self):
        if self.fields.get(self.heading) == "text":
            return self.heading
        return next((name for name, kind in self.fields.items() if kind == "text"), None)

    def category_field(self):
        # Dashboard infers tags for non-primary Category/Categories text fields.
        for key in ("category", "categories"):
            name = next((n for n in self.fields if n.lower() == key), None)
            if name:
                if self.fields[name] == "text" and self.inputs[name] in ("", "text", "tags") and name != self.primary_text():
                    return name
                break
        return None

    def has_card_category(self):
        # Fixed filters can also use the card reader's fallback tag names.
        return any(
            kind == "text" and (name.lower() in ("category", "categories", "tags", "kategoria", "kategorie")
                                or self.inputs[name] == "tags")
            for name, kind in self.fields.items()
        )

    def start(self, tag, attrs):
        stack = self.page.stack
        keys = [key for key, _ in attrs if key in ATTRIBUTES or key in CONNECTIONS]
        if len(keys) != len(set(keys)):
            self.page.issue("cms-duplicate", f"Line {self.page.getpos()[0]}. Specify each CMS attribute once", "error")
        if any(key in ("data-pb-template-path", "data-pb-category-field", "data-pb-input", "data-pb-gallery", "data-pb-part")
               and value and value != value.strip() for key, value in attrs):
            self.page.issue("cms-whitespace", "Remove leading and trailing whitespace from connection keys", "error")
        if tag != "body" and {"data-pb-template-id", "data-pb-model", "data-pb-cms-layout"}.intersection(keys):
            self.page.issue("cms-body", "Keep model, layout and template ID on body. Lists use the saved template path", "error")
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
        hidden = "hidden" in a or any("hidden" in props for _, props, _ in stack)
        if hidden:
            self.page.issue("cms-hidden", f"Line {self.line}. This list or its container is hidden")
        if draft:
            self.page.issue("cms-draft", f"Line {self.line}. Draft lists are omitted from public pages")
        if (MARKERS | BINDINGS).intersection(a):
            self.error("wrapper", "Keep templates and bindings inside the wrapper")
        path = a.get("data-pb-template-path")
        folder = a.get("data-pb-folder")
        if sum(key in a for key in ("data-pb-template-path", "data-pb-folder", "data-pb-ids")) > 1:
            self.error("scope", "Use just one template path, folder or hand-picked selection")
        if path:
            self.template_paths.add(path)
        if path is not None and (self.source != "pages" or not valid_path(path) or path.endswith("/")):
            self.error("path", "Use a saved template pathname on a pages list")
        if folder is not None and (self.source not in ("pages", "posts") or not valid_path(folder)):
            self.error("folder", "Use a folder path on a pages or posts list")
        if ("data-pb-category" in a or "data-pb-category-field" in a) and not path:
            self.error("category", "A category filter needs the item template path")
        if "data-pb-category-field" in a:
            if not any(t == "main" for t, _, _ in stack):
                self.error("category", "Put the connected category list inside main")
            self.filters.append(a)
            if not draft and not hidden:
                self.visible_filters.add((a["data-pb-category-field"], path, a.get("data-pb-index-list", "").strip()))
        elif path and a.get("data-pb-category", "").strip():
            self.fixed_categories.add((path, a["data-pb-category"].strip().lower()))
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
        if self.source in FIELDS and not draft and not hidden:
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
        if CONNECTIONS.intersection(a):
            self.error("card-field", "Use record bindings inside cards and keep editable fields on the detail page")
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


def import_paths(pages):
    """Match Pineapple ZIP routes. Only directory indexes with children get /index."""
    folders = set()
    for page in pages:
        directory, _, filename = page.file.rpartition("/")
        if filename in ("index.html", "index.htm"):
            directory = directory.rpartition("/")[0]
        while directory:
            folders.add("/" + directory)
            directory = directory.rpartition("/")[0]
    paths = {}
    seen = {}
    for page in pages:
        route = page.route.rstrip("/")
        if page.route.endswith("/"):
            if route.endswith("/index"):
                page.issue("cms-route", "Choose a folder name other than the reserved index", "error")
            if not route or route in folders:
                route += "/index"
        if route in seen:
            page.issue("cms-route", f"Same saved path as {seen[route]}", "error")
        if route in folders:
            page.issue("cms-route", "A folder and a page cannot use the same saved path", "error")
        seen[route] = page.file
        paths[page] = route
    return paths


def gallery_values(page, gallery):
    photos = gallery["source"] if gallery["source"] is not None else gallery["images"]
    values = []
    for src, alt, crop, row, figure, direct in photos:
        caption = (row or {}).get("row")
        if caption is None:
            caption = (figure or {}).get("figure", [])
            if "".join(caption).strip() and not direct:
                page.issue("cms-caption", "Place the photo directly in its figure or use a photo row caption for refresh")
        values.append((src, alt, crop, "".join(caption).strip()))
    return values


def check_templates(pages, complete=False):
    """Compare portable paths, never infer destination identity from an exported ID."""
    missing = "error" if complete else "review"
    has_models = complete or any(p.cms.body.keys() & {
        "data-pb-model", "data-pb-cms-layout", "data-pb-template-path", "data-pb-template-id"
    } for p in pages)
    paths = import_paths(pages) if has_models else {}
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
                route = paths[page]
                if route == "/index":
                    page.issue("cms-layout", "Give each layout a unique saved page path", "error")
                if not cms.fields:
                    page.issue("cms-fields", "Connect the fields that the owner should edit", "error")
                layouts[route] = page
            elif connected:
                if not path or not valid_path(path) or path.endswith("/"):
                    page.issue("cms-path", "Include the template path for cards and portable imports", "error")
                else:
                    items[path].append(page)
                if body.get("data-pb-template-id"):
                    page.issue("cms-id", "Verify the template ID belongs to this destination or export by path only")
            else:
                page.issue("cms-example", "Confirm this legacy example should be a row or mark a separate layout")
        for copies in cms.galleries.values():
            photos = [gallery_values(page, g) for g in copies]
            if any(value != photos[0] for value in photos[1:]):
                page.issue("cms-value", "Keep the same ordered photos on repeated galleries", "error")
        if cms.parts - cms.fields.keys():
            page.issue("cms-part", "Match every optional part to a field or gallery", "error")
        for field, options in cms.choices.items():
            value = cms.values.get(field, "").lower()
            if value and value not in options:
                page.issue("cms-choice", "Use one of the choices declared on this page", "error")
        for attrs in cms.filters:
            field = attrs["data-pb-category-field"]
            if cms.fields.get(field) != "text" or attrs.get("data-pb-category") != cms.values.get(field):
                page.issue("cms-filter", "Match the category field name and current filter to its text value", "error")

    for page in pages:
        if page.cms.template_paths - layouts.keys():
            page.issue("cms-list-path", "Verify the list template exists at this exact path on the destination", missing)
        for path, _ in page.cms.fixed_categories:
            if path in layouts and not layouts[path].cms.has_card_category():
                page.issue("cms-tags", "The fixed filter needs a category or tags field in its target template")
        for listing in page.cms.filters:
            target = layouts.get(listing.get("data-pb-template-path"))
            if "data-pb-cms-layout" in page.cms.body:
                options = page.cms.choices.get(listing["data-pb-category-field"])
                if not options:
                    page.issue("cms-choice", "For automatic folders use a choice field with pipe-separated options")
                elif any("," in option for option in options):
                    page.issue("cms-choice", "Avoid commas in category labels because commas separate tags", "error")
            if target and not target.cms.category_field():
                page.issue("cms-tags", "Check the target template has a non-title Category or Categories tags field")
    for path, records in items.items():
        layout = layouts.get(path)
        for page in records:
            if layout is None:
                page.issue("cms-item-path", "Include the connected layout or verify this template path on the destination", missing)
                continue
            if page.cms.body.get("data-pb-model") != layout.cms.body.get("data-pb-model"):
                page.issue("cms-model", "Use the same model name on the item and layout", "error")
            for field, options in layout.cms.choices.items():
                value = page.cms.values.get(field, "").lower()
                if value and value not in options:
                    page.issue("cms-choice", "Use a value from the shared template’s choices", "error")
                if field in page.cms.choices and page.cms.choices[field] != options:
                    page.issue("cms-options", "Keep the item's choices in sync with the shared template")
            for field in layout.cms.fields.keys() & page.cms.fields.keys():
                if page.cms.inputs[field] != layout.cms.inputs[field]:
                    page.issue("cms-input", "Check that item input modes match the shared template")
            if page.cms.visible_filters != layout.cms.visible_filters:
                page.issue("cms-list-binding", "Match the visible category fields and item lists on the template and index", "error")
            for listing in layout.cms.filters:
                field = listing["data-pb-category-field"]
                target = listing.get("data-pb-template-path")
                if (field, target, listing.get("data-pb-index-list", "").strip()) not in layout.cms.visible_filters:
                    layout.issue("cms-draft-filter", "Check that the template's category list should remain hidden or in draft")
                    continue
                visible = (field, target, listing.get("data-pb-index-list", "").strip()) in page.cms.visible_filters
                options = layout.cms.choices.get(field)
                value = page.cms.values.get(field)
                if not options:
                    continue
                if not value:
                    page.issue("cms-choice", "Select a category on the connected index", "error")
                elif visible and value.lower() in options:
                    if paths[page].endswith("/index") and paths[page] != "/index":
                        category_homes[target, value.lower()].add(page)
                    else:
                        page.issue("cms-folder-home", "Map this category to a non-root folder home for automatic placement")
            if page.cms.index_lists != layout.cms.index_lists:
                page.issue("cms-index-list", "Match the template’s index list keys and sources", "error")
            if page.cms.index_content - layout.cms.index_content:
                page.issue("cms-content", "Restore the item’s rich content containers on the layout", "error")
            if layout.cms.index_content - page.cms.index_content:
                page.issue("cms-incomplete", "Confirm missing per-item rich content should be empty")
            if page.cms.fields.items() - layout.cms.fields.items():
                page.issue("cms-schema", "Restore missing or changed item fields on the layout", "error")
            if layout.cms.fields.keys() - page.cms.fields.keys():
                page.issue("cms-incomplete", "Confirm omitted template fields are intentional on this item")
    if complete:
        # Multiple index templates may supply choices to the same collection.
        vocabulary = defaultdict(set)
        for layout in layouts.values():
            for listing in layout.cms.filters:
                target = listing.get("data-pb-template-path")
                field = listing["data-pb-category-field"]
                options = layout.cms.choices.get(field, set())
                vocabulary[target].update(options)
                if (field, target, listing.get("data-pb-index-list", "").strip()) not in layout.cms.visible_filters:
                    continue
                if any((target, option) not in category_homes for option in options):
                    layout.issue("cms-missing-home", "Check the folder home for each category choice before relying on automatic placement")
        for page in pages:
            for target, value in page.cms.fixed_categories:
                if vocabulary.get(target) and value not in vocabulary[target]:
                    page.issue("cms-unknown-tag", "Check the fixed category filter against the linked choices")
        for target, allowed in vocabulary.items():
            if not allowed or target not in layouts:
                continue
            field = layouts[target].cms.category_field()
            if not field:
                continue
            for page in items.get(target, []):
                values = page.cms.values.get(field, "").split(",")
                if any(tag.strip().lower() not in allowed for tag in values if tag.strip()):
                    page.issue("cms-unknown-tag", "Check item tags against the linked category choices")
    for candidates in category_homes.values():
        if len(candidates) > 1:
            for page in candidates:
                page.issue("cms-ambiguous", "Check that only one matching category is a folder home on the destination")
    return {path: {"file": page.file, "items": len(items[path])} for path, page in layouts.items()}
