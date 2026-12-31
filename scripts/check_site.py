#!/usr/bin/env python3
"""Checks of the site (standard library only, Python 3.9 or later).

    python3 scripts/check_site.py                   run every check
    python3 scripts/check_site.py --list            also print the cases behind every counter
    python3 scripts/check_site.py --list NAME       print the cases of one counter
    python3 scripts/check_site.py --json FILE       also write the results to FILE
    python3 scripts/check_site.py --lower-limits    store the lower values after a repair
    python3 scripts/check_site.py --add-limit NAME  store the first limit of a new counter
    python3 scripts/check_site.py --test-run        while a workflow is tested on a work branch

The script has two kinds of test.

Hard tests must always pass: the data files and feed.xml parse, every entry of
assets/publications.json is well formed, every HTML file parses and closes its
tags, every translated page exists in the three languages, the home page and
the feed have the same number of news items, every string of
scripts/protected_strings.txt is still present in its file, the repository
tracks no file in the unpublished folders data/ and photos/, the workflow of
the link check has its two triggers and reads no secret, a push starts a
workflow only for the branches improvement and main, no file contains a string
in the form of a GitHub token, publications.htm contains the block of the
link check, the workflow of the impact factors starts only by hand and commits
only in a run on main, and the table of impact factors is well formed (the
tests of scripts/impact_factors.py check).

Counters count the known classes of defect. scripts/check_limits.json stores
the highest allowed value of each counter, and the script fails when a counter
rises above its limit. A counter without a stored limit has the limit 0. After
a repair, --lower-limits stores the lower values. The option writes only a
lower value, and it writes no value at all while a hard test fails or the
limits file cannot be read.

The exit code is 0 for a pass, 1 for a failure and 2 for a wrong option.

scripts/README.md describes every test and counter.
"""

import argparse
import datetime
import html
import json
import os
import posixpath
import re
import subprocess
import sys
import traceback
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit, urlunsplit

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SITE_HOSTS = {"ptaszynski.github.io"}
LANGS = ("ja", "pl")
# Pages that exist in the three languages (English in the root, ja/, pl/).
# The pages that must exist in every language. A further page counts as translated
# as soon as one language folder contains a page of the same name.
TRANSLATED_PAGES = ("index.html", "profile.htm", "research.htm", "demos.htm", "contact.htm")

# The types that publications.htm draws. A new type is added here in the change that adds it to the page.
PUB_TYPES = ("book", "journal", "conference", "local", "talk", "patent", "dissertation", "other")
PUB_FIELDS = ("id", "type", "year", "authors", "title", "venue", "image", "links")
# Fields that an entry may leave out. A field that is present contains text.
PUB_OPTIONAL = ("authors_alt", "title_alt", "journal", "note", "doi", "bibtex", "date")
# An optional field that is a whole number: the place of the entry among the selected publications.
PUB_NUMBERS = ("selected",)
DATE_RE = re.compile(r"(\d{4})-(\d{2})(?:-(\d{2}))?")
# The keys of a link. 'label' and 'url' are printed by the page. The other keys are
# written by scripts/open_pdfs.py for a link that it changed to an official free PDF.
LINK_KEYS = ("label", "url")
LINK_OPTIONAL = ("local", "local_label", "pdf_source", "checked")
PDF_SOURCES = "scripts/pdf_sources.json"
SLIDES_LABEL_RE = re.compile(r"^(?:slides|poster|cover slide)", re.I)
# White space at the ends of a field, between the parts of a note and inside a DOI.
# Python's strip() and JavaScript's trim() do not remove the same characters, so
# this script and admin/index.html both use this written class.
WS_CLASS = " \\t\\n\\r\\x0b\\x0c\\x1c-\\x1f\\x85\\xa0\\u1680\\u2000-\\u200b\\u2028\\u2029\\u202f\\u205f\\u3000\\ufeff"
WS_ENDS_RE = re.compile("^[%s]+|[%s]+$" % (WS_CLASS, WS_CLASS))
DOI_RE = re.compile(r"10\.[0-9]{4,9}/[^%s]+" % WS_CLASS)
# An opening quotation mark and the marks that can close it.
QUOTE_PAIRS = {'"': '"”', "'": "'’", "“": "”\"", "”": "”", "„": "”“\"", "‘": "’'", "’": "’",
               "«": "»", "»": "«", "「": "」", "『": "』", "《": "》", "〈": "〉", "＂": "＂"}



def strip_ws(text):
    """The text without white space at its ends."""
    return WS_ENDS_RE.sub("", text)


def quoted_whole(text):
    """True when the whole text stands in one pair of quotation marks: the first and
    the last character are a pair, and neither of these two marks stands between them.
    A title that begins and ends with two different quoted words is not such a text,
    and a quoted word in another kind of mark inside the pair changes nothing.
    White space at the ends and one final full stop are left out, a straight and a
    curly mark are a pair, and an apostrophe between two letters is no mark."""
    if not isinstance(text, str):
        return False
    text = strip_ws(text)
    if text.endswith((".", "。", "．")):
        text = strip_ws(text[:-1])
    if len(text) < 2:
        return False
    closing = QUOTE_PAIRS.get(text[0])
    if closing is None or text[-1] not in closing:
        return False
    inner = text[1:-1]
    for i, c in enumerate(inner):
        if c != text[0] and c != text[-1]:
            continue
        if c in "'’" and 0 < i < len(inner) - 1 and inner[i - 1].isalpha() and inner[i + 1].isalpha():
            continue
        return False
    return True


def doi_problem(doi):
    """The fault of a DOI as text, or None."""
    if not DOI_RE.fullmatch(doi):
        return "is not a DOI of the form 10.1234/abc (without the address part)"
    if doi[-1] in ".,;:" or (doi[-1] == ")" and doi.count("(") < doi.count(")")):
        return "ends with a punctuation mark that is no part of the DOI"
    return None
# Images that mark an award or an invitation. They are not covers.
def date_problem(date):
    """A reason why a value of the field date is not YYYY-MM-DD or YYYY-MM, or None."""
    m = DATE_RE.fullmatch(date)
    if not m:
        return "does not have the form YYYY-MM-DD or YYYY-MM"
    try:
        datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3) or 1))
    except ValueError:
        return "is not a day of the calendar"
    return None


BADGE_IMAGES = {"images/best.png", "images/invited.png", "images/invitedpaper.png",
                "images/googlepatentslogo.png"}

# Folders of the old site that are not published (see .gitignore). Links into
# them are counted on their own, and the repository never tracks a file there,
# because a working copy can contain local files in these folders.
UNPUBLISHED_DIRS = ("data", "photos")
# Folders that never belong to the site when the files are listed without git.
WALK_SKIP = {"data", "photos", "templety", "ccount", "_site", "node_modules", "__pycache__"}

VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link",
             "meta", "param", "source", "track", "wbr"}
# Elements whose end tag may be left out in HTML.
OPTIONAL_END = {"li", "dt", "dd", "p", "tr", "td", "th", "option", "optgroup", "thead",
                "tbody", "tfoot", "colgroup", "caption", "rt", "rp", "html", "head", "body"}
# A start tag of the key closes an open element of the value.
IMPLIED_END = {
    "li": {"li"}, "dt": {"dt", "dd"}, "dd": {"dt", "dd"}, "tr": {"tr", "td", "th"},
    "td": {"td", "th"}, "th": {"td", "th"}, "option": {"option"},
    "optgroup": {"option", "optgroup"}, "thead": {"tr", "td", "th", "tbody", "caption", "colgroup"},
    "tbody": {"tr", "td", "th", "thead", "tbody", "caption", "colgroup"},
    "tfoot": {"tr", "td", "th", "thead", "tbody"},
}
# Block elements whose start tag closes an open <p>.
CLOSES_P = {"address", "article", "aside", "blockquote", "details", "div", "dl", "fieldset",
            "figcaption", "figure", "footer", "form", "h1", "h2", "h3", "h4", "h5", "h6",
            "header", "hr", "main", "menu", "nav", "ol", "p", "pre", "section", "table", "ul"}

FILE_EXT = (r"html?|png|jpe?g|gif|webp|avif|svg|ico|css|js|json|xml|pdf|zip|txt|csv|bib|"
            r"gz|tgz|7z|exe|pptx?|docx?|xlsx?|mp3|mp4|webm|woff2?|ttf")
LOCAL_FILE_RE = re.compile(r"^[^\s:?#<>{}$`'\"]+\.(?:%s)(?:[?#][^\s]*)?$" % FILE_EXT, re.I)
ID_REF_ATTRS = ("aria-labelledby", "aria-describedby", "aria-controls", "for")
URL_ATTRS = {"href", "src", "poster", "data", "action", "background", "cite", "manifest"}
META_URL_KEYS = {"og:image", "og:url", "twitter:image", "og:image:secure_url"}

HOST_LABEL_RE = re.compile(r"^(?:[a-z0-9-]+\.)+[a-z]{2,}$", re.I)
FILE_LABEL_RE = re.compile(r"\.(?:pdf|pptx?|docx?|png|jpe?g|gif|webp|svg|zip|html?|txt)$", re.I)
# One-word labels that are ordinary link words or names of services. Such a label is
# never counted as a file name, also when an image file of the site has the same name.
ORDINARY_LABELS = frozenset("""
    pdf slides poster video paper chapter preprint abstract demo book code data dataset
    dissertation thesis here brochure infographics website web link page project program
    proceedings journal bibtex supplement appendix errata press news blog recording
    announcement doi arxiv github pypi youtube zenodo huggingface amazon hmv 7net
    sciencedirect elsevier springer mdpi ieee acm acl aaai wiley huscap cinii
""".split())
EMPTY_URL_RE = re.compile(r"^\s*(?:https?:/*)?\s*$", re.I)
IMAGE_EXT_RE = re.compile(r"\.(?:png|jpe?g|gif|webp|avif|svg|ico)$", re.I)

# Link words and file sizes that the migration left in the venue text.
VENUE_SIZE_RE = re.compile(r"\b\d+(?:[.,]\d+)?\s?[kKMG]B\b")
VENUE_SHOP_RE = re.compile(r"\b(?:Buy at|Available at|Availbale at|Order at|Purchase at)\b")
VENUE_HTML_RE = re.compile(r"<a\s|<img\s|</a>|href\s*=", re.I)
# A link word at the end of a part of the venue (the parts are separated by "||").
VENUE_TAIL_RE = re.compile(
    r"(?:^|[\s,.;(:])(?:paper|slides|cover slide|poster|video|preprint|abstract|infographics|"
    r"chapter|dissertation|thesis|here|PDF|brochure|(?:recording|announcement)(?: ?\([^()]*\))?|"
    r"Day \d+)(?:\s+(?:or|and))?[\s)]*$")


class Stop(Exception):
    """An input that the script cannot read. The message states the file."""


def collapse(text):
    """Collapse every run of white space to one space."""
    return re.sub(r"\s+", " ", text).strip()


def plain(text):
    """Text for comparisons: white space collapsed, quotes and dashes made plain."""
    text = collapse(text)
    for a, b in (("\u201c", '"'), ("\u201d", '"'), ("\u2018", "'"), ("\u2019", "'"),
                 ("\u2014", "-"), ("\u2013", "-"), ("\u00a0", " ")):
        text = text.replace(a, b)
    return collapse(text)


# --------------------------------------------------------------------------
# The files of the site
# --------------------------------------------------------------------------

class Site:
    """The files that belong to the site, with exact letter case."""

    def __init__(self, root):
        self.root = root
        self.from_git = False
        self.tracked = None
        files = self._git_files(["ls-files", "-z", "--cached", "--others", "--exclude-standard"])
        if files is not None:
            self.from_git = True
            self.tracked = set(self._git_files(["ls-files", "-z", "--cached"]) or [])
            # A file that was deleted in the working tree is still in the index.
            files = [f for f in files if os.path.isfile(os.path.join(root, f))]
        else:
            files = self._walk()
        self.files = set(files)
        self.dirs = set()
        for f in self.files:
            d = posixpath.dirname(f)
            while d:
                self.dirs.add(d)
                d = posixpath.dirname(d)
        self._cache = {}

    def _git_files(self, args):
        env = dict(os.environ, GIT_OPTIONAL_LOCKS="0")
        try:
            out = subprocess.run(["git", "-C", self.root] + args, env=env, check=True,
                                 stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout
        except (OSError, subprocess.CalledProcessError):
            return None
        return [f for f in out.decode("utf-8", "surrogateescape").split("\0") if f]

    def _walk(self):
        found = []
        for base, dirs, names in os.walk(self.root):
            rel = os.path.relpath(base, self.root).replace(os.sep, "/")
            rel = "" if rel == "." else rel
            dirs[:] = [d for d in dirs if not d.startswith(".")
                       and not (rel == "" and d in WALK_SKIP) and d != "__pycache__"]
            for n in names:
                if not n.startswith("."):
                    found.append(posixpath.join(rel, n) if rel else n)
        return found

    def read(self, rel):
        if rel not in self._cache:
            with open(os.path.join(self.root, rel), "rb") as fh:
                self._cache[rel] = fh.read()
        return self._cache[rel]

    def text(self, rel):
        try:
            return self.read(rel).decode("utf-8")
        except UnicodeDecodeError as exc:
            raise Stop("%s is not UTF-8 text (%s)" % (rel, exc))

    def pages(self):
        # A verification file of Google Search Console is one line of text with
        # the ending .html. It is no page: check_counter tests its content.
        return sorted(f for f in self.files if re.search(r"\.html?$", f, re.I) and not VERIFICATION_FILE_RE.match(f))


# --------------------------------------------------------------------------
# HTML
# --------------------------------------------------------------------------

class PageParser(HTMLParser):
    """Collects references, ids, news items and structure problems of one page."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.refs = []          # dicts: attr, value, line, tag, rel, hreflang
        self.ids = {}           # id -> number of uses
        self.names = set()      # <a name>
        self.problems = []      # (line, text)
        self.nested = []        # (line, href)
        self.id_refs = []       # (line, attribute, id) for aria-labelledby and similar attributes
        self.stack = []         # (tag, line)
        self.has_doctype = False
        self.lang = None
        self.title = ""
        self.h1 = 0
        self.base_href = None
        self.scripts = []       # text of inline scripts
        self.styles = []        # text of <style> elements and style attributes
        self.news = []          # dicts: datetime, date_text, text
        self.news_lists = 0
        self._a_open = []
        self._capture = None    # "title", "script" or "style"
        self._buf = []
        self._news_depth = None
        self._item = None
        self._in_time = False

    # -- helpers
    def _line(self):
        return self.getpos()[0]

    def _pop_to(self, index):
        """Close every element above stack[index]. Report the ones that need an end tag."""
        while len(self.stack) > index + 1:
            tag, line = self.stack.pop()
            if tag not in OPTIONAL_END:
                self.problems.append((line, "<%s> is not closed" % tag))
            self._left(tag)

    def _left(self, tag):
        if tag == "a" and self._a_open:
            self._a_open.pop()

    # -- parser events
    def handle_decl(self, decl):
        if decl.lower().startswith("doctype html"):
            self.has_doctype = True

    def handle_startendtag(self, tag, attrs):
        self._start(tag, attrs, self_closing=True)

    def handle_starttag(self, tag, attrs):
        self._start(tag, attrs, self_closing=False)

    def _start(self, tag, attrs, self_closing):
        line = self._line()
        a = {k: (v if v is not None else "") for k, v in attrs}
        if tag == "html" and a.get("lang"):
            self.lang = a["lang"]
        if tag == "base" and a.get("href"):
            self.base_href = a["href"]
        if tag == "h1":
            self.h1 += 1
        if "id" in a and a["id"]:
            self.ids[a["id"]] = self.ids.get(a["id"], 0) + 1
        if tag == "a" and a.get("name"):
            self.names.add(a["name"])
        for key in ID_REF_ATTRS:
            if a.get(key) and (key != "for" or tag in ("label", "output")):
                for ident in a[key].split():
                    self.id_refs.append((line, key, ident))

        # references to files and pages
        for key, value in a.items():
            if key in URL_ATTRS:
                self._ref(key, value, line, tag, a)
            elif key in ("srcset", "imagesrcset"):
                for address in srcset_addresses(value):
                    self._ref(key, address, line, tag, a)
            elif key == "style":
                self.styles.append((line, value))
            elif key.startswith("data-") and LOCAL_FILE_RE.match(value.strip()):
                self._ref(key, value, line, tag, a)
        if tag == "meta" and (a.get("property") or a.get("name") or "").lower() in META_URL_KEYS:
            self._ref("content", a.get("content", ""), line, tag, a)

        # news list of the home pages
        if tag == "ul" and "news-list" in a.get("class", "").split():
            self._news_depth = len(self.stack)
            self.news_lists += 1
        elif tag == "li" and self._news_depth is not None and self._item is None \
                and len(self.stack) == self._news_depth + 1:
            self._item = {"datetime": None, "date_text": "", "parts": [], "line": line}
        elif tag == "time" and self._item is not None:
            if self._item["datetime"] is None:
                self._item["datetime"] = a.get("datetime", "")
            self._in_time = True

        if tag == "a":
            if self._a_open:
                self.nested.append((line, a.get("href", "")))
        if tag in VOID_TAGS or self_closing:
            return

        # implied end tags
        if tag in CLOSES_P:
            for i in range(len(self.stack) - 1, -1, -1):
                if self.stack[i][0] == "p":
                    self._pop_to(i - 1)
                    break
                if self.stack[i][0] not in ("span", "a", "b", "i", "em", "strong", "small",
                                            "code", "sup", "sub", "u", "time", "abbr", "cite"):
                    break
        if tag in IMPLIED_END and self.stack and self.stack[-1][0] in IMPLIED_END[tag]:
            closed = self.stack.pop()
            self._closed_item(closed[0])
        self.stack.append((tag, line))
        if tag == "a":
            self._a_open.append(line)
        if tag in ("title", "script", "style"):
            self._capture = tag
            self._buf = []

    def handle_endtag(self, tag):
        line = self._line()
        if tag in ("title", "script", "style") and self._capture == tag:
            text = "".join(self._buf)
            if tag == "title":
                self.title = collapse(text)
            elif tag == "script":
                self.scripts.append(text)
            else:
                self.styles.append((line, text))
            self._capture = None
        if tag == "time":
            self._in_time = False
        if tag in VOID_TAGS:
            return
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                self._pop_to(i)
                self.stack.pop()
                self._left(tag)
                self._closed_item(tag)
                if tag == "ul" and self._news_depth is not None and len(self.stack) == self._news_depth:
                    self._news_depth = None
                return
        if tag == "p":
            return  # a stray </p> is an empty paragraph in HTML
        self.problems.append((line, "</%s> has no start tag" % tag))

    def _closed_item(self, tag):
        if tag == "li" and self._item is not None and self._news_depth is not None \
                and len(self.stack) == self._news_depth + 1:
            item = self._item
            self.news.append({"datetime": item["datetime"] or "",
                              "date_text": collapse(item["date_text"]),
                              "text": plain("".join(item["parts"])),
                              "line": item["line"]})
            self._item = None

    def handle_data(self, data):
        if self._capture:
            self._buf.append(data)
            return
        if self._item is not None:
            if self._in_time:
                self._item["date_text"] += data
            else:
                self._item["parts"].append(data)

    def _ref(self, attr, value, line, tag, attrs):
        self.refs.append({"attr": attr, "value": value, "line": line, "tag": tag,
                          "rel": attrs.get("rel", "").lower(), "hreflang": attrs.get("hreflang", "")})

    def finish(self):
        self.close()
        while self.stack:
            tag, line = self.stack.pop()
            if tag not in OPTIONAL_END:
                self.problems.append((line, "<%s> is not closed" % tag))
        if self._item is not None:
            self._closed_item_force()

    def _closed_item_force(self):
        item = self._item
        self.news.append({"datetime": item["datetime"] or "", "date_text": collapse(item["date_text"]),
                          "text": plain("".join(item["parts"])), "line": item["line"]})
        self._item = None


def srcset_addresses(value):
    """The addresses of a srcset value. A comma inside an address does not end it."""
    found, i, n = [], 0, len(value)
    while i < n:
        while i < n and (value[i].isspace() or value[i] == ","):
            i += 1
        j = i
        while j < n and not value[j].isspace():
            j += 1
        address = value[i:j]
        if not address:
            break
        if address.endswith(","):
            address = address.rstrip(",")
            i = j
        else:
            k = value.find(",", j)      # the descriptor ends at the next comma
            i = n if k < 0 else k + 1
        if address:
            found.append(address)
    return found


def parse_page(text):
    parser = PageParser()
    parser.feed(text)
    parser.finish()
    return parser


CSS_URL_RE = re.compile(r"url\(\s*(['\"]?)([^'\")]+)\1\s*\)", re.I)
JS_STRING_RE = re.compile(r"""(["'`])((?:\\.|(?!\1)[^\\\n])*)\1""")
# Ids that a script writes into the page: id="x", id='x', id=\"x\", .id = "x", setAttribute("id", "x")
JS_ID_RES = (
    re.compile(r"""(?<![\w.$-])id=\\?(["'])([^"'\\<>\s]*)"""),
    re.compile(r"""\.id\s*=\s*(["'`])([^"'`\n]*)"""),
    re.compile(r"""setAttribute\(\s*["']id["']\s*,\s*(["'`])([^"'`\n]*)"""),
)


def js_id_patterns(source):
    """Regular expressions for the ids that a script creates at run time."""
    patterns = set()
    for rx in JS_ID_RES:
        for m in rx.finditer(source):
            value = m.group(2)
            end = m.end()
            rest = source[end:end + 3]
            open_end = not rest.startswith(m.group(1)) and not rest.startswith("\\" + m.group(1))
            parts = re.split(r"\$\{[^}]*\}", value)
            body = ".+".join(re.escape(p) for p in parts)
            if not value and not open_end:
                continue
            if open_end:
                body += ".*"      # the id continues with a value that the script joins on
            if body in ("", ".*", ".+"):
                continue
            patterns.add("^" + body + "$")
    return [re.compile(p) for p in sorted(patterns)]


# --------------------------------------------------------------------------
# References
# --------------------------------------------------------------------------

def split_address(value, where):
    try:
        parts = urlsplit(value)
        parts.hostname          # a broken bracket in the host shows here on some versions
        return parts
    except ValueError as exc:
        raise Stop("%s: the address %r does not parse (%s)" % (where, value, exc))


def classify(value, from_file, site, base_dir=None):
    """Classify one reference. Returns a dict with kind and, for local ones, path and fragment."""
    raw = value
    value = value.strip()
    if not value:
        return {"kind": "empty"}
    if value.startswith("#"):
        return {"kind": "local", "path": from_file, "fragment": value[1:], "same_page": True}
    if value.startswith("//"):
        return {"kind": "external", "url": "https:" + value}
    scheme = re.match(r"^([a-zA-Z][a-zA-Z0-9+.-]*):", value)
    if scheme:
        name = scheme.group(1).lower()
        if name not in ("http", "https"):
            return {"kind": "other", "scheme": name}
        parts = split_address(value, from_file)
        if (parts.hostname or "").lower() not in SITE_HOSTS:
            return {"kind": "external", "url": raw.strip()}
        value = (parts.path or "/") + ("#" + parts.fragment if parts.fragment else "")
    if value.startswith("?"):
        # Only a query: the reference stays on the page itself.
        return {"kind": "local", "path": from_file, "fragment": value.partition("#")[2], "same_page": True}
    path, _, fragment = value.partition("#")
    path = path.split("?", 1)[0]
    path = unquote(path)
    if path.startswith("/"):
        full = path.lstrip("/")
    else:
        start = base_dir if base_dir is not None else posixpath.dirname(from_file)
        full = posixpath.join(start, path) if start else path
    is_dir_form = full.endswith("/") or full == "" or path in (".", "..") or path.endswith(("/.", "/.."))
    norm = posixpath.normpath(full) if full else "."
    if norm == ".":
        norm = ""
    if norm.startswith("../") or norm == "..":
        return {"kind": "local", "path": norm, "fragment": fragment, "outside": True}
    return {"kind": "local", "path": norm, "fragment": fragment, "dir_form": is_dir_form}


# --------------------------------------------------------------------------
# The checks
# --------------------------------------------------------------------------

class Results:
    def __init__(self):
        self.hard = []        # (name, ok, [details])
        self.counters = {}    # name -> {"text": str, "items": [str]}
        self.notes = []

    def hard_test(self, name, problems):
        self.hard.append((name, not problems, list(problems)))

    def counter(self, name, text, items):
        self.counters[name] = {"text": text, "items": sorted(items)}


def pdf_source_classes(site):
    """The class of every host in scripts/pdf_sources.json, and the problems of the file."""
    if PDF_SOURCES not in site.files:
        return {}, ["%s is missing" % PDF_SOURCES]
    try:
        data = json.loads(site.text(PDF_SOURCES))
    except ValueError as exc:
        return {}, ["%s does not parse: %s" % (PDF_SOURCES, exc)]
    hosts = data.get("hosts") if isinstance(data, dict) else None
    if not isinstance(hosts, list) or not all(isinstance(h, dict) and isinstance(h.get("host"), str)
                                              and isinstance(h.get("class"), str) for h in hosts):
        return {}, ["%s: 'hosts' must be a list of objects with the texts 'host' and 'class'" % PDF_SOURCES]
    return {h["host"].lower(): h["class"] for h in hosts}, []


def host_class(classes, host):
    """The class of a host. A name that begins with a dot stands for every host that ends with it."""
    host = (host or "").lower()
    if host in classes:
        return classes[host]
    for name, value in classes.items():
        if name.startswith(".") and host.endswith(name):
            return value
    return "to review"


def local_link_problems(link, where, classes):
    """A link that scripts/open_pdfs.py changed to an official free PDF."""
    problems = []
    who = "%s: the link '%s'" % (where, link["label"])
    if not isinstance(link.get("local"), str) or not link["local"].startswith("data/"):
        problems.append("%s has a 'local' that does not begin with data/" % who)
    parts = urlsplit(link["url"])
    if parts.scheme != "https" or not parts.hostname:
        problems.append("%s has the key 'local' and an address that is not https://: %s" % (who, link["url"]))
    elif host_class(classes, parts.hostname) != "official":
        problems.append("%s has the key 'local' and an address on the host %s, which has the class '%s' in %s"
                        % (who, parts.hostname, host_class(classes, parts.hostname), PDF_SOURCES))
    if not isinstance(link.get("pdf_source"), str):
        problems.append("%s has the key 'local' without 'pdf_source'" % who)
    if not isinstance(link.get("checked"), str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", link["checked"]):
        problems.append("%s has the key 'local' without a 'checked' of the form YYYY-MM-DD" % who)
    return problems


def check_publications(site, res):
    problems = []
    entries = []
    try:
        data = json.loads(site.text("assets/publications.json"))
    except (OSError, ValueError) as exc:
        res.hard_test("assets/publications.json parses", ["%s" % exc])
        return []
    if not isinstance(data, dict) or not isinstance(data.get("publications"), list):
        res.hard_test("assets/publications.json parses", ["the key 'publications' is not a list"])
        return []
    res.hard_test("assets/publications.json parses", [])
    if not isinstance(data.get("_schema"), dict):
        problems.append("the key '_schema' is missing")
    if not data["publications"]:
        problems.append("the list 'publications' is empty")
    seen = {}
    selected = {}
    classes, local_problems = pdf_source_classes(site)
    for n, e in enumerate(data["publications"]):
        where = "entry %d" % n
        before = len(problems)
        if not isinstance(e, dict):
            problems.append("%s is not an object" % where)
            continue
        eid = e.get("id")
        where = "%s (%s)" % (where, eid)
        for field in PUB_FIELDS:
            if field not in e:
                problems.append("%s: the field '%s' is missing" % (where, field))
        for field in e:
            if field not in PUB_FIELDS and field not in PUB_OPTIONAL and field not in PUB_NUMBERS:
                problems.append("%s: unknown field %r (the fields are listed in '_schema')" % (where, field))
        if not isinstance(eid, str) or not re.fullmatch(r"p[0-9]{4}", eid):
            problems.append("%s: the id does not have the form p0000" % where)
        elif eid in seen:
            problems.append("%s: the id is also used by entry %d" % (where, seen[eid]))
        else:
            seen[eid] = n
        if not isinstance(e.get("type"), str) or e.get("type") not in PUB_TYPES:
            problems.append("%s: unknown type %r" % (where, e.get("type")))
        year = e.get("year")
        if year is not None and (isinstance(year, bool) or not isinstance(year, int)):
            problems.append("%s: the year is not a whole number" % where)
        for field in ("authors", "title", "venue"):
            if field in e and not isinstance(e[field], str):
                problems.append("%s: the field '%s' is not text" % (where, field))
            elif field in e and e[field] != strip_ws(e[field]):
                problems.append("%s: the field '%s' begins or ends with white space" % (where, field))
        if e.get("image") is not None and not isinstance(e.get("image"), str):
            problems.append("%s: the field 'image' is not text" % where)
        for field in PUB_OPTIONAL:
            if field in e and (not isinstance(e[field], str) or not strip_ws(e[field]) or e[field] != strip_ws(e[field])):
                problems.append("%s: the field '%s' is empty, is not text, or begins or ends with white space"
                                % (where, field))
        if isinstance(e.get("date"), str) and date_problem(e["date"]):
            problems.append("%s: the field 'date' %s" % (where, date_problem(e["date"])))
        if "selected" in e:
            place = e["selected"]
            if isinstance(place, bool) or not isinstance(place, int) or place < 1:
                problems.append("%s: the field 'selected' is not a whole number from 1" % where)
            elif place in selected:
                problems.append("%s: the number %d of 'selected' is also used by %s" % (where, place, selected[place]))
            else:
                selected[place] = eid
        if isinstance(e.get("doi"), str) and doi_problem(e["doi"]):
            problems.append("%s: the field 'doi' %s" % (where, doi_problem(e["doi"])))
        if isinstance(e.get("note"), str) and any(not strip_ws(part) for part in e["note"].split(";")):
            problems.append("%s: the field 'note' has an empty part before or after a semicolon" % where)
        if isinstance(e.get("bibtex"), str) and not re.match(r"@[A-Za-z]+\s*\{", e["bibtex"]):
            problems.append("%s: the field 'bibtex' does not begin with a record such as @article{" % where)
        for field in ("title", "title_alt"):
            if quoted_whole(e.get(field)):
                problems.append("%s: the field '%s' stands in quotation marks" % (where, field))
        for field in ("venue", "note", "title", "title_alt", "authors", "authors_alt"):
            if isinstance(e.get(field), str) and "||" in e[field] and field != "venue":
                problems.append("%s: the field '%s' contains '||'" % (where, field))
        links = e.get("links")
        if not isinstance(links, list):
            problems.append("%s: the field 'links' is not a list" % where)
            links = []
        for link in links:
            if not isinstance(link, dict) or not isinstance(link.get("label"), str) \
                    or not isinstance(link.get("url"), str):
                problems.append("%s: a link lacks a text 'label' or a text 'url'" % where)
                continue
            for key in link:
                if key not in LINK_KEYS and key not in LINK_OPTIONAL:
                    problems.append("%s: a link has the unknown key %r (the keys are listed in '_schema')"
                                    % (where, key))
            for key in LINK_OPTIONAL:
                if key in link and (not isinstance(link[key], str) or not strip_ws(link[key])
                                    or link[key] != strip_ws(link[key])):
                    problems.append("%s: the key '%s' of a link is empty, is not text, or begins or ends "
                                    "with white space" % (where, key))
            if "local" in link:
                local_problems += local_link_problems(link, where, classes)
            elif any(key in link for key in LINK_OPTIONAL):
                local_problems.append("%s: the link '%s' has %s without the key 'local'" % (
                    where, link["label"], ", ".join("'%s'" % k for k in LINK_OPTIONAL if k in link)))
        if len(problems) == before:
            entries.append(e)      # the counters read only entries that are well formed
    res.hard_test("every entry of assets/publications.json is well formed", problems)
    res.hard_test("a link with the key 'local' has an https address on a host of the class official "
                  "(%s), its 'local' begins with data/, and it has 'pdf_source' and 'checked'" % PDF_SOURCES,
                  local_problems)

    # publications.htm draws a section for every type that an entry may have.
    drawn = []
    if "publications.htm" in site.files:
        m = re.search(r"const\s+TYPE_ORDER\s*=\s*\[([^\]]*)\]", site.text("publications.htm"))
        drawn = re.findall(r"[\"']([a-z]+)[\"']", m.group(1)) if m else []
    res.hard_test("publications.htm draws the types of scripts/check_site.py (TYPE_ORDER)",
                  [] if sorted(drawn) == sorted(PUB_TYPES) else
                  ["TYPE_ORDER of publications.htm is %s, PUB_TYPES is %s" % (drawn, list(PUB_TYPES))])
    # assets/site.js holds the type order that the search and the list share.
    shared = []
    if "assets/site.js" in site.files:
        m = re.search(r"const\s+PUB_TYPE_ORDER\s*=\s*\[([^\]]*)\]", site.text("assets/site.js"))
        shared = re.findall(r"[\"']([a-z]+)[\"']", m.group(1)) if m else []
    res.hard_test("assets/site.js names the types of scripts/check_site.py in their order (PUB_TYPE_ORDER)",
                  [] if shared == list(PUB_TYPES) else
                  ["PUB_TYPE_ORDER of assets/site.js is %s, PUB_TYPES is %s" % (shared, list(PUB_TYPES))])
    return entries


def read_allow_list(site, rel):
    if rel not in site.files:
        return set()
    return {line.strip() for line in site.text(rel).splitlines()
            if line.strip() and not line.lstrip().startswith("#")}


def links_of(entry):
    return [l for l in (entry.get("links") or []) if isinstance(l, dict)
            and isinstance(l.get("url"), str) and isinstance(l.get("label"), str)]


def stem_of(address):
    last = address.split("?", 1)[0].split("#", 1)[0].rstrip("/").rsplit("/", 1)[-1]
    return posixpath.splitext(unquote(last))[0]


def site_path(address):
    """A file of the site as the path from its root, however the address is spelled."""
    path = re.sub(r"^(?:https?:)?//(?:%s)/" % "|".join(re.escape(h) for h in SITE_HOSTS), "",
                  address.strip(), flags=re.I)
    path = path.split("?", 1)[0].split("#", 1)[0]
    while path.startswith("./"):
        path = path[2:]
    return path.lstrip("/")


def count_publications(site, res, entries):
    allow = read_allow_list(site, "scripts/shared_links_allow.txt")
    users = {}
    for e in entries:
        for link in links_of(e):
            users.setdefault(link["url"].strip(), set()).add(e.get("id"))
    shared = ["%s (%s)" % (u, ", ".join(sorted(str(i) for i in ids)))
              for u, ids in users.items() if len(ids) > 1 and u not in allow and u]
    res.counter("shared_url", "address used by more than one entry (outside scripts/shared_links_allow.txt)", shared)

    covers, twice_url, twice_label = {}, [], []
    for e in entries:
        if isinstance(e.get("image"), str) and e["image"].strip():
            covers.setdefault(e["image"].strip(), set()).add(e.get("id"))
        urls = [link["url"].strip() for link in links_of(e)]
        labels = [link["label"].strip() for link in links_of(e)]
        twice_url += ["%s: %s" % (e.get("id"), u) for u in sorted(set(urls)) if u and urls.count(u) > 1]
        twice_label += ["%s: '%s'" % (e.get("id"), l) for l in sorted(set(labels)) if l and labels.count(l) > 1]
    res.counter("shared_image", "cover used by more than one entry (outside scripts/shared_links_allow.txt)",
                ["%s (%s)" % (i, ", ".join(sorted(str(x) for x in ids)))
                 for i, ids in covers.items() if len(ids) > 1 and i not in allow])
    res.counter("link_twice_in_entry", "address that one entry lists more than once", twice_url)
    res.counter("label_twice_in_entry", "label that one entry gives to more than one link", twice_label)

    def venue(e):
        return e.get("venue") if isinstance(e.get("venue"), str) else ""

    res.counter("venue_double_pipe", "'||' in a venue",
                ["%s: %s" % (e.get("id"), venue(e)) for e in entries if "||" in venue(e)])
    res.counter("venue_space_before_comma", "space before a comma in a venue",
                ["%s: %s" % (e.get("id"), venue(e)) for e in entries if re.search(r"\s,", venue(e))])

    link_words = []
    for e in entries:
        v = venue(e)
        why = []
        m = VENUE_SIZE_RE.search(v)
        if m:
            why.append("file size '%s'" % m.group(0))
        m = VENUE_SHOP_RE.search(v)
        if m:
            why.append("shop sentence '%s'" % m.group(0))
        if VENUE_HTML_RE.search(v):
            why.append("HTML")
        labels = [link["label"].strip() for link in links_of(e)]
        for part in v.split("||"):
            tail = re.sub(r"[\s.,;]+$", "", part)
            m = VENUE_TAIL_RE.search(tail)
            if m:
                why.append("link word at the end '%s'" % m.group(0).strip(" ,.;(:"))
            for label in labels:
                if len(label) >= 3 and re.search(r"\s,\s" + re.escape(label) + r"$", tail):
                    why.append("link label at the end '%s'" % label)
        if why:
            link_words.append("%s: %s | %s" % (e.get("id"), "; ".join(sorted(set(why))), v[-90:]))
    res.counter("venue_link_words", "link words, shop sentences or file sizes in a venue", link_words)

    res.counter("missing_year", "entry without a year",
                ["%s: %s" % (e.get("id"), (e.get("title") or "")[:70]) for e in entries
                 if not isinstance(e.get("year"), int) or isinstance(e.get("year"), bool)])

    image_stems = {posixpath.splitext(posixpath.basename(f))[0] for f in site.files if IMAGE_EXT_RE.search(f)}
    image_stems |= {stem_of(e["image"]) for e in entries if isinstance(e.get("image"), str) and e["image"]}
    bad_labels, http, white, empty = [], [], [], []
    for e in entries:
        for link in links_of(e):
            label, url = link["label"].strip(), link["url"]
            reason = None
            if HOST_LABEL_RE.match(label):
                reason = "host name"
            elif FILE_LABEL_RE.search(label):
                reason = "file name"
            elif label and not re.search(r"\s", label) and label.lower() not in ORDINARY_LABELS \
                    and (label == stem_of(url) or label in image_stems):
                reason = "file name without its ending"
            if reason:
                bad_labels.append("%s: label '%s' (%s) -> %s" % (e.get("id"), label, reason, url))
            if url.strip().lower().startswith("http://"):
                http.append("%s: %s" % (e.get("id"), url.strip()))
            if EMPTY_URL_RE.match(url):
                empty.append("%s: label '%s', address '%s'" % (e.get("id"), label, url))
            elif re.search(r"\s", url):
                white.append("%s: %r" % (e.get("id"), url))
        image = e.get("image")
        if isinstance(image, str) and image.strip().lower().startswith("http://"):
            http.append("%s: image %s" % (e.get("id"), image.strip()))
    res.counter("label_file_or_host", "link label that is a file name or a host name", bad_labels)
    res.counter("pub_http", "link or image with a plain http:// address in assets/publications.json", http)
    res.counter("date_year_differs", "entry whose field 'date' names another year than its field 'year'",
                ["%s: date %s, year %s" % (e.get("id"), e["date"], e.get("year")) for e in entries
                 if isinstance(e.get("date"), str) and e["date"][:4] != str(e.get("year"))])
    res.counter("url_whitespace", "address with white space in assets/publications.json", white)
    res.counter("url_empty", "address that is empty or only 'https://' in assets/publications.json", empty)
    res.counter("badge_cover", "badge or logo used as cover",
                ["%s: %s" % (e.get("id"), e["image"]) for e in entries if isinstance(e.get("image"), str)
                 and (site_path(e["image"]) in BADGE_IMAGES or "/badge/" in e["image"])])


def check_site(site, res, entries):
    pages = {}
    parse_problems = []
    for rel in site.pages():
        try:
            text = site.text(rel)
        except Stop as exc:
            parse_problems.append("%s" % exc)
            continue
        try:
            pages[rel] = parse_page(text)
        except Exception as exc:
            parse_problems.append("%s: %s" % (rel, exc))
            continue
        for line, problem in pages[rel].problems:
            parse_problems.append("%s:%d: %s" % (rel, line, problem))
    res.hard_test("every HTML file is UTF-8 and parses (every tag is closed and has a start tag)", parse_problems)

    # --- scripts: local files named only in JavaScript, and ids made at run time
    shared_js = sorted(f for f in site.files if f.endswith(".js"))
    js_sources = {f: site.text(f) for f in shared_js}
    js_patterns = {f: js_id_patterns(src) for f, src in js_sources.items()}
    base_dirs, page_id_patterns = {}, {}
    for rel, p in pages.items():
        base_dir = None
        if p.base_href:
            b = classify(p.base_href, rel, site)
            if b["kind"] == "local":
                base_dir = b["path"] if p.base_href.endswith("/") or b["path"] in site.dirs or b["path"] == "" \
                    else posixpath.dirname(b["path"])
        base_dirs[rel] = base_dir
        # The ids come from the scripts inside the page and from the script files that the page loads.
        found = js_id_patterns("\n".join(p.scripts))
        for ref in p.refs:
            if ref["tag"] == "script" and ref["attr"] == "src":
                c = classify(ref["value"], rel, site, base_dir)
                if c["kind"] == "local":
                    found += js_patterns.get(c["path"], [])
        page_id_patterns[rel] = found

    pub_types = {e.get("type") for e in entries}
    pub_ids = {e.get("id") for e in entries}

    def dynamic_id(page, ident):
        """True when a script of the page creates this id at run time."""
        if page == "publications.htm" and ident in pub_ids:
            return True      # the page writes one article per entry, with the id of the entry
        if not any(rx.match(ident) for rx in page_id_patterns.get(page, [])):
            return False
        if page == "publications.htm":
            # The page writes one heading t-<type> per type that has an entry,
            # and one BibTeX card bib-<id> per entry.
            if ident.startswith("t-"):
                return ident[2:] in pub_types
            if ident.startswith("bib-"):
                return ident[4:] in pub_ids
        return True

    def has_anchor(page, fragment):
        p = pages.get(page)
        if p is None:
            return None
        fragment = unquote(fragment.split(":~:", 1)[0])     # ":~:text=" is a text fragment, not an id
        if not fragment or fragment in p.ids or fragment in p.names or fragment == "top":
            return True
        return dynamic_id(page, fragment)

    missing, data_links, photos_links, anchors, folders = [], [], [], [], []
    data_papers, data_slides = [], []
    page_http = []
    local_refs = {}      # page -> list of (attr, path, fragment, ref)
    external_refs = {}   # page -> set of addresses

    def handle(ref_value, from_file, where, base_dir=None, record=None, kind=None):
        """Check one reference. Returns its classification.

        kind is 'paper' or 'slides' for a link of the publication list."""
        c = classify(ref_value, from_file, site, base_dir)
        if c["kind"] == "external":
            if record is not None:
                if c["url"].lower().startswith("http://"):
                    page_http.append("%s: %s" % (from_file, c["url"]))
                external_refs.setdefault(record, set()).add(c["url"])
            return c
        if c["kind"] != "local":
            return c
        path, fragment = c["path"], c.get("fragment", "")
        first = path.split("/", 1)[0]
        if c.get("outside"):
            missing.append("%s: %s (leaves the site)" % (where, ref_value))
            return c
        if first in UNPUBLISHED_DIRS and "/" in path:
            if first == "photos":
                photos_links.append("%s: %s" % (where, ref_value))
            elif kind == "slides":
                data_slides.append("%s: %s" % (where, ref_value))
            elif kind == "paper":
                data_papers.append("%s: %s" % (where, ref_value))
            else:
                data_links.append("%s: %s" % (where, ref_value))
            return c
        target = path
        if path == "" or path in site.dirs or c.get("dir_form"):
            index = posixpath.join(path, "index.html") if path else "index.html"
            if index in site.files:
                target = index
            elif path in site.dirs or path == "":
                folders.append("%s: %s (folder without index.html)" % (where, ref_value))
                return c
            else:
                missing.append("%s: %s" % (where, ref_value))
                return c
        elif path not in site.files:
            missing.append("%s: %s" % (where, ref_value))
            return c
        c["target"] = target
        if fragment and target in pages:
            if not has_anchor(target, fragment):
                anchors.append("%s: %s (no id '%s' in %s)" % (where, ref_value, fragment, target))
        return c

    for rel, p in sorted(pages.items()):
        base_dir = base_dirs[rel]
        for ref in p.refs:
            where = "%s:%d" % (rel, ref["line"])
            value = ref["value"]
            if value.strip().startswith("#"):
                c = handle(value, rel, where, None, rel)
            else:
                c = handle(value, rel, where, base_dir, rel)
            if c["kind"] == "local":
                local_refs.setdefault(rel, []).append((ref, c))
        for line, css in p.styles:
            for m in CSS_URL_RE.finditer(css):
                if not m.group(2).startswith("data:"):
                    handle(m.group(2), rel, "%s:%d (style)" % (rel, line), base_dir)
        for script in p.scripts:
            check_js_literals(script, rel, site, missing, data_links, photos_links, "%s (script)" % rel)

    for rel in sorted(f for f in site.files if f.endswith(".css")):
        text = site.text(rel)
        for n, line in enumerate(text.splitlines(), 1):
            for m in CSS_URL_RE.finditer(line):
                if not m.group(2).startswith("data:"):
                    handle(m.group(2), rel, "%s:%d" % (rel, n))
    for rel, src in js_sources.items():
        check_js_literals(src, rel, site, missing, data_links, photos_links, rel)

    # --- pages and files named in the data files
    for e in entries:
        where = "assets/publications.json %s" % e.get("id")
        image = e.get("image")
        if isinstance(image, str) and image.strip():
            handle(image, "publications.htm", where + " image")
        for link in links_of(e):
            if link["url"].strip():
                handle(link["url"], "publications.htm", where + " link '%s'" % link["label"][:30],
                       kind="slides" if SLIDES_LABEL_RE.match(link["label"].strip()) else "paper")
    if "assets/search-index.json" in site.files:
        try:
            index = json.loads(site.text("assets/search-index.json"))
            found = list(find_addresses(index))
            res.hard_test("assets/search-index.json parses and contains at least one address",
                          [] if found else ["the file contains no address"])
        except ValueError as exc:
            found = []
            res.hard_test("assets/search-index.json parses and contains at least one address", ["%s" % exc])
        for title, address in found:
            handle(address, "index.html", "assets/search-index.json '%s'" % title[:50])

    if "feed.xml" in site.files:
        try:
            feed = ET.fromstring(site.read("feed.xml"))
        except (ET.ParseError, LookupError, ValueError):
            feed = None          # check_news reports the error
        if feed is not None:
            groups = [("channel", [n for ch in feed.iter("channel") for n in ch if n.tag != "item"])]
            for item in feed.iter("item"):
                groups.append(("item '%s'" % collapse(item.findtext("title") or "")[:50], list(item)))
            for label, nodes in groups:
                for node in nodes:
                    name = node.tag.rsplit("}", 1)[-1]
                    address = node.get("href") if name == "link" and node.get("href") else None
                    if address is None and name in ("link", "guid", "url", "comments") and (node.text or "").strip() \
                            and node.get("isPermaLink", "true").lower() != "false":
                        address = node.text.strip()
                    if address and re.match(r"^(?:https?:)?//|^[./#]|^[\w-]+\.html?", address):
                        handle(address, "index.html", "feed.xml %s <%s>" % (label, name))

    res.counter("missing_local_file", "local file that is named but does not exist (exact letter case)", missing)
    res.counter("data_links_papers", "link of the publication list to a paper in the unpublished folder data/",
                data_papers)
    res.counter("data_links_slides", "link of the publication list to slides or a poster in the unpublished "
                "folder data/", data_slides)
    res.counter("data_links_other", "link into the unpublished folder data/ outside the publication list",
                data_links)
    res.counter("photos_links", "link into the unpublished folder photos/", photos_links)
    res.counter("missing_anchor", "link to an anchor that does not exist", anchors)
    res.counter("folder_without_index", "link to a folder without index.html", folders)
    res.counter("page_http", "plain http:// address in a page", page_http)
    res.counter("nested_links", "link inside another link",
                ["%s:%d: <a href='%s'> inside an open <a>" % (rel, line, href)
                 for rel, p in pages.items() for line, href in p.nested])

    structure = []
    for rel, p in pages.items():
        for ident, n in p.ids.items():
            if n > 1:
                structure.append("%s: the id '%s' is used %d times" % (rel, ident, n))
        if not p.has_doctype:
            structure.append("%s: no <!DOCTYPE html>" % rel)
        if not p.lang:
            structure.append("%s: <html> has no lang" % rel)
        if not p.title:
            structure.append("%s: no <title>" % rel)
        if p.h1 == 0:
            structure.append("%s: no <h1>" % rel)
        for line, attr, ident in p.id_refs:
            if ident not in p.ids and not dynamic_id(rel, ident):
                structure.append("%s:%d: %s refers to the id '%s', which the page lacks" % (rel, line, attr, ident))
    res.counter("html_structure",
                "repeated id, reference to a missing id, or missing doctype, lang, title or h1", structure)

    check_languages(site, res, pages, local_refs, external_refs)
    check_news(site, res, pages)


# Files that only scripts/build.py writes. They exist in the built site and not in
# the repository, so a script may name them.
BUILT_ONLY_FILES = {"build.json", "sitemap.xml", "robots.txt",
                    "cv/ptaszynski-cv-en.pdf", "cv/ptaszynski-cv-ja.pdf", "cv/ptaszynski-cv-pl.pdf"}


def check_js_literals(source, rel, site, missing, data_links, photos_links, where):
    """Local files named in a string of a script."""
    basenames = {}
    for f in site.files:
        basenames.setdefault(posixpath.basename(f), []).append(f)
    seen = set()
    for m in JS_STRING_RE.finditer(source):
        value = m.group(2)
        if value in seen or not LOCAL_FILE_RE.match(value) or "\\" in value:
            continue
        seen.add(value)
        if re.match(r"^(?:[a-z][a-z0-9+.-]*:|//)", value, re.I):
            continue
        path = unquote(value.split("?", 1)[0].split("#", 1)[0])
        if "/" not in path:
            # A bare name: a script joins it to a folder. Its exact name must exist somewhere.
            if path not in basenames and not re.match(r"^[\w.-]+\.(?:js|json|css)$", path):
                missing.append("%s: '%s' (no file of this name)" % (where, value))
            continue
        candidates = [posixpath.normpath(path.lstrip("/")),
                      posixpath.normpath(posixpath.join(posixpath.dirname(rel), path))]
        first = candidates[0].split("/", 1)[0]
        if first == "data":
            data_links.append("%s: '%s'" % (where, value))
        elif first == "photos":
            photos_links.append("%s: '%s'" % (where, value))
        elif not any(c in site.files or c in site.dirs or c in BUILT_ONLY_FILES for c in candidates):
            missing.append("%s: '%s'" % (where, value))


def find_addresses(node):
    """Every value of a key named url or href in a JSON structure, with the title beside it."""
    if isinstance(node, dict):
        title = node.get("title") if isinstance(node.get("title"), str) else ""
        for key, value in node.items():
            if key in ("url", "href") and isinstance(value, str):
                yield title, value
            else:
                for found in find_addresses(value):
                    yield found
    elif isinstance(node, list):
        for value in node:
            for found in find_addresses(value):
                yield found


def translated_names(pages):
    """The names of the pages that have, or must have, a version in every language."""
    names = set(TRANSLATED_PAGES)
    for rel in pages:
        for lang in LANGS:
            rest = rel[len(lang) + 1:]
            if rel.startswith(lang + "/") and "/" not in rest:
                names.add(rest)
    return sorted(names)


def language_neutral(path, names):
    """ja/profile.htm and pl/profile.htm count as profile.htm."""
    for lang in LANGS:
        if path.startswith(lang + "/") and path[len(lang) + 1:] in names:
            return path[len(lang) + 1:]
    return path


def neutral_addresses(addresses):
    """External addresses of a page without the parts that differ by language on purpose.

    Each language version links its own Wikipedia articles, so only their number
    is compared. The parameter hl of an address only sets the language of the
    target page, so it is left out. KAKEN shows every project in English (/en/)
    and in Japanese (/ja/), so both forms count as the same address. Google
    Patents shows every patent in English (.../en) and in Japanese (.../ja),
    and these two forms count as the same address too.
    """
    found, wikipedia = set(), set()
    for address in addresses:
        parts = split_address(address, "a translated page")
        host = (parts.hostname or "").lower()
        if host == "wikipedia.org" or host.endswith(".wikipedia.org"):
            wikipedia.add(address)
            continue
        query = "&".join(q for q in parts.query.split("&") if q and not q.startswith("hl="))
        path = parts.path
        if host == "kaken.nii.ac.jp":
            path = re.sub(r"^/(?:en|ja)/", "/", path)
        if host == "patents.google.com":
            path = re.sub(r"/(?:en|ja)$", "", path)
        found.add(urlunsplit((parts.scheme, parts.netloc, path, query, parts.fragment)))
    if wikipedia:
        found.add("%d address(es) at wikipedia.org" % len(wikipedia))
    return found


def check_languages(site, res, pages, local_refs, external_refs):
    link_diff, id_diff, ext_diff, missing_pages = [], [], [], []
    names = translated_names(pages)

    def local_set(page):
        found = set()
        for ref, c in local_refs.get(page, []):
            if ref["tag"] == "link" and ref["attr"] == "href" \
                    and (ref["hreflang"] or "alternate" in ref["rel"].split()):
                continue        # the links between the language versions differ on purpose
            # The file that the link reaches, so that a folder counts as its index.html.
            target = language_neutral(c.get("target", c["path"]), names) if not c.get("same_page") \
                else language_neutral(page, names)
            found.add(target + ("#" + c["fragment"] if c.get("fragment") else ""))
        return found

    for name in names:
        if name not in pages:
            missing_pages.append("%s is missing in English" % name)
            continue
        for lang in LANGS:
            other = "%s/%s" % (lang, name)
            if other not in pages:
                missing_pages.append("%s is missing" % other)
                continue
            a, b = local_set(name), local_set(other)
            link_diff += ["%s has %s, %s lacks it" % (name, x, other) for x in a - b]
            link_diff += ["%s has %s, %s lacks it" % (other, x, name) for x in b - a]
            a, b = set(pages[name].ids), set(pages[other].ids)
            id_diff += ["%s has the id '%s', %s lacks it" % (name, x, other) for x in a - b]
            id_diff += ["%s has the id '%s', %s lacks it" % (other, x, name) for x in b - a]
            a = neutral_addresses(external_refs.get(name, set()))
            b = neutral_addresses(external_refs.get(other, set()))
            ext_diff += ["%s has %s, %s lacks it" % (name, x, other) for x in a - b]
            ext_diff += ["%s has %s, %s lacks it" % (other, x, name) for x in b - a]
    res.hard_test("every translated page exists in English, Japanese and Polish", missing_pages)
    res.counter("lang_local_link_diff", "local link that one language version has and another lacks", link_diff)
    res.counter("lang_id_diff", "id that one language version has and another lacks", id_diff)
    res.counter("lang_external_link_diff",
                "external address that one language version has and another lacks "
                "(Wikipedia articles by number, the parameter hl and the language of a KAKEN or Google Patents page left out)", ext_diff)


def month_key(value):
    m = re.match(r"^(\d{4})(?:-(\d{2}))?", value.strip())
    return (m.group(1), m.group(2) or "") if m else (value.strip(), "")


def check_news(site, res, pages):
    feed_problems, feed_items = [], []
    tree = None
    if "feed.xml" in site.files:
        try:
            tree = ET.fromstring(site.read("feed.xml"))
        except (ET.ParseError, LookupError, ValueError) as exc:
            feed_problems.append("%s" % exc)
    else:
        feed_problems.append("feed.xml is missing")
    if tree is not None:
        if tree.tag != "rss" or tree.find("channel") is None:
            feed_problems.append("the root of feed.xml is not <rss> with a <channel>")
        for item in tree.iter("item"):
            date = (item.findtext("pubDate") or "").strip()
            try:
                when = parsedate_to_datetime(date)
                key = ("%04d" % when.year, "%02d" % when.month)
            except (TypeError, ValueError):
                key = (date, "")
                feed_problems.append("item '%s': pubDate '%s' is not a date" % (item.findtext("title"), date))
            # The description is HTML: take the tags out, then read the character references.
            description = html.unescape(re.sub(r"<[^>]+>", "", item.findtext("description") or ""))
            feed_items.append({"key": key, "title": collapse(item.findtext("title") or ""),
                               "text": plain(description)})
        if not feed_items:
            feed_problems.append("feed.xml contains no <item>")
    res.hard_test("feed.xml parses and is an RSS feed with at least one item", feed_problems)

    home = pages.get("index.html")
    home_items = home.news if home else []
    count_problems = []
    if home is None:
        count_problems.append("index.html is missing or does not parse")
    else:
        if home.news_lists != 1:
            count_problems.append("index.html has %d lists with the class news-list (expected 1)"
                                  % home.news_lists)
        if len(home_items) != len(feed_items) or not home_items:
            count_problems.append("index.html has %d news items, feed.xml has %d"
                                  % (len(home_items), len(feed_items)))
    res.hard_test("the home page has one news list, with as many items as feed.xml", count_problems)

    mismatch = []
    for n in range(min(len(home_items), len(feed_items))):
        h, f = home_items[n], feed_items[n]
        hk = month_key(h["datetime"])
        if hk[0] != f["key"][0] or (hk[1] and hk[1] != f["key"][1]):
            mismatch.append("item %d: date %s on the home page, %s-%s in the feed"
                            % (n + 1, h["datetime"], f["key"][0], f["key"][1]))
        elif h["text"] != f["text"]:
            mismatch.append("item %d (%s): the text differs | home: %s | feed: %s"
                            % (n + 1, h["datetime"], h["text"][:110], f["text"][:110]))
    res.counter("news_feed_diff", "news item whose date or text differs between the home page and feed.xml",
                mismatch)

    # The lists of the three home pages and feed.xml are written from assets/news.json.
    source_problems = []
    try:
        sys.path.insert(0, os.path.join(site.root, "scripts"))
        import build_news
        for rel in build_news.differences(site.root):
            source_problems.append("%s differs from what scripts/build_news.py writes from assets/news.json" % rel)
    except Exception as exc:                                  # a broken news.json must fail the test, not the script
        source_problems.append("assets/news.json or scripts/build_news.py: %s" % exc)
    finally:
        if sys.path and sys.path[0] == os.path.join(site.root, "scripts"):
            del sys.path[0]
    res.hard_test("the news of the three home pages and feed.xml come from assets/news.json", source_problems)

    lang_mismatch = []
    for lang in LANGS:
        other = pages.get("%s/index.html" % lang)
        if home is None or other is None:
            continue
        a = [x["datetime"] for x in home_items]
        b = [x["datetime"] for x in other.news]
        if a != b:
            lang_mismatch.append("index.html has the news dates %s, %s/index.html has %s" % (a, lang, b))
    res.counter("news_lang_diff", "home page whose news dates differ from the English home page", lang_mismatch)


def check_protected(site, res):
    rel = "scripts/protected_strings.txt"
    problems = []
    if rel not in site.files:
        res.hard_test("every protected string is present", ["%s is missing" % rel])
        return 0
    current, total, texts = None, 0, {}
    for n, line in enumerate(site.text(rel).splitlines(), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        section = re.match(r"^\[([^\]]+)\]$", stripped)
        if section:
            current = section.group(1).strip()
            if current not in site.files:
                problems.append("line %d: the file %s does not exist" % (n, current))
                current = None
            elif current not in texts:
                text = site.text(current)
                if re.search(r"\.html?$", current, re.I):
                    text = re.sub(r"<!--.*?-->", " ", text, flags=re.S)    # a comment is not shown
                texts[current] = collapse(text)
            continue
        if current is None:
            problems.append("line %d: a string stands before the first [file] line, or its file is missing" % n)
            continue
        total += 1
        if collapse(stripped) not in texts[current]:
            problems.append("%s: missing '%s' (list line %d)" % (current, stripped, n))
    if total == 0:
        problems.append("the list contains no string")
    res.hard_test("every protected string is present (%d strings)" % total, problems)
    return total


def check_data_pages(site, res, entries):
    """assets/datasets.json and the cards that scripts/build_data_pages.py writes from it."""
    name = ("assets/datasets.json has its required fields (a description of 50 to 5000 characters for a dataset, "
            "the form of a DOI, the address of a licence, existing entries), and the cards of the three Demos "
            "pages come from it")
    problems = []
    scripts = os.path.join(site.root, "scripts")
    sys.path.insert(0, scripts)
    try:
        import build_data_pages
        rel = build_data_pages.DATASETS
        if rel not in site.files:
            problems.append("%s is missing" % rel)
        else:
            pubs = {e.get("id"): e for e in entries if isinstance(e, dict)}
            doc = json.loads(site.text(rel))
            problems += ["%s: %s" % (rel, p) for p in build_data_pages.dataset_problems(doc, pubs)]
            if not problems:
                for page in build_data_pages.differences(site.root):
                    problems.append("%s differs from what scripts/build_data_pages.py writes from %s" % (page, rel))
                without = [i["id"] for i in doc["items"] if i.get("type") != "Link" and not i.get("licence")]
                if without:
                    res.notes.append("datasets: %d item(s) state no licence and get no structured data: %s"
                                     % (len(without), ", ".join(without)))
    except Exception as exc:                                  # a broken data file must fail the test, not the script
        problems.append("assets/datasets.json or scripts/build_data_pages.py: %s" % exc)
    finally:
        if sys.path and sys.path[0] == scripts:
            del sys.path[0]
    res.hard_test(name, problems)
    check_teaching(site, res)


def check_teaching(site, res):
    """assets/teaching.json and the three teaching pages. The pages and the file exist together or not at all."""
    name = ("the teaching pages and assets/teaching.json exist together, the file has its required fields, every "
            "course is a course of the profile page of the same language, and the three pages show the same courses")
    problems = []
    scripts = os.path.join(site.root, "scripts")
    sys.path.insert(0, scripts)
    try:
        import build_data_pages
        rel = build_data_pages.TEACHING
        pages = sorted(build_data_pages.TEACHING_PAGES.values())
        present = [page for page in pages if page in site.files]
        if rel not in site.files:
            problems += ["%s exists without %s" % (page, rel) for page in present]
        elif len(present) != len(pages):
            problems.append("%s exists, and these pages are missing: %s"
                            % (rel, ", ".join(page for page in pages if page not in present)))
        else:
            doc = json.loads(site.text(rel))
            problems += ["%s: %s" % (rel, p) for p in build_data_pages.teaching_problems(doc, site.root)]
            if not problems:
                want = ["course-%s" % course["id"] for course in doc["courses"]]
                for page in pages:
                    got = re.findall(r'<dt id="(course-[^"]+)"', site.text(page))
                    if got != want:
                        problems.append("%s shows %d course(s), and %s lists %d, or their order differs"
                                        % (page, len(got), rel, len(want)))
                for page in build_data_pages.differences(site.root):
                    if page in pages:
                        problems.append("%s differs from what scripts/build_data_pages.py writes from %s" % (page, rel))
                res.notes.append("teaching: %d courses on %d pages" % (len(want), len(pages)))
    except Exception as exc:                                  # a broken data file must fail the test, not the script
        problems.append("assets/teaching.json or scripts/build_data_pages.py: %s" % exc)
    finally:
        if sys.path and sys.path[0] == scripts:
            del sys.path[0]
    res.hard_test(name, problems)


def check_galleries(site, res):
    """The tests of scripts/galleries.py check, without the image files, which are stored elsewhere."""
    name = "assets/galleries.json is well formed, and photos.htm and the site search list its galleries"
    if "assets/galleries.json" not in site.files:
        res.hard_test(name, ["assets/galleries.json is missing"])
        return
    try:
        import galleries
        galleries.ROOT = site.root
        galleries.DATA = os.path.join(site.root, "assets", "galleries.json")
        galleries.PAGE = os.path.join(site.root, "photos.htm")
        galleries.INDEX = os.path.join(site.root, "assets", "search-index.json")
        problems, counts = galleries.problems()
    except Exception as exc:                                  # a fault of the helper is a failed test
        res.hard_test(name, ["scripts/galleries.py failed: %s" % exc])
        return
    res.hard_test(name, problems)
    res.notes.append("galleries: %d local galleries, %d external albums, %d photos" % counts)


def check_reserved(site, res):
    if not site.from_git:
        res.notes.append("The files were listed without git, so the test of the unpublished folders was skipped.")
        return
    hits = ["%s is tracked" % f for f in sorted(site.tracked or [])
            if f.split("/", 1)[0] in UNPUBLISHED_DIRS and "/" in f]
    res.hard_test("the repository tracks no file in the unpublished folders data/ and photos/", hits)


# --------------------------------------------------------------------------
# Workflows, tokens and the link check
# --------------------------------------------------------------------------

WORKFLOW_DIR = ".github/workflows"
MAIL_RE = re.compile(r"([\w.$+-]+)@[\w-]+(?:\.[\w-]+)+")
CITATIONS_FILE = "assets/citations.json"
CITATION_MAP = "scripts/citation_map.json"
FETCH_SCRIPT = "scripts/fetch_data.py"
SCHOLAR_PROFILE = "scripts/scholar_profile.json"
LINKS_WORKFLOW = WORKFLOW_DIR + "/links.yml"
PDFS_WORKFLOW = WORKFLOW_DIR + "/open-pdfs.yml"
IMPACT_WORKFLOW = WORKFLOW_DIR + "/impact-factors.yml"
PUBLISH_WORKFLOW = WORKFLOW_DIR + "/publish.yml"
IMPACT_TABLE = "assets/impact_factors.json"
VISITORS_WORKFLOW = WORKFLOW_DIR + "/visitors.yml"
VISITORS_FILE = "assets/visitors.json"
VISITORS_SCRIPT = "scripts/visitor_stats.py"
SITE_SETTINGS = "assets/site.json"
SITE_SCRIPT = "assets/site.js"
COUNTER_CODE_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
COUNTER_CONST_RE = re.compile(r'''^\s*const COUNTER_CODE = "([^"]*)";\s*$''', re.M)
COUNTER_HOST = "%s.goatcounter.com"
VERIFICATION_FILE_RE = re.compile(r"^google[0-9a-f]{16}\.html$")
# The branches whose pushes may start a workflow. A workflow is tested through a
# temporary push trigger for one work branch, which is removed before the merge.
PUSH_BRANCHES = {"improvement", "main"}
# The forms of a GitHub token: a classic token (ghp_ and the related prefixes with
# 36 characters) and a fine-grained token (github_pat_ with 22 or more characters).
TOKEN_RE = re.compile(rb"(?<![A-Za-z0-9_])(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{22,})")
LINK_CHECK_BLOCK = ('id="link-check"', 'data-link-check="date"', 'data-link-check="report"',
                    'data-link-check="history"',
                    "https://github.com/ptaszynski/ptaszynski.github.io/blob/reports/links.md",
                    "https://github.com/ptaszynski/ptaszynski.github.io/actions/workflows/links.yml")


def yaml_lines(text):
    """(indent, text) of every line of a workflow file, without comments and empty lines."""
    lines = []
    for raw in text.splitlines():
        out, quote = [], ""
        for i, ch in enumerate(raw):
            if quote:
                quote = "" if ch == quote else quote
            elif ch in "'\"":
                quote = ch
            elif ch == "#" and (i == 0 or raw[i - 1] in " \t"):
                break
            out.append(ch)
        line = "".join(out).rstrip()
        if line.strip():
            lines.append((len(line) - len(line.lstrip(" ")), line.strip()))
    return lines


def yaml_scalar(text):
    return text.strip().strip("'\"")


def yaml_list(text):
    """The items of a value in one line: 'main' or '[improvement, main]'."""
    text = text.strip()
    if text.startswith("[") and text.endswith("]"):
        text = text[1:-1]
    return [yaml_scalar(part) for part in text.split(",") if part.strip()]


def yaml_block(lines, start):
    """The lines that belong to the key in line `start`, and the indent of its first child."""
    indent = lines[start][0]
    block = []
    for line in lines[start + 1:]:
        if line[0] < indent or (line[0] == indent and not line[1].startswith("- ")):
            break
        block.append(line)
    return block, (block[0][0] if block else None)


def workflow_triggers(text):
    """The triggers of a workflow file: {name: lines of its settings}. None when 'on' is not found.

    The function reads the forms that a workflow of this repository uses: one trigger
    in the line of 'on', a list in one line, a block list and a block of keys."""
    lines = yaml_lines(text)
    for i, (indent, line) in enumerate(lines):
        key, sep, value = line.partition(":")
        if indent == 0 and sep and yaml_scalar(key) == "on":
            if value.strip():
                names = yaml_list(value)
                # A set of triggers in braces is a form that this reader does not know.
                return {name: [] for name in names} if all(re.fullmatch(r"[a-z_]+", n) for n in names) else None
            block, child = yaml_block(lines, i)
            triggers, name = {}, None
            for sub_indent, sub in block:
                if sub_indent == child and sub.startswith("- ") and name is not None:
                    # YAML allows the items of a list at the indent of their key (schedule).
                    triggers[name].append((sub_indent + 1, sub))
                elif sub_indent == child and sub.startswith("- "):
                    triggers[yaml_scalar(sub[2:])] = []
                elif sub_indent == child:
                    name = yaml_scalar(sub.partition(":")[0])
                    triggers[name] = []
                    rest = sub.partition(":")[2].strip()
                    if rest:
                        triggers[name].append((sub_indent + 1, rest))
                elif name is not None:
                    triggers[name].append((sub_indent, sub))
            return triggers if all(re.fullmatch(r"[a-z_]+", n) for n in triggers) else None
    return None


def push_branches(settings):
    """What a push trigger says about branches: (branches or None, other filters)."""
    branches, others = None, []
    for i, (indent, line) in enumerate(settings):
        key, sep, value = line.partition(":")
        key = yaml_scalar(key)
        if not sep or line.startswith("- "):
            continue
        if key == "branches":
            if value.strip():
                branches = yaml_list(value)
            else:
                block, _ = yaml_block(settings, i)
                branches = [yaml_scalar(sub[2:]) for _, sub in block if sub.startswith("- ")]
        elif key in ("branches-ignore", "tags", "tags-ignore", "paths", "paths-ignore"):
            others.append(key)
    return branches, others


def workflow_permissions(text):
    """The permissions at the top level of a workflow file, as {scope: access}."""
    lines = yaml_lines(text)
    for i, (indent, line) in enumerate(lines):
        key, sep, value = line.partition(":")
        if indent == 0 and sep and yaml_scalar(key) == "permissions":
            value = value.strip()
            if value.startswith("{") and value.endswith("}"):
                pairs = [part.partition(":") for part in value[1:-1].split(",") if part.strip()]
                return {yaml_scalar(key): yaml_scalar(access) for key, _, access in pairs}
            if value:
                return {"(all)": yaml_scalar(value)}
            block, child = yaml_block(lines, i)
            return {yaml_scalar(sub.partition(":")[0]): yaml_scalar(sub.partition(":")[2])
                    for sub_indent, sub in block if sub_indent == child}
    return None


def workflow_inner_permissions(text):
    """True when a job or a step of a workflow file sets permissions of its own.

    GitHub uses the permissions of a job in place of the ones at the top level,
    so a test of the top level alone would miss them."""
    return any(indent > 0 and re.match(r"(?:-\s+)?['\"]?permissions['\"]?\s*:", line)
               for indent, line in yaml_lines(text))


def check_workflows(site, res, test_run):
    folder = os.path.join(site.root, WORKFLOW_DIR)
    names = sorted(n for n in (os.listdir(folder) if os.path.isdir(folder) else [])
                   if n.endswith((".yml", ".yaml")))
    triggers = {}
    unread = []
    for name in names:
        rel = WORKFLOW_DIR + "/" + name
        with open(os.path.join(folder, name), "rb") as fh:
            text = fh.read().decode("utf-8", "replace")
        found = workflow_triggers(text)
        if found is None:
            unread.append("%s: the triggers under 'on' have a form that this check does not read" % rel)
        triggers[rel] = (found or {}, text)

    # The monthly link check.
    problems = []
    if LINKS_WORKFLOW not in triggers:
        problems.append("%s is missing" % LINKS_WORKFLOW)
    else:
        found, text = triggers[LINKS_WORKFLOW]
        allowed = {"schedule", "workflow_dispatch"} | ({"push"} if test_run else set())
        if not ({"schedule", "workflow_dispatch"} <= set(found) <= allowed):
            problems.append("the triggers are %s, expected schedule and workflow_dispatch"
                            % (", ".join(sorted(found)) or "(not found)"))
        # The word is searched outside the comments and in any letter case, so that
        # secrets.NAME, secrets['NAME'] and toJSON(secrets) are all found.
        if any(re.search(r"\bsecrets\b", line, re.I) for _, line in yaml_lines(text)):
            problems.append("the file names the context 'secrets' outside a comment")
        permissions = workflow_permissions(text)
        if permissions != {"contents": "write", "actions": "write"}:
            problems.append("the permissions are %s, expected contents: write and actions: write only"
                            % (json.dumps(permissions, sort_keys=True)))
        if workflow_inner_permissions(text):
            problems.append("a job or a step sets permissions of its own, and only the top level may set them")
    res.hard_test("%s has the triggers schedule and workflow_dispatch only, the permissions "
                  "contents: write and actions: write only, and reads no secret" % LINKS_WORKFLOW, problems)

    # The search for free PDFs. It starts only by hand, because it requests the PDFs
    # of the papers, and a publisher should receive these requests seldom.
    problems = []
    if PDFS_WORKFLOW not in triggers:
        problems.append("%s is missing" % PDFS_WORKFLOW)
    else:
        found, text = triggers[PDFS_WORKFLOW]
        allowed = {"workflow_dispatch"} | ({"push"} if test_run else set())
        if not ({"workflow_dispatch"} <= set(found) <= allowed):
            problems.append("the triggers are %s, expected workflow_dispatch only"
                            % (", ".join(sorted(found)) or "(not found)"))
        if any(re.search(r"\bsecrets\b", line, re.I) for _, line in yaml_lines(text)):
            problems.append("the file names the context 'secrets' outside a comment")
        permissions = workflow_permissions(text)
        if permissions != {"contents": "write"}:
            problems.append("the permissions are %s, expected contents: write only"
                            % (json.dumps(permissions, sort_keys=True)))
        if workflow_inner_permissions(text):
            problems.append("a job or a step sets permissions of its own, and only the top level may set them")
    res.hard_test("%s has the trigger workflow_dispatch only, the permission contents: write only, "
                  "and reads no secret" % PDFS_WORKFLOW, problems)

    # The update of the impact factors. It starts only by hand, once a year. It
    # commits the table to the live branch, so the step that commits must run
    # only there, and no push of the file may name a fixed branch of the site.
    problems = []
    if IMPACT_WORKFLOW not in triggers:
        problems.append("%s is missing" % IMPACT_WORKFLOW)
    else:
        found, text = triggers[IMPACT_WORKFLOW]
        allowed = {"workflow_dispatch"} | ({"push"} if test_run else set())
        if not ({"workflow_dispatch"} <= set(found) <= allowed):
            problems.append("the triggers are %s, expected workflow_dispatch only"
                            % (", ".join(sorted(found)) or "(not found)"))
        if any(re.search(r"\bsecrets\b", line, re.I) for _, line in yaml_lines(text)):
            problems.append("the file names the context 'secrets' outside a comment")
        permissions = workflow_permissions(text)
        if permissions != {"contents": "write", "issues": "write", "pages": "write", "actions": "write"}:
            problems.append("the permissions are %s, expected contents, issues, pages and actions: write only"
                            % (json.dumps(permissions, sort_keys=True)))
        if workflow_inner_permissions(text):
            problems.append("a job or a step sets permissions of its own, and only the top level may set them")
        lines = [line for _, line in yaml_lines(text)]
        if not any("git push" in line and '"HEAD:$GITHUB_REF"' in line for line in lines):
            problems.append("the push of the table does not go to the branch of the run (HEAD:$GITHUB_REF)")
        if any(re.search(r"git push.*(HEAD:(refs/heads/)?(main|improvement)\b|origin\s+(main|improvement)\b)", line)
               for line in lines):
            problems.append("a push names a fixed branch of the site")
        if sum("github.ref == 'refs/heads/main'" in line for line in lines) < 3:
            problems.append("the steps that commit, ask for a build and open an issue do not all have "
                            "the condition github.ref == 'refs/heads/main'")
    res.hard_test("%s has the trigger workflow_dispatch only, the permissions contents, issues, pages and "
                  "actions: write only, reads no secret, and commits only in a run on main" % IMPACT_WORKFLOW, problems)

    # The monthly copy of the visitor totals. It reads one secret, the token of
    # the counter, and commits one data file, only in a run on the live branch.
    problems = []
    if VISITORS_WORKFLOW not in triggers:
        problems.append("%s is missing" % VISITORS_WORKFLOW)
    else:
        found, text = triggers[VISITORS_WORKFLOW]
        allowed = {"schedule", "workflow_dispatch"} | ({"push"} if test_run else set())
        if not ({"schedule", "workflow_dispatch"} <= set(found) <= allowed):
            problems.append("the triggers are %s, expected schedule and workflow_dispatch"
                            % (", ".join(sorted(found)) or "(not found)"))
        lines = [line for _, line in yaml_lines(text)]
        joined = "\n".join(lines)
        named = set(re.findall(r"\bsecrets\.(\w+)", joined))
        # Another form (secrets['NAME'], toJSON(secrets)) could read every secret.
        if len(re.findall(r"\bsecrets\b", joined, re.I)) != len(re.findall(r"\bsecrets\.\w+", joined)):
            named.add("(another form than secrets.NAME)")
        if named != {"GOATCOUNTER_TOKEN"}:
            problems.append("the file reads the secrets %s, expected GOATCOUNTER_TOKEN alone"
                            % (", ".join(sorted(named)) or "(none)"))
        permissions = workflow_permissions(text)
        if permissions != {"contents": "write"}:
            problems.append("the permissions are %s, expected contents: write only"
                            % (json.dumps(permissions, sort_keys=True)))
        if workflow_inner_permissions(text):
            problems.append("a job or a step sets permissions of its own, and only the top level may set them")
        if not any("git push" in line and '"HEAD:$GITHUB_REF"' in line for line in lines):
            problems.append("the push of the totals does not go to the branch of the run (HEAD:$GITHUB_REF)")
        if any(re.search(r"git push.*(HEAD:(refs/heads/)?(main|improvement)\b|origin\s+(main|improvement)\b)", line)
               for line in lines):
            problems.append("a push names a fixed branch of the site")
        if not any("github.ref == 'refs/heads/main'" in line for line in lines):
            problems.append("the step that commits lacks the condition github.ref == 'refs/heads/main'")
        if not any("git add " + VISITORS_FILE == line.strip() for line in lines):
            problems.append("the step that commits must add %s alone" % VISITORS_FILE)
    res.hard_test("%s has the triggers schedule and workflow_dispatch only, the permission contents: write only, "
                  "reads the secret GOATCOUNTER_TOKEN alone, and commits %s only in a run on main"
                  % (VISITORS_WORKFLOW, VISITORS_FILE), problems)

    # The publishing workflow. It checks every pull request, and it publishes only
    # from the live branch. Only the job deploy may write, and only to GitHub Pages.
    problems = []
    if PUBLISH_WORKFLOW not in triggers:
        problems.append("%s is missing" % PUBLISH_WORKFLOW)
    else:
        found, text = triggers[PUBLISH_WORKFLOW]
        if set(found) != {"pull_request", "push", "workflow_dispatch"}:
            problems.append("the triggers are %s, expected pull_request, push and workflow_dispatch"
                            % (", ".join(sorted(found)) or "(not found)"))
        if any(re.search(r"\bsecrets\b", line, re.I) for _, line in yaml_lines(text)):
            problems.append("the file names the context 'secrets' outside a comment")
        if workflow_permissions(text) != {"contents": "read"}:
            problems.append("the permissions of the top level are %s, expected contents: read only"
                            % json.dumps(workflow_permissions(text), sort_keys=True))
        lines = [line for _, line in yaml_lines(text)]
        writes = sorted(set(m.group(1) for line in lines
                            for m in [re.match(r"\s*([a-z-]+):\s*write\s*$", line)] if m))
        if writes != ["id-token", "pages"]:
            problems.append("the jobs have the write permissions %s, expected pages and id-token (job deploy) only"
                            % (", ".join(writes) or "(none)"))
        used = sorted(set(m.group(1) for line in lines for m in [re.search(r"\buses:\s*(\S+)", line)] if m))
        for action in used:
            if not re.fullmatch(r"actions/[a-z-]+@v\d+", action):
                problems.append("the action %s is not one of GitHub's own actions with a version" % action)
        if not any("github.ref == 'refs/heads/main'" in line and "needs.build.outputs.deploy == 'yes'" in line
                   for line in lines):
            problems.append("the job deploy lacks the condition that it runs only on main and only when "
                            "GitHub Pages takes the site from the workflow")
        for name in ("check_site.py", "bibtex_check.js", "validate_html.sh", "build.py", "check_site.py --built"):
            if not any(name in line for line in lines):
                problems.append("no step runs %s" % name)
    res.hard_test("%s has the triggers pull_request, push and workflow_dispatch, reads no secret, uses only "
                  "GitHub's own actions, and only its job deploy can write, on main only" % PUBLISH_WORKFLOW,
                  problems)

    # A push trigger starts a workflow only for the work branch and the live branch.
    if test_run:
        res.notes.append("--test-run: the test of the push triggers was skipped, and %s and %s may have "
                         "the temporary trigger push." % (LINKS_WORKFLOW, PDFS_WORKFLOW))
    else:
        problems = list(unread)
        for rel in sorted(triggers):
            found = triggers[rel][0]
            if "push" not in found:
                continue
            branches, others = push_branches(found["push"])
            if "branches-ignore" in others:
                problems.append("%s: the push trigger uses branches-ignore" % rel)
            elif branches is None and not ({"tags", "tags-ignore"} & set(others)):
                problems.append("%s: the push trigger names no branch, so every branch starts it" % rel)
            for branch in branches or []:
                if branch not in PUSH_BRANCHES:
                    problems.append("%s: the push trigger names the branch %s" % (rel, branch))
        res.hard_test("no workflow has a push trigger for a branch other than improvement and main", problems)


def check_impact_factors(site, res, entries):
    """The tests of scripts/impact_factors.py check: the table and the journal entries."""
    name = ("the table of impact factors is well formed, every value has its year, source and date, "
            "and no venue contains impact factor text")
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import impact_factors
        table = json.loads(site.read(IMPACT_TABLE).decode("utf-8"))
        failures, warnings = impact_factors.table_problems(table, datetime.date.today())
        more_failures, more_warnings = impact_factors.entry_problems(table, entries)
    except Exception as error:
        res.hard_test(name, ["%s or scripts/impact_factors.py cannot be read: %s" % (IMPACT_TABLE, error)])
        return
    res.hard_test(name, failures + more_failures)
    for line in warnings + more_warnings:
        res.notes.append("impact factors: " + line)


def check_citations(site, res, entries):
    """The map of the citation sources, the counts, and the program that reads them."""
    name = ("every automatic row of %s holds again (equal DOI, or equal title and year), %s has a count only "
            "for a mapped entry, and %s and %s contain no e-mail address"
            % (CITATION_MAP, CITATIONS_FILE, FETCH_SCRIPT, SCHOLAR_PROFILE))
    problems = []
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import fetch_data
        table = json.loads(site.read(CITATION_MAP).decode("utf-8"))
        problems += fetch_data.map_problems(table, entries)
        # Without the file of the counts, the page shows no count. That is a valid state.
        if CITATIONS_FILE in site.files or os.path.isfile(os.path.join(site.root, CITATIONS_FILE)):
            data = json.loads(site.read(CITATIONS_FILE).decode("utf-8"))
            problems += fetch_data.citations_problems(data, table, entries)
        source = site.text(FETCH_SCRIPT)
        for match in MAIL_RE.finditer(source):
            problems.append("%s contains an e-mail address (%s...)" % (FETCH_SCRIPT, match.group(0)[:12]))
        # The profile page that the owner saves contains the addresses of the signed-in account.
        # The stored copy holds the public part only.
        if "scholar" in table.get("sources", []):
            profile = site.text(SCHOLAR_PROFILE)
            for match in MAIL_RE.finditer(profile):
                problems.append("%s contains an e-mail address (%s...)" % (SCHOLAR_PROFILE, match.group(0)[:12]))
            if not json.loads(profile).get("articles"):
                problems.append("%s lists no article" % SCHOLAR_PROFILE)
        if re.search(r"mailto\s*=|[?&]email=", source, re.I):
            problems.append("%s sends an e-mail parameter to a source" % FETCH_SCRIPT)
    except Exception as error:
        problems.append("%s, %s or %s cannot be read: %s" % (CITATION_MAP, CITATIONS_FILE, FETCH_SCRIPT, error))
    res.hard_test(name, problems)
    if not problems:
        rows = sum(len(rows) for block in table["entries"].values() for rows in block.values())
        res.notes.append("citation counts: %d entries are mapped (%d rows)" % (len(table["entries"]), rows))


PROFILE_PAGES = ("profile.htm", "ja/profile.htm", "pl/profile.htm")
DAMAGED_RE = re.compile("[\u0080-\u009f\u0600-\u06ff\u0750-\u077f\ufffd]")
DAMAGED_PAGE_SUFFIXES = (".htm", ".html", ".xml")
DAMAGED_ASSET_SUFFIXES = (".json", ".js", ".css")     # only inside assets/: download files keep their bytes


def profile_counts(text):
    """The number of entries of every section of a profile page, and of every year of the activities."""
    text = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
    counts = {}
    for match in re.finditer(r'<section id="([^"]+)"[^>]*>(.*?)</section>', text, flags=re.S):
        name, body = match.group(1), match.group(2)
        if name == "activities":
            parts = re.split(r'<h3 class="activities-year">([^<]*)</h3>', body)
            for i in range(1, len(parts), 2):
                counts["activities %s" % parts[i].strip()] = len(re.findall(r"<li[\s>]", parts[i + 1]))
        else:
            counts[name] = len(re.findall(r"<dt[\s>]", body)) or len(re.findall(r"<li[\s>]", body))
    return counts


def check_profile(site, res):
    problems = []
    counts = {}
    for rel in PROFILE_PAGES:
        if rel not in site.files:
            problems.append("%s is missing" % rel)
        else:
            counts[rel] = profile_counts(site.text(rel))
    if not problems:
        base = counts[PROFILE_PAGES[0]]
        if not base:
            problems.append("%s: no section was found" % PROFILE_PAGES[0])
        for rel in PROFILE_PAGES[1:]:
            for name in sorted(set(base) | set(counts[rel])):
                if base.get(name) != counts[rel].get(name):
                    problems.append("%s: section '%s' has %s entries, %s has %s"
                                    % (rel, name, counts[rel].get(name, "no"), PROFILE_PAGES[0], base.get(name, "no")))
    res.hard_test("the three profile pages have the same number of entries in every section", problems)

    hits = []
    for rel in sorted(site.files):
        low = rel.lower()
        if not (low.endswith(DAMAGED_PAGE_SUFFIXES)
                or (low.startswith("assets/") and low.endswith(DAMAGED_ASSET_SUFFIXES))):
            continue
        try:
            text = site.read(rel).decode("utf-8")
        except UnicodeDecodeError:
            continue
        for n, line in enumerate(text.split("\n"), 1):    # splitlines() would cut a line at U+0085
            found = DAMAGED_RE.search(line)
            if found:
                hits.append("%s line %d: U+%04X" % (rel, n, ord(found.group(0))))
    res.hard_test("no page and no file of assets/ contains a damaged character (U+0080 to U+009F, an Arabic letter, U+FFFD)", hits)


def counter_settings(site):
    """counter of assets/site.json as a dict, and the problem of reading it (or None)."""
    if SITE_SETTINGS not in site.files:
        return {}, "%s is missing" % SITE_SETTINGS
    try:
        counter = json.loads(site.text(SITE_SETTINGS)).get("counter")
    except ValueError as exc:
        return {}, "%s cannot be read: %s" % (SITE_SETTINGS, exc)
    if not isinstance(counter, dict):
        return {}, "%s has no object 'counter'" % SITE_SETTINGS
    return counter, None


def month_problem(key):
    m = re.match(r"^(\d{4})-(\d{2})$", key if isinstance(key, str) else "")
    return not (m and 1 <= int(m.group(2)) <= 12)


def check_counter(site, res):
    """The visitor statistics: the settings, the script of the pages, the saved totals, the workflow."""
    problems = []
    counter, problem = counter_settings(site)
    code = counter.get("code")
    since = counter.get("since")
    if problem:
        problems.append(problem)
    else:
        if counter.get("service") != "goatcounter":
            problems.append("%s: counter.service must be \"goatcounter\"" % SITE_SETTINGS)
        if not isinstance(code, str) or (code and not COUNTER_CODE_RE.match(code)):
            problems.append("%s: counter.code must be empty or the code of the site at the counter "
                            "(small letters, digits and hyphens)" % SITE_SETTINGS)
            code = None
        if not isinstance(since, str) or (since and date_problem(since)) \
                or (since and not re.match(r"^\d{4}-\d{2}-\d{2}$", since)):
            problems.append("%s: counter.since must be empty or a day as YYYY-MM-DD" % SITE_SETTINGS)
        elif code and not since:
            problems.append("%s: with a code, counter.since must state the day on which the count started"
                            % SITE_SETTINGS)
        elif since and code == "":
            problems.append("%s: counter.since is set, but counter.code is empty" % SITE_SETTINGS)
    # The script of the pages has the same code.
    if SITE_SCRIPT in site.files:
        source = site.text(SITE_SCRIPT)
        found = COUNTER_CONST_RE.findall(source)
        if len(found) != 1:
            problems.append("%s: the line 'const COUNTER_CODE = \"...\";' must stand there once" % SITE_SCRIPT)
        elif code is not None and found[0] != code:
            problems.append("%s: COUNTER_CODE is \"%s\", and counter.code of %s is \"%s\". Both must be equal."
                            % (SITE_SCRIPT, found[0], SITE_SETTINGS, code))
        for needle, what in (("doNotTrack", "Do Not Track"), ("globalPrivacyControl", "Global Privacy Control"),
                             ("counterAdminPage()", "the pages under admin/"), ("counterLocal()", "localhost")):
            if needle not in source:
                problems.append("%s: the count no longer tests %s" % (SITE_SCRIPT, what))
    # No page and no other script names the host of the counter by itself.
    if code:
        host = COUNTER_HOST % code
        allowed = read_third_party(site)[0]
        if allowed.get(host) != "load":
            problems.append("%s: with the code \"%s\", the list needs the line '%s  load  ...'"
                            % (THIRD_PARTY_LIST, code, host))
    else:
        for host in read_third_party(site)[0]:
            if host.endswith(".goatcounter.com") and host != "www.goatcounter.com":
                problems.append("%s: the host %s stands there, but counter.code is empty" % (THIRD_PARTY_LIST, host))
    for rel in sorted(site.files):
        if rel.startswith(("scripts/", ".github/")) or not rel.endswith((".htm", ".html", ".js", ".css")):
            continue
        for m in re.finditer(r"([a-z0-9-]+)\.goatcounter\.com|gc\.zgo\.at", site.text(rel)):
            if m.group(0) != "www.goatcounter.com":
                problems.append("%s: names %s. Only %s builds the address of the counter, from the code."
                                % (rel, m.group(0), SITE_SCRIPT))
    # The saved totals.
    if VISITORS_FILE not in site.files:
        problems.append("%s is missing" % VISITORS_FILE)
    else:
        try:
            data = json.loads(site.text(VISITORS_FILE))
        except ValueError as exc:
            data = None
            problems.append("%s cannot be read: %s" % (VISITORS_FILE, exc))
        if data is not None:
            months = data.get("months") if isinstance(data, dict) else None
            if not isinstance(months, dict):
                problems.append("%s: 'months' must be an object" % VISITORS_FILE)
            else:
                if list(months) != sorted(months):
                    problems.append("%s: the months are not in order" % VISITORS_FILE)
                for key, month in months.items():
                    if month_problem(key):
                        problems.append("%s: '%s' is no month as YYYY-MM" % (VISITORS_FILE, key))
                        continue
                    pages = month.get("pages") if isinstance(month, dict) else None
                    visits = month.get("visits") if isinstance(month, dict) else None
                    if type(visits) is not int or visits < 0 or not isinstance(pages, dict):
                        problems.append("%s: %s needs 'visits' (a whole number) and 'pages' (an object)"
                                        % (VISITORS_FILE, key))
                        continue
                    for path, n in pages.items():
                        if type(n) is not int or n < 0 or not (path == "(other)" or VISITOR_PATH_RE.match(path)):
                            problems.append("%s: %s: the page %r or its number has a wrong form"
                                            % (VISITORS_FILE, key, path[:60]))
                    if sum(n for n in pages.values() if type(n) is int) != visits:
                        problems.append("%s: %s: the numbers of the pages do not add up to 'visits'"
                                        % (VISITORS_FILE, key))
                if months and not code:
                    problems.append("%s has months, but counter.code of %s is empty" % (VISITORS_FILE, SITE_SETTINGS))
    if VISITORS_SCRIPT not in site.files:
        problems.append("%s is missing" % VISITORS_SCRIPT)
    # A verification file of Search Console contains its own name and no other text.
    for rel in sorted(f for f in site.files if VERIFICATION_FILE_RE.match(f)):
        if site.text(rel).strip() != "google-site-verification: " + rel:
            problems.append("%s: the file must contain the line 'google-site-verification: %s' alone" % (rel, rel))
    res.hard_test("the visitor statistics: counter of %s is empty or complete, %s has the same code and its four "
                  "exceptions, only %s names the host of the counter, and %s has its form (count: %s)"
                  % (SITE_SETTINGS, SITE_SCRIPT, SITE_SCRIPT, VISITORS_FILE, "on" if code else "off"), problems)


VISITOR_PATH_RE = re.compile(r"^/[A-Za-z0-9._~/%-]{0,199}$")


def check_tokens(site, res):
    hits = []
    contents = {rel: site.read(rel) for rel in site.files}
    # Outside a git clone, the list of files leaves out the folders whose name
    # begins with a dot, so the workflow files are read from their folder.
    folder = os.path.join(site.root, WORKFLOW_DIR)
    for name in (os.listdir(folder) if os.path.isdir(folder) else []):
        rel = WORKFLOW_DIR + "/" + name
        if rel not in contents and os.path.isfile(os.path.join(folder, name)):
            with open(os.path.join(folder, name), "rb") as fh:
                contents[rel] = fh.read()
    for rel in sorted(contents):
        for match in TOKEN_RE.finditer(contents[rel]):
            hits.append("%s: a string in the form of a GitHub token (%s...)"
                        % (rel, match.group(0)[:8].decode("ascii")))
    res.hard_test("no file contains a string in the form of a GitHub token", hits)


def check_link_check_block(site, res):
    rel = "publications.htm"
    if rel not in site.files:
        res.hard_test("publications.htm contains the block of the link check", ["%s is missing" % rel])
        return
    text = re.sub(r"<!--.*?-->", " ", site.text(rel), flags=re.S)    # a comment is not shown
    script = site.text("assets/site.js") if "assets/site.js" in site.files else ""
    problems = ["%s lacks %s" % (rel, part) for part in LINK_CHECK_BLOCK if part not in text]
    if not re.search(r"^\s*bindLinkCheck\(\);", script, re.M):
        problems.append("assets/site.js does not call bindLinkCheck()")
    for name in ("linksChecked", "linksMonthly", "linksReport", "linksHistory"):
        count = len(re.findall(r"^\s*%s\s*:" % name, script, re.M))
        if count != 1 + len(LANGS):
            problems.append("assets/site.js has the string %s %d times, expected once per language" % (name, count))
    if "raw.githubusercontent.com/ptaszynski/ptaszynski.github.io/reports/link-check.json" not in script:
        problems.append("assets/site.js does not read the summary link-check.json of the branch reports")
    if "api.github.com" in text or "api.github.com" in script:
        problems.append("publications.htm or assets/site.js names api.github.com (the block sends no call to it)")
    res.hard_test("publications.htm contains the block of the link check, with its strings in the three languages",
                  problems)


# --------------------------------------------------------------------------
# Limits and output
# --------------------------------------------------------------------------

LIMITS_FILE = "scripts/check_limits.json"


def read_limits(root):
    path = os.path.join(root, LIMITS_FILE)
    if not os.path.isfile(path):
        return {}, ["%s is missing" % LIMITS_FILE]
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except ValueError as exc:
        return {}, ["%s does not parse: %s" % (LIMITS_FILE, exc)]
    limits = data.get("limits") if isinstance(data, dict) else None
    if not isinstance(limits, dict) or not all(isinstance(v, int) and not isinstance(v, bool) and v >= 0
                                               for v in limits.values()):
        return {}, ["%s: 'limits' must map every counter to a whole number" % LIMITS_FILE]
    return limits, []


def write_limits(root, limits):
    data = {
        "_comment": "Highest allowed value of each counter of scripts/check_site.py. "
                    "Lower a limit after a repair with: python3 scripts/check_site.py --lower-limits. "
                    "Never raise a limit to let a new defect in.",
        "limits": {name: limits[name] for name in sorted(limits)},
    }
    with open(os.path.join(root, LIMITS_FILE), "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
        fh.write("\n")


THIRD_PARTY_LIST = "scripts/third_party_allow.txt"
# Attributes whose address the browser loads without a click.
LOADING_ATTR_RE = re.compile(
    r"""<(?:img|script|iframe|source|video|audio|embed|track|input)\b[^>]*?\s(?:src|poster)\s*=\s*["']([^"']+)["']""", re.I | re.S)
SRCSET_ATTR_RE = re.compile(r"""<(?:img|source)\b[^>]*?\ssrcset\s*=\s*["']([^"']+)["']""", re.I | re.S)
OBJECT_ATTR_RE = re.compile(r"""<object\b[^>]*?\sdata\s*=\s*["']([^"']+)["']""", re.I | re.S)
LINK_TAG_RE = re.compile(r"<link\b[^>]*>", re.I | re.S)
LOADING_RELS = {"stylesheet", "icon", "preload", "modulepreload", "prefetch", "preconnect", "dns-prefetch",
                "manifest", "apple-touch-icon", "mask-icon"}
CSS_URL_RE = re.compile(r"""(?:url\(\s*["']?|@import\s+["'])((?:https?:)?//[^"')\s]+)""", re.I)
ABSOLUTE_RE = re.compile(r"""https?://([A-Za-z0-9.-]+)""")
SCRIPT_TAG_RE = re.compile(r"<script\b([^>]*)>(.*?)</script>", re.I | re.S)
STYLE_TAG_RE = re.compile(r"<style\b[^>]*>(.*?)</style>", re.I | re.S)
THEME_SCRIPT_RE = re.compile(r"<script>/\* The theme, before the page is drawn.*?</script>", re.S)


def host_of(address):
    """The host of an absolute address ("https://host/…" or "//host/…"), or None."""
    m = re.match(r"^(?:https?:)?//([^/?#\s]+)", address.strip(), re.I)
    return m.group(1).lower().split("@")[-1].split(":")[0].rstrip(".") if m else None


def read_third_party(site):
    """The lines of scripts/third_party_allow.txt: {host: kind}, and the problems of the file."""
    hosts, problems = {}, []
    if THIRD_PARTY_LIST not in site.files:
        return hosts, ["%s is missing" % THIRD_PARTY_LIST]
    for n, line in enumerate(site.text(THIRD_PARTY_LIST).splitlines(), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        parts = stripped.split(None, 2)
        if len(parts) < 3 or parts[1] not in ("load", "link"):
            problems.append("%s:%d: a line needs a host, the kind 'load' or 'link', and a reason" % (THIRD_PARTY_LIST, n))
            continue
        host = parts[0].lower()
        if not re.match(r"^[a-z0-9-]+(?:\.[a-z0-9-]+)+$", host):
            problems.append("%s:%d: '%s' is no host name" % (THIRD_PARTY_LIST, n, parts[0]))
        elif host in hosts:
            problems.append("%s:%d: the host %s stands twice" % (THIRD_PARTY_LIST, n, host))
        else:
            hosts[host] = parts[1]
    return hosts, problems


def check_third_party(site, res, entries):
    """Every host outside the site that a page loads from, or that a script names, is on the list."""
    allowed, problems = read_third_party(site)
    loads, names = {}, {}             # host -> the places that load from it / that name it in a script

    def load(address, where):
        host = host_of(address)
        if host:
            loads.setdefault(host, set()).add(where)

    def script(source, where):
        for m in ABSOLUTE_RE.finditer(source):
            names.setdefault(m.group(1).lower().rstrip("."), set()).add(where)

    def style(source, where):
        for m in CSS_URL_RE.finditer(source):
            load(m.group(1), where)

    theme_scripts = {}
    for rel in site.pages():
        try:
            text = site.text(rel)
        except Stop:
            continue                  # reported by the test of the HTML files
        visible = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
        markup = SCRIPT_TAG_RE.sub(lambda m: "<script%s></script>" % m.group(1), visible)
        for m in LOADING_ATTR_RE.finditer(markup):
            load(m.group(1), rel)
        for m in OBJECT_ATTR_RE.finditer(markup):
            load(m.group(1), rel)
        for m in SRCSET_ATTR_RE.finditer(markup):
            for part in m.group(1).split(","):
                if part.strip():
                    load(part.strip().split()[0], rel)
        for m in LINK_TAG_RE.finditer(markup):
            rels = re.search(r"""\srel\s*=\s*["']([^"']*)["']""", m.group(0), re.I)
            href = re.search(r"""\shref\s*=\s*["']([^"']*)["']""", m.group(0), re.I)
            if rels and href and set(rels.group(1).lower().split()) & LOADING_RELS:
                load(href.group(1), rel)
        for m in re.finditer(r"""\sstyle\s*=\s*["']([^"']*)["']""", markup, re.I):
            style(m.group(1), rel)
        for m in STYLE_TAG_RE.finditer(visible):
            style(m.group(1), rel)
        for m in SCRIPT_TAG_RE.finditer(visible):
            if "ld+json" not in m.group(1).lower():      # structured data is text, not a program
                script(m.group(2), rel)
        # The page of a redirect (links.htm) has no theme and no style sheet.
        if "assets/site.css" in text:
            found = THEME_SCRIPT_RE.findall(text)
            head = text.split("</head>")[0]
            if len(found) != 1 or found[0] not in head or head.index(found[0]) > head.index("assets/site.css"):
                problems.append("%s: the script that sets the theme must stand once in the <head>, before the style sheet" % rel)
            else:
                theme_scripts.setdefault(found[0], []).append(rel)
    if len(theme_scripts) > 1:
        groups = sorted(theme_scripts.values(), key=len)
        problems.append("the script that sets the theme differs between pages: %s differ from the other pages"
                        % ", ".join(groups[0][:5]))
    for rel in sorted(site.files):
        if rel.startswith("scripts/") or rel.startswith(".github/"):
            continue                  # tools of the repository, which no page loads
        if rel.endswith(".css"):
            style(site.text(rel), rel)
        elif rel.endswith(".js"):
            script(site.text(rel), rel)
    for e in entries:
        if isinstance(e.get("image"), str):
            load(e["image"], "assets/publications.json (cover of %s)" % e.get("id"))
    # The script builds the address of the counter from the code, so no file
    # contains the host as text. With a code, every page loads from this host.
    code = counter_settings(site)[0].get("code")
    if isinstance(code, str) and COUNTER_CODE_RE.match(code):
        load("https://" + COUNTER_HOST % code, "%s (counter.code)" % SITE_SETTINGS)
    for host in sorted(names):
        if host not in allowed:
            problems.append("a script names the host %s, which is not in %s: %s"
                            % (host, THIRD_PARTY_LIST, ", ".join(sorted(names[host])[:3])))
    for host in sorted(loads):
        if allowed.get(host) != "load":
            problems.append("a page loads from the host %s, which is not in %s with the kind 'load': %s"
                            % (host, THIRD_PARTY_LIST, ", ".join(sorted(loads[host])[:3])))
    for host, kind in sorted(allowed.items()):
        if host not in loads and host not in names:
            problems.append("%s: the host %s is no longer used. Remove the line." % (THIRD_PARTY_LIST, host))
        elif kind == "link" and host in loads:
            problems.append("%s: the host %s has the kind 'link', but a page loads from it" % (THIRD_PARTY_LIST, host))
    res.hard_test("every outside host that a page loads from or a script names is in %s (%d hosts), "
                  "and every page sets the theme with the same script in the <head>"
                  % (THIRD_PARTY_LIST, len(allowed)), problems)


def run(root, test_run=False):
    site = Site(root)
    res = Results()
    entries = check_publications(site, res)
    count_publications(site, res, entries)
    check_site(site, res, entries)
    total = check_protected(site, res)
    check_reserved(site, res)
    check_galleries(site, res)
    check_data_pages(site, res, entries)
    check_workflows(site, res, test_run)
    check_impact_factors(site, res, entries)
    check_citations(site, res, entries)
    check_tokens(site, res)
    check_profile(site, res)
    check_link_check_block(site, res)
    check_third_party(site, res, entries)
    check_counter(site, res)
    check_policy(site, res)
    check_author_lines(res, entries)
    summary = {"pages": len(site.pages()), "entries": len(entries),
               "links": sum(len(links_of(e)) for e in entries), "protected_strings": total,
               "files": len(site.files), "files_from_git": site.from_git}
    return res, summary


def store_limits(root, args, res, limits):
    """Write the limits file for --lower-limits and --add-limit. Returns the limits that apply."""
    new = {name: value for name, value in limits.items() if name in res.counters}
    changed = ["%s: removed, because the script has no counter of this name" % name
               for name in sorted(set(limits) - set(res.counters))]
    wanted = set(res.counters) if "all" in args.add_limit else set(args.add_limit)
    for name in sorted(res.counters):
        value = len(res.counters[name]["items"])
        if name not in new:
            if name in wanted:
                new[name] = value
                changed.append("%s: first limit %d" % (name, value))
        elif name in wanted and "all" not in args.add_limit:
            print("\n%s has the limit %d already. --add-limit leaves it unchanged." % (name, new[name]))
        elif args.lower_limits and value < new[name]:
            changed.append("%s: %d -> %d" % (name, new[name], value))
            new[name] = value
    if changed:
        write_limits(root, new)
        print("\n%s written. %s" % (LIMITS_FILE, "; ".join(changed)))
    else:
        print("\n%s is unchanged." % LIMITS_FILE)
    return new


def check_policy(site, res):
    """Every page that runs a script states a content security policy before its first script."""
    base = ("default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
            "img-src %s; connect-src %s; object-src 'none'; base-uri 'self'; form-action 'self'")
    images = "'self' data: https: http:"
    # The pages that read data from another host, with the host that each one may reach.
    special = {
        "publications.htm": base % (images, "'self' https://raw.githubusercontent.com"),
        "admin/index.html": base % ("'self' data:", "'self' https://api.github.com"),
    }
    usual = base % (images, "'self'")
    meta_re = re.compile(r'<meta\s+http-equiv="Content-Security-Policy"\s+content="([^"]*)"\s*/?>', re.I)
    problems = []
    for rel in site.pages():
        if rel.startswith("scripts/"):
            continue
        text = site.text(rel)
        first_script = re.search(r"<script\b", text, re.I)
        found = list(meta_re.finditer(text))
        if not first_script:
            continue
        if len(found) != 1:
            problems.append("%s: the page runs a script and has %d content security policies in place of one"
                            % (rel, len(found)))
            continue
        if found[0].start() > first_script.start():
            problems.append("%s: the content security policy stands after the first script" % rel)
        if found[0].group(1) != special.get(rel, usual):
            problems.append("%s: the content security policy differs from the one that check_policy expects"
                            % rel)
    res.hard_test("every page that runs a script has the content security policy of the site", problems)


def check_author_lines(res, entries):
    """The author lines that scripts/build.py cannot split into names. For such an
    entry the structured data of the publications page states the line as one name."""
    import build                          # here, because build.py imports this file
    items = ["%s: %s" % (e.get("id"), collapse(str(e.get("authors"))))
             for e in entries if build.split_authors(e.get("authors")) is None]
    res.counter("jsonld_authors_unsplit", "author line that the build cannot split into names", items)


def main_built(folder, root, with_cv=False):
    """The tests of a folder that scripts/build.py wrote. These tests have no limits:
    every one of them passes or fails."""
    import check_built                    # here, because check_built.py imports this file
    res = Results()
    try:
        check_built.run_built(folder, res, source_root=root, with_cv=with_cv)
    except Stop as exc:
        print("check_site.py --built stopped: %s" % exc)
        print("\nRESULT: FAIL (the check could not read the built site)")
        return 1
    except Exception:
        traceback.print_exc()
        print("\nRESULT: FAIL (an error inside the check, see the lines above)")
        return 1
    print("check_site.py --built %s" % folder)
    failed = 0
    print("\nHard tests")
    for name, ok, details in res.hard:
        print("  %-4s %s" % ("ok" if ok else "FAIL", name))
        if not ok:
            failed += 1
            for d in details[:60]:
                print("         - %s" % d)
            if len(details) > 60:
                print("         - ... and %d more" % (len(details) - 60))
    for note in res.notes:
        print("\nNote: %s" % note)
    print("\nRESULT: %s (%d hard test(s) failed)" % ("pass" if not failed else "FAIL", failed))
    return 0 if not failed else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="Checks of the site. See scripts/README.md.")
    ap.add_argument("--root", default=ROOT, help="folder of the site (default: the folder above scripts/)")
    ap.add_argument("--list", nargs="?", const="*", metavar="COUNTER",
                    help="print the cases behind every counter, or behind the named one")
    ap.add_argument("--json", metavar="FILE", help="write the results to FILE as JSON")
    ap.add_argument("--lower-limits", action="store_true",
                    help="store the present value of every counter that is below its limit")
    ap.add_argument("--add-limit", action="append", default=[], metavar="COUNTER",
                    help="store the present value as the first limit of a counter without a limit "
                         "('all' for every such counter)")
    ap.add_argument("--test-run", action="store_true",
                    help="for the test of a workflow on a work branch: skip the test of the push triggers")
    ap.add_argument("--built", metavar="FOLDER",
                    help="test a folder that scripts/build.py wrote (for example _site), "
                         "in place of the source files")
    ap.add_argument("--cv", action="store_true",
                    help="with --built: the three CV files must be there (the build ran with --cv)")
    args = ap.parse_args(argv)
    root = os.path.abspath(args.root)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")     # a terminal that is not UTF-8
    if args.json and not os.path.isdir(os.path.dirname(os.path.abspath(args.json))):
        print("The folder of %s does not exist." % args.json)
        return 2

    if args.built:
        return main_built(os.path.abspath(args.built), root, args.cv)

    try:
        res, summary = run(root, args.test_run)
    except Stop as exc:
        print("check_site.py stopped: %s" % exc)
        print("\nRESULT: FAIL (the check could not read the site)")
        return 1
    except Exception:
        traceback.print_exc()
        print("\nRESULT: FAIL (an error inside check_site.py, see the lines above)")
        return 1

    writing = args.lower_limits or bool(args.add_limit)
    unknown = sorted(n for n in set(args.add_limit + ([args.list] if args.list else []))
                     if n not in res.counters and n not in ("all", "*"))
    if unknown or (args.list == "all") or ("*" in args.add_limit):
        print("Unknown counter: %s. Known: %s" % (", ".join(unknown) or args.list or "*",
                                                   ", ".join(sorted(res.counters))))
        return 2
    limits, limit_problems = read_limits(root)
    creating = bool(args.add_limit) and not os.path.isfile(os.path.join(root, LIMITS_FILE))
    res.hard_test("%s is readable" % LIMITS_FILE, [] if creating else limit_problems)

    print("check_site.py: %(pages)d pages, %(entries)d entries, %(links)d links, "
          "%(protected_strings)d protected strings, %(files)d files" % summary)
    failed = 0
    print("\nHard tests")
    for name, ok, details in res.hard:
        print("  %-4s %s" % ("ok" if ok else "FAIL", name))
        if not ok:
            failed += 1
            for d in details[:60]:
                print("         - %s" % d)
            if len(details) > 60:
                print("         - ... and %d more" % (len(details) - 60))

    if writing and failed:
        print("\nNo limit was written, because a hard test failed. The counters may be incomplete.")
    elif writing:
        limits = store_limits(root, args, res, limits)

    print("\nCounters (value / limit)")
    below, without = [], []
    for name in sorted(res.counters):
        c = res.counters[name]
        value, limit = len(c["items"]), limits.get(name, 0)
        status = "FAIL" if value > limit else "ok"
        if value < limit:
            below.append(name)
        if name not in limits and not limit_problems:
            without.append(name)
        print("  %-4s %-26s %5d / %-5d %s" % (status, name, value, limit, c["text"]))
        if (status == "FAIL" and not writing) or args.list == "*" or args.list == name:
            for item in c["items"]:
                print("         - %s" % item)
    for name in sorted(set(limits) - set(res.counters)):
        print("  note %-26s the limits file contains a counter that is unknown to the script" % name)
    for note in res.notes:
        print("\nNote: %s" % note)
    if below and not writing:
        print("\n%d counter(s) are below their limit. Run with --lower-limits to store the lower values: %s"
              % (len(below), ", ".join(below)))
    if without:
        print("\n%d counter(s) have no stored limit, so their limit is 0: %s. "
              "Store a first limit with --add-limit NAME." % (len(without), ", ".join(without)))
    above = sum(1 for name, c in res.counters.items() if len(c["items"]) > limits.get(name, 0))

    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump({"summary": summary,
                       "hard": [{"name": n, "ok": ok, "details": d} for n, ok, d in res.hard],
                       "counters": {n: {"value": len(c["items"]), "limit": limits.get(n, 0),
                                        "text": c["text"], "items": c["items"]}
                                    for n, c in res.counters.items()}},
                      fh, indent=1, ensure_ascii=False)
            fh.write("\n")

    ok = failed == 0 and above == 0
    print("\nRESULT: %s (%d hard test(s) failed, %d counter(s) above the limit)"
          % ("pass" if ok else "FAIL", failed, above))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
