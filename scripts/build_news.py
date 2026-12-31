#!/usr/bin/env python3
"""Writes the news of the site from assets/news.json.

The script writes feed.xml (with the address of the site from assets/site.json)
and the list of news in index.html, ja/index.html
and pl/index.html (the part between <ul class="news-list"> and </ul>). The
lists in the pages are what a visitor without JavaScript and a search engine
see. With JavaScript, assets/site.js builds the same list from the same file.

Usage:
    python3 scripts/build_news.py           writes the four files
    python3 scripts/build_news.py --check   changes nothing; exit code 1 if a file differs

Python 3.9 or later, no extra package.
"""
import datetime
import json
import os
import re
import sys
from email.utils import format_datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = "assets/news.json"
SETTINGS = "assets/site.json"
PAGES = {"en": "index.html", "ja": "ja/index.html", "pl": "pl/index.html"}
MONTHS = {
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    "pl": ["styczeń", "luty", "marzec", "kwiecień", "maj", "czerwiec", "lipiec", "sierpień",
           "wrzesień", "październik", "listopad", "grudzień"],
}
LIST = re.compile(r'(<ul class="news-list">)(.*?)(\n\t\t</ul>)', re.S)


def read_items(root=ROOT):
    with open(os.path.join(root, SOURCE), encoding="utf-8") as fh:
        items = json.load(fh)["items"]
    seen = set()
    for item in items:
        for key in ("id", "date", "title", "en", "ja", "pl"):
            if not str(item.get(key, "")).strip():
                raise ValueError("news item %r: the field %r is missing or empty" % (item.get("id"), key))
        if not re.fullmatch(r"[a-z0-9-]+", item["id"]):
            raise ValueError("news item %r: an id has small letters, digits and hyphens only" % item["id"])
        if item["id"] in seen:
            raise ValueError("news item %r: the id is used twice" % item["id"])
        seen.add(item["id"])
        if not re.fullmatch(r"\d{4}(-(0[1-9]|1[0-2]))?", item["date"]):
            raise ValueError("news item %r: the date must be YYYY-MM or YYYY" % item["id"])
    years = [x["date"][:4] for x in items]
    if years != sorted(years, reverse=True):
        raise ValueError("the news items are not ordered with the newest year first")
    return items


def date_label(date, lang):
    year, month = date[:4], int(date[5:7]) if len(date) > 4 else 0
    if lang == "ja":
        return "%s年%d月" % (year, month) if month else "%s年" % year
    return "%s %s" % (MONTHS[lang][month - 1], year) if month else year


def page_list(items, lang):
    out = []
    for item in items:
        out.append('\n\t\t\t<li id="news-%s">\n\t\t\t\t<time datetime="%s">%s</time>\n\t\t\t\t<p>%s</p>\n\t\t\t</li>'
                   % (item["id"], item["date"], date_label(item["date"], lang), item[lang]))
    return "".join(out)


def xml_text(text):
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def site_address(root=ROOT):
    """The address of the site with a slash at the end, from base_url of assets/site.json."""
    with open(os.path.join(root, SETTINGS), encoding="utf-8") as fh:
        base = str(json.load(fh).get("base_url", "")).strip().rstrip("/")
    if not re.fullmatch(r"https?://[^/\s]+", base):
        raise ValueError("%s: base_url must be an address like https://example.org, without a path" % SETTINGS)
    return base + "/"


def feed(items, site):
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom" xmlns:dc="http://purl.org/dc/elements/1.1/">',
           "\t<channel>",
           "\t\t<title>Michal Ptaszynski — News</title>",
           "\t\t<link>%s</link>" % site,
           '\t\t<atom:link href="%sfeed.xml" rel="self" type="application/rss+xml" />' % site,
           "\t\t<description>Latest news from Michal Ptaszynski — affect analysis, cyberbullying detection, "
           "NLP for low-resource languages.</description>",
           "\t\t<language>en</language>",
           "\t\t<dc:creator>Michal Ptaszynski</dc:creator>",
           "\t\t<copyright>© Michal Ptaszynski</copyright>",
           "\t\t<ttl>1440</ttl>"]
    for item in items:
        if "]]>" in item["en"]:
            raise ValueError("news item %r: the text contains ]]>" % item["id"])
        year, month = int(item["date"][:4]), int(item["date"][5:7]) if len(item["date"]) > 4 else 1
        when = datetime.datetime(year, month, 1, tzinfo=datetime.timezone.utc)
        out += ["",
                "\t\t<item>",
                "\t\t\t<title>%s</title>" % xml_text(item["title"]),
                "\t\t\t<link>%s#news-%s</link>" % (site, item["id"]),
                '\t\t\t<guid isPermaLink="false">ptaszynski-news-%s</guid>' % item["id"],
                "\t\t\t<pubDate>%s</pubDate>" % format_datetime(when),
                "\t\t\t<description><![CDATA[",
                "\t\t\t\t%s" % item["en"],
                "\t\t\t]]></description>",
                "\t\t</item>"]
    out += ["\t</channel>", "</rss>", ""]
    return "\n".join(out)


def outputs(root=ROOT, site=None):
    """The text that each of the four files should have: {path: text}."""
    items = read_items(root)
    result = {"feed.xml": feed(items, site or site_address(root))}
    for lang, rel in PAGES.items():
        with open(os.path.join(root, rel), encoding="utf-8") as fh:
            text = fh.read()
        if len(LIST.findall(text)) != 1:
            raise ValueError('%s: expected exactly one <ul class="news-list"> that ends with </ul> on its own line' % rel)
        result[rel] = LIST.sub(lambda m: m.group(1) + page_list(items, lang) + m.group(3), text)
    return result


def differences(root=ROOT):
    """The files whose content differs from what the script would write."""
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
                print("%s differs from %s. Run: python3 scripts/build_news.py" % (rel, SOURCE))
            print("news: %s" % ("FAIL" if changed else "pass"))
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
        print("build_news.py: %s" % exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
