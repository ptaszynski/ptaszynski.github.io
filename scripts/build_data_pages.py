#!/usr/bin/env python3
"""Writes the parts of the pages that come from a data file.

  assets/datasets.json   the cards of the sections #datasets and #code of
                         demos.htm, ja/demos.htm and pl/demos.htm
  assets/teaching.json   the list of courses of teaching.htm, ja/teaching.htm
                         and pl/teaching.htm (only when the file exists)

A card shows the text of the data file in the language of the page, the licence
and the DOI of the item, and the line "How to cite" with the entry of
assets/publications.json that the item names. The cards in the pages are what a
visitor and a search engine read. scripts/build.py adds the structured data
(JSON-LD) from the same file when the site is published.

Usage:
    python3 scripts/build_data_pages.py           writes the pages
    python3 scripts/build_data_pages.py --check   changes nothing; exit code 1 if a page differs

Python 3.9 or later, no extra package.
"""
import html
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANGS = ("en", "ja", "pl")
DATASETS = "assets/datasets.json"
PUBLICATIONS = "assets/publications.json"
DEMOS_PAGES = {"en": "demos.htm", "ja": "ja/demos.htm", "pl": "pl/demos.htm"}
TEACHING = "assets/teaching.json"
TEACHING_PAGES = {"en": "teaching.htm", "ja": "ja/teaching.htm", "pl": "pl/teaching.htm"}
PROFILE_PAGES = {"en": "profile.htm", "ja": "ja/profile.htm", "pl": "pl/profile.htm"}
# The list of courses stands between these two lines of a teaching page.
TEACHING_RE = re.compile(r"(\t<!-- data:teaching\b[^>]*-->\n)(.*?)(\t<!-- data:end -->\n)", re.S)
SECTIONS = ("datasets", "code")
ITEM_TYPES = ("Dataset", "SoftwareSourceCode", "Link")
# The pages that exist once for all languages. A link to them from ja/ or pl/ goes one folder up.
SHARED_PAGES = ("publications.htm", "photos.htm")
SHARED_FOLDERS = ("repository/", "papers/", "slides/", "images/", "assets/")
DOI_RE = re.compile(r"10\.\d{4,9}/[^\s\"<>]+")
ID_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
DESCRIPTION_LENGTH = (50, 5000)


def grid_re(section):
    """The grid of cards below the heading of a section, up to the line that closes the grid."""
    return re.compile(r'(<h2 class="demo-section" id="%s">[^\n]*\n\t<div class="demo-grid">\n)(.*?)(\n\t</div>\n)'
                      % section, re.S)


def plain(text):
    """The text of a field without HTML entities, as the structured data needs it."""
    return html.unescape(re.sub(r"<[^>]+>", "", text or "")).strip()


def is_external(href):
    return bool(re.match(r"[a-z][a-z0-9+.-]*:", href, re.I))


def local_href(href, lang):
    """An address of the data file, written for a page of the language."""
    if is_external(href) or lang == "en":
        return href
    if href.startswith(SHARED_FOLDERS) or href.split("?")[0].split("#")[0] in SHARED_PAGES:
        return "../" + href
    return href


def read_publications(root=ROOT):
    with open(os.path.join(root, PUBLICATIONS), encoding="utf-8") as fh:
        return {e["id"]: e for e in json.load(fh)["publications"] if isinstance(e, dict) and e.get("id")}


def dataset_problems(doc, pubs):
    """Everything that is wrong with assets/datasets.json, as a list of sentences."""
    problems = []
    labels = doc.get("labels") or {}
    for key in ("cite", "licence", "entry"):
        for lang in LANGS:
            if not str((labels.get(key) or {}).get(lang, "")).strip():
                problems.append("labels.%s.%s is missing" % (key, lang))
    items = doc.get("items")
    if not isinstance(items, list) or not items:
        return problems + ["the list 'items' is missing or empty"]
    seen = set()
    for item in items:
        name = item.get("id") if isinstance(item, dict) else None
        where = "item %r" % name
        if not isinstance(item, dict) or not isinstance(name, str) or not ID_RE.fullmatch(name):
            problems.append("%s: an id has small letters, digits and hyphens" % where)
            continue
        if name in seen:
            problems.append("%s: the id is used twice" % where)
        seen.add(name)
        if item.get("section") not in SECTIONS:
            problems.append("%s: section must be one of %s" % (where, ", ".join(SECTIONS)))
        kind = item.get("type")
        if kind not in ITEM_TYPES:
            problems.append("%s: type must be one of %s" % (where, ", ".join(ITEM_TYPES)))
        for key in ("name", "kind", "description"):
            for lang in LANGS:
                if not str((item.get(key) or {}).get(lang, "")).strip():
                    problems.append("%s: %s.%s is missing" % (where, key, lang))
        if kind == "Link":
            if not is_external(str(item.get("card_href") or "")):
                problems.append("%s: a card of the type Link needs card_href" % where)
            for lang in LANGS:
                if not str((item.get("card_text") or {}).get(lang, "")).strip():
                    problems.append("%s: card_text.%s is missing" % (where, lang))
            continue
        links = item.get("links")
        if not isinstance(links, list) or not links:
            problems.append("%s: the list 'links' is missing or empty" % where)
        for link in links or []:
            if not isinstance(link, dict) or not str(link.get("href") or "").strip():
                problems.append("%s: a link has no href" % where)
                continue
            for lang in LANGS:
                if not str((link.get("text") or {}).get(lang, "")).strip():
                    problems.append("%s: the link %s has no text in %s" % (where, link["href"], lang))
        if not str(item.get("url") or "").strip():
            problems.append("%s: url is missing" % where)
        creators = item.get("creators")
        if not isinstance(creators, list) or not creators or not all(isinstance(c, str) and c.strip() for c in creators):
            problems.append("%s: creators must be a list of names" % where)
        licence = item.get("licence")
        if licence is not None:
            if not isinstance(licence, dict) or not str(licence.get("name") or "").strip():
                problems.append("%s: licence needs a name" % where)
            elif not re.fullmatch(r"https://[^\s\"<>]+", str(licence.get("url") or "")):
                problems.append("%s: licence.url must be an https address" % where)
        if not str(item.get("licence_source") or "").strip():
            problems.append("%s: licence_source is missing" % where)
        if kind == "Dataset":
            low, high = DESCRIPTION_LENGTH
            for lang in LANGS:
                size = len(plain((item.get("description") or {}).get(lang, "")))
                if not low <= size <= high:
                    problems.append("%s: description.%s has %d characters, and a Dataset needs %d to %d"
                                    % (where, lang, size, low, high))
        for key in ("doi", "concept_doi"):
            value = item.get(key)
            if value is not None and (not isinstance(value, str) or not DOI_RE.fullmatch(value)):
                problems.append("%s: %s must look like 10.1234/abc, without https://doi.org/" % (where, key))
        cite = item.get("cite")
        if cite not in pubs:
            problems.append("%s: cite names %r, which is no entry of %s" % (where, cite, PUBLICATIONS))
        related = item.get("related")
        if not isinstance(related, list) or not related:
            problems.append("%s: related must list at least one entry" % where)
        for pid in related or []:
            if pid not in pubs:
                problems.append("%s: related names %r, which is no entry of %s" % (where, pid, PUBLICATIONS))
        if cite in pubs and cite not in (related or []):
            problems.append("%s: the entry of cite (%s) is missing in related" % (where, cite))
    return problems


def read_datasets(root=ROOT, pubs=None):
    with open(os.path.join(root, DATASETS), encoding="utf-8") as fh:
        doc = json.load(fh)
    problems = dataset_problems(doc, pubs if pubs is not None else read_publications(root))
    if problems:
        raise ValueError("%s: %s" % (DATASETS, "; ".join(problems)))
    return doc


def citation_text(entry):
    """The citation of an entry as plain text: authors, title, venue."""
    return "%s, \u201c%s\u201d. %s." % (entry["authors"].strip(), entry["title"].strip(), entry["venue"].strip().rstrip("."))


def anchor(href, text, lang):
    rel = ' rel="noopener"' if is_external(href) else ""
    return '<a href="%s"%s>%s</a>' % (html.escape(local_href(href, lang), quote=True), rel, text)


def cite_line(item, doc, pubs, lang):
    entry = pubs[item["cite"]]
    labels = doc["labels"]
    parts = ['<strong>%s:</strong> %s, <em>\u201c%s\u201d</em>. %s.'
             % (labels["cite"][lang], html.escape(entry["authors"].strip(), quote=False),
                html.escape(entry["title"].strip(), quote=False),
                html.escape(entry["venue"].strip().rstrip("."), quote=False)),
             anchor("publications.htm?id=%s" % entry["id"], labels["entry"][lang], lang)]
    if entry.get("doi"):
        parts.append(anchor("https://doi.org/" + entry["doi"], "DOI \u2197", lang))
    return '\t\t\t<p class="demo__cite">%s</p>\n' % " ".join(parts)


def meta_line(item, doc, lang):
    parts = []
    if item.get("licence"):
        parts.append('<strong>%s:</strong> %s' % (doc["labels"]["licence"][lang],
                                                    anchor(item["licence"]["url"], html.escape(item["licence"]["name"]), lang)))
    if item.get("doi"):
        parts.append('<strong>DOI:</strong> %s' % anchor("https://doi.org/" + item["doi"], html.escape(item["doi"]), lang))
    return '\t\t\t<p class="demo__cite">%s</p>\n' % " \u00b7 ".join(parts) if parts else ""


def card(item, doc, pubs, lang):
    head = ('\t\t\t<div class="demo__kind">%s</div>\n' % item["kind"][lang])
    desc = '\t\t\t<p class="demo__desc">%s</p>\n' % item["description"][lang]
    if item["type"] == "Link":
        return ('\t\t<a class="demo" id="item-%s" href="%s" rel="noopener">\n%s'
                '\t\t\t<h3 class="demo__title">%s</h3>\n%s'
                '\t\t\t<div class="demo__links"><span>%s</span></div>\n\t\t</a>\n'
                % (item["id"], html.escape(item["card_href"], quote=True), head, item["name"][lang], desc,
                   item["card_text"][lang]))
    title = item["name"][lang]
    if item.get("title_href"):
        title = anchor(item["title_href"], title, lang)
    links = "".join("\t\t\t\t%s\n" % anchor(link["href"], link["text"][lang], lang) for link in item["links"])
    return ('\t\t<div class="demo" id="item-%s">\n%s\t\t\t<h3 class="demo__title">%s</h3>\n%s'
            '\t\t\t<div class="demo__links">\n%s\t\t\t</div>\n%s%s\t\t</div>\n'
            % (item["id"], head, title, desc, links, meta_line(item, doc, lang), cite_line(item, doc, pubs, lang)))


def grid(doc, pubs, section, lang):
    cards = [card(item, doc, pubs, lang) for item in doc["items"] if item["section"] == section]
    return "\n" + "\n".join(cards)


def by_language(value, what, problems, required=LANGS):
    """True when the value is a text in each language."""
    if not isinstance(value, dict) or any(not isinstance(value.get(lang), str) or not value[lang].strip()
                                          for lang in required):
        problems.append("%s must be a text in each of: %s" % (what, ", ".join(required)))
        return False
    return True


def profile_courses(root, lang):
    """The names of the courses in the section "teaching" of the profile page of a language."""
    with open(os.path.join(root, PROFILE_PAGES[lang]), encoding="utf-8") as fh:
        text = fh.read()
    start = text.find('id="teaching"')
    end = text.find("</section>", start)
    return set(re.findall(r"<dd><strong>(.*?)</strong>", text[start:end])) if start >= 0 else set()


def teaching_problems(doc, root=ROOT):
    """What is wrong in assets/teaching.json: a list of sentences, empty when the file is sound."""
    problems = []
    if not isinstance(doc, dict) or not isinstance(doc.get("courses"), list) or not doc["courses"]:
        return ['the file must be an object with a list "courses" of at least one course']
    labels = doc.get("labels") or {}
    for key in ("since", "syllabus"):
        by_language(labels.get(key), 'labels: "%s"' % key, problems)
    for lang in LANGS:
        if isinstance(labels.get("since"), dict) and "%d" not in str(labels["since"].get(lang)):
            problems.append('labels: "since" in %s must contain %%d for the year' % lang)
    syllabus = doc.get("syllabus")
    if syllabus is not None:
        if not isinstance(syllabus, dict) or not str(syllabus.get("url", "")).startswith("https://"):
            problems.append('"syllabus" must have a "url" that starts with https://')
        else:
            by_language(syllabus.get("text"), 'syllabus: "text"', problems)
    seen = set()
    listed = {lang: profile_courses(root, lang) for lang in LANGS}
    for n, course in enumerate(doc["courses"], 1):
        if not isinstance(course, dict):
            problems.append("course %d is not an object" % n)
            continue
        cid = course.get("id")
        what = "course %s" % (cid or n)
        if not isinstance(cid, str) or not ID_RE.fullmatch(cid):
            problems.append('%s: "id" must be lower-case words joined by hyphens' % what)
        elif cid in seen:
            problems.append("%s: the id occurs twice" % what)
        seen.add(cid)
        if not isinstance(course.get("since"), int) or not 1990 <= course["since"] <= 2100:
            problems.append('%s: "since" must be a year' % what)
        by_language(course.get("description"), '%s: "description"' % what, problems)
        if by_language(course.get("name"), '%s: "name"' % what, problems):
            for lang in LANGS:
                if course["name"][lang] not in listed[lang]:
                    problems.append('%s: the name "%s" is not a course of the section "teaching" of %s'
                                    % (what, course["name"][lang], PROFILE_PAGES[lang]))
        if course.get("syllabus") is not None and not str(course["syllabus"]).startswith("https://"):
            problems.append('%s: "syllabus" must start with https://' % what)
    return problems


def read_teaching(root=ROOT):
    """The data file of the teaching pages, or None when the repository has no such file."""
    path = os.path.join(root, TEACHING)
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as fh:
        doc = json.load(fh)
    problems = teaching_problems(doc, root)
    if problems:
        raise ValueError("%s: %s" % (TEACHING, "; ".join(problems)))
    return doc


def course_list(doc, lang):
    lines = ['\t<dl class="course-list">\n']
    for course in doc["courses"]:
        link = ""
        if course.get("syllabus"):
            link = ' <a class="course-list__syllabus" href="%s" rel="noopener">%s \u2197</a>' % (
                html.escape(course["syllabus"], quote=True), doc["labels"]["syllabus"][lang])
        lines.append('\t\t<dt id="course-%s">%s</dt>\n\t\t<dd><strong>%s</strong>%s<br><span class="course-list__details">%s</span></dd>\n'
                     % (course["id"], doc["labels"]["since"][lang] % course["since"], course["name"][lang], link,
                        course["description"][lang]))
    lines.append("\t</dl>\n")
    if doc.get("syllabus"):
        lines.append('\t<p class="course-list__source"><a href="%s" rel="noopener">%s \u2197</a></p>\n'
                     % (html.escape(doc["syllabus"]["url"], quote=True), doc["syllabus"]["text"][lang]))
    return "".join(lines)


def teaching_outputs(root=ROOT):
    """The text that each teaching page should have. Empty when the repository has no data file."""
    doc = read_teaching(root)
    result = {}
    if doc is None:
        return result
    for lang, rel in TEACHING_PAGES.items():
        with open(os.path.join(root, rel), encoding="utf-8") as fh:
            text = fh.read()
        if len(TEACHING_RE.findall(text)) != 1:
            raise ValueError("%s: expected exactly one pair of the lines <!-- data:teaching ... --> and "
                             "<!-- data:end -->" % rel)
        result[rel] = TEACHING_RE.sub(lambda m: m.group(1) + course_list(doc, lang) + m.group(3), text)
    return result


def outputs(root=ROOT):
    """The text that each page should have: {path: text}."""
    result = demos_outputs(root)
    result.update(teaching_outputs(root))
    return result


def demos_outputs(root=ROOT):
    pubs = read_publications(root)
    doc = read_datasets(root, pubs)
    result = {}
    for lang, rel in DEMOS_PAGES.items():
        with open(os.path.join(root, rel), encoding="utf-8") as fh:
            text = fh.read()
        for section in SECTIONS:
            pattern = grid_re(section)
            if len(pattern.findall(text)) != 1:
                raise ValueError('%s: expected exactly one <h2 class="demo-section" id="%s"> followed by '
                                 '<div class="demo-grid">' % (rel, section))
            text = pattern.sub(lambda m: m.group(1) + grid(doc, pubs, section, lang) + m.group(3), text)
        result[rel] = text
    return result


def differences(root=ROOT):
    """The pages whose content differs from what the script would write."""
    out = []
    for rel, text in outputs(root).items():
        try:
            with open(os.path.join(root, rel), encoding="utf-8") as fh:
                same = fh.read() == text
        except OSError:
            same = False
        if not same:
            out.append(rel)
    return out


def main(argv):
    if argv not in ([], ["--check"]):
        print(__doc__)
        return 2
    try:
        if argv:
            changed = differences()
            for rel in changed:
                print("%s differs from its data file. Run: python3 scripts/build_data_pages.py" % rel)
            print("data pages: %s" % ("FAIL" if changed else "pass"))
            return 1 if changed else 0
        for rel, text in outputs().items():
            path = os.path.join(ROOT, rel)
            with open(path, encoding="utf-8") as fh:
                old = fh.read()
            if old != text:
                with open(path, "w", encoding="utf-8", newline="\n") as fh:
                    fh.write(text)
                print("written: %s" % rel)
            else:
                print("unchanged: %s" % rel)
    except (OSError, ValueError, KeyError) as exc:
        print("build_data_pages.py: %s" % exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
