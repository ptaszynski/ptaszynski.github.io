#!/usr/bin/env python3
"""Data that the site takes from open services. Standard library only.

Part "citations": how often other works cite each publication of the list.
The source in use is the Google Scholar profile of the owner of the site, read
from the profile page that the owner saves in a browser. The readers of OpenAlex
and Semantic Scholar are kept for a later use and are switched off in the map.

    python3 scripts/fetch_data.py citations --mode import --scholar-page FILE
        reads the saved profile page and writes scripts/scholar_profile.json

    python3 scripts/fetch_data.py citations --mode report
        reads the sources of the map, prints matches, near matches and
        coverage, and changes no file of the site
    python3 scripts/fetch_data.py citations --mode update
        adds new automatic rows to scripts/citation_map.json and writes
        assets/citations.json
    python3 scripts/fetch_data.py citations --mode selftest
        tests the rules, the reading of a saved page, and an update on the
        stored profile

Options: --report FOLDER writes the report as citations_report.md and .json,
--map FILE and --out FILE name other files than the two of the site,
--date YYYY-MM-DD sets the date of an import, --sources NAMES reads only these
sources (report mode). For OpenAlex and Semantic Scholar, --fixtures FOLDER
reads saved answers in place of the network, and --save FOLDER stores the
answers of a run.

This program sends no request to Google Scholar. A request to OpenAlex or to
Semantic Scholar contains only public identifiers: the ORCID and the Semantic
Scholar author id that the home page prints. It contains no e-mail address.
A key is optional. The program reads it from the environment (OPENALEX_API_KEY,
S2_API_KEY) and never prints it. See scripts/README.md, part "Citation counts".
"""

import argparse
import datetime
import difflib
import json
import os
import re
import shutil
import sys
import tempfile
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUBLICATIONS = "assets/publications.json"
CITATIONS = "assets/citations.json"
MAP = "scripts/citation_map.json"
FIXTURES = "scripts/fixtures"
HOME_PAGE = "index.html"

CLIENT = "site-citation-counts/1.0"
SCHOLAR_PROFILE = "scripts/scholar_profile.json"
SOURCES = ("scholar", "openalex", "s2")
SOURCE_NAMES = {"scholar": "Google Scholar", "openalex": "OpenAlex", "s2": "Semantic Scholar"}
ID_FORMS = {"scholar": r"[\w-]{6,40}", "openalex": r"W\d+", "s2": r"[0-9a-f]{40}"}
URL_STARTS = {"scholar": "https://scholar.google.com/citations?view_op=view_citation&",
              "openalex": "https://openalex.org/W", "s2": "https://www.semanticscholar.org/paper/"}
KEY_VARIABLES = {"openalex": "OPENALEX_API_KEY", "s2": "S2_API_KEY"}

# OpenAlex lists the works of the ORCID in these ranges of years.
YEAR_RANGES = (("to2012", "<2013"), ("2013to2019", "2013-2019"), ("from2020", ">2019"))
OPENALEX_FIELDS = "id,doi,title,publication_year,cited_by_count,authorships,primary_location"
S2_FIELDS = "paperId,title,year,externalIds,citationCount,venue,authors"
S2_PAGE = 500

# A source that no longer returns more than this share of its mapped works has failed.
MAX_LOSS = 0.10
# A title shorter than this (after normalisation) is never matched by title alone.
MIN_TITLE = 12
NEAR_RATIO = 0.90
PAUSES = (5, 15, 45, 120, 300)


class SourceError(Exception):
    """A source did not answer, or answered in a form that the program cannot read."""


# ---- Texts ---------------------------------------------------------------

def norm_title(text):
    """A title without tags, capitals, diacritics, punctuation and spaces."""
    text = re.sub(r"<[^>]+>", "", str(text or ""))
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    # Letters that Unicode does not split into a letter and a mark.
    text = text.lower().translate(str.maketrans({"ł": "l", "ø": "o", "đ": "d", "ß": "ss", "æ": "ae", "œ": "oe"}))
    return "".join(c for c in text if c.isalnum())


def norm_doi(text):
    text = str(text or "").strip().lower()
    text = re.sub(r"^https?://(dx\.)?doi\.org/", "", text)
    return text


def year_of(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def h_index(counts):
    h = 0
    for i, n in enumerate(sorted(counts, reverse=True), 1):
        if n >= i:
            h = i
        else:
            break
    return h


# ---- The identifiers that the home page prints -----------------------------

def public_ids(root):
    with open(os.path.join(root, HOME_PAGE), encoding="utf-8") as fh:
        page = fh.read()
    orcid = re.search(r"https://orcid\.org/(\d{4}-\d{4}-\d{4}-\d{3}[\dX])", page)
    author = re.search(r"https://www\.semanticscholar\.org/author/(?:[^/\"]+/)?(\d+)", page)
    scholar = re.search(r"https://scholar\.google\.com/citations\?[^\"]*", page)
    user = re.search(r"[?&;]user=([\w-]+)", scholar.group(0)) if scholar else None
    if not orcid or not author:
        raise SystemExit("%s does not print the ORCID and the Semantic Scholar author id" % HOME_PAGE)
    return {"orcid": orcid.group(1), "s2_author": author.group(1),
            "scholar": scholar.group(0).replace("&amp;", "&") if scholar else "",
            "scholar_user": user.group(1) if user else ""}


# ---- Requests --------------------------------------------------------------

class Fetcher:
    """Reads an answer from the network or from a folder of saved answers."""

    def __init__(self, fixtures=None, save=None):
        self.fixtures = fixtures
        self.save = save
        self.requests = 0
        if save:
            os.makedirs(save, exist_ok=True)

    def get(self, name, url, source, slim):
        if self.fixtures:
            path = os.path.join(self.fixtures, name + ".json")
            if not os.path.isfile(path):
                raise SourceError("%s: the saved answer %s.json is missing" % (SOURCE_NAMES[source], name))
            with open(path, encoding="utf-8") as fh:
                return json.load(fh)
        data = slim(self._request(url, source))
        if self.save:
            with open(os.path.join(self.save, name + ".json"), "w", encoding="utf-8") as fh:
                json.dump(data, fh, ensure_ascii=False, indent=1, sort_keys=True)
                fh.write("\n")
        return data

    def _request(self, url, source):
        headers = {"User-Agent": CLIENT, "Accept": "application/json"}
        key = os.environ.get(KEY_VARIABLES[source], "").strip()
        if key and source == "openalex":
            url += ("&" if "?" in url else "?") + "api_key=" + urllib.parse.quote(key)
        if key and source == "s2":
            headers["x-api-key"] = key
        last = ""
        for pause in PAUSES + (None,):
            self.requests += 1
            try:
                request = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(request, timeout=60) as answer:
                    return json.loads(answer.read().decode("utf-8"))
            except urllib.error.HTTPError as error:
                body = error.read(300).decode("utf-8", "replace").replace("\n", " ")
                last = "HTTP %s %s" % (error.code, body)
                # A full pool or a fault of the server: wait and ask again.
                if error.code not in (429, 500, 502, 503, 504) or "budget" in body.lower():
                    break
            except (urllib.error.URLError, OSError, ValueError) as error:
                last = "%s: %s" % (type(error).__name__, error)
            if pause is None:
                break
            time.sleep(pause)
        if key:
            last = last.replace(key, "(key)")
        raise SourceError("%s did not answer: %s" % (SOURCE_NAMES[source], last))


def slim_openalex_works(data):
    works = []
    for w in data.get("results") or []:
        works.append({
            "id": w.get("id"), "doi": w.get("doi"), "title": w.get("title"),
            "publication_year": w.get("publication_year"), "cited_by_count": w.get("cited_by_count"),
            "authorships": [{"author": {"display_name": ((a or {}).get("author") or {}).get("display_name")}}
                            for a in (w.get("authorships") or [])],
            "primary_location": {"source": {"display_name": (((w.get("primary_location") or {}).get("source")
                                                              or {}).get("display_name"))}},
        })
    meta = data.get("meta") or {}
    return {"meta": {"count": meta.get("count"), "next_cursor": meta.get("next_cursor")}, "results": works}


def slim_openalex_author(data):
    stats = data.get("summary_stats") or {}
    return {"id": data.get("id"), "works_count": data.get("works_count"),
            "cited_by_count": data.get("cited_by_count"), "summary_stats": {"h_index": stats.get("h_index")}}


def slim_s2_papers(data):
    papers = []
    for p in data.get("data") or []:
        ids = p.get("externalIds") or {}
        papers.append({
            "paperId": p.get("paperId"), "title": p.get("title"), "year": p.get("year"),
            "citationCount": p.get("citationCount"), "venue": p.get("venue"),
            "externalIds": {k: ids[k] for k in ("DOI", "ArXiv", "ACL") if ids.get(k)},
            "authors": [{"name": (a or {}).get("name")} for a in (p.get("authors") or [])],
        })
    out = {"offset": data.get("offset"), "data": papers}
    if data.get("next") is not None:
        out["next"] = data["next"]
    return out


def slim_s2_author(data):
    return {k: data.get(k) for k in ("authorId", "paperCount", "citationCount", "hIndex")}


def read_openalex(fetcher, ids):
    """All works of the ORCID at OpenAlex, as a list of plain records, and the numbers of the author."""
    works = {}
    for label, years in YEAR_RANGES:
        cursor, page = "*", 1
        while cursor:
            url = ("https://api.openalex.org/works?filter=author.orcid:%s,publication_year:%s"
                   "&select=%s&per-page=200&cursor=%s"
                   % (ids["orcid"], urllib.parse.quote(years), OPENALEX_FIELDS, urllib.parse.quote(cursor)))
            data = fetcher.get("openalex_works_%s_%d" % (label, page), url, "openalex", slim_openalex_works)
            results = data.get("results") or []
            for w in results:
                wid = str(w.get("id") or "").rsplit("/", 1)[-1]
                if not re.fullmatch(r"W\d+", wid):
                    continue
                works[wid] = {
                    "id": wid, "doi": norm_doi(w.get("doi")), "title": w.get("title") or "",
                    "year": year_of(w.get("publication_year")), "n": int(w.get("cited_by_count") or 0),
                    "authors": [a["author"]["display_name"] for a in w.get("authorships") or []
                                if (a.get("author") or {}).get("display_name")],
                    "venue": ((w.get("primary_location") or {}).get("source") or {}).get("display_name") or "",
                    "url": "https://openalex.org/" + wid,
                }
            cursor = (data.get("meta") or {}).get("next_cursor") if results else None
            page += 1
            if page > 50:
                raise SourceError("OpenAlex: the list of works does not end")
    try:
        a = fetcher.get("openalex_author", "https://api.openalex.org/authors/orcid:%s" % ids["orcid"],
                        "openalex", slim_openalex_author)
        author = {"works": a.get("works_count"), "citations": a.get("cited_by_count"),
                  "h_index": (a.get("summary_stats") or {}).get("h_index")}
    except SourceError:
        author = {}
    return works, author


def read_s2(fetcher, ids):
    """All papers of the author id at Semantic Scholar, and the numbers of the author."""
    works = {}
    offset = 0
    while offset is not None:
        url = ("https://api.semanticscholar.org/graph/v1/author/%s/papers?fields=%s&limit=%d&offset=%d"
               % (ids["s2_author"], S2_FIELDS, S2_PAGE, offset))
        data = fetcher.get("s2_papers_%d" % offset, url, "s2", slim_s2_papers)
        for p in data.get("data") or []:
            pid = str(p.get("paperId") or "")
            if not re.fullmatch(r"[0-9a-f]{40}", pid):
                continue
            works[pid] = {
                "id": pid, "doi": norm_doi((p.get("externalIds") or {}).get("DOI")), "title": p.get("title") or "",
                "year": year_of(p.get("year")), "n": int(p.get("citationCount") or 0),
                "authors": [a["name"] for a in p.get("authors") or [] if a.get("name")],
                "venue": p.get("venue") or "",
                "url": "https://www.semanticscholar.org/paper/" + pid,
            }
        offset = data.get("next")
        if offset is not None and offset > 20000:
            raise SourceError("Semantic Scholar: the list of papers does not end")
    try:
        a = fetcher.get("s2_author", "https://api.semanticscholar.org/graph/v1/author/%s"
                        "?fields=paperCount,citationCount,hIndex" % ids["s2_author"], "s2", slim_s2_author)
        author = {"works": a.get("paperCount"), "citations": a.get("citationCount"), "h_index": a.get("hIndex")}
    except SourceError:
        author = {}
    return works, author


# ---- Google Scholar: the profile page that the owner saves in a browser -----
# Google Scholar has no interface for programs, and it refuses requests from
# the network of GitHub. Its robots file forbids a program to page through the
# list of a profile. So the owner of the profile opens the page in a browser,
# shows the whole list, and saves the page. The command "import" reads that
# file and stores the public part (titles, years, counts, totals) as
# scripts/scholar_profile.json. The saved page itself is never stored in the
# repository, because it contains the addresses of the signed-in account.

def text_of(markup):
    import html as html_module
    return re.sub(r"\s+", " ", html_module.unescape(re.sub(r"<[^>]+>", "", markup))).strip()


def parse_scholar_page(page, user):
    """The public data of a saved profile page. Raises SourceError when the page is not complete."""
    saved = re.search(r"saved from url=\(\d+\)(\S+)", page)
    if f"user={user}" not in (saved.group(1) if saved else page[:200000]):
        raise SourceError("the saved page is not the profile %s that the home page links" % user)
    articles = []
    for row in re.findall(r'<tr class="gsc_a_tr">(.*?)</tr>', page, flags=re.S):
        link = re.search(r'citation_for_view=([\w-]+):([\w-]+)"[^>]*class="gsc_a_at">(.*?)</a>', row, flags=re.S)
        if not link or link.group(1) != user:
            continue
        gray = re.findall(r'<div class="gs_gray">(.*?)</div>', row, flags=re.S)
        count = re.search(r'class="gsc_a_ac[^"]*">(\d*)</a>', row)
        year = re.search(r'class="gsc_a_h[^"]*">(\d*)</span>', row)
        articles.append({"id": link.group(2), "title": text_of(link.group(3)),
                         "authors": text_of(gray[0]) if gray else "",
                         "venue": text_of(gray[1]) if len(gray) > 1 else "",
                         "year": int(year.group(1)) if year and year.group(1) else None,
                         "n": int(count.group(1)) if count and count.group(1) else 0})
    shown = re.search(r'id="gsc_a_nn"[^>]*>[^<]*?(\d+)\s*[–-]\s*(\d+)<', page)
    more = re.search(r'<button[^>]*id="gsc_bpf_more"[^>]*>', page)
    if not articles:
        raise SourceError("the saved page contains no article")
    if not shown or int(shown.group(2)) != len(articles):
        raise SourceError("the saved page states another number of articles than it contains")
    if not more or "disabled" not in more.group(0):
        raise SourceError("the saved page does not show the whole list: press 'Show more' until the button "
                          "turns grey, and save the page as 'Webpage, Complete'")
    numbers = [int(n) for n in re.findall(r'class="gsc_rsb_std">(\d+)<', page)]
    if len(numbers) < 6:
        raise SourceError("the saved page does not contain the table of the totals")
    if sum(a["n"] for a in articles) < 0.8 * numbers[0]:
        raise SourceError("the counts of the articles are far below the total of the profile")
    return {"user": user, "articles": articles,
            "totals": {"citations": numbers[0], "h_index": numbers[2], "i10_index": numbers[4]}}


def scholar_url(user, ident):
    return ("https://scholar.google.com/citations?view_op=view_citation&hl=en&user=%s&citation_for_view=%s:%s"
            % (user, user, ident))


def read_scholar(fetcher, ids, root=ROOT):
    path = os.path.join(fetcher.fixtures, "scholar_profile.json") if fetcher.fixtures \
        else os.path.join(root, SCHOLAR_PROFILE)
    if not os.path.isfile(path):
        raise SourceError("Google Scholar: %s is missing. Save the profile page and run the mode import"
                          % SCHOLAR_PROFILE)
    with open(path, encoding="utf-8") as fh:
        profile = json.load(fh)
    works = {}
    for a in profile.get("articles") or []:
        works[a["id"]] = {"id": a["id"], "doi": "", "title": a.get("title") or "", "year": year_of(a.get("year")),
                          "n": int(a.get("n") or 0), "authors": [a.get("authors") or ""],
                          "venue": a.get("venue") or "", "url": scholar_url(profile.get("user"), a["id"])}
    totals = profile.get("totals") or {}
    author = {"works": len(works), "citations": totals.get("citations"), "h_index": totals.get("h_index"),
              "i10_index": totals.get("i10_index"), "date": profile.get("date")}
    return works, author


def run_import(args):
    ids = public_ids(args.root)
    if not args.scholar_page:
        raise SystemExit("The mode import needs --scholar-page FILE.")
    with open(args.scholar_page, encoding="utf-8", errors="replace") as fh:
        page = fh.read()
    try:
        profile = parse_scholar_page(page, ids["scholar_user"])
    except SourceError as error:
        print("ERROR: %s" % error, file=sys.stderr)
        return 1
    date = args.date or datetime.date.fromtimestamp(os.path.getmtime(args.scholar_page)).isoformat()
    out = {"_comment": "The public data of the Google Scholar profile of the owner of the site, read from the "
                       "profile page that the owner saved in a browser. Written by scripts/fetch_data.py "
                       "citations --mode import. See scripts/README.md, part 'Citation counts'.",
           "date": date, "user": profile["user"], "totals": profile["totals"], "articles": profile["articles"]}
    path = os.path.join(args.root, SCHOLAR_PROFILE)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(dump(out))
    print("Written: %s (%d articles, %d citations, h-index %d, i10-index %d, page of %s)"
          % (SCHOLAR_PROFILE, len(out["articles"]), out["totals"]["citations"], out["totals"]["h_index"],
             out["totals"]["i10_index"], date))
    return 0


READERS = {"scholar": read_scholar, "openalex": read_openalex, "s2": read_s2}


# ---- Matching --------------------------------------------------------------

def entry_titles(entry):
    return [t for t in (norm_title(entry.get("title")), norm_title(entry.get("title_alt"))) if t]


def auto_rule(entry, work):
    """'doi', 'title' or '' : the rule under which the work belongs to the entry by itself."""
    edoi, wdoi = norm_doi(entry.get("doi")), norm_doi(work.get("doi"))
    if edoi and wdoi:
        return "doi" if edoi == wdoi else ""
    title = norm_title(work.get("title"))
    if len(title) < MIN_TITLE or title not in entry_titles(entry):
        return ""
    ey, wy = year_of(entry.get("year")), year_of(work.get("year"))
    if wy is None and ey is not None and not wdoi:
        return "title"      # a record without a year (Google Scholar has them): the whole title decides
    if ey is None or wy is None or abs(ey - wy) > 1:
        return ""
    return "title"


def match_source(entries, works, approved):
    """Automatic rows, and the cases for a decision.

    approved: {entry id: [work id, ...]} from the map (rows that Michal approved).
    Returns (rows, cases). rows: {entry id: [(work id, how), ...]}.
    """
    by_doi, by_title = {}, {}
    for e in entries:
        if norm_doi(e.get("doi")):
            by_doi.setdefault(norm_doi(e.get("doi")), []).append(e)
        for t in entry_titles(e):
            by_title.setdefault(t, []).append(e)

    taken = {w for ids in approved.values() for w in ids}
    found = {}          # entry id -> [(work id, how)]
    cases = []
    loose = []          # works without an automatic entry
    for wid in sorted(works):
        if wid in taken:
            continue
        work = works[wid]
        candidates = []
        for e in by_doi.get(work["doi"], []) if work["doi"] else []:
            candidates.append((e, "doi"))
        if not candidates:
            seen = set()
            for e in by_title.get(norm_title(work["title"]), []):
                if e["id"] in seen:
                    continue
                seen.add(e["id"])
                how = auto_rule(e, work)
                if how:
                    candidates.append((e, how))
        if len(candidates) == 1:
            found.setdefault(candidates[0][0]["id"], []).append((wid, candidates[0][1]))
        elif len(candidates) > 1 and all(how == "doi" for _, how in candidates):
            # Two entries with the DOI of the work: a paper that the list shows twice,
            # for example as a conference paper and as a chapter of the proceedings.
            for e, how in candidates:
                found.setdefault(e["id"], []).append((wid, how))
        elif len(candidates) > 1:
            # One title on two entries, for example a journal paper and the conference paper before it.
            # The year of the work decides, and after it the page numbers in the venue of the work.
            same_year = [c for c in candidates if year_of(c[0].get("year")) == work["year"]]
            pages = re.search(r"\b(\d+)\s*[-–]\s*(\d+)\b", work.get("venue") or "")
            same_pages = [c for c in candidates if pages and re.search(
                r"\b%s\s*[-–]\s*%s\b" % pages.groups(), str(c[0].get("venue") or ""))]
            one = same_year if len(same_year) == 1 else same_pages if len(same_pages) == 1 else None
            if one:
                found.setdefault(one[0][0]["id"], []).append((wid, one[0][1]))
            else:
                cases.append({"kind": "two entries", "work": wid, "entries": [e["id"] for e, _ in candidates]})
        else:
            loose.append(wid)

    # An entry with a number of records: the source lists the same paper more than once
    # (Google Scholar does this often). All records are kept, and the counts are added.
    rows = {eid: items for eid, items in found.items()}
    for eid, ids in approved.items():
        ids = [w for w in ids if w in works]
        if not ids:
            continue
        rows.setdefault(eid, [])
        rows[eid] = [(w, "approved") for w in ids] + [r for r in rows[eid] if r[0] not in ids]

    # Near matches: the same title with years further apart or with another DOI, or a similar title.
    titles = [(t, e) for e in entries for t in entry_titles(e)]
    for wid in loose:
        work = works[wid]
        wt = norm_title(work["title"])
        if len(wt) < MIN_TITLE:
            continue
        best = None
        for t, e in titles:
            if t == wt:
                ratio = 1.0
            else:
                if abs(len(t) - len(wt)) > 0.25 * max(len(t), len(wt)):
                    continue
                matcher = difflib.SequenceMatcher(None, t, wt, autojunk=False)
                if matcher.quick_ratio() < NEAR_RATIO:
                    continue
                ratio = matcher.ratio()
                if ratio < NEAR_RATIO:
                    continue
                ey, wy = year_of(e.get("year")), work["year"]
                if ey is not None and wy is not None and abs(ey - wy) > 2:
                    continue
            if best is None or ratio > best[0]:
                best = (ratio, e)
        if best:
            cases.append({"kind": "near", "work": wid, "entry": best[1]["id"], "ratio": round(best[0], 3)})
    return rows, cases


def row_record(work, how):
    record = {"id": work["id"], "how": how, "title": work["title"], "year": work["year"], "doi": work["doi"]}
    if "venue" in work:
        record["venue"] = work["venue"]
    return record


def map_problems(table, entries):
    """Checks every automatic row of the map again. Used by scripts/check_site.py."""
    problems = []
    by_id = {e["id"]: e for e in entries}
    if not isinstance(table, dict) or not isinstance(table.get("entries"), dict):
        return ["%s: the key 'entries' is missing" % MAP]
    if table.get("main") not in SOURCES:
        problems.append("%s: 'main' must be one of %s" % (MAP, ", ".join(SOURCES)))
    if not isinstance(table.get("sources"), list) or not set(table["sources"]) <= set(SOURCES) \
            or table.get("main") not in table.get("sources", []):
        problems.append("%s: 'sources' must list the sources in use, with the main source among them" % MAP)
    owners = {}
    for eid in sorted(table["entries"]):
        entry = by_id.get(eid)
        if entry is None:
            problems.append("%s: %s is not an entry of the list" % (MAP, eid))
            continue
        for source, rows in sorted(table["entries"][eid].items()):
            if source not in SOURCES or not isinstance(rows, list) or not rows:
                problems.append("%s: %s has an unknown source or an empty list (%s)" % (MAP, eid, source))
                continue
            for row in rows:
                where = "%s: %s, %s %s" % (MAP, eid, source, row.get("id"))
                if not re.fullmatch(ID_FORMS[source], str(row.get("id") or "")):
                    problems.append(where + ": the id has the wrong form")
                    continue
                if row.get("how") not in ("doi", "title", "approved"):
                    problems.append(where + ": 'how' must be doi, title or approved")
                    continue
                other = owners.setdefault((source, row["id"]), eid)
                if other != eid and row["how"] == "title":
                    problems.append(where + ": the work is also mapped to %s" % other)
                if row["how"] != "approved" and auto_rule(entry, row) != row["how"]:
                    problems.append(where + ": the rule '%s' does not hold (equal DOI, or equal normalised "
                                            "title with the year at most one apart)" % row["how"])
    return problems


def citations_problems(data, table, entries):
    """The form of assets/citations.json. Used by scripts/check_site.py."""
    problems = []
    ids = {e["id"] for e in entries}
    if not isinstance(data, dict) or not isinstance(data.get("entries"), dict):
        return ["%s: the key 'entries' is missing" % CITATIONS]
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(data.get("date") or "")):
        problems.append("%s: 'date' is not a date" % CITATIONS)
    if data.get("main") not in (data.get("sources") or {}):
        problems.append("%s: the main source has no block in 'sources'" % CITATIONS)
    mapped = (table or {}).get("entries") or {}
    for eid, block in sorted(data["entries"].items()):
        if eid not in ids:
            problems.append("%s: %s is not an entry of the list" % (CITATIONS, eid))
            continue
        for source, value in sorted((block or {}).items()):
            if source not in SOURCES or source not in (mapped.get(eid) or {}):
                problems.append("%s: %s has a count of %s without a row in the map" % (CITATIONS, eid, source))
                continue
            if not isinstance(value.get("n"), int) or value["n"] < 0:
                problems.append("%s: %s, %s: the count is not a whole number" % (CITATIONS, eid, source))
            if not str(value.get("url") or "").startswith(URL_STARTS[source]):
                problems.append("%s: %s, %s: the address is not a record of the source" % (CITATIONS, eid, source))
    return problems


# ---- The run ---------------------------------------------------------------

def load_json(path, default=None):
    if not os.path.isfile(path):
        return default
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def dump(data):
    return json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


def empty_map():
    return {"_comment": "Ties each entry of assets/publications.json to its records at the citation sources. "
                        "Written by scripts/fetch_data.py. A row with how 'doi' or 'title' was matched by rule, "
                        "a row with how 'approved' was approved by hand and is never changed by the program. "
                        "'sources' lists the sources that a run asks, and 'main' is the one whose count the "
                        "page shows first. See scripts/README.md, part 'Citation counts'.",
            "main": "scholar", "sources": ["scholar"], "entries": {}}


def collect(args, table, entries, sources, strict):
    """Reads the sources. Returns {source: (works, author, rows, cases)} and the list of failures."""
    ids = public_ids(args.root)
    fetcher = Fetcher(args.fixtures, args.save)
    results, failures = {}, []
    for source in sources:
        try:
            works, author = (read_scholar(fetcher, ids, args.root) if source == "scholar"
                             else READERS[source](fetcher, ids))
            if not works:
                raise SourceError("%s returned no work" % SOURCE_NAMES[source])
        except SourceError as error:
            failures.append(str(error))
            continue
        old = {eid: [r["id"] for r in block.get(source, [])] for eid, block in table["entries"].items()
               if block.get(source)}
        known = {w for rows in old.values() for w in rows}
        lost = sorted(w for w in known if w not in works)
        if known and len(lost) > MAX_LOSS * len(known):
            failures.append("%s no longer returns %d of its %d mapped works (more than %d%%)"
                            % (SOURCE_NAMES[source], len(lost), len(known), round(MAX_LOSS * 100)))
            if strict:
                continue
        approved = {eid: [r["id"] for r in block.get(source, []) if r.get("how") == "approved"]
                    for eid, block in table["entries"].items()}
        approved = {eid: rows for eid, rows in approved.items() if rows}
        rows, cases = match_source(entries, works, approved)
        # A row of an earlier run stays, also when the rule would no longer find it.
        for eid, block in table["entries"].items():
            if block.get(source) and eid not in rows:
                rows[eid] = [(r["id"], r["how"]) for r in block[source]]
        results[source] = {"works": works, "author": author, "rows": rows, "cases": cases, "lost": lost,
                           "old": {eid: block[source] for eid, block in table["entries"].items()
                                   if block.get(source)}}
    return results, failures, fetcher.requests


def source_numbers(result):
    """Totals over the mapped works of one source. Each work counts once."""
    works, counted = result["works"], {}
    for rows in result["rows"].values():
        for wid, _ in rows:
            if wid in works:
                counted[wid] = works[wid]["n"]
    return {"found": sum(1 for rows in result["rows"].values() if any(w in works for w, _ in rows)),
            "citations": sum(counted.values()), "h_index": h_index(counted.values()),
            "works": len(works)}


def entry_value(result, eid):
    works = result["works"]
    rows = [works[w] for w, _ in result["rows"].get(eid, []) if w in works]
    if not rows:
        return None
    top = max(rows, key=lambda w: (w["n"], w["id"]))
    return {"n": sum(w["n"] for w in rows), "url": top["url"]}


def build_report(entries, results, failures, table, date):
    by_id = {e["id"]: e for e in entries}
    types = []
    for e in entries:
        if e["type"] not in types:
            types.append(e["type"])
    report = {"date": date, "entries": len(entries), "failures": failures, "sources": {}, "types": types}
    lines = ["# Citation counts: coverage report of %s" % date, "",
             "The list has %d entries." % len(entries), ""]
    for failure in failures:
        lines += ["**Failure:** %s" % failure, ""]

    for source in SOURCES:
        if source not in results:
            continue
        r = results[source]
        numbers = source_numbers(r)
        per_type = {t: [0, 0] for t in types}
        for e in entries:
            per_type[e["type"]][1] += 1
            if entry_value(r, e["id"]):
                per_type[e["type"]][0] += 1
        ranked = sorted(((entry_value(r, e["id"])["n"], e["id"]) for e in entries if entry_value(r, e["id"])),
                        key=lambda x: (-x[0], x[1]))
        report["sources"][source] = {
            "numbers": numbers, "author": r["author"], "per_type": per_type,
            "top": ranked[:10], "cases": r["cases"], "lost": r["lost"],
            "rows": {eid: [list(x) for x in rows] for eid, rows in sorted(r["rows"].items())},
            "not_found": [e["id"] for e in entries if not entry_value(r, e["id"])],
        }
        lines += ["## %s" % SOURCE_NAMES[source], "",
                  "- Works that the source lists for the author: %d" % numbers["works"],
                  "- Entries found: %d of %d" % (numbers["found"], len(entries)),
                  "- Citations of the found entries: %d, h-index: %d" % (numbers["citations"], numbers["h_index"]),
                  "- Numbers that the source reports for the author (for comparison): %s"
                  % (json.dumps(r["author"], sort_keys=True) if r["author"] else "not read"), "",
                  "| Type | Found | Entries |", "|---|---|---|"]
        lines += ["| %s | %d | %d |" % (t, per_type[t][0], per_type[t][1]) for t in types]
        lines += ["", "Ten most cited entries:", "", "| Citations | Entry | Year | Title |", "|---|---|---|---|"]
        for n, eid in ranked[:10]:
            lines.append("| %d | %s | %s | %s |" % (n, eid, by_id[eid].get("year"), by_id[eid].get("title")))
        kinds = {}
        for case in r["cases"]:
            kinds[case["kind"]] = kinds.get(case["kind"], 0) + 1
        lines += ["", "Cases for a decision: %s" % (", ".join("%d %s" % (n, k) for k, n in sorted(kinds.items()))
                                                     or "none"), ""]
        for case in r["cases"]:
            if case["kind"] == "near":
                w, e = r["works"][case["work"]], by_id[case["entry"]]
                lines.append("- near (%.2f): %s (%s) \"%s\" and the work %s (%s, cited %d) \"%s\""
                             % (case["ratio"], e["id"], e.get("year"), e.get("title"), w["id"], w["year"],
                                w["n"], w["title"]))
            elif case["kind"] == "two works":
                e = by_id[case["entry"]]
                lines.append("- two works for %s (%s) \"%s\": %s" % (
                    e["id"], e.get("year"), e.get("title"),
                    "; ".join("%s (%s, cited %d, %s)" % (w, r["works"][w]["year"], r["works"][w]["n"],
                                                         r["works"][w]["venue"] or "no venue")
                              for w in case["works"])))
            else:
                w = r["works"][case["work"]]
                lines.append("- two entries for the work %s (%s, cited %d) \"%s\": %s"
                             % (w["id"], w["year"], w["n"], w["title"], ", ".join(case["entries"])))
        lines.append("")

    both = [s for s in SOURCES if s in results]
    if len(both) == 2:
        either = [e["id"] for e in entries if any(entry_value(results[s], e["id"]) for s in both)]
        report["found_in_either"] = len(either)
        lines += ["## Both sources", "", "Entries found in at least one source: %d of %d." % (len(either), len(entries)), ""]
    return report, "\n".join(lines) + "\n"


def merged_map(table, results):
    new = json.loads(json.dumps(table))
    for source, r in results.items():
        for eid, rows in r["rows"].items():
            kept = {row["id"]: row for row in r["old"].get(eid, [])}
            out = []
            for wid, how in rows:
                if wid in kept:
                    out.append(kept[wid])
                elif wid in r["works"]:
                    out.append(row_record(r["works"][wid], how))
            if out:
                new["entries"].setdefault(eid, {})[source] = out
    return new


def build_citations(entries, results, table, date, ids):
    data = {
        "_comment": "Citation counts of the entries of assets/publications.json, written by "
                    "scripts/fetch_data.py. An entry without a record at a source has no count there.",
        "date": date, "main": table["main"], "entries_total": len(entries),
        "scholar": ids.get("scholar", ""), "sources": {}, "entries": {},
    }
    for source in SOURCES:
        if source not in results:
            continue
        numbers = source_numbers(results[source])
        data["sources"][source] = {"name": SOURCE_NAMES[source], "found": numbers["found"],
                                   "citations": numbers["citations"], "h_index": numbers["h_index"],
                                   "author": results[source]["author"]}
        for e in entries:
            value = entry_value(results[source], e["id"])
            if value:
                data["entries"].setdefault(e["id"], {})[source] = value
    return data


def run_citations(args):
    with open(os.path.join(args.root, PUBLICATIONS), encoding="utf-8") as fh:
        entries = [e for e in json.load(fh)["publications"] if isinstance(e, dict) and e.get("id")]
    map_path = args.map or os.path.join(args.root, MAP)
    out_path = args.out or os.path.join(args.root, CITATIONS)
    table = load_json(map_path) or empty_map()
    if args.mode == "import":
        return run_import(args)
    update = args.mode == "update"
    sources = [s for s in (args.sources.split(",") if args.sources else table["sources"]) if s in SOURCES]
    date = datetime.date.today().isoformat()
    if args.fixtures:
        date = (load_json(os.path.join(args.fixtures, "meta.json")) or {}).get("date", date)

    results, failures, requests = collect(args, table, entries, sources, strict=update)
    if args.save:
        with open(os.path.join(args.save, "meta.json"), "w", encoding="utf-8") as fh:
            fh.write(dump({"date": date}))
    main = results.get(table["main"])
    if main and main["author"].get("date"):
        date = main["author"]["date"]          # the day on which the profile page was saved
    report, text = build_report(entries, results, failures, table, date)
    if args.report:
        os.makedirs(args.report, exist_ok=True)
        with open(os.path.join(args.report, "citations_report.md"), "w", encoding="utf-8") as fh:
            fh.write(text)
        with open(os.path.join(args.report, "citations_report.json"), "w", encoding="utf-8") as fh:
            fh.write(dump(report))
    if not args.quiet:
        sys.stdout.write(text)
    print("Requests sent: %d." % requests)

    if not update:
        return 0
    if failures:
        for failure in failures:
            print("ERROR: " + failure, file=sys.stderr)
        print("No file was changed. The counts of the last run stay.", file=sys.stderr)
        return 1
    new_map = merged_map(table, results)
    data = build_citations(entries, results, new_map, date, public_ids(args.root))
    problems = map_problems(new_map, entries) + citations_problems(data, new_map, entries)
    if problems:
        for problem in problems:
            print("ERROR: " + problem, file=sys.stderr)
        print("No file was changed.", file=sys.stderr)
        return 1
    for path, content in ((map_path, dump(new_map)), (out_path, dump(data))):
        old = None
        if os.path.isfile(path):
            with open(path, encoding="utf-8") as fh:
                old = fh.read()
        if old != content:
            with open(path + ".tmp", "w", encoding="utf-8") as fh:
                fh.write(content)
            os.replace(path + ".tmp", path)
            print("Written: %s" % os.path.relpath(path, args.root))
    return 0


# ---- Self test -------------------------------------------------------------

def selftest(args):
    """The rules of the acceptance list, against the saved answers."""
    failed = []
    holder = tempfile.TemporaryDirectory()
    fixtures = args.fixtures
    if not fixtures:
        # The saved answers: the stored profile of Google Scholar, and the files of scripts/fixtures/.
        fixtures = os.path.join(holder.name, "fixtures")
        if os.path.isdir(os.path.join(args.root, FIXTURES)):
            shutil.copytree(os.path.join(args.root, FIXTURES), fixtures)
        else:
            os.makedirs(fixtures)
        if os.path.isfile(os.path.join(args.root, SCHOLAR_PROFILE)):
            shutil.copy(os.path.join(args.root, SCHOLAR_PROFILE), fixtures)

    def check(name, ok):
        print("%s  %s" % ("ok  " if ok else "FAIL", name))
        if not ok:
            failed.append(name)

    def run(folder, out, table):
        options = argparse.Namespace(root=args.root, mode="update", fixtures=folder, save=None, report=None,
                                     map=table, out=out, sources=None, quiet=True)
        stderr, sys.stderr = sys.stderr, open(os.devnull, "w")
        stdout, sys.stdout = sys.stdout, open(os.devnull, "w")
        try:
            return run_citations(options)
        finally:
            sys.stderr.close()
            sys.stdout.close()
            sys.stderr, sys.stdout = stderr, stdout

    check("norm_title folds capitals, diacritics, tags and punctuation",
          norm_title("<i>Żółw</i>: A Study—of  X") == "zolwastudyofx")
    check("h-index", h_index([10, 8, 5, 4, 3]) == 4 and h_index([]) == 0 and h_index([0, 0]) == 0)
    entry = {"id": "p1", "title": "A Long Enough Title Here", "year": 2020}
    check("equal title, one year apart: automatic",
          auto_rule(entry, {"title": "a long enough title here.", "year": 2021, "doi": ""}) == "title")
    check("equal title, two years apart: not automatic",
          auto_rule(entry, {"title": "A Long Enough Title Here", "year": 2022, "doi": ""}) == "")
    check("different DOIs: not automatic, even with an equal title",
          auto_rule(dict(entry, doi="10.1/a"), {"title": entry["title"], "year": 2020, "doi": "10.1/b"}) == "")
    check("equal DOI: automatic", auto_rule(dict(entry, doi="10.1/A"),
                                            {"title": "Other", "year": 1999, "doi": "https://doi.org/10.1/a"}) == "doi")

    with tempfile.TemporaryDirectory() as tmp:
        table = os.path.join(tmp, "map.json")
        out = os.path.join(tmp, "citations.json")
        real_map = os.path.join(args.root, MAP)
        if os.path.isfile(real_map):
            shutil.copy(real_map, table)
        first = run(fixtures, out, table)
        one = open(out, encoding="utf-8").read() if os.path.isfile(out) else ""
        one_map = open(table, encoding="utf-8").read() if os.path.isfile(table) else ""
        second = run(fixtures, out, table)
        two = open(out, encoding="utf-8").read() if os.path.isfile(out) else ""
        two_map = open(table, encoding="utf-8").read() if os.path.isfile(table) else ""
        check("update with the saved answers: exit code 0, twice", first == 0 and second == 0)
        check("update, run twice, writes the same files", bool(one) and one == two and one_map == two_map)
        site_file = os.path.join(args.root, CITATIONS)
        if os.path.isfile(site_file) and not args.fixtures:
            with open(site_file, encoding="utf-8") as fh:
                check("the saved answers give the stored %s" % CITATIONS, fh.read() == one)

        # A source that loses 20% of its mapped works: an error, and no change.
        mapped = json.loads(one_map)["entries"] if one_map else {}
        for source in json.loads(one_map)["sources"] if one_map else []:
            ids = sorted({r["id"] for block in mapped.values() for r in block.get(source, [])})
            drop = set(ids[::5])
            broken = os.path.join(tmp, "broken_" + source)
            shutil.copytree(fixtures, broken)
            for name in os.listdir(broken):
                path = os.path.join(broken, name)
                data = json.load(open(path, encoding="utf-8"))
                if source == "openalex" and name.startswith("openalex_works"):
                    data["results"] = [w for w in data["results"] if w["id"].rsplit("/", 1)[-1] not in drop]
                elif source == "s2" and name.startswith("s2_papers"):
                    data["data"] = [p for p in data["data"] if p["paperId"] not in drop]
                elif source == "scholar" and name == "scholar_profile.json":
                    data["articles"] = [a for a in data["articles"] if a["id"] not in drop]
                else:
                    continue
                with open(path, "w", encoding="utf-8") as fh:
                    json.dump(data, fh)
            code = run(broken, out, table)
            same = open(out, encoding="utf-8").read() == one and open(table, encoding="utf-8").read() == one_map
            check("%s without 20%% of its works: error, and no file changed" % SOURCE_NAMES[source],
                  code != 0 and same and len(drop) > MAX_LOSS * len(ids))
    page = ('<!-- saved from url=(0060)https://scholar.google.com/citations?hl=en&user=U1 -->'
            '<td class="gsc_rsb_std">9</td><td class="gsc_rsb_std">9</td><td class="gsc_rsb_std">1</td>'
            '<td class="gsc_rsb_std">1</td><td class="gsc_rsb_std">0</td><td class="gsc_rsb_std">0</td>'
            '<tr class="gsc_a_tr"><td><a href="x?user=U1&amp;citation_for_view=U1:abcdef" class="gsc_a_at">A &amp; B'
            '</a><div class="gs_gray">X Y</div><div class="gs_gray">Venue<span>, 2020</span></div></td>'
            '<td><a class="gsc_a_ac gs_ibl">9</a></td><td><span class="gsc_a_h gsc_a_hc gs_ibl">2020</span></td></tr>'
            '<span id="gsc_a_nn">Articles 1\u20131</span>%s')
    done = '<button type="button" id="gsc_bpf_more" class="b" disabled="">'
    try:
        parsed = parse_scholar_page(page % done, "U1")
    except SourceError:
        parsed = None
    check("a complete saved profile page is read", bool(parsed) and parsed["articles"] == [
        {"id": "abcdef", "title": "A & B", "authors": "X Y", "venue": "Venue, 2020", "year": 2020, "n": 9}]
          and parsed["totals"] == {"citations": 9, "h_index": 1, "i10_index": 0})
    for name, text, user in (("a page with the button 'Show more' still active is refused",
                              page % '<button type="button" id="gsc_bpf_more" class="b">', "U1"),
                             ("a page of another profile is refused", page % done, "U2")):
        try:
            parse_scholar_page(text, user)
            check(name, False)
        except SourceError:
            check(name, True)
    holder.cleanup()
    print("RESULT: %s" % ("pass" if not failed else "FAIL (%d)" % len(failed)))
    return 1 if failed else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("part", choices=["citations"])
    parser.add_argument("--mode", choices=["report", "update", "import", "selftest"], default="report")
    parser.add_argument("--scholar-page", help="mode import: the saved Google Scholar profile page")
    parser.add_argument("--date", help="mode import: the day on which the page was saved (default: the date of the file)")
    parser.add_argument("--fixtures", help="folder with saved answers, read in place of the network")
    parser.add_argument("--save", help="folder that receives the answers of the run")
    parser.add_argument("--report", help="folder that receives citations_report.md and citations_report.json")
    parser.add_argument("--map", help="another map file than scripts/citation_map.json")
    parser.add_argument("--out", help="another output file than assets/citations.json")
    parser.add_argument("--sources", help="report mode: ask only these sources (openalex,s2)")
    parser.add_argument("--quiet", action="store_true", help="do not print the report")
    parser.add_argument("--root", default=ROOT, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.mode == "selftest":
        return selftest(args)
    return run_citations(args)


if __name__ == "__main__":
    sys.exit(main())
