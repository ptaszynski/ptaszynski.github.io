#!/usr/bin/env python3
"""Builds the published site from the files of the repository.

The repository contains the files that a person writes. This script copies them
to a folder (default: _site/) and adds what a program can derive from them:

  - in the <head> of every page for search engines: the canonical address, the
    links between the language versions (hreflang), the Open Graph and Twitter
    tags, and the structured data (JSON-LD)
  - in publications.htm: the whole list as plain HTML and one JSON-LD node per entry
  - in the three home pages: the selected and the newest publications
  - in the three profile pages: the lines that only the printed CV shows, and with
    --cv the button "Download CV (PDF)" and the three PDF files in cv/
  - in the three Demos pages: one JSON-LD node per dataset and per code release
    of assets/datasets.json
  - sitemap.xml, robots.txt, feed.xml and build.json

Nothing that this script writes is committed. Every source page still works
without the build. See scripts/README.md, part "The build".

Usage:
    python3 scripts/build.py                      builds _site/
    python3 scripts/build.py --out FOLDER         builds another folder
    python3 scripts/build.py --base-url https://example.org
                                                  another address than base_url of assets/site.json
    python3 scripts/build.py --cv                 also prints the three profile pages to cv/*.pdf (needs Chrome)

Two runs on the same commit write the same files. Python 3.9 or later, no extra package.
"""
import argparse
import datetime
import html
import json
import os
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_news          # noqa: E402
import build_data_pages    # noqa: E402
from check_site import Site          # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SETTINGS = "assets/site.json"
DATA = "assets/publications.json"
JOURNALS = "assets/impact_factors.json"
PUBS_PAGE = "publications.htm"
MARKER = "build.json"          # a folder with this file was written by this script

# Files of the repository that are not part of the published site.
LEFT_OUT_DIRS = ("scripts/", ".github/")
LEFT_OUT_FILES = {"page-template.html", "README.md", "CHANGELOG.md", "MAINTENANCE.md", ".gitignore"}
# Files that the build writes. A file of the repository with one of these names
# is replaced (feed.xml), and the others must not exist in the repository.
GENERATED = ("sitemap.xml", "robots.txt", "feed.xml", MARKER)

LANGS = ("en", "ja", "pl")
LOCALE = {"en": "en_US", "ja": "ja_JP", "pl": "pl_PL"}
SHARE_SIZE = (1200, 630)
# The data files that a page shows. Their last change counts as a change of the page.
PAGE_DATA = {
    "index.html": ["assets/news.json"],
    "ja/index.html": ["assets/news.json"],
    "pl/index.html": ["assets/news.json"],
    "publications.htm": [DATA, JOURNALS],
    "photos.htm": ["assets/galleries.json"],
    "demos.htm": ["assets/datasets.json"],
    "ja/demos.htm": ["assets/datasets.json"],
    "pl/demos.htm": ["assets/datasets.json"],
    "teaching.htm": ["assets/teaching.json"],
    "ja/teaching.htm": ["assets/teaching.json"],
    "pl/teaching.htm": ["assets/teaching.json"],
}
# The pages that are about the person: they receive the ProfilePage block.
PROFILE_NAMES = ("index.html", "profile.htm")

HEAD_SLOT = re.compile(r"^([ \t]*)<!-- build:head\b[^>]*-->[ \t]*\n", re.M)
LIST_SLOT = re.compile(r"^([ \t]*)<!-- build:pubs-list\b[^>]*-->.*?<!-- build:end -->[ \t]*\n", re.M | re.S)
JSONLD_SLOT = re.compile(r"^([ \t]*)<!-- build:pubs-jsonld\b[^>]*-->[ \t]*\n", re.M)
HOME_SELECTED_SLOT = re.compile(r"^([ \t]*)<!-- build:home-selected\b[^>]*-->[ \t]*\n", re.M)
HOME_NEWEST_SLOT = re.compile(r"^([ \t]*)<!-- build:home-newest\b[^>]*-->[ \t]*\n", re.M)
CV_BUTTON_SLOT = re.compile(r"^([ \t]*)<!-- build:cv-button\b[^>]*-->[ \t]*\n", re.M)
CV_PRINT_SLOT = re.compile(r"^([ \t]*)<!-- build:cv-print\b[^>]*-->[ \t]*\n", re.M)
DATA_JSONLD_SLOT = re.compile(r"^([ \t]*)<!-- build:data-jsonld\b[^>]*-->[ \t]*\n", re.M)
ANY_SLOT = re.compile(r"<!-- build:")

# The home pages and the profile pages, by language.
HOME_PAGES = {"en": "index.html", "ja": "ja/index.html", "pl": "pl/index.html"}
CV_PAGES = {"en": "profile.htm", "ja": "ja/profile.htm", "pl": "pl/profile.htm"}
CV_FOLDER = "cv"
CV_FILES = {lang: "%s/ptaszynski-cv-%s.pdf" % (CV_FOLDER, lang) for lang in ("en", "ja", "pl")}
# The types that count as "newest publications" on the home pages, and how many are shown.
NEWEST_TYPES = ("book", "journal", "conference")
NEWEST_COUNT = 5

# The words that the build writes into a page, by language.
WORDS = {
    "en": {"selected": "Selected publications", "newest": "Newest publications",
           "all_selected": "All selected publications →", "all": "All publications →",
           "cv_button": "Download CV (PDF)",
           "cv_pubs": "Publications", "cv_total": "%d publications in total: %s.",
           "cv_list": "The full list with links and BibTeX records:", "cv_contact": "Contact:",
           "types": {"book": "books and book chapters", "journal": "journal papers",
                     "conference": "papers at international conferences",
                     "local": "papers at local conferences and workshops", "talk": "talks and lectures",
                     "patent": "patents and standards", "dissertation": "dissertations", "other": "other"},
           "count": "%d %s", "join": ", "},
    "ja": {"selected": "主な業績", "newest": "最新の業績",
           "all_selected": "主な業績をすべて見る →", "all": "すべての業績 →",
           "cv_button": "履歴書をダウンロード（PDF）",
           "cv_pubs": "業績", "cv_total": "業績は合計 %d 件です：%s。",
           "cv_list": "リンクと BibTeX 付きの全業績一覧：", "cv_contact": "連絡先：",
           "types": {"book": "書籍・分担執筆", "journal": "学術雑誌論文", "conference": "国際会議論文",
                     "local": "国内学会・ワークショップ発表", "talk": "講演・講義", "patent": "特許・標準",
                     "dissertation": "学位論文", "other": "その他"},
           "count": "%s %d 件", "join": "、"},
    "pl": {"selected": "Wybrane publikacje", "newest": "Najnowsze publikacje",
           "all_selected": "Wszystkie wybrane publikacje →", "all": "Wszystkie publikacje →",
           "cv_button": "Pobierz CV (PDF)",
           "cv_pubs": "Publikacje", "cv_total": "Łączna liczba publikacji: %d, w tym: %s.",
           "cv_list": "Pełna lista z linkami i rekordami BibTeX:", "cv_contact": "Kontakt:",
           "types": {"book": "książki i rozdziały", "journal": "artykuły w czasopismach",
                     "conference": "referaty na konferencjach międzynarodowych",
                     "local": "referaty na konferencjach krajowych i warsztatach", "talk": "wykłady i odczyty",
                     "patent": "patenty i standardy", "dissertation": "rozprawy", "other": "inne"},
           "count": "%s: %d", "join": ", "},
}
TITLE_RE = re.compile(r"<title>(.*?)</title>", re.S)
DESC_RE = re.compile(r'<meta\s+name="description"\s+content="([^"]*)"\s*/?>')
LANG_RE = re.compile(r'<html\b[^>]*\slang="([^"]+)"')
ROBOTS_RE = re.compile(r'<meta\s+name="robots"\s+content="([^"]*)"', re.I)
REFRESH_RE = re.compile(r'^([ \t]*)<meta\s+http-equiv="refresh"\s+content="\s*\d+\s*;\s*url=([^"]+)"', re.I | re.M)
BIBTEX_SITE_RE = re.compile(r'^(\s*const SITE = )"[^"]*";', re.M)


class Stop(Exception):
    pass


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------

def esc(value):
    """The same escaping as esc() of publications.htm."""
    return (str("" if value is None else value).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;").replace("'", "&#39;"))


def json_script(data, indent=None):
    """JSON for a <script> element: no '<', so the text cannot end the element."""
    text = json.dumps(data, ensure_ascii=False, indent=indent, separators=None if indent else (",", ":"))
    return text.replace("<", "\\u003c")


def git(root, *args):
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0")
    try:
        out = subprocess.run(["git", "-C", root] + list(args), env=env, check=True,
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout
    except (OSError, subprocess.CalledProcessError):
        return None
    return out.decode("utf-8", "replace").strip()


def utc(stamp):
    """An ISO time of git as a time in UTC, or None."""
    try:
        return datetime.datetime.fromisoformat(stamp).astimezone(datetime.timezone.utc)
    except (TypeError, ValueError):
        return None


class History:
    """The time of the last commit that touched a set of files."""

    def __init__(self, root):
        self.root = root
        self.cache = {}
        self.head = git(root, "rev-parse", "HEAD")
        self.head_time = utc(git(root, "log", "-1", "--format=%cI")) if self.head else None
        self.shallow = git(root, "rev-parse", "--is-shallow-repository") == "true"

    def last_change(self, files):
        key = tuple(sorted(files))
        if key not in self.cache:
            stamp = git(self.root, "log", "-1", "--format=%cI", "--", *key) if self.head else None
            self.cache[key] = utc(stamp) if stamp else None
        return self.cache[key]


# --------------------------------------------------------------------------
# Settings and pages
# --------------------------------------------------------------------------

def read_settings(root, base_url=None):
    try:
        with open(os.path.join(root, SETTINGS), encoding="utf-8") as fh:
            settings = json.load(fh)
    except (OSError, ValueError) as exc:
        raise Stop("%s cannot be read: %s" % (SETTINGS, exc))
    base = str(base_url or settings.get("base_url", "")).strip().rstrip("/")
    if not re.fullmatch(r"https?://[^/\s]+", base):
        raise Stop("%s: base_url must be an address like https://example.org, without a path" % SETTINGS)
    settings["base_url"] = base
    for key in ("site_name", "share_image"):
        for lang in LANGS:
            if not str((settings.get(key) or {}).get(lang, "")).strip():
                raise Stop("%s: %s lacks the language %s" % (SETTINGS, key, lang))
    person = settings.get("person") or {}
    for key in ("name", "givenName", "familyName", "jobTitle", "image", "sameAs"):
        if not person.get(key):
            raise Stop("%s: person lacks %s" % (SETTINGS, key))
    return settings


def canonical_path(rel):
    """index.html is published as the address of its folder."""
    if posixpath.basename(rel) == "index.html":
        folder = posixpath.dirname(rel)
        return folder + "/" if folder else ""
    return rel


class Page:
    def __init__(self, rel, text):
        self.rel = rel
        self.text = text
        self.indexable = bool(HEAD_SLOT.search(text))
        m = LANG_RE.search(text)
        self.lang = (m.group(1).split("-")[0] if m else "")
        m = TITLE_RE.search(text)
        self.title = m.group(1).strip() if m else ""
        m = DESC_RE.search(text)
        self.description = m.group(1).strip() if m else ""
        m = ROBOTS_RE.search(text)
        self.robots = m.group(1).lower() if m else ""


def read_pages(root, files, settings):
    """Every HTML page of the site, sorted into indexable pages and the rest."""
    kept = tuple(settings.get("kept_as_written") or [])
    pages, problems = {}, []
    for rel in sorted(f for f in files if re.search(r"\.html?$", f, re.I)):
        with open(os.path.join(root, rel), encoding="utf-8") as fh:
            page = Page(rel, fh.read())
        pages[rel] = page
        if rel.startswith(kept):
            if page.indexable:
                problems.append("%s is listed under kept_as_written in %s and has a build slot" % (rel, SETTINGS))
            continue
        if page.indexable:
            if len(HEAD_SLOT.findall(page.text)) != 1:
                problems.append("%s: more than one slot 'build:head'" % rel)
            if "noindex" in page.robots:
                problems.append("%s has the slot 'build:head' and is marked noindex" % rel)
            if not page.title:
                problems.append("%s has no <title>" % rel)
            if not page.description:
                problems.append('%s has no <meta name="description" content="...">' % rel)
            if page.lang not in LANGS:
                problems.append('%s: <html lang="..."> must be one of %s' % (rel, ", ".join(LANGS)))
            if re.search(r'<link\s[^>]*rel="canonical"|<link\s[^>]*hreflang=|<meta\s+property="og:|'
                         r'<meta\s+name="twitter:|application/ld\+json', page.text):
                problems.append("%s contains a hand-written canonical, hreflang, Open Graph, Twitter or "
                                "JSON-LD line. The build writes these lines." % rel)
        elif "noindex" not in page.robots:
            problems.append("%s has no slot '<!-- build:head -->' in its <head>. Add the slot, or mark the page "
                            '<meta name="robots" content="noindex">, or list it under kept_as_written in %s'
                            % (rel, SETTINGS))
    if problems:
        raise Stop("\n  ".join(["the pages are not ready for the build:"] + problems))
    return pages


def language_groups(pages):
    """{English page: {lang: page}} for the pages that exist in the three languages."""
    groups, problems = {}, []
    for rel, page in pages.items():
        if not page.indexable:
            continue
        first = rel.split("/")[0]
        folder_lang = first if first in LANGS[1:] and "/" in rel else "en"
        if page.lang != folder_lang:
            problems.append('%s: the folder means the language %s, and the page says lang="%s"'
                            % (rel, folder_lang, page.lang))
        if folder_lang != "en":
            name = rel.split("/", 1)[1]
            if name not in pages or not pages[name].indexable:
                problems.append("%s has no English version %s" % (rel, name))
            continue
        versions = {lang: "%s/%s" % (lang, rel) for lang in LANGS[1:]}
        have = [lang for lang, other in versions.items() if other in pages and pages[other].indexable]
        if len(have) == len(versions):
            groups[rel] = dict(versions, en=rel)
        elif have:
            problems.append("%s exists in %s and not in every language" % (rel, ", ".join(["en"] + have)))
    if problems:
        raise Stop("\n  ".join(["the language versions do not fit together:"] + problems))
    return groups


# --------------------------------------------------------------------------
# The generated head
# --------------------------------------------------------------------------

def person_node(settings):
    base = settings["base_url"]
    person = settings["person"]
    node = {"@type": "Person", "@id": base + "/#person", "name": person["name"]}
    for key in ("alternateName", "givenName", "familyName", "jobTitle", "description"):
        if person.get(key):
            node[key] = person[key]
    node["url"] = base + "/"
    node["image"] = "%s/%s" % (base, person["image"])
    if person.get("affiliation"):
        node["affiliation"] = person["affiliation"]
    node["sameAs"] = person["sameAs"]
    return node


def head_block(page, indent, settings, groups, history):
    base = settings["base_url"]
    canonical = "%s/%s" % (base, canonical_path(page.rel))
    name = page.rel.split("/", 1)[1] if page.lang != "en" else page.rel
    group = groups.get(name)
    is_profile = posixpath.basename(page.rel) in PROFILE_NAMES and group is not None
    image = "%s/%s" % (base, settings["share_image"][page.lang])
    title, description = page.title, page.description          # escaped already, as the page writes them
    lines = ['<link rel="canonical" href="%s">' % esc(canonical)]
    if group:
        for lang in LANGS:
            lines.append('<link rel="alternate" hreflang="%s" href="%s/%s">'
                         % (lang, base, esc(canonical_path(group[lang]))))
        lines.append('<link rel="alternate" hreflang="x-default" href="%s/%s">' % (base, esc(canonical_path(group["en"]))))
    lines += ['<meta property="og:type" content="%s">' % ("profile" if is_profile else "website"),
              '<meta property="og:site_name" content="%s">' % esc(settings["site_name"][page.lang]),
              '<meta property="og:title" content="%s">' % title.replace('"', "&quot;"),
              '<meta property="og:description" content="%s">' % description,
              '<meta property="og:url" content="%s">' % esc(canonical),
              '<meta property="og:image" content="%s">' % esc(image),
              '<meta property="og:image:width" content="%d">' % SHARE_SIZE[0],
              '<meta property="og:image:height" content="%d">' % SHARE_SIZE[1],
              '<meta property="og:locale" content="%s">' % LOCALE[page.lang]]
    if group:
        lines += ['<meta property="og:locale:alternate" content="%s">' % LOCALE[lang]
                  for lang in LANGS if lang != page.lang]
    if is_profile:
        lines += ['<meta property="profile:first_name" content="%s">' % esc(settings["person"]["givenName"]),
                  '<meta property="profile:last_name" content="%s">' % esc(settings["person"]["familyName"])]
    lines += ['<meta name="twitter:card" content="summary_large_image">',
              '<meta name="twitter:title" content="%s">' % title.replace('"', "&quot;"),
              '<meta name="twitter:description" content="%s">' % description,
              '<meta name="twitter:image" content="%s">' % esc(image)]
    if is_profile:
        block = {"@context": "https://schema.org", "@type": "ProfilePage", "url": canonical,
                 "inLanguage": page.lang, "name": html.unescape(page.title)}
        changed = history.last_change([page.rel] + PAGE_DATA.get(page.rel, []))
        if changed:
            block["dateModified"] = changed.strftime("%Y-%m-%dT%H:%M:%SZ")
        block["mainEntity"] = person_node(settings)
        lines.append('<script type="application/ld+json">%s</script>' % json_script(block))
    return "".join("%s%s\n" % (indent, line) for line in lines)


# --------------------------------------------------------------------------
# The list of publications as plain HTML (the same markup as publications.htm draws)
# --------------------------------------------------------------------------

TYPE_META = {
    "book": ("Books & Chapters", "📚"),
    "journal": ("Journals", "📰"),
    "conference": ("International Conferences", "🌐"),
    "local": ("Local / Workshops", "🏛"),
    "talk": ("Talks & Lectures", "🎤"),
    "patent": ("Patents & Standards", "📜"),
    "dissertation": ("Dissertations", "🎓"),
    "other": ("Other", "✦"),
}
TYPE_ORDER = ["book", "journal", "conference", "local", "talk", "patent", "dissertation", "other"]
JA_RE = re.compile("[\u3040-\u30ff\u3400-\u9fff]")
NAME_SEP = re.compile(r"(\s*[(（][^:：)）]*[:：]\s*|\s*[,，、;；]\s*(?:(?:and|&)\s+)?|\s+(?:and|&|/|／)\s+)", re.I)
TAIL_RE = re.compile(r"(?:\s+et\s+al\.?|\s*[(（][^)）]*[)）]?|\s*[)）])*\s*$", re.I)
PLAIN = {"ł": "l", "ø": "o", "đ": "d", "ß": "ss", "æ": "ae", "œ": "oe", "ı": "i"}
HYPHENS = re.compile("[\u002d\u00ad\u2010-\u2015\u2212]")


def fold(text):
    text = "".join(PLAIN.get(c, c) for c in str(text or "").lower())
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not "\u0300" <= c <= "\u036f")
    return HYPHENS.sub("", text)


def is_owner(name):
    return "ptaszynski" in fold(name) or "プタシンスキ" in name


def ja_attr(text):
    return ' lang="ja"' if JA_RE.search(str(text or "")) else ""


def type_of(entry):
    return entry.get("type") if entry.get("type") in TYPE_ORDER else "other"


def safe_url(url):
    """An http(s) address or an address inside the site, as safeUrl() of the page accepts it."""
    url = str("" if url is None else url).strip()
    if not url:
        return ""
    if re.match(r"https?://", url, re.I):
        return url
    if re.match(r"[a-z][a-z0-9+.\-]*:", url, re.I) or re.match(r"[\\/]{2}", url) or url.startswith("/\\"):
        return ""
    return url


def mark_authors(authors):
    out, inside_open = [], False
    for i, piece in enumerate(NAME_SEP.split(str(authors or ""))):
        if i % 2:
            out.append(esc(piece))
            continue
        inside = inside_open
        for c in piece:
            if c in "(（":
                inside_open = True
            elif c in ")）":
                inside_open = False
        if inside or not is_owner(piece):
            out.append(esc(piece))
            continue
        tail = TAIL_RE.search(piece).group(0)
        name = piece[:len(piece) - len(tail)]
        if not is_owner(name):
            out.append(esc(piece))
            continue
        out.append("<strong>" + esc(name) + "</strong>" + esc(tail))
    return "".join(out)


def note_class(note):
    if re.search(r"award|prize|best\s|賞", note, re.I):
        return "pub__note pub__note--award"
    if re.search(r"invited|keynote|招待|基調", note, re.I):
        return "pub__note pub__note--invited"
    return "pub__note"


def render_notes(note):
    return "".join('<span class="%s"%s>%s</span>' % (note_class(n), ja_attr(n), esc(n))
                   for n in re.split(r"\s*;\s+", str(note or "")) if n)


def render_impact(entry, journals):
    j = journals.get(entry.get("journal")) if entry.get("journal") else None
    if not j or j.get("in_jcr") != "yes" or not j.get("jif") or not j.get("jif_year"):
        return ""
    year = int(j["jif_year"])
    tip = "%d Journal Impact Factor, Journal Citation Reports %d." % (year, year + 1)
    if j.get("checked"):
        tip += " Read at the source on %s." % j["checked"]
    old = ["%s (%s)" % (h["jif"], h["jif_year"]) for h in (j.get("history") or [])
           if h and h.get("jif") and h.get("jif_year")]
    if old:
        tip += " Earlier: %s." % ", ".join(old)
    text = "IF %s (%s)" % (esc(j["jif"]), esc(year))
    url = safe_url(j.get("source_url"))
    if url:
        return '<a class="pub__if" href="%s" rel="noopener" title="%s">%s</a>' % (esc(url), esc(tip), text)
    return '<span class="pub__if" title="%s">%s</span>' % (esc(tip), text)


def impact_remark(journals):
    dates = sorted(j["checked"] for j in journals.values() if j.get("jif") and j.get("checked"))
    if not dates:
        return ""
    return ('<p class="pub-if-remark">IF: the latest Journal Impact Factor of the journal with the year of its data, '
            'as the publisher states it. Last checked on %s.</p>' % esc(dates[-1]))


def render_pub(entry, journals):
    kind = type_of(entry)
    emoji = TYPE_META[kind][1]
    image = safe_url(entry.get("image"))
    if image:
        cover = ('<div class="pub__cover"><img src="%s" alt="" loading="lazy" data-fallback="%s"></div>'
                 % (esc(image), esc(emoji)))
    else:
        cover = '<div class="pub__cover pub__cover--empty">%s</div>' % emoji
    links = "".join('<a class="pub__link" href="%s" rel="noopener">%s ↗</a>' % (esc(safe_url(l.get("url"))), esc(l.get("label")))
                    for l in (entry.get("links") if isinstance(entry.get("links"), list) else [])
                    if isinstance(l, dict) and safe_url(l.get("url")))
    year = '<span class="pub__year">%s</span>' % esc(entry["year"]) if entry.get("year") else ""
    body = ['<h3 class="pub__title"%s>%s</h3>' % (ja_attr(entry.get("title")), esc(entry.get("title")))]
    if entry.get("title_alt"):
        body.append('<p class="pub__title-alt"%s>%s</p>' % (ja_attr(entry["title_alt"]), esc(entry["title_alt"])))
    if entry.get("authors"):
        body.append('<p class="pub__authors"%s>%s</p>' % (ja_attr(entry["authors"]), mark_authors(entry["authors"])))
    if entry.get("authors_alt"):
        body.append('<p class="pub__authors pub__authors--alt"%s>%s</p>'
                    % (ja_attr(entry["authors_alt"]), mark_authors(entry["authors_alt"])))
    if entry.get("venue"):
        body.append('<p class="pub__venue"%s>%s</p>' % (ja_attr(entry["venue"]), esc(entry["venue"])))
    # The script of the page adds the BibTeX button. An invisible box of the same
    # size keeps its place, so that the list has the same height before and after.
    space = ('<span class="pub__bib-wrap pub__bib-space" aria-hidden="true"><span class="pub__bib-btn">'
             '<svg class="pub__bib-icon" viewBox="0 0 24 24"></svg>BibTeX</span></span>')
    body.append('<div class="pub__meta">%s%s%s%s%s</div>'
                % (year, render_impact(entry, journals), render_notes(entry.get("note")), links, space))
    return ('<article class="pub" id="%s" data-type="%s" data-year="%s">%s<div class="pub__body">%s</div></article>'
            % (esc(entry.get("id")), esc(kind), esc(entry.get("year") or ""), cover, "".join(body)))


def static_list(entries, journals, indent):
    groups = {}
    for entry in entries:
        groups.setdefault(type_of(entry), []).append(entry)
    out = []
    for kind in TYPE_ORDER:
        items = groups.get(kind)
        if not items:
            continue
        label, emoji = TYPE_META[kind]
        out.append('<h2 class="pub-section" id="t-%s">%s %s <span class="pub-section__count">· %d</span></h2>'
                   % (kind, emoji, esc(label), len(items)))
        current = None
        for entry in sorted(items, key=lambda e: -(e.get("year") or 0)):          # a stable sort, as in the page
            year = entry.get("year") or "—"
            if year != current:
                current = year
                out.append('<div class="pub-year">%s</div>' % esc(year))
            out.append(render_pub(entry, journals))
        if kind == "journal" and impact_remark(journals):
            out.append(impact_remark(journals))
    return "".join("%s%s\n" % (indent, line) for line in out)


# --------------------------------------------------------------------------
# The home pages: selected and newest publications
# --------------------------------------------------------------------------

def is_selected(entry):
    place = entry.get("selected")
    return isinstance(place, int) and not isinstance(place, bool) and place > 0


def date_key(entry):
    """The field date as a text of ten characters. A month without a day stands
    after the days of that month, and an entry without a date after the dated ones of its year."""
    date = str(entry.get("date") or "")
    return date + "-00" if len(date) == 7 else date


def newest_first(entries):
    """Newer before older: by the year, then by the field date where an entry has
    it, then by the place in the file. The same rule as pubsNewestFirst() of assets/site.js."""
    return sorted(entries, key=lambda e: (e.get("year") or 0, date_key(e)), reverse=True)     # a stable sort


def home_lists(entries):
    """(selected, newest): the marked entries in the order of their numbers, and the
    newest books, journal papers and conference papers that are not marked."""
    selected = sorted((e for e in entries if is_selected(e)), key=lambda e: e["selected"])
    newest = [e for e in newest_first(entries) if type_of(e) in NEWEST_TYPES and not is_selected(e)]
    return selected, newest[:NEWEST_COUNT]


def home_section(kind, items, lang, indent):
    """One block of a home page. Each line: the authors, the title as a link to
    the entry in the list, the venue and the notes."""
    if not items:
        return ""
    words = WORDS[lang]
    prefix = "" if lang == "en" else "../"
    more = prefix + PUBS_PAGE + ("?selected=1" if kind == "selected" else "")
    lines = ['<section class="home-pubs" id="%s-publications" aria-labelledby="%s-pubs-heading">' % (kind, kind),
             '\t<h2 class="section-heading" id="%s-pubs-heading">%s</h2>' % (kind, esc(words[kind])),
             '\t<ul class="home-pubs__list">']
    for entry in items:
        parts = []
        if entry.get("authors"):
            parts.append('<span class="home-pubs__authors"%s>%s</span>'
                         % (ja_attr(entry["authors"]), mark_authors(entry["authors"])))
        parts.append('<a class="home-pubs__title" href="%s%s?id=%s"%s>%s</a>'
                     % (prefix, PUBS_PAGE, esc(entry["id"]), ja_attr(entry.get("title")), esc(entry.get("title"))))
        if entry.get("venue"):
            parts.append('<span class="home-pubs__venue"%s>%s</span>' % (ja_attr(entry["venue"]), esc(entry["venue"])))
        if entry.get("note"):
            parts.append('<span class="home-pubs__notes">%s</span>' % render_notes(entry["note"]))
        lines.append('\t\t<li data-pub="%s">%s</li>' % (esc(entry["id"]), " ".join(parts)))
    lines += ['\t</ul>',
              '\t<p class="home-pubs__more"><a href="%s">%s</a></p>'
              % (esc(more), esc(words["all_selected" if kind == "selected" else "all"])),
              '</section>', '']
    return "".join("%s%s\n" % (indent if line else "", line) for line in lines)


# --------------------------------------------------------------------------
# The CV: the profile pages in print
# --------------------------------------------------------------------------

def cv_button(lang, indent):
    prefix = "" if lang == "en" else "../"
    return ('%s<p class="cv-download"><a class="cv-button" href="%s%s" download>%s</a></p>\n'
            % (indent, prefix, CV_FILES[lang], esc(WORDS[lang]["cv_button"])))


def cv_print_block(lang, entries, settings, history, indent):
    """The lines that only the printed profile shows: the number of publications
    per type with the address of the list, the address of the contact page, and
    a last line with the address of the page and the date of the version."""
    words = WORDS[lang]
    base = settings["base_url"]
    counts = {}
    for entry in entries:
        counts[type_of(entry)] = counts.get(type_of(entry), 0) + 1
    if lang == "en":
        per_type = [words["count"] % (counts[k], words["types"][k]) for k in TYPE_ORDER if counts.get(k)]
    else:
        per_type = [words["count"] % (words["types"][k], counts[k]) for k in TYPE_ORDER if counts.get(k)]
    home = HOME_PAGES[lang]
    contact = "%s/%s" % (base, posixpath.join(posixpath.dirname(home), "contact.htm"))
    address = "%s/%s" % (base, CV_PAGES[lang])
    day = history.head_time.strftime("%Y-%m-%d") if history.head_time else datetime.date.today().isoformat()
    lines = ['<div class="cv-print">',
             '\t<h2 class="section-heading">%s</h2>' % esc(words["cv_pubs"]),
             '\t<p>%s %s <a href="%s/%s">%s/%s</a></p>'
             % (esc(words["cv_total"] % (len(entries), words["join"].join(per_type))), esc(words["cv_list"]),
                base, PUBS_PAGE, base, PUBS_PAGE),
             '\t<p>%s <a href="%s">%s</a></p>' % (esc(words["cv_contact"]), esc(contact), esc(contact)),
             '\t<p class="cv-print__last">%s</p>' % esc("%s · %s" % (address, day)),
             '</div>']
    return "".join("%s%s\n" % (indent, line) for line in lines)


CHROME_NAMES = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome",
                "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                "/Applications/Chromium.app/Contents/MacOS/Chromium")


def find_chrome():
    """The Chrome of the machine: the value of CHROME, or the first name that is found."""
    named = os.environ.get("CHROME", "").strip()
    for name in ([named] if named else []) + list(CHROME_NAMES):
        path = name if os.path.isabs(name) and os.access(name, os.X_OK) else shutil.which(name)
        if path:
            return path
    return None


def print_cv(out, chrome):
    """Prints the three built profile pages to PDF files in cv/, with the print style
    of the pages. Chrome reads the files of the build from the disk."""
    os.makedirs(os.path.join(out, CV_FOLDER), exist_ok=True)
    for lang in LANGS:
        page = os.path.join(out, CV_PAGES[lang])
        target = os.path.join(out, CV_FILES[lang])
        with tempfile.TemporaryDirectory() as profile:
            cmd = [chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage", "--disable-background-networking", "--no-first-run",
                   "--user-data-dir=" + profile, "--no-pdf-header-footer", "--print-to-pdf-no-header",
                   "--print-to-pdf=" + target, "file://" + page]
            try:
                done = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180)
            except (OSError, subprocess.TimeoutExpired) as exc:
                raise Stop("Chrome did not print %s: %s" % (CV_PAGES[lang], exc))
        if done.returncode != 0 or not os.path.isfile(target) or os.path.getsize(target) < 1000:
            raise Stop("Chrome did not print %s (exit %d): %s"
                       % (CV_PAGES[lang], done.returncode, done.stdout.decode("utf-8", "replace")[-600:]))


# --------------------------------------------------------------------------
# JSON-LD of the publications
# --------------------------------------------------------------------------

LD_TYPE = {"journal": "ScholarlyArticle", "conference": "ScholarlyArticle", "dissertation": "Thesis"}
AUTHOR_SEP = re.compile(r"\s*[,，、;；]\s*(?:(?:and|&)\s+)?|\s+(?:and|&)\s+", re.I)
AUTHOR_UNSPLIT = re.compile(r"[()（）/／]|\bet\s+al\b|\bwith\b", re.I)


def split_authors(authors):
    """The names of an author line, or None when the rule cannot split the line.

    The rule: names are divided by a comma, a semicolon, the Japanese comma, "and"
    or "&". A line with a bracket, a slash, "et al." or "with" is not split.
    """
    authors = str(authors or "").strip()
    if not authors:
        return []
    if AUTHOR_UNSPLIT.search(authors):
        return None
    names = [n.strip() for n in AUTHOR_SEP.split(authors)]
    return names if all(names) else None


def pubs_jsonld(entries, page, settings):
    base = settings["base_url"]
    address = "%s/%s" % (base, canonical_path(page.rel))
    graph = [{"@type": "CollectionPage", "@id": address, "url": address, "name": html.unescape(page.title),
              "inLanguage": page.lang, "about": {"@id": base + "/#person"}}]
    for entry in entries:
        node = {"@type": LD_TYPE.get(type_of(entry), "CreativeWork"),
                "@id": "%s#%s" % (address, entry["id"]), "url": "%s#%s" % (address, entry["id"]),
                "name": entry.get("title") or ""}
        if entry.get("title_alt"):
            node["alternateName"] = entry["title_alt"]
        names = split_authors(entry.get("authors"))
        if names:
            node["author"] = [{"@type": "Person", "name": n} for n in names]
        if entry.get("year"):
            node["datePublished"] = str(entry["year"])
        if entry.get("journal") and type_of(entry) == "journal":
            node["isPartOf"] = {"@type": "Periodical", "name": entry["journal"]}
        if entry.get("doi"):
            node["identifier"] = {"@type": "PropertyValue", "propertyID": "doi", "value": entry["doi"]}
            node["sameAs"] = "https://doi.org/" + entry["doi"]
        graph.append(node)
    return {"@context": "https://schema.org", "@graph": graph}


# --------------------------------------------------------------------------
# The structured data of the Demos pages (assets/datasets.json)
# --------------------------------------------------------------------------

def absolute(base, href):
    return href if build_data_pages.is_external(href) else "%s/%s" % (base, href)


def data_jsonld(doc, pubs, page, settings):
    """One node per item of assets/datasets.json that states a licence."""
    base = settings["base_url"]
    address = "%s/%s" % (base, canonical_path(page.rel))
    owner = settings["person"]["name"]
    graph = []
    for item in doc["items"]:
        if item["type"] not in ("Dataset", "SoftwareSourceCode") or not item.get("licence"):
            continue
        people = [{"@id": base + "/#person"} if name == owner else {"@type": "Person", "name": name}
                  for name in item["creators"]]
        url = absolute(base, item["url"])
        node = {"@type": item["type"], "@id": "%s#item-%s" % (address, item["id"]),
                "name": build_data_pages.plain(item["name"][page.lang]),
                "description": build_data_pages.plain(item["description"][page.lang]),
                "inLanguage": page.lang, "url": url}
        if item.get("doi"):
            node["identifier"] = "https://doi.org/" + item["doi"]
            node["sameAs"] = "https://doi.org/" + item["doi"]
        if item["type"] == "Dataset":
            node["creator"] = people
            node["isAccessibleForFree"] = True
        else:
            node["author"] = people
            node["codeRepository" if "github.com/" in url else "downloadUrl"] = url
            if item.get("language"):
                node["programmingLanguage"] = item["language"]
        node["license"] = item["licence"]["url"]
        if item.get("version"):
            node["version"] = item["version"]
        entry = pubs[item["cite"]]
        cite = {"@type": "ScholarlyArticle" if type_of(entry) in ("journal", "conference") else "CreativeWork",
                "name": entry["title"], "url": "%s/%s?id=%s" % (base, PUBS_PAGE, entry["id"])}
        if entry.get("doi"):
            cite["sameAs"] = "https://doi.org/" + entry["doi"]
        node["citation"] = cite
        graph.append(node)
    if any(node.get("creator") == [{"@id": base + "/#person"}] or {"@id": base + "/#person"} in
           (node.get("creator") or node.get("author") or []) for node in graph):
        graph.insert(0, person_node(settings))
    return {"@context": "https://schema.org", "@graph": graph}


# --------------------------------------------------------------------------
# The build
# --------------------------------------------------------------------------

def prepare_out(root, out):
    out = os.path.abspath(out)
    root = os.path.abspath(root)
    if out == root or root.startswith(out + os.sep):
        raise Stop("the output folder %s contains the repository" % out)
    if os.path.exists(out):
        if not os.path.isdir(out):
            raise Stop("%s exists and is not a folder" % out)
        if os.listdir(out) and not os.path.isfile(os.path.join(out, MARKER)):
            raise Stop("%s is not empty and was not written by this script (it has no %s). "
                       "Choose another folder or empty this one." % (out, MARKER))
        shutil.rmtree(out)
    os.makedirs(out)
    return out


def place(src, dst):
    """A file that the build does not change: a hard link where the disk allows it, a copy otherwise."""
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def write(out, rel, text):
    path = os.path.join(out, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def build(root, out, base_url=None, cv=False):
    settings = read_settings(root, base_url)
    chrome = find_chrome() if cv else None
    if cv and not chrome:
        raise Stop("--cv needs Chrome or Chromium. None was found: install one, or name it in the variable CHROME.")
    base = settings["base_url"]
    site = Site(root)
    out_abs = os.path.abspath(out)
    files = sorted(f for f in site.files
                   if not f.startswith(LEFT_OUT_DIRS) and f not in LEFT_OUT_FILES
                   and not os.path.abspath(os.path.join(root, f)).startswith(out_abs + os.sep)
                   and not (posixpath.basename(f).startswith(".") and f != ".nojekyll"))
    for name in GENERATED:
        if name in files and name != "feed.xml":
            raise Stop("the repository contains %s, which the build writes" % name)
    if any(f.startswith(CV_FOLDER + "/") for f in files):
        raise Stop("the repository contains the folder %s/, which the build writes" % CV_FOLDER)
    for lang in LANGS:
        if settings["share_image"][lang] not in site.files:
            raise Stop("%s: the share image %s does not exist" % (SETTINGS, settings["share_image"][lang]))
    if settings["person"]["image"] not in site.files:
        raise Stop("%s: the image of the person %s does not exist" % (SETTINGS, settings["person"]["image"]))

    pages = read_pages(root, files, settings)
    groups = language_groups(pages)
    history = History(root)
    try:
        with open(os.path.join(root, DATA), encoding="utf-8") as fh:
            entries = [e for e in json.load(fh)["publications"] if isinstance(e, dict)]
        with open(os.path.join(root, JOURNALS), encoding="utf-8") as fh:
            journals = {j["name"]: j for j in json.load(fh).get("journals", []) if isinstance(j, dict) and j.get("name")}
    except (OSError, ValueError, KeyError) as exc:
        raise Stop("the data of the publications cannot be read: %s" % exc)
    try:
        by_id = {e["id"]: e for e in entries if e.get("id")}
        datasets = build_data_pages.read_datasets(root, by_id)
        stale = build_data_pages.differences(root)
    except (OSError, ValueError, KeyError) as exc:
        raise Stop("the data of the Demos pages cannot be read: %s" % exc)
    if stale:
        raise Stop("%s: the cards differ from %s. Run: python3 scripts/build_data_pages.py"
                   % (", ".join(stale), build_data_pages.DATASETS))

    out = prepare_out(root, out)
    rewritten = set(pages) | {"feed.xml", "assets/bibtex.js"}
    for rel in files:
        if rel not in rewritten:
            place(os.path.join(root, rel), os.path.join(out, rel))

    # The pages.
    indexable = []
    selected, newest = home_lists(entries)
    for rel in list(HOME_PAGES.values()) + list(CV_PAGES.values()):
        if rel not in pages or not pages[rel].indexable:
            raise Stop("%s is missing or has no slot 'build:head'" % rel)
    for rel, page in pages.items():
        text = page.text
        if page.indexable:
            indexable.append(page)
            text = HEAD_SLOT.sub(lambda m: head_block(page, m.group(1), settings, groups, history), text)
            if rel == HOME_PAGES.get(page.lang):
                if len(HOME_SELECTED_SLOT.findall(text)) != 1 or len(HOME_NEWEST_SLOT.findall(text)) != 1:
                    raise Stop("%s lacks the slot 'build:home-selected' or the slot 'build:home-newest'" % rel)
                text = HOME_SELECTED_SLOT.sub(lambda m: home_section("selected", selected, page.lang, m.group(1)), text)
                text = HOME_NEWEST_SLOT.sub(lambda m: home_section("newest", newest, page.lang, m.group(1)), text)
            if rel == CV_PAGES.get(page.lang):
                if len(CV_BUTTON_SLOT.findall(text)) != 1 or len(CV_PRINT_SLOT.findall(text)) != 1:
                    raise Stop("%s lacks the slot 'build:cv-button' or the slot 'build:cv-print'" % rel)
                text = CV_BUTTON_SLOT.sub(lambda m: cv_button(page.lang, m.group(1)) if cv else "", text)
                text = CV_PRINT_SLOT.sub(lambda m: cv_print_block(page.lang, entries, settings, history, m.group(1)), text)
            if rel == build_data_pages.DEMOS_PAGES.get(page.lang):
                if len(DATA_JSONLD_SLOT.findall(text)) != 1:
                    raise Stop("%s lacks the slot 'build:data-jsonld'" % rel)
                text = DATA_JSONLD_SLOT.sub(lambda m: '%s<script type="application/ld+json">%s</script>\n'
                                            % (m.group(1), json_script(data_jsonld(datasets, by_id, page, settings))), text)
            if rel == PUBS_PAGE:
                if len(LIST_SLOT.findall(text)) != 1 or len(JSONLD_SLOT.findall(text)) != 1:
                    raise Stop("%s lacks the slot 'build:pubs-list' ... 'build:end' or the slot 'build:pubs-jsonld'" % rel)
                text = LIST_SLOT.sub(lambda m: static_list(entries, journals, m.group(1)), text)
                text = JSONLD_SLOT.sub(lambda m: '%s<script type="application/ld+json">%s</script>\n'
                                       % (m.group(1), json_script(pubs_jsonld(entries, page, settings))), text)
        else:
            # A forwarding page names its target as the canonical address.
            m = REFRESH_RE.search(text)
            if m and "noindex" in page.robots:
                target = posixpath.normpath(posixpath.join(posixpath.dirname(rel), m.group(2).strip()))
                if target.startswith(".."):
                    raise Stop("%s forwards to an address outside the site" % rel)
                line = '%s<link rel="canonical" href="%s/%s">\n' % (m.group(1), base, esc(target))
                text = text[:m.start()] + line + text[m.start():]
        if ANY_SLOT.search(text):
            raise Stop("%s contains a slot '<!-- build:...' that the build does not know" % rel)
        write(out, rel, text)
    if PUBS_PAGE not in pages or not pages[PUBS_PAGE].indexable:
        raise Stop("%s is missing or has no slot 'build:head'" % PUBS_PAGE)

    # The BibTeX code writes the address of the site into a record.
    with open(os.path.join(root, "assets/bibtex.js"), encoding="utf-8") as fh:
        source = fh.read()
    if len(BIBTEX_SITE_RE.findall(source)) != 1:
        raise Stop('assets/bibtex.js: the line const SITE = "..."; was not found exactly once')
    write(out, "assets/bibtex.js", BIBTEX_SITE_RE.sub(lambda m: '%s"%s/";' % (m.group(1), base), source))

    # The feed, with the address of this build.
    try:
        write(out, "feed.xml", build_news.feed(build_news.read_items(root), base + "/"))
    except (OSError, ValueError, KeyError) as exc:
        raise Stop("feed.xml: %s" % exc)

    # sitemap.xml and robots.txt.
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for page in sorted(indexable, key=lambda p: (p.lang != "en", p.rel)):
        changed = history.last_change([page.rel] + PAGE_DATA.get(page.rel, []))
        lines.append("\t<url>")
        lines.append("\t\t<loc>%s/%s</loc>" % (base, esc(canonical_path(page.rel))))
        if changed:
            lines.append("\t\t<lastmod>%s</lastmod>" % changed.strftime("%Y-%m-%d"))
        lines.append("\t</url>")
    lines += ["</urlset>", ""]
    write(out, "sitemap.xml", "\n".join(lines))
    write(out, "robots.txt", "User-agent: *\nAllow: /\n\nSitemap: %s/sitemap.xml\n" % base)

    # The CV files. Chrome reads the finished pages, so this step comes last.
    if cv:
        print_cv(out, chrome)

    # build.json: what was built. The time is the time of the commit, so that two
    # builds of one commit are equal.
    count = sum(len(names) for _, _, names in os.walk(out)) + 1
    info = {"commit": history.head or "unknown",
            "commit_time": history.head_time.strftime("%Y-%m-%dT%H:%M:%SZ") if history.head_time else None,
            "base_url": base,
            "cv": [CV_FILES[lang] for lang in LANGS] if cv else [],
            "home": {"selected": [e["id"] for e in selected], "newest": [e["id"] for e in newest]},
            "data": {"structured": [i["id"] for i in datasets["items"]
                                    if i["type"] != "Link" and i.get("licence")],
                     "cards_only": [i["id"] for i in datasets["items"]
                                    if i["type"] == "Link" or not i.get("licence")]},
            "counts": {"pages": len(indexable), "publications": len(entries), "files": count}}
    write(out, MARKER, json.dumps(info, indent=2) + "\n")
    return info, history


def main(argv=None):
    ap = argparse.ArgumentParser(description="Builds the published site. See scripts/README.md.")
    ap.add_argument("--out", default="_site", help="the folder to write (default: _site)")
    ap.add_argument("--root", default=ROOT, help="the folder of the repository (default: the folder above scripts/)")
    ap.add_argument("--base-url", help="the address of the site, in place of base_url of %s" % SETTINGS)
    ap.add_argument("--cv", action="store_true",
                    help="print the three profile pages to cv/*.pdf with Chrome, and write the button "
                         "'Download CV (PDF)' into them")
    args = ap.parse_args(argv)
    out = args.out if os.path.isabs(args.out) else os.path.join(os.getcwd(), args.out)
    try:
        info, history = build(os.path.abspath(args.root), out, args.base_url, args.cv)
    except Stop as exc:
        print("build.py stopped: %s" % exc)
        return 1
    print("build.py: %s written: %d pages for search engines, %d publications, %d files, commit %s"
          % (args.out, info["counts"]["pages"], info["counts"]["publications"], info["counts"]["files"],
             info["commit"][:7]))
    print("build.py: home pages: %d selected and %d newest publications. CV files: %s"
          % (len(info["home"]["selected"]), len(info["home"]["newest"]),
             ", ".join(info["cv"]) if info["cv"] else "not printed (run with --cv)"))
    if history.shallow:
        print("Note: this clone has only a part of the history, so the dates of the sitemap can be too new. "
              "A full clone gives the right dates.")
    if not history.head:
        print("Note: the folder is not a git clone, so the sitemap has no dates and build.json has no commit.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
