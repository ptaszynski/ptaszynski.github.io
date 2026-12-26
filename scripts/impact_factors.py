#!/usr/bin/env python3
"""The table of journals with their Journal Impact Factors, and its yearly update.

    python3 scripts/impact_factors.py list                 the table
    python3 scripts/impact_factors.py check                the tests that scripts/check_site.py runs
    python3 scripts/impact_factors.py add NAME ...         a new journal without a value
    python3 scripts/impact_factors.py issns                the ISSNs, one per line
    python3 scripts/impact_factors.py strip-venues         remove "(Impact factor X)" from the venues
    python3 scripts/impact_factors.py probe --out DIR      request the pages and report what they print
    python3 scripts/impact_factors.py update               read the new values from the pages
    python3 scripts/impact_factors.py import FILE          an export of the Journal Citation Reports
    python3 scripts/impact_factors.py set NAME ...         enter one value by hand, with its source
    python3 scripts/impact_factors.py selftest             the tests of the rule and of the readers

The table is assets/impact_factors.json. The page publications.htm joins it to
the journal entries through their field "journal", so an update changes the
table alone. Every value has its year, the address of its source and the date
of the check. One function, judge(), holds the rule for a new value, and the
commands update, import and set all call it. See scripts/README.md, part
"Yearly impact factor update".

The script uses only the standard library (Python 3.9 or later).
"""

import argparse
import datetime
import gzip
import html
import json
import os
import re
import sys
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TABLE = "assets/impact_factors.json"
PUBS = "assets/publications.json"
SAMPLES = "scripts/impact_factor_samples.json"

AGENT = "Mozilla/5.0 (compatible; impact-factor-check; +https://ptaszynski.github.io)"
TIMEOUT = 40
MAX_BYTES = 3000000

JOURNAL_KEYS = ("name", "aliases", "issn_print", "issn_online", "publisher", "in_jcr", "jif",
                "jif_year", "source_url", "checked", "page_url", "reader", "note", "history")
IN_JCR = ("yes", "no", "unknown")
VALUE = re.compile(r"\d{1,3}(?:\.\d{1,3})?")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
VENUE_TEXT = re.compile(r"\(\s*impact\s+factor[^)]*\)", re.I)


# ----------------------------------------------------------------- files

def load_json(root, rel):
    with open(os.path.join(root, rel), encoding="utf-8") as handle:
        return json.load(handle)


def save_json(root, rel, data):
    with open(os.path.join(root, rel), "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def find_journal(table, name):
    """The journal with this name or alias (letter case and '&'/'and' ignored), or None."""
    wanted = fold_name(name)
    for journal in table["journals"]:
        if wanted in [fold_name(n) for n in [journal["name"]] + list(journal.get("aliases") or [])]:
            return journal
    return None


def fold_name(name):
    name = re.sub(r"\s*&\s*", " and ", str(name).lower())
    return " ".join(re.sub(r"[^\w\s]", " ", name).split())


def parse_date(text):
    if not DATE.fullmatch(str(text)):
        raise ValueError("a date is written as YYYY-MM-DD: %r" % (text,))
    return datetime.date.fromisoformat(text)


def add_months(day, months):
    index = day.year * 12 + day.month - 1 + months
    year, month = divmod(index, 12)
    month += 1
    last = [31, 29 if year % 4 == 0 and (year % 100 != 0 or year % 400 == 0) else 28,
            31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month - 1]
    return datetime.date(year, month, min(day.day, last))


# ------------------------------------------------------------------ rule

def expected_year(today):
    """The data year of the newest Journal Citation Reports.

    The reports appear in the second half of June with the data of the year
    before. From 15 June on, the expected year is the previous calendar year.
    """
    return today.year - 1 if (today.month, today.day) >= (6, 15) else today.year - 2


def label_problem(label):
    """Why a label is not the Journal Impact Factor, or None."""
    text = " ".join(str(label or "").lower().split())
    if not re.search(r"impact\s*factor|\bjif\b", text):
        return "the label is not 'Impact Factor' or 'JIF'"
    if re.search(r"\b(5|five)[\s-]*(year|yr)", text):
        return "a 5-year value"
    if re.search(r"citescore|cite score|\bsjr\b|\bsnip\b|h-?index|eigenfactor|immediacy|"
                 r"global impact|\bsjif\b|cosmos|index copernicus|scientific journal impact", text):
        return "another metric"
    return None


def judge(journal, reading, today, by_hand=False, batch_changed=0):
    """The rule for a new value. Returns (verdict, reason, year).

    verdict: 'accept' (the value replaces the stored one), 'same' (the reading
    confirms the stored value) or 'reject' (the stored value stays).
    reading: {'label', 'value', 'year' or None, 'source_url'}.
    by_hand: the value was read by a person or a session at its source (set,
    import). Only then a first value is accepted, and a year older than the
    expected one, which keeps the label true for a journal whose source is late.
    batch_changed: how many journals of the same source without a year have a
    changed value in this run.
    """
    problem = label_problem(reading.get("label"))
    if problem:
        return "reject", problem, None
    value = str(reading.get("value") or "").strip()
    if not VALUE.fullmatch(value) or float(value) <= 0:
        return "reject", "the value %r is not a number above 0" % value, None
    if not by_hand and journal.get("in_jcr") == "no":
        return "reject", "the table says that the journal is outside the Journal Citation Reports", None
    expected = expected_year(today)
    old_value, old_year = journal.get("jif"), journal.get("jif_year")
    year = reading.get("year")
    if year is None:
        if by_hand:
            return "reject", "a value entered by hand needs the year that the source prints", None
        if old_value is not None and value == old_value:
            return "same", "the source prints no year and the value is unchanged", old_year
        if batch_changed < 3:
            return "reject", ("the source prints no year, and fewer than three of its journals "
                              "changed in this run"), None
        year = expected
    year = int(year)
    if year > expected:
        return "reject", "the year %d is later than the expected year %d" % (year, expected), None
    if old_value is not None and old_year is not None and year < int(old_year):
        return "reject", "the year %d is older than the stored year %s" % (year, old_year), None
    if old_value is not None and value == old_value and year == old_year:
        return "same", "the reading confirms the stored value", year
    if year < expected and not by_hand:
        return "reject", "the source prints the year %d, expected %d" % (year, expected), None
    if old_value is None:
        if not by_hand:
            return "reject", "a first value needs a check by a person", None
        return "accept", "first value", year
    if not (float(old_value) / 2 <= float(value) <= float(old_value) * 2):
        return "reject", ("the value %s is not between half and twice the stored value %s"
                          % (value, old_value)), None
    return "accept", "new value", year


def apply_reading(journal, reading, year, today):
    """Stores an accepted reading. The replaced value moves into the history."""
    if journal.get("jif") is not None:
        journal.setdefault("history", []).insert(0, {
            "jif": journal["jif"], "jif_year": journal.get("jif_year"),
            "source_url": journal.get("source_url"), "checked": journal.get("checked"),
            "replaced": today.isoformat()})
    journal["jif"] = str(reading["value"]).strip()
    journal["jif_year"] = int(year)
    journal["source_url"] = reading["source_url"]
    journal["checked"] = today.isoformat()


# --------------------------------------------------------------- readers

def page_text(source):
    """The visible text of an HTML page, with single spaces."""
    source = re.sub(r"(?is)<(script|style|noscript|template)\b.*?</\1\s*>", " ", source)
    source = re.sub(r"(?s)<!--.*?-->", " ", source)
    source = re.sub(r"(?s)<[^>]+>", " ", source)
    return " ".join(html.unescape(source).split())


LABEL = r"(?:Journal\s+)?Impact\s+Factor|JIF"
NUMBER = r"\d{1,3}\.\d{1,3}"
YEAR = r"(?:19|20)\d{2}"
FORMS = (
    # "2025 Journal Impact Factor: 6.9", "2025 Impact Factor 6.9"
    re.compile(r"(?P<year>%s)\s+(?P<label>%s)\s*[:=]?\s*(?P<value>%s)(?![\d.])" % (YEAR, LABEL, NUMBER), re.I),
    # "Impact Factor (2025): 6.9", "Impact Factor 2025: 6.9"
    re.compile(r"(?P<label>%s)\s*\(?\s*(?P<year>%s)\s*\)?\s*[:=]\s*(?P<value>%s)(?![\d.])" % (LABEL, YEAR, NUMBER), re.I),
    # "Impact Factor: 2.5 (2024)", "Journal Impact Factor 3.1 (2024)"
    re.compile(r"(?P<label>%s)\s*[:=]?\s*(?P<value>%s)\s*\(\s*(?P<year>%s)\s*\)" % (LABEL, NUMBER, YEAR), re.I),
    # "4.6 (2024) Impact Factor"
    re.compile(r"(?<![\d.])(?P<value>%s)\s*\(\s*(?P<year>%s)\s*\)\s*(?P<label>%s)" % (NUMBER, YEAR, LABEL), re.I),
    # "0.7 2025 Journal Impact Factor (JIF)"
    re.compile(r"(?<![\d.])(?P<value>%s)\s+(?P<year>%s)\s+(?P<label>%s)" % (NUMBER, YEAR, LABEL), re.I),
    # "Impact Factor: 6.9", "Impact Factor 6.9" (no year)
    re.compile(r"(?P<label>%s)\s*[:=]?\s*(?P<value>%s)(?![\d.])(?!\s*\(\s*%s)" % (LABEL, NUMBER, YEAR), re.I),
    # "6.9 Impact Factor" (no year)
    re.compile(r"(?<![\d.(])(?P<value>%s)\s+(?P<label>%s)" % (NUMBER, LABEL), re.I),
)


def find_readings(text):
    """Every impact factor that a text prints: [{'label', 'value', 'year', 'near'}].

    The label carries the words directly before it, so that judge() sees a
    '5-Year Impact Factor' as what it is. A place of the text counts once, in
    the first form that matches it.
    """
    found, taken = [], []
    for form in FORMS:
        for match in form.finditer(text):
            span = match.span()
            if any(span[0] < end and start < span[1] for start, end in taken):
                continue
            taken.append(span)
            start = match.start("label")
            before = text[max(0, start - 14):start]
            year = match.groupdict().get("year")
            found.append({
                "label": (before + match.group("label")).strip(),
                "value": match.group("value"),
                "year": int(year) if year else None,
                "near": text[max(0, span[0] - 60):span[1] + 60],
                "at": span[0]})
    found.sort(key=lambda item: item["at"])
    for item in found:
        del item["at"]
    return found


def choose_reading(readings):
    """The one Journal Impact Factor of a page: (reading, problem).

    Other metrics are left out. Two different values with the newest year are
    a problem, and so is a page that prints no value.
    """
    good = [r for r in readings if not label_problem(r["label"])]
    if not good:
        return None, "the page prints no value with the label 'Impact Factor'"
    with_year = [r for r in good if r["year"] is not None]
    pool = with_year or good
    if with_year:
        newest = max(r["year"] for r in with_year)
        pool = [r for r in with_year if r["year"] == newest]
    values = sorted({r["value"] for r in pool})
    if len(values) > 1:
        return None, "the page prints more than one value: %s" % ", ".join(values)
    return pool[0], None


def read_ieee_access(text):
    """The bibliometrics page of IEEE Access: 'Impact factor of 4.2', and the year in
    'Impact factor = citations in 2025 to articles published in 2023 and 2024'."""
    value = re.search(r"Impact\s+factor\s+of\s+(%s)(?![\d.])" % NUMBER, text, re.I)
    year = re.search(r"Impact\s+factor\s*=\s*citations\s+in\s+(%s)\s+to\s+articles" % YEAR, text, re.I)
    if not value:
        return []
    return [{"label": "Impact factor", "value": value.group(1),
             "year": int(year.group(1)) if year else None,
             "near": text[max(0, value.start() - 60):value.end() + 60]}]


def read_elsevier_shop(text):
    """A journal page of shop.elsevier.com: '5 Year impact factor: 4 Impact factor: 3'.

    The page prints no year, and it prints a value without its last zero
    ('3' for 3.0). The reader writes the value with one decimal, as the
    Journal Citation Reports print it.
    """
    found = []
    for match in re.finditer(r"(?<![\w-])Impact\s+factor:\s*(\d{1,3}(?:\.\d{1,3})?)(?![\d.])", text, re.I):
        before = text[max(0, match.start() - 14):match.start()]
        value = match.group(1) if "." in match.group(1) else match.group(1) + ".0"
        found.append({"label": (before + "Impact factor").strip(), "value": value, "year": None,
                      "near": text[max(0, match.start() - 60):match.end() + 60]})
    return found


# The readers: 'page' reads the usual forms, and a named reader reads one page
# whose form is its own.
READERS = {"page": find_readings, "ieee-access": read_ieee_access, "elsevier-shop": read_elsevier_shop}


def mentions(text, limit=6):
    """The places of a text that name an impact factor, for the report of the probe."""
    return [text[max(0, m.start() - 90):m.end() + 90]
            for m in list(re.finditer(r"impact\s+factor|\bJIF\b", text, re.I))[:limit]]


def fetch(address):
    """(status, final address, text or error) of one request."""
    request = urllib.request.Request(address, headers={
        "User-Agent": AGENT, "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.5",
        "Accept-Language": "en", "Accept-Encoding": "gzip"})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            body = response.read(MAX_BYTES)
            if response.headers.get("Content-Encoding", "").lower() == "gzip":
                body = gzip.decompress(body)
            charset = response.headers.get_content_charset() or "utf-8"
            return response.status, response.geturl(), body.decode(charset, "replace")
    except urllib.error.HTTPError as error:
        return error.code, address, "HTTP %d" % error.code
    except Exception as error:  # a refused connection, a time-out, a broken answer
        return 0, address, "%s: %s" % (type(error).__name__, error)


def read_page(address, fetcher=fetch, reader="page"):
    """One request: {'status', 'final', 'readings', 'reading', 'problem', 'mentions'}."""
    status, final, body = fetcher(address)
    if status != 200:
        return {"status": status, "final": final, "readings": [], "reading": None, "mentions": [],
                "problem": "the host did not answer with the page (%s)" % body[:80]}
    text = page_text(body)
    readings = READERS.get(reader or "page", find_readings)(text)
    reading, problem = choose_reading(readings)
    return {"status": status, "final": final, "readings": readings, "reading": reading,
            "problem": problem, "mentions": mentions(text)}


def host_of(address):
    return re.sub(r"^https?://([^/]+).*$", r"\1", address or "").lower()


# -------------------------------------------------------------- commands

def table_problems(table, today):
    """(failures, warnings) of the table by itself."""
    failures, warnings = [], []
    names = set()
    for journal in table.get("journals", []):
        name = journal.get("name") or "?"
        if set(journal) != set(JOURNAL_KEYS):
            failures.append("%s: the keys differ from the schema (%s)"
                            % (name, ", ".join(sorted(set(journal) ^ set(JOURNAL_KEYS)))))
            continue
        for alias in [name] + list(journal["aliases"]):
            if fold_name(alias) in names:
                failures.append("%s: the name or alias %r stands twice in the table" % (name, alias))
            names.add(fold_name(alias))
        if journal["reader"] is not None and journal["reader"] not in READERS:
            failures.append("%s: the reader %r does not exist" % (name, journal["reader"]))
        if journal["reader"] and not journal["page_url"]:
            failures.append("%s: a reader without a page" % name)
        if journal["in_jcr"] not in IN_JCR:
            failures.append("%s: in_jcr is %r" % (name, journal["in_jcr"]))
        if journal["jif"] is None:
            if journal["jif_year"] is not None:
                failures.append("%s: a year without a value" % name)
        else:
            if not VALUE.fullmatch(str(journal["jif"])):
                failures.append("%s: the value %r is not a number as printed" % (name, journal["jif"]))
            if not isinstance(journal["jif_year"], int):
                failures.append("%s: the value has no year" % name)
            if not re.match(r"https://", str(journal["source_url"] or "")):
                failures.append("%s: the value has no source address" % name)
            if not DATE.fullmatch(str(journal["checked"] or "")):
                failures.append("%s: the value has no date of the check" % name)
            if journal["in_jcr"] != "yes":
                failures.append("%s: a value, but in_jcr is %r" % (name, journal["in_jcr"]))
            if isinstance(journal["jif_year"], int) and journal["jif_year"] < expected_year(today) - 1:
                warnings.append("%s: the shown value is of %d, two editions old"
                                % (name, journal["jif_year"]))
        if journal["in_jcr"] != "no" and not str(journal["note"] or "").strip() and journal["jif"] is None:
            warnings.append("%s: no value and no note with the reason" % name)
        for old in journal["history"]:
            if not (VALUE.fullmatch(str(old.get("jif"))) and isinstance(old.get("jif_year"), int)):
                failures.append("%s: an entry of the history has no value or no year" % name)
    return failures, warnings


def entry_problems(table, entries):
    """(failures, warnings) of the journal entries against the table."""
    failures, warnings = [], []
    for entry in entries:
        ident = entry.get("id", "?")
        if VENUE_TEXT.search(entry.get("venue") or ""):
            failures.append("%s: the venue contains impact factor text" % ident)
        for key in ("jif", "impact_factor", "if"):
            if key in entry:
                failures.append("%s: the entry has a value of its own (%s)" % (ident, key))
        if "journal" in entry and entry.get("type") != "journal":
            failures.append("%s: the field journal on an entry of the type %s" % (ident, entry.get("type")))
        if entry.get("type") != "journal":
            continue
        if not entry.get("journal"):
            warnings.append("%s: a journal entry without the field journal (it shows no label)" % ident)
        else:
            journal = find_journal(table, entry["journal"])
            if journal is None:
                warnings.append("%s: the journal %r is outside the table (it shows no label)"
                                % (ident, entry["journal"]))
            elif journal["name"] != entry["journal"]:
                failures.append("%s: the field journal is %r, the table writes %r"
                                % (ident, entry["journal"], journal["name"]))
    return failures, warnings


def cmd_check(args):
    table = load_json(args.root, TABLE)
    entries = load_json(args.root, PUBS)["publications"]
    failures, warnings = table_problems(table, args.today)
    more_failures, more_warnings = entry_problems(table, entries)
    for line in warnings + more_warnings:
        print("warning: " + line)
    for line in failures + more_failures:
        print("FAIL: " + line)
    shown = sum(1 for j in table["journals"] if j["jif"] is not None)
    print("impact factors: %d journals, %d with a value, %d failures, %d warnings"
          % (len(table["journals"]), shown, len(failures + more_failures), len(warnings + more_warnings)))
    return 1 if failures or more_failures else 0


def cmd_list(args):
    table = load_json(args.root, TABLE)
    entries = load_json(args.root, PUBS)["publications"]
    papers = {}
    for entry in entries:
        if entry.get("journal"):
            papers[entry["journal"]] = papers.get(entry["journal"], 0) + 1
    for journal in table["journals"]:
        value = "%s (%s)" % (journal["jif"], journal["jif_year"]) if journal["jif"] is not None else "-"
        print("%-78s %2d  %-7s  %-12s  %s" % (journal["name"][:78], papers.get(journal["name"], 0),
                                              journal["in_jcr"], value, journal["checked"] or ""))
    return 0


def cmd_issns(args):
    table = load_json(args.root, TABLE)
    for journal in table["journals"]:
        if journal["in_jcr"] == "no" and not args.all:
            continue
        for issn in (journal["issn_print"], journal["issn_online"]):
            if issn:
                print(issn)
    return 0


def cmd_add(args):
    table = load_json(args.root, TABLE)
    if find_journal(table, args.name):
        print("The table already has %r." % args.name)
        return 1
    table["journals"].append({
        "name": args.name, "aliases": list(args.alias or []), "issn_print": args.issn_print,
        "issn_online": args.issn_online, "publisher": args.publisher or "", "in_jcr": "unknown",
        "jif": None, "jif_year": None, "source_url": None, "checked": None,
        "page_url": args.page_url, "reader": None, "note": args.note or "", "history": []})
    table["journals"].sort(key=lambda journal: fold_name(journal["name"]))
    save_json(args.root, TABLE, table)
    print("Added %r without a value. Enter its value with the command set." % args.name)
    return 0


def cmd_set(args):
    table = load_json(args.root, TABLE)
    journal = find_journal(table, args.name)
    if journal is None:
        print("The table has no journal %r. Add it with the command add." % args.name)
        return 1
    if args.in_jcr:
        journal["in_jcr"] = args.in_jcr
    if args.note is not None:
        journal["note"] = args.note
    if args.page_url is not None:
        journal["page_url"] = args.page_url or None
    if args.reader is not None:
        journal["reader"] = args.reader or None
    if args.jif is not None:
        if not (args.year and args.source):
            print("A value needs --year and --source, as the source prints them.")
            return 1
        if not args.source.startswith("https://"):
            print("The source address begins with https://.")
            return 1
        reading = {"label": args.label, "value": args.jif, "year": args.year, "source_url": args.source}
        verdict, reason, year = judge(journal, reading, args.today, by_hand=True)
        if verdict == "reject":
            print("Not accepted for %s: %s." % (journal["name"], reason))
            return 1
        if verdict == "accept":
            apply_reading(journal, reading, year, args.checked or args.today)
            journal["in_jcr"] = "yes"
        else:
            journal["source_url"] = args.source
            journal["checked"] = (args.checked or args.today).isoformat()
        print("%s: %s %s (%d), %s" % (journal["name"], verdict, journal["jif"], journal["jif_year"], reason))
    save_json(args.root, TABLE, table)
    return 0


def cmd_import(args):
    print("The reading of an export of the Journal Citation Reports is not built yet.\n"
          "The columns of an export are read from a real export file, and none has\n"
          "arrived so far. Until then, enter a value with the command set.")
    return 2


def strip_venue(venue):
    """The venue without its '(Impact factor X)' remark."""
    match = VENUE_TEXT.search(venue)
    if not match:
        return venue
    before, after = venue[:match.start()], venue[match.end():].strip()
    if not after:
        return before.rstrip(" ,.;")
    return before.rstrip() + " " + after


def cmd_strip_venues(args):
    data = load_json(args.root, PUBS)
    rows = []
    for entry in data["publications"]:
        venue = entry.get("venue") or ""
        new = strip_venue(venue)
        if new != venue:
            rows.append((entry["id"], venue, new))
            entry["venue"] = new
    if args.save:
        import csv
        with open(args.save, "w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["id", "venue_before", "venue_after"])
            writer.writerows(rows)
    if not args.dry_run:
        with open(os.path.join(args.root, PUBS), "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
    for ident, venue, new in rows:
        print("%s\n  - %s\n  + %s" % (ident, venue, new))
    print("%d venues %s." % (len(rows), "would change" if args.dry_run else "changed"))
    return 0


def probe_targets(args, table):
    if args.addresses:
        targets = []
        with open(args.addresses, encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if line and not line.startswith("#"):
                    name, _, address = line.rpartition("\t")
                    journal = find_journal(table, name)
                    targets.append((name or "?", address, "page"))
                    if journal and journal["reader"] and journal["reader"] != "page":
                        targets.append((name, address, journal["reader"]))
        return targets
    return [(j["name"], j["page_url"], j["reader"] or "page") for j in table["journals"] if j["page_url"]]


def cmd_probe(args):
    """Requests each page once and reports what it prints. Changes no file of the site."""
    table = load_json(args.root, TABLE)
    rows, hosts = [], {}
    for name, address, reader in probe_targets(args, table):
        result = read_page(address, reader=reader)
        reading = result["reading"]
        row = {"journal": name, "address": address, "host": host_of(address),
               "status": result["status"], "final": result["final"],
               "value": reading["value"] if reading else None,
               "year": reading["year"] if reading else None,
               "problem": result["problem"], "reader": reader, "mentions": result["mentions"],
               "readings": [{k: r[k] for k in ("label", "value", "year", "near")}
                            for r in result["readings"][:12]]}
        rows.append(row)
        host = hosts.setdefault(row["host"], {"pages": 0, "answered": 0, "value": 0, "year": 0})
        host["pages"] += 1
        host["answered"] += row["status"] == 200
        host["value"] += row["value"] is not None
        host["year"] += row["year"] is not None
        print("%3s  %-8s %-6s %s" % (row["status"], row["value"] or "-", row["year"] or "-", address))
    os.makedirs(args.out, exist_ok=True)
    report = {"date": args.today.isoformat(), "hosts": hosts, "pages": rows}
    with open(os.path.join(args.out, "impact_factors_probe.json"), "w", encoding="utf-8") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=1)
    lines = ["# Probe of the pages with impact factors, %s" % args.today.isoformat(), "",
             "| Host | Pages | Answered | With a value | With a year |", "|---|---:|---:|---:|---:|"]
    for host in sorted(hosts):
        h = hosts[host]
        lines.append("| %s | %d | %d | %d | %d |" % (host, h["pages"], h["answered"], h["value"], h["year"]))
    lines += ["", "| Journal | Status | Value | Year | Address | Problem |", "|---|---:|---|---|---|---|"]
    for row in rows:
        lines.append("| %s | %s | %s | %s | %s | %s |" % (
            row["journal"], row["status"], row["value"] or "", row["year"] or "", row["address"],
            row["problem"] or ""))
    with open(os.path.join(args.out, "impact_factors_probe.md"), "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")
    return 0


def lock_until(table):
    """The first day on which a run is allowed again, or None when the lock is off."""
    state = table.get("update") or {}
    if not state.get("lock_on") or not state.get("last_run"):
        return None
    return add_months(parse_date(state["last_run"]), int(state.get("lock_months") or 10))


def run_update(table, today, fetcher=fetch, read_all=False, test=False, log=print):
    """Reads the pages and applies the rule to the table in memory.

    Returns the report: {'requests', 'changed', 'confirmed', 'look', 'skipped'}.
    """
    expected = expected_year(today)
    report = {"date": today.isoformat(), "expected_year": expected, "requests": 0,
              "changed": [], "confirmed": [], "look": [], "skipped": []}
    pending = []
    for journal in table["journals"]:
        name = journal["name"]
        if journal["in_jcr"] == "no":
            continue
        if not journal["page_url"] or not journal["reader"]:
            if journal["in_jcr"] == "yes":
                report["look"].append({"journal": name, "reason": "no page that the program can read",
                                       "stored": stored_text(journal)})
            continue
        if journal["jif_year"] == expected and not (read_all or test):
            report["skipped"].append(name)
            continue
        result = read_page(journal["page_url"], fetcher, journal["reader"])
        report["requests"] += 1
        if result["reading"] is None:
            report["look"].append({"journal": name, "reason": result["problem"],
                                   "stored": stored_text(journal), "address": journal["page_url"]})
            continue
        reading = dict(result["reading"], source_url=journal["page_url"])
        pending.append((journal, reading))
        if test and judge(journal, reading, today)[0] == "same":
            break
    # A source without a year counts only when three of its journals changed together.
    changed_by_host = {}
    for journal, reading in pending:
        if reading["year"] is None and journal["jif"] is not None and reading["value"] != journal["jif"]:
            host = host_of(journal["page_url"])
            changed_by_host[host] = changed_by_host.get(host, 0) + 1
    for journal, reading in pending:
        batch = changed_by_host.get(host_of(journal["page_url"]), 0)
        verdict, reason, year = judge(journal, reading, today, batch_changed=batch)
        name = journal["name"]
        if verdict == "accept" and not test:
            before = stored_text(journal)
            apply_reading(journal, reading, year, today)
            report["changed"].append({"journal": name, "before": before, "after": stored_text(journal),
                                      "source": reading["source_url"]})
            log("changed    %s: %s to %s" % (name, before, stored_text(journal)))
        elif verdict == "same":
            journal["checked"] = today.isoformat()
            report["confirmed"].append(name)
            log("confirmed  %s: %s" % (name, stored_text(journal)))
        else:
            if verdict == "accept":
                reason = "a test run changes no value (%s %s)" % (reading["value"], year)
            report["look"].append({"journal": name, "reason": reason, "stored": stored_text(journal),
                                   "read": "%s (%s)" % (reading["value"], reading["year"] or "no year"),
                                   "address": journal["page_url"]})
            log("needs look %s: %s" % (name, reason))
    return report


def stored_text(journal):
    if journal["jif"] is None:
        return "no value"
    return "%s (%s)" % (journal["jif"], journal["jif_year"])


def report_markdown(report, title):
    lines = ["# %s, %s" % (title, report["date"]), "",
             "Expected year of the values: %d. Requests: %d." % (report["expected_year"], report["requests"]), ""]
    lines.append("## Changed values (%d)" % len(report["changed"]))
    lines += ["", "| Journal | Before | Now | Source |", "|---|---|---|---|"] if report["changed"] else [""]
    for row in report["changed"]:
        lines.append("| %s | %s | %s | %s |" % (row["journal"], row["before"], row["after"], row["source"]))
    lines += ["", "## Journals that need a look (%d)" % len(report["look"]), ""]
    if report["look"]:
        lines += ["| Journal | Stored | Read | Reason |", "|---|---|---|---|"]
    for row in report["look"]:
        lines.append("| %s | %s | %s | %s |" % (row["journal"], row["stored"], row.get("read", ""), row["reason"]))
    lines += ["", "Confirmed without a change: %d. Already on the expected year: %d."
              % (len(report["confirmed"]), len(report["skipped"])), ""]
    if report["look"]:
        lines += ["Enter a value that you read at its source with:", "",
                  "    python3 scripts/impact_factors.py set \"NAME\" --jif VALUE --year YEAR --source ADDRESS", ""]
    return "\n".join(lines)


def cmd_update(args):
    table = load_json(args.root, TABLE)
    until = lock_until(table)
    if until and args.today < until and not (args.run_anyway or args.test or args.dry_run):
        print("Locked: the last update ran on %s, and the next one is possible from %s on.\n"
              "Start the run with the box 'run anyway' to update before that day."
              % (table["update"]["last_run"], until.isoformat()))
        return 3
    report = run_update(table, args.today, read_all=args.all, test=args.test)
    if not args.dry_run:
        if not args.test:
            table.setdefault("update", {})["last_run"] = args.today.isoformat()
        if report["changed"] or report["confirmed"] or not args.test:
            save_json(args.root, TABLE, table)
    title = "Impact factors: " + ("test run" if args.test else "dry run" if args.dry_run else "update")
    text = report_markdown(report, title)
    if args.report:
        os.makedirs(args.report, exist_ok=True)
        with open(os.path.join(args.report, "impact_factors_update.json"), "w", encoding="utf-8") as handle:
            json.dump(report, handle, ensure_ascii=False, indent=1)
        with open(os.path.join(args.report, "impact_factors_update.md"), "w", encoding="utf-8") as handle:
            handle.write(text)
    print(text)
    if args.test and not report["confirmed"]:
        print("The test run found no reading that confirms a stored value.")
        return 1
    return 0


# -------------------------------------------------------------- selftest

def cmd_selftest(args):
    failed = []

    def expect(name, got, wanted):
        ok = got == wanted
        print("%s  %s" % ("ok  " if ok else "FAIL", name))
        if not ok:
            failed.append(name)
            print("      got %r, wanted %r" % (got, wanted))

    def journal(jif="4.0", year=2024, in_jcr="yes"):
        return {"name": "J", "aliases": [], "issn_print": None, "issn_online": None, "publisher": "",
                "in_jcr": in_jcr, "jif": jif, "jif_year": year, "source_url": "https://example.org/j",
                "checked": "2025-07-01", "page_url": "https://example.org/j", "reader": "page",
                "note": "", "history": []}

    def reading(value, year, label="Impact Factor"):
        return {"label": label, "value": value, "year": year, "source_url": "https://example.org/j"}

    inside, before = datetime.date(2026, 7, 20), datetime.date(2026, 6, 14)
    expect("dates: before 15 June the expected year is two years back", expected_year(before), 2024)
    expect("dates: from 15 June on it is the previous year", expected_year(datetime.date(2026, 6, 15)), 2025)
    expect("rule: a new value with the expected year", judge(journal(), reading("4.4", 2025), inside)[0], "accept")
    expect("rule: a 5-year value", judge(journal(), reading("4.4", 2025, "5-Year Impact Factor"), inside)[0], "reject")
    expect("rule: a CiteScore", judge(journal(), reading("4.4", 2025, "CiteScore"), inside)[0], "reject")
    expect("rule: an older year", judge(journal(), reading("3.1", 2023), inside)[0], "reject")
    expect("rule: the stored year again with another value, in the season",
           judge(journal(), reading("4.4", 2024), inside)[0], "reject")
    expect("rule: the stored value and year again", judge(journal(), reading("4.0", 2024), inside)[0], "same")
    expect("rule: before the season the year 2025 is too early",
           judge(journal(), reading("4.4", 2025), before)[0], "reject")
    expect("rule: a source without a year, one changed journal",
           judge(journal(), reading("4.4", None), inside, batch_changed=1)[0], "reject")
    expect("rule: a source without a year, three changed journals",
           judge(journal(), reading("4.4", None), inside, batch_changed=3), ("accept", "new value", 2025))
    expect("rule: a source without a year, unchanged value",
           judge(journal(), reading("4.0", None), inside, batch_changed=3)[0], "same")
    expect("rule: a jump above factor two", judge(journal(), reading("8.1", 2025), inside)[0], "reject")
    expect("rule: a fall below one half", judge(journal(), reading("1.9", 2025), inside)[0], "reject")
    expect("rule: a first value from a page", judge(journal(None, None), reading("4.4", 2025), inside)[0], "reject")
    expect("rule: a first value by hand",
           judge(journal(None, None), reading("4.4", 2025), inside, by_hand=True)[0], "accept")
    expect("rule: by hand, an older year than expected keeps the label true",
           judge(journal(None, None), reading("4.4", 2024), inside, by_hand=True)[0], "accept")
    expect("rule: by hand without a year",
           judge(journal(), reading("4.4", None), inside, by_hand=True)[0], "reject")
    expect("rule: a journal outside the reports", judge(journal(in_jcr="no"), reading("4.4", 2025), inside)[0], "reject")
    expect("rule: not a number", judge(journal(), reading("n/a", 2025), inside)[0], "reject")

    j = journal()
    apply_reading(j, reading("4.4", 2025), 2025, inside)
    expect("history: the replaced value is kept",
           (j["jif"], j["jif_year"], j["history"][0]["jif"], j["history"][0]["jif_year"]), ("4.4", 2025, "4.0", 2024))

    with open(os.path.join(ROOT, SAMPLES), encoding="utf-8") as handle:
        samples = json.load(handle)["samples"]
    for sample in samples:
        got, problem = choose_reading(READERS[sample.get("reader", "page")](page_text(sample["text"])))
        result = [got["value"], got["year"]] if got else None
        expect("reader: %s" % sample["name"], result, sample["expect"])

    # An update on a table in memory, with pages from the samples in place of requests.
    pages = {
        "https://example.org/a": "<p>Impact Factor: 4.4 (2025)</p><p>5-Year Impact Factor: 9.9 (2025)</p>",
        "https://example.org/b": "<p>CiteScore 7.7</p>",
        "https://example.org/c": "<p>Impact Factor: 9.9 (2025)</p>",
        "https://example.org/d": "<p>Impact Factor: 4.0 (2024)</p>",
    }
    calls = []

    def fake(address):
        calls.append(address)
        return (200, address, pages[address]) if address in pages else (403, address, "HTTP 403")

    def table_of():
        rows = []
        for letter in "abcde":
            row = journal()
            row["name"], row["page_url"] = letter.upper(), "https://example.org/" + letter
            rows.append(row)
        return {"update": {"lock_on": True, "lock_months": 10, "last_run": None}, "journals": rows}

    table = table_of()
    report = run_update(table, inside, fetcher=fake, log=lambda line: None)
    expect("update: one value changes, one is confirmed, three need a look",
           (len(report["changed"]), len(report["confirmed"]), len(report["look"])), (1, 1, 3))
    expect("update: the old value stays with its year after a refused reading",
           (table["journals"][2]["jif"], table["journals"][2]["jif_year"]), ("4.0", 2024))
    pages["https://example.org/d"] = pages["https://example.org/a"]
    again = run_update(table, inside, fetcher=fake, log=lambda line: None)
    expect("update: a second run directly after the first changes only what is new",
           [row["journal"] for row in again["changed"]], ["D"])
    del calls[:]
    third = run_update(table, inside, fetcher=fake, log=lambda line: None)
    expect("update: journals on the expected year are not requested again",
           (sorted(third["skipped"]), len(third["changed"]), len(calls)), (["A", "D"], 0, 3))
    pages["https://example.org/d"] = "<p>Impact Factor: 4.0 (2024)</p>"
    table = table_of()
    test = run_update(table, inside, fetcher=fake, test=True, log=lambda line: None)
    expect("update: a test run changes no value and stops at the first confirmed one",
           (len(test["changed"]), test["confirmed"], table["journals"][0]["jif"]), (0, ["D"], "4.0"))

    table = table_of()
    table["update"]["last_run"] = "2026-07-20"
    expect("lock: ten months after the last run", lock_until(table), datetime.date(2027, 5, 20))
    table["update"]["lock_on"] = False
    expect("lock: off", lock_until(table), None)
    expect("venue: the remark at the end", strip_venue("Vol. 1, pp. 1-2, 2026. (Impact factor 6.0)"), "Vol. 1, pp. 1-2, 2026")
    expect("venue: the remark before other text",
           strip_venue("Elsevier, 2013. (Impact factor 8.5) doi: 10.1/x"), "Elsevier, 2013. doi: 10.1/x")
    print("%d tests failed." % len(failed) if failed else "All tests passed.")
    return 1 if failed else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="The table of journals with their impact factors.")
    parser.add_argument("--root", default=ROOT, help="the folder of the site")
    parser.add_argument("--today", type=parse_date, default=datetime.date.today(),
                        help="the date of the run, YYYY-MM-DD (for tests)")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list").set_defaults(run=cmd_list)
    commands.add_parser("check").set_defaults(run=cmd_check)
    commands.add_parser("selftest").set_defaults(run=cmd_selftest)
    sub = commands.add_parser("issns")
    sub.add_argument("--all", action="store_true", help="also the journals outside the reports")
    sub.set_defaults(run=cmd_issns)
    sub = commands.add_parser("add")
    sub.add_argument("name")
    sub.add_argument("--alias", action="append")
    sub.add_argument("--issn-print")
    sub.add_argument("--issn-online")
    sub.add_argument("--publisher")
    sub.add_argument("--page-url")
    sub.add_argument("--note")
    sub.set_defaults(run=cmd_add)
    sub = commands.add_parser("set")
    sub.add_argument("name")
    sub.add_argument("--jif", help="the value as the source prints it")
    sub.add_argument("--year", type=int, help="the year that the source prints with the value")
    sub.add_argument("--source", help="the address of the page that prints the value")
    sub.add_argument("--label", default="Impact Factor", help="the label of the value at the source")
    sub.add_argument("--checked", type=parse_date, help="the date on which the source was read")
    sub.add_argument("--in-jcr", choices=IN_JCR)
    sub.add_argument("--note")
    sub.add_argument("--page-url")
    sub.add_argument("--reader")
    sub.set_defaults(run=cmd_set)
    sub = commands.add_parser("import")
    sub.add_argument("file")
    sub.set_defaults(run=cmd_import)
    sub = commands.add_parser("strip-venues")
    sub.add_argument("--dry-run", action="store_true")
    sub.add_argument("--save", help="write the venues before and after to this CSV file")
    sub.set_defaults(run=cmd_strip_venues)
    sub = commands.add_parser("probe")
    sub.add_argument("--out", required=True, help="folder for the report")
    sub.add_argument("--addresses", help="file with lines 'journal<TAB>address' in place of the table")
    sub.set_defaults(run=cmd_probe)
    sub = commands.add_parser("update")
    sub.add_argument("--dry-run", action="store_true", help="change no file")
    sub.add_argument("--all", action="store_true", help="also read the journals on the expected year")
    sub.add_argument("--run-anyway", action="store_true", help="ignore the lock after the last run")
    sub.add_argument("--test", action="store_true",
                     help="read until one page confirms its stored value, and change no value")
    sub.add_argument("--report", help="folder for the report files")
    sub.set_defaults(run=cmd_update)
    args = parser.parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
