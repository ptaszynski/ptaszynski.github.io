#!/usr/bin/env python3
"""The tests of the built site. scripts/check_site.py --built _site runs them.

The tests read a folder that scripts/build.py wrote: the generated tags of every
page, sitemap.xml, robots.txt, feed.xml, build.json, the structured data and the
list of publications as plain HTML. See scripts/README.md, part "The build".

Python 3.9 or later, no extra package.
"""
import json
import os
import posixpath
import re
import struct
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

LANGS = ("en", "ja", "pl")
LEFT_OUT = ("scripts", ".github", "page-template.html", "README.md", "CHANGELOG.md", ".gitignore")
PROFILE_PAGES = ("index.html", "profile.htm", "ja/index.html", "ja/profile.htm", "pl/index.html", "pl/profile.htm")
PUBS_PAGE = "publications.htm"
LD_TYPE = {"journal": "ScholarlyArticle", "conference": "ScholarlyArticle", "dissertation": "Thesis"}
PUB_TYPES = ("book", "journal", "conference", "local", "talk", "patent", "dissertation", "other")
SHARE_SIZE = (1200, 630)
SHARE_MAX_BYTES = 300 * 1024
PAGE_MAX_BYTES = 1000 * 1000


class Head(HTMLParser):
    """The tags of a page that the tests read."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lang = ""
        self.title = ""
        self.meta = {}            # name or property -> [content]
        self.canonical = []
        self.alternates = []      # (hreflang, href)
        self.jsonld = []
        self.refs = []            # local addresses of links, images and scripts
        self.refresh = False
        self._in = None
        self._buf = []

    def handle_starttag(self, tag, attrs):
        a = dict((k, v or "") for k, v in attrs)
        if tag == "html":
            self.lang = a.get("lang", "").split("-")[0]
        elif tag == "title":
            self._in, self._buf = "title", []
        elif tag == "meta":
            key = a.get("name") or a.get("property")
            if key:
                self.meta.setdefault(key.lower(), []).append(a.get("content", ""))
            if a.get("http-equiv", "").lower() == "refresh":
                self.refresh = True
        elif tag == "link":
            rel = a.get("rel", "").lower().split()
            if "canonical" in rel:
                self.canonical.append(a.get("href", ""))
            elif "alternate" in rel and a.get("hreflang"):
                self.alternates.append((a["hreflang"], a.get("href", "")))
            elif a.get("href"):
                self.refs.append(a["href"])
        elif tag == "script":
            if a.get("type", "").lower() == "application/ld+json":
                self._in, self._buf = "jsonld", []
            elif a.get("src"):
                self.refs.append(a["src"])
        elif tag in ("a", "area") and a.get("href"):
            self.refs.append(a["href"])
        elif tag in ("img", "source", "iframe") and a.get("src"):
            self.refs.append(a["src"])

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_data(self, data):
        if self._in:
            self._buf.append(data)

    def handle_endtag(self, tag):
        if tag == "title" and self._in == "title":
            self.title, self._in = "".join(self._buf).strip(), None
        elif tag == "script" and self._in == "jsonld":
            self.jsonld.append("".join(self._buf))
            self._in = None


class PubList(HTMLParser):
    """The entries of the list of publications in the plain HTML of the page."""

    FIELDS = {"pub__title": "title", "pub__title-alt": "title_alt", "pub__venue": "venue"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.entries = []
        self.inside = False       # inside <div id="pubs-list">
        self.depth = 0
        self.cur = None
        self.field = None
        self.stack = []

    def handle_starttag(self, tag, attrs):
        a = dict((k, v or "") for k, v in attrs)
        if not self.inside:
            if tag == "div" and a.get("id") == "pubs-list":
                self.inside, self.depth = True, 1
            return
        if tag in ("div", "article", "p", "h2", "h3", "span", "a", "strong", "noscript", "svg"):
            self.depth += 1
        classes = a.get("class", "").split()
        if tag == "article" and "pub" in classes:
            self.cur = {"id": a.get("id", ""), "type": a.get("data-type", ""), "title": "", "title_alt": "",
                        "authors": [], "venue": "", "links": []}
            self.entries.append(self.cur)
            return
        if self.cur is None:
            return
        for name, field in self.FIELDS.items():
            if name in classes:
                self.field = field
                self.stack.append((self.depth, field))
        if "pub__authors" in classes:
            self.cur["authors"].append("")
            self.field = "authors"
            self.stack.append((self.depth, "authors"))
        if tag == "a" and "pub__link" in classes:
            self.cur["links"].append(a.get("href", ""))

    def handle_data(self, data):
        if self.cur is None or not self.field:
            return
        if self.field == "authors":
            self.cur["authors"][-1] += data
        else:
            self.cur[self.field] += data

    def handle_endtag(self, tag):
        if not self.inside:
            return
        if tag in ("div", "article", "p", "h2", "h3", "span", "a", "strong", "noscript", "svg"):
            if self.stack and self.stack[-1][0] == self.depth:
                self.stack.pop()
                self.field = self.stack[-1][1] if self.stack else None
            self.depth -= 1
            if tag == "article":
                self.cur, self.field, self.stack = None, None, []
            if self.depth == 0:
                self.inside = False


def read(root, rel):
    with open(os.path.join(root, rel), encoding="utf-8") as fh:
        return fh.read()


def canonical_path(rel):
    if posixpath.basename(rel) == "index.html":
        folder = posixpath.dirname(rel)
        return folder + "/" if folder else ""
    return rel


def png_size(path):
    with open(path, "rb") as fh:
        head = fh.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return struct.unpack(">II", head[16:24])


def ld_nodes(block):
    """Every object of a JSON-LD block that has a type."""
    found = []

    def walk(node):
        if isinstance(node, dict):
            if "@type" in node:
                found.append(node)
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)
    walk(block)
    return found


def run_built(root, res, source_root=None):
    """Adds the hard tests of the built site in the folder root to res."""
    root = os.path.abspath(root)
    files = set()
    for base, dirs, names in os.walk(root):
        rel = os.path.relpath(base, root).replace(os.sep, "/")
        for n in names:
            files.add(n if rel == "." else posixpath.join(rel, n))

    # build.json and the files that stay out of the published site.
    problems, info, settings = [], {}, {}
    try:
        info = json.loads(read(root, "build.json"))
        settings = json.loads(read(root, "assets/site.json"))
    except (OSError, ValueError) as exc:
        problems.append("build.json or assets/site.json cannot be read: %s" % exc)
    base = str(info.get("base_url", ""))
    if not re.fullmatch(r"https?://[^/\s]+", base):
        problems.append("build.json has no base_url")
    if not info.get("commit") or not isinstance(info.get("counts"), dict):
        problems.append("build.json lacks the commit or the counts")
    for name in LEFT_OUT:
        if name in files or any(f.startswith(name + "/") for f in files):
            problems.append("%s is in the built site" % name)
    res.hard_test("built: build.json states the commit, the address and the counts, and the files that are "
                  "not for the published site are left out", problems)
    if not base:
        return

    kept = tuple(settings.get("kept_as_written") or [])
    pages, indexable = {}, []
    problems = []
    for rel in sorted(f for f in files if re.search(r"\.html?$", f, re.I)):
        text = read(root, rel)
        head = Head()
        head.feed(text)
        pages[rel] = head
        head.size = len(text.encode("utf-8"))
        if "<!-- build:" in text:
            problems.append("%s still contains a slot '<!-- build:'" % rel)
        robots = " ".join(head.meta.get("robots", [])).lower()
        head.noindex = "noindex" in robots
        if not head.noindex and not rel.startswith(kept):
            indexable.append(rel)
    res.hard_test("built: no page contains an unfilled slot", problems)

    # Canonical address, title, description and the tags for shared links.
    problems, canon = [], {}
    for rel in indexable:
        head = pages[rel]
        want = "%s/%s" % (base, canonical_path(rel))
        if head.canonical != [want]:
            problems.append("%s: canonical %s, expected exactly one: %s" % (rel, head.canonical or "(none)", want))
        canon[rel] = want
        if not head.title:
            problems.append("%s has no title" % rel)
        if len(head.meta.get("description", [])) != 1 or not head.meta["description"][0].strip():
            problems.append("%s has no description, or more than one" % rel)
        for key in ("og:title", "og:description", "og:url", "og:image", "og:type", "og:locale",
                    "twitter:card", "twitter:title", "twitter:description", "twitter:image"):
            if len(head.meta.get(key, [])) != 1 or not head.meta[key][0].strip():
                problems.append("%s: the tag %s is missing, empty or doubled" % (rel, key))
        if head.meta.get("og:url") != [want]:
            problems.append("%s: og:url differs from the canonical address" % rel)
        if head.meta.get("og:description") != head.meta.get("description") or \
                head.meta.get("og:title") != [head.title]:
            problems.append("%s: og:title or og:description differs from the title or the description" % rel)
        want_image = "%s/%s" % (base, (settings.get("share_image") or {}).get(head.lang, "?"))
        for key in ("og:image", "twitter:image"):
            if head.meta.get(key) != [want_image]:
                problems.append("%s: %s is not the share image of the language, %s" % (rel, key, want_image))
        if head.size >= PAGE_MAX_BYTES:
            problems.append("%s has %d bytes, and the limit is %d" % (rel, head.size, PAGE_MAX_BYTES))
    for rel, head in pages.items():
        if rel not in indexable and not rel.startswith(kept):
            for address in head.canonical:
                if not address.startswith(base + "/"):
                    problems.append("%s: the canonical address %s is not under %s" % (rel, address, base))
    res.hard_test("built: every page for search engines has one canonical address under base_url, a title, "
                  "a description and the tags for shared links", problems)

    # The share images.
    problems = []
    for lang in LANGS:
        rel = (settings.get("share_image") or {}).get(lang, "")
        path = os.path.join(root, rel)
        if rel not in files:
            problems.append("the share image of %s (%s) is missing" % (lang, rel))
            continue
        if png_size(path) != SHARE_SIZE:
            problems.append("%s is not a PNG image of %d x %d px" % ((rel,) + SHARE_SIZE))
        if os.path.getsize(path) >= SHARE_MAX_BYTES:
            problems.append("%s has %d bytes, and the limit is %d" % (rel, os.path.getsize(path), SHARE_MAX_BYTES))
    res.hard_test("built: the three share images are PNG files of 1200 x 630 px below 300 KB", problems)

    # The links between the language versions.
    problems = []
    by_canon = dict((v, k) for k, v in canon.items())
    for rel in indexable:
        if "/" in rel and rel.split("/")[0] in LANGS[1:]:
            continue
        versions = dict(("en" if lang == "en" else lang, rel if lang == "en" else "%s/%s" % (lang, rel))
                        for lang in LANGS)
        have = [lang for lang in LANGS if versions[lang] in indexable]
        if have == ["en"]:
            if pages[rel].alternates:
                problems.append("%s exists once and has hreflang links" % rel)
            continue
        if len(have) != len(LANGS):
            problems.append("%s: only the versions %s exist" % (rel, ", ".join(have)))
            continue
        want = sorted([(lang, canon[versions[lang]]) for lang in LANGS] + [("x-default", canon[rel])])
        for lang in LANGS:
            got = sorted(pages[versions[lang]].alternates)
            if got != want:
                problems.append("%s: the hreflang links are %s, expected %s" % (versions[lang], got, want))
            for code, address in got:
                if address not in by_canon:
                    problems.append("%s: hreflang %s names %s, which is no canonical address of a page"
                                    % (versions[lang], code, address))
    for rel in indexable:
        if "/" in rel and rel.split("/")[0] in LANGS[1:] and not pages[rel].alternates:
            problems.append("%s has no hreflang links" % rel)
    res.hard_test("built: the three versions of a translated page have the same four hreflang addresses, "
                  "and each address is the canonical address of its page", problems)

    # sitemap.xml and robots.txt.
    problems = []
    try:
        tree = ET.fromstring(read(root, "sitemap.xml").encode("utf-8"))
        ns = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
        locs = [(u.findtext(ns + "loc") or "").strip() for u in tree.iter(ns + "url")]
        if sorted(locs) != sorted(canon.values()):
            extra = sorted(set(locs) - set(canon.values()))
            lacking = sorted(set(canon.values()) - set(locs))
            problems.append("sitemap.xml and the pages differ. Only in the sitemap: %s. Missing in the sitemap: %s"
                            % (extra or "-", lacking or "-"))
        if len(locs) != len(set(locs)):
            problems.append("sitemap.xml lists an address twice")
        for u in tree.iter(ns + "url"):
            date = u.findtext(ns + "lastmod")
            if date is not None and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date.strip()):
                problems.append("sitemap.xml: lastmod %s is not a date" % date)
    except (OSError, ET.ParseError) as exc:
        problems.append("sitemap.xml cannot be read: %s" % exc)
    try:
        robots = read(root, "robots.txt")
        if "Sitemap: %s/sitemap.xml" % base not in robots.splitlines():
            problems.append("robots.txt does not state the sitemap as %s/sitemap.xml" % base)
        if re.search(r"^Disallow:\s*\S", robots, re.M):
            problems.append("robots.txt closes a part of the site to robots")
    except OSError as exc:
        problems.append("robots.txt cannot be read: %s" % exc)
    res.hard_test("built: sitemap.xml lists exactly the canonical addresses of the pages for search engines, "
                  "and robots.txt states the sitemap", problems)

    # JSON-LD.
    problems, blocks = [], {}
    for rel, head in pages.items():
        blocks[rel] = []
        for text in head.jsonld:
            try:
                blocks[rel].append(json.loads(text))
            except ValueError as exc:
                problems.append("%s: a JSON-LD block does not parse: %s" % (rel, exc))
    persons = {}
    for rel in PROFILE_PAGES:
        found = [n for b in blocks.get(rel, []) for n in ld_nodes(b) if n.get("@type") == "ProfilePage"]
        if len(found) != 1 or not isinstance(found[0].get("mainEntity"), dict) \
                or found[0]["mainEntity"].get("@type") != "Person":
            problems.append("%s: expected one ProfilePage block with a Person as mainEntity" % rel)
            continue
        persons[rel] = found[0]["mainEntity"]
        if found[0].get("url") != canon.get(rel):
            problems.append("%s: the url of the ProfilePage block differs from the canonical address" % rel)
    if persons:
        first = persons[sorted(persons)[0]]
        if first.get("@id") != base + "/#person":
            problems.append("the Person node has the @id %s, expected %s/#person" % (first.get("@id"), base))
        for rel, node in persons.items():
            if node != first:
                problems.append("%s: the Person node differs from the one of %s" % (rel, sorted(persons)[0]))
    entries = []
    try:
        entries = [e for e in json.loads(read(root, "assets/publications.json"))["publications"] if isinstance(e, dict)]
    except (OSError, ValueError, KeyError) as exc:
        problems.append("assets/publications.json cannot be read: %s" % exc)
    address = canon.get(PUBS_PAGE, "")
    nodes = {}
    for block in blocks.get(PUBS_PAGE, []):
        for node in ld_nodes(block):
            ident = str(node.get("@id", ""))
            if ident.startswith(address + "#"):
                nodes.setdefault(ident[len(address) + 1:], []).append(node)
    for entry in entries:
        found = nodes.pop(entry.get("id"), [])
        if len(found) != 1:
            problems.append("%s has %d JSON-LD nodes, expected 1" % (entry.get("id"), len(found)))
            continue
        node = found[0]
        kind = entry.get("type") if entry.get("type") in PUB_TYPES else "other"
        if node.get("@type") != LD_TYPE.get(kind, "CreativeWork"):
            problems.append("%s: the JSON-LD type is %s" % (entry["id"], node.get("@type")))
        if node.get("name") != (entry.get("title") or ""):
            problems.append("%s: the JSON-LD name differs from the title" % entry["id"])
        if entry.get("doi") and node.get("sameAs") != "https://doi.org/" + entry["doi"]:
            problems.append("%s: the JSON-LD node lacks the DOI" % entry["id"])
        if entry.get("year") and node.get("datePublished") != str(entry["year"]):
            problems.append("%s: the JSON-LD year differs" % entry["id"])
        names = [a.get("name") for a in node.get("author", [])]
        if any(n and n not in (entry.get("authors") or "") for n in names):
            problems.append("%s: a JSON-LD author is not a part of the author line" % entry["id"])
    if nodes:
        problems.append("JSON-LD nodes without an entry: %s" % ", ".join(sorted(nodes)))
    res.hard_test("built: every JSON-LD block parses, the Person node is the same on the six home and profile "
                  "pages, and the publications page has one node per entry", problems)

    # The list of publications as plain HTML.
    problems = []
    if PUBS_PAGE in files:
        parser = PubList()
        parser.feed(read(root, PUBS_PAGE))
        listed = dict((e["id"], e) for e in parser.entries)
        if len(parser.entries) != len(entries) or len(listed) != len(entries):
            problems.append("the page lists %d entries (%d ids), the data file has %d"
                            % (len(parser.entries), len(listed), len(entries)))
        squeeze = lambda s: re.sub(r"\s+", " ", str(s or "")).strip()
        for entry in entries:
            got = listed.get(entry.get("id"))
            if not got:
                problems.append("%s is missing in the page" % entry.get("id"))
                continue
            if squeeze(got["title"]) != squeeze(entry.get("title")):
                problems.append("%s: the title differs" % entry["id"])
            want_authors = [squeeze(entry.get(k)) for k in ("authors", "authors_alt") if entry.get(k)]
            if [squeeze(a) for a in got["authors"]] != want_authors:
                problems.append("%s: the authors differ" % entry["id"])
            if squeeze(got["venue"]) != squeeze(entry.get("venue")):
                problems.append("%s: the venue differs" % entry["id"])
            want_links = sorted(str(l.get("url", "")).strip() for l in (entry.get("links") or [])
                                if isinstance(l, dict) and str(l.get("url", "")).strip())
            if sorted(got["links"]) != want_links:
                problems.append("%s: the link addresses differ" % entry["id"])
    else:
        problems.append("%s is missing" % PUBS_PAGE)
    res.hard_test("built: the publications page lists every entry as plain HTML, with the title, the authors, "
                  "the venue and the link addresses of the data file", problems)

    # Local links of the pages: a file that the repository has and the build lacks.
    problems = []
    if source_root:
        for rel, head in pages.items():
            if rel.startswith(kept) or "404.html" == rel:
                continue
            for ref in head.refs:
                if re.match(r"[a-z][a-z0-9+.\-]*:|//|#|\?", ref, re.I):
                    continue
                target = posixpath.normpath(posixpath.join(posixpath.dirname(rel), re.split(r"[?#]", ref)[0]))
                if target in (".", "") or target.startswith(".."):
                    continue
                here = os.path.join(root, target)
                there = os.path.join(source_root, target)
                if not os.path.exists(here) and os.path.exists(there):
                    problems.append("%s links to %s, which is not in the built site" % (rel, target))
        res.hard_test("built: no page links to a file that the build leaves out", sorted(set(problems)))

    # feed.xml and the address of the site in generated files.
    problems = []
    try:
        feed = read(root, "feed.xml")
        ET.fromstring(feed.encode("utf-8"))
        if "<link>%s/</link>" % base not in feed:
            problems.append("feed.xml does not name %s/ as its site" % base)
    except (OSError, ET.ParseError) as exc:
        problems.append("feed.xml cannot be read: %s" % exc)
    try:
        if 'const SITE = "%s/";' % base not in read(root, "assets/bibtex.js"):
            problems.append("assets/bibtex.js does not write %s/ into a record" % base)
    except OSError as exc:
        problems.append("assets/bibtex.js cannot be read: %s" % exc)
    other = str(settings.get("base_url", "")).rstrip("/")
    if other and other != base:
        # A build for another address: the address of the setting file must not be left in a generated place.
        host = re.sub(r"^https?://", "", other)
        for rel in ("sitemap.xml", "robots.txt", "feed.xml", "build.json"):
            if rel in files and host in read(root, rel):
                problems.append("%s contains the address %s" % (rel, host))
        for rel, head in pages.items():
            values = list(head.canonical) + [h for _, h in head.alternates] + head.jsonld
            for key in ("og:url", "og:image", "twitter:image"):
                values += head.meta.get(key, [])
            if any(host in v for v in values):
                problems.append("%s: a generated tag contains the address %s" % (rel, host))
    res.hard_test("built: feed.xml, the BibTeX code and every generated tag use the address of build.json", problems)
    res.notes.append("built site: %d files, %d pages for search engines, %d entries, address %s, commit %s"
                     % (len(files), len(indexable), len(entries), base, str(info.get("commit"))[:7]))
