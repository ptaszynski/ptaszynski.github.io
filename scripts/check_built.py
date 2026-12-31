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
import shutil
import struct
import subprocess
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

LANGS = ("en", "ja", "pl")
LEFT_OUT = ("scripts", ".github", "page-template.html", "README.md", "CHANGELOG.md", "MAINTENANCE.md", ".gitignore")
PROFILE_PAGES = ("index.html", "profile.htm", "ja/index.html", "ja/profile.htm", "pl/index.html", "pl/profile.htm")
PUBS_PAGE = "publications.htm"
LD_TYPE = {"journal": "ScholarlyArticle", "conference": "ScholarlyArticle", "dissertation": "Thesis"}
PUB_TYPES = ("book", "journal", "conference", "local", "talk", "patent", "dissertation", "other")
SHARE_SIZE = (1200, 630)
SHARE_MAX_BYTES = 300 * 1024
PAGE_MAX_BYTES = 1000 * 1000
HOME_PAGES = {"en": "index.html", "ja": "ja/index.html", "pl": "pl/index.html"}
CV_PAGES = {"en": "profile.htm", "ja": "ja/profile.htm", "pl": "pl/profile.htm"}
DEMOS_PAGES = {"en": "demos.htm", "ja": "ja/demos.htm", "pl": "pl/demos.htm"}
CV_FILES = {"en": "cv/ptaszynski-cv-en.pdf", "ja": "cv/ptaszynski-cv-ja.pdf", "pl": "cv/ptaszynski-cv-pl.pdf"}
CV_NAMES = {"en": "Ptaszynski", "ja": "プタシンスキ", "pl": "Ptaszyński"}
CV_MAX_BYTES = 2 * 1000 * 1000
A4_POINTS = (595.28, 841.89)
NEWEST_TYPES = ("book", "journal", "conference")
NEWEST_COUNT = 5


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


def expected_home_lists(entries):
    """The ids of the selected and of the newest publications, computed here and
    not taken from the build: the marked entries by their numbers, then the five
    newest books, journal papers and conference papers that are not marked, by
    the year, then by the field date, then by the place in the file."""
    def marked(e):
        return isinstance(e.get("selected"), int) and not isinstance(e.get("selected"), bool) and e["selected"] > 0
    selected = [e["id"] for e in sorted((e for e in entries if marked(e)), key=lambda e: e["selected"])]
    rows = []
    for place, e in enumerate(entries):
        if e.get("type") in NEWEST_TYPES and not marked(e):
            date = str(e.get("date") or "")
            if len(date) == 7:
                date += "-00"
            rows.append((-(e.get("year") or 0), [-ord(c) for c in date.ljust(10, "\0")], place, e["id"]))
    rows.sort()
    return selected, [r[3] for r in rows[:NEWEST_COUNT]]


def home_blocks(page):
    """kind -> the ids of one home page, in the order of the page, with the link problems."""
    found, problems = {}, []
    for m in re.finditer(r'<section class="home-pubs" id="(selected|newest)-publications"(.*?)</section>', page, re.S):
        ids = []
        for item in re.finditer(r'<li data-pub="([^"]*)">(.*?)</li>', m.group(2), re.S):
            ids.append(item.group(1))
            if not re.search(r'href="(?:\.\./)?publications\.htm\?id=%s"' % re.escape(item.group(1)), item.group(2)):
                problems.append("the line of %s does not link to publications.htm?id=%s" % (item.group(1), item.group(1)))
        if m.group(1) in found:
            problems.append("two blocks of the kind %s" % m.group(1))
        found[m.group(1)] = ids
    return found, problems


def squeeze(text):
    """A text without spaces and in small letters, to compare a heading with the text of a PDF."""
    return re.sub(r"\s+", "", text).casefold()


def cv_problems(root, lang, rel, page):
    """The problems of one CV file: a PDF of A4 pages below the size limit, whose text
    has the name and the section headings of the profile page in its language."""
    problems = []
    path = os.path.join(root, rel)
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError:
        return ["%s is missing" % rel], False
    if not data.startswith(b"%PDF-"):
        problems.append("%s is not a PDF file" % rel)
    if len(data) > CV_MAX_BYTES:
        problems.append("%s has %d bytes, more than %d" % (rel, len(data), CV_MAX_BYTES))
    boxes = set(re.findall(rb"/MediaBox\s*\[\s*0\s+0\s+([\d.]+)\s+([\d.]+)\s*\]", data))
    if not boxes:
        problems.append("%s: no page size was found" % rel)
    for w, h in boxes:
        if abs(float(w) - A4_POINTS[0]) > 2 or abs(float(h) - A4_POINTS[1]) > 2:
            problems.append("%s: a page of %s x %s points, not A4" % (rel, w.decode(), h.decode()))
    tool = shutil.which("pdftotext")
    if not tool:
        return problems, False
    try:
        text = subprocess.run([tool, "-enc", "UTF-8", path, "-"], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              timeout=120, check=True).stdout.decode("utf-8", "replace")
    except (OSError, subprocess.SubprocessError) as exc:
        return problems + ["%s: pdftotext failed: %s" % (rel, exc)], True
    flat = squeeze(text)
    if squeeze(CV_NAMES[lang]) not in flat:
        problems.append("%s: the text does not contain the name %s" % (rel, CV_NAMES[lang]))
    headings = [re.sub(r"<[^>]+>", "", h) for h in re.findall(r'<h2 class="section-heading"[^>]*>(.*?)</h2>', page, re.S)]
    if len(headings) < 5:
        problems.append("%s: the profile page has fewer than five section headings" % CV_PAGES[lang])
    for h in headings:
        h = h.replace("&amp;", "&")
        if squeeze(h) not in flat:
            problems.append("%s: the text does not contain the heading \"%s\"" % (rel, h.strip()))
    if lang == "ja" and len(re.findall(r"[\u3040-\u30ff\u4e00-\u9fff]", text)) < 500:
        problems.append("%s: the text has almost no Japanese characters" % rel)
    return problems, True


def run_built(root, res, source_root=None, with_cv=False):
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
    # The publication lists of the home pages.
    problems = []
    want_selected, want_newest = expected_home_lists(entries)
    for lang, rel in HOME_PAGES.items():
        try:
            found, bad = home_blocks(read(root, rel))
        except OSError as exc:
            problems.append("%s cannot be read: %s" % (rel, exc))
            continue
        problems += ["%s: %s" % (rel, b) for b in bad]
        if found.get("newest") != want_newest:
            problems.append("%s: the newest publications are %s, expected %s" % (rel, found.get("newest"), want_newest))
        if found.get("selected", []) != want_selected:
            problems.append("%s: the selected publications are %s, expected %s" % (rel, found.get("selected"), want_selected))
        if not want_selected and "selected" in found:
            problems.append("%s: has a block of selected publications, and no entry is marked" % rel)
    stated = info.get("home") if isinstance(info.get("home"), dict) else {}
    if stated.get("selected") != want_selected or stated.get("newest") != want_newest:
        problems.append("build.json states other lists than the data file gives")
    res.hard_test("built: the three home pages show the selected publications in the order of their numbers "
                  "(no block when none is marked) and the same five newest ones, each linked to its entry", problems)

    # The CV: the button of the profile pages and the three PDF files.
    problems = []
    cv_files = info.get("cv") if isinstance(info.get("cv"), list) else []
    if with_cv and sorted(cv_files) != sorted(CV_FILES.values()):
        problems.append("build.json does not list the three CV files (the build ran without --cv)")
    read_text = None
    for lang, rel in CV_PAGES.items():
        try:
            page = read(root, rel)
        except OSError as exc:
            problems.append("%s cannot be read: %s" % (rel, exc))
            continue
        if page.count('<div class="cv-print">') != 1:
            problems.append("%s: the lines for the printed CV are missing" % rel)
        link = 'href="%s%s"' % ("" if lang == "en" else "../", CV_FILES[lang])
        if cv_files:
            if page.count(link) != 1:
                problems.append("%s: the button does not lead to %s" % (rel, CV_FILES[lang]))
            bad, could_read = cv_problems(root, lang, CV_FILES[lang], page)
            problems += bad
            read_text = could_read if read_text is None else (read_text and could_read)
        elif "cv-button" in page or CV_FILES[lang] in files:
            problems.append("%s: a CV button or a CV file exists, and build.json lists no CV" % rel)
    if cv_files and read_text is False:
        if with_cv or os.environ.get("GITHUB_ACTIONS"):
            problems.append("pdftotext is not installed, so the text of the CV files was not read")
        else:
            res.notes.append("pdftotext is not installed: the text of the CV files was not read")
    if not cv_files:
        res.notes.append("the build has no CV files (scripts/build.py --cv prints them)")
    res.hard_test("built: the profile pages have the lines for print, and with CV files: the button leads to "
                  "the file of its language, and each file is an A4 PDF below 2 MB with the name and the section headings", problems)

    # The structured data of the Demos pages.
    problems = []
    try:
        catalogue = json.loads(read(source_root or root, "assets/datasets.json"))["items"]
    except (OSError, ValueError, KeyError) as exc:
        catalogue = []
        problems.append("assets/datasets.json cannot be read: %s" % exc)
    expected = {i["id"]: i for i in catalogue if i.get("type") in ("Dataset", "SoftwareSourceCode") and i.get("licence")}
    for lang, rel in DEMOS_PAGES.items():
        address = canon.get(rel, "")
        nodes = {}
        for block in blocks.get(rel, []):
            for node in ld_nodes(block):
                ident = str(node.get("@id", ""))
                if ident.startswith(address + "#item-"):
                    nodes.setdefault(ident[len(address) + 6:], []).append(node)
        try:
            page = read(root, rel)
        except OSError as exc:
            problems.append("%s cannot be read: %s" % (rel, exc))
            continue
        for ident, item in expected.items():
            found = nodes.pop(ident, [])
            where = "%s, item %s" % (rel, ident)
            if len(found) != 1:
                problems.append("%s: %d JSON-LD nodes, expected 1" % (where, len(found)))
                continue
            node = found[0]
            if node.get("@type") != item["type"]:
                problems.append("%s: the JSON-LD type is %s" % (where, node.get("@type")))
            if not str(node.get("name") or "").strip():
                problems.append("%s: no name" % where)
            size = len(str(node.get("description") or ""))
            if item["type"] == "Dataset" and not 50 <= size <= 5000:
                problems.append("%s: the description has %d characters, expected 50 to 5000" % (where, size))
            people = node.get("creator" if item["type"] == "Dataset" else "author")
            if not isinstance(people, list) or len(people) != len(item.get("creators") or []):
                problems.append("%s: the creators differ from the data file" % where)
            if node.get("license") != item["licence"]["url"] or not str(node.get("license")).startswith("https://"):
                problems.append("%s: the licence is not the address of the data file" % where)
            if not re.fullmatch(r"https://[^\s]+", str(node.get("url") or "")):
                problems.append("%s: no address" % where)
            if item.get("doi") and node.get("identifier") != "https://doi.org/" + item["doi"]:
                problems.append("%s: the identifier is not the DOI address" % where)
            if not item.get("doi") and "identifier" in node:
                problems.append("%s: an identifier without a DOI in the data file" % where)
            if 'id="item-%s"' % ident not in page:
                problems.append("%s: the page has no card with the id item-%s" % (where, ident))
        if nodes:
            problems.append("%s: JSON-LD nodes without an item with a licence: %s" % (rel, ", ".join(sorted(nodes))))
    res.hard_test("built: each of the three Demos pages has one JSON-LD node per dataset and code release with a "
                  "licence, with a name, a description, the creators, the licence and an address", problems)

    res.notes.append("built site: %d files, %d pages for search engines, %d entries, address %s, commit %s"
                     % (len(files), len(indexable), len(entries), base, str(info.get("commit"))[:7]))
