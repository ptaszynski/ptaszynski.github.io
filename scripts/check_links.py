#!/usr/bin/env python3
"""Check of the external addresses of the site (standard library only, Python 3.9 or later).

    python3 scripts/check_links.py list                  print every external address with its places
    python3 scripts/check_links.py run --out reports     request every address and write the report
    python3 scripts/check_links.py run --limit 20        the same for a sample (a test)
    python3 scripts/check_links.py dois --out reports    search Crossref for the DOI of entries without one

`run` collects the external addresses of the pages, of assets/publications.json,
of assets/search-index.json and of feed.xml. It requests each address (HEAD
first, then GET), with a pause between two addresses of one host, and follows
redirects. It writes three files into the folder of --out:

    links.csv         one row per address: class, status, final address, places
    links.md          the short report
    link-check.json   the date of the last check and the counts

The classes of an address:

    ok        the address answers (2xx), or doi.org answers with a redirect
    dead      404, 410, or a host name that does not exist
    refused   401, 403, 429 and similar answers, a waiting page for robots, a
              redirect in a circle, or no answer in time. Many publishers
              refuse automatic requests, so such an address is probably alive
    error     a server error (5xx), a broken certificate, a dropped connection, or a
              name server that did not answer
    blocked   the network of the machine that ran the check refused the request.
              Such a row states nothing about the address

A link of the list of publications with the key `local` is a link that
scripts/open_pdfs.py changed from a local file to the official free PDF. `run`
requests such an address once more with GET and without cookies. The report
lists the address when the answer is no longer a PDF, so that an official PDF
that stopped being free is seen within a month.

For a plain http:// address the script also requests the https:// form, so that
the report shows whether the same page answers there. For a dead address the
script asks the Internet Archive for a stored copy, and so it does for an
address with an error.

The monthly workflow .github/workflows/links.yml runs `run` on GitHub's network
and commits the three files to the branch `reports`. scripts/README.md
describes the ways to start a check.

`dois` sends the title of an entry to Crossref (the title alone, no name) and
writes the candidates to doi_candidates.csv. A candidate is marked "equal" only
when the normalised titles are equal and the years agree.
"""

import argparse
import csv
import datetime
import http.client
import http.cookiejar
import json
import os
import re
import socket
import ssl
import string
import sys
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_site as cs  # noqa: E402  (the parser and the classification of references)

CLIENT = "Mozilla/5.0 (compatible; site-link-check/1.0)"
HEADERS = {
    "User-Agent": CLIENT,
    "Accept": "text/html,application/xhtml+xml,application/pdf;q=0.9,*/*;q=0.8",
    "Accept-Language": "en,ja;q=0.8,pl;q=0.7",
}
TIMEOUT = 25
PAUSE = 2.0
MAX_REDIRECTS = 10
MAX_HOSTS_AT_ONCE = 16
SILENT_LIMIT = 3          # after this number of addresses without an answer, a host is not asked again
DOI_HOSTS = {"doi.org", "dx.doi.org", "www.doi.org"}
REFUSED_STATUS = {401, 402, 403, 406, 407, 409, 418, 429, 451, 999}
DEAD_STATUS = {404, 410}
CLASSES = ("ok", "dead", "refused", "error", "blocked")
UNPUBLISHED = ("data", "photos")
CSV_FIELDS = ["address", "class", "status", "final_address", "redirects", "redirect_chain", "content_type",
              "page_title", "https_class", "https_status", "https_final", "archive", "note", "places", "checked"]
# Words in the title of a page that answers 200 and is an error page all the same.
SOFT_404_RE = re.compile(r"not found|page not found|404|no longer available|does not exist|"
                         r"ページが見つかりません|見つかりませんでした|お探しのページ|nie znaleziono", re.I)
# Titles of the waiting pages that some sites send to a robot with the status 200.
WALL_RE = re.compile(r"^\s*(one moment, please|just a moment|checking your browser|"
                     r"making sure you.re not a bot|attention required)", re.I)
TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)
XML_NAMESPACE_HOSTS = {"www.w3.org", "purl.org", "search.yahoo.com", "www.sitemaps.org"}


# --------------------------------------------------------------------------
# Collection
# --------------------------------------------------------------------------

def publications(site):
    data = json.loads(site.text("assets/publications.json"))
    entries = data.get("publications") if isinstance(data, dict) else data
    return [e for e in entries or [] if isinstance(e, dict)]


def host_of(address):
    """The host name of an address in small letters, or '' for an address that does not parse."""
    try:
        return (urllib.parse.urlsplit(address).hostname or "").lower()
    except ValueError:
        return ""


def collect(root):
    """Returns (external, unpublished).

    external: address -> list of places. unpublished: (folder, address) -> list
    of places, for the links into the folders that are not on the site."""
    site = cs.Site(root)
    external, unpublished = {}, {}

    def add(value, from_file, place):
        try:
            c = cs.classify(value, from_file, site)
        except cs.Stop:
            external.setdefault(value.strip(), []).append(place)
            return
        if c["kind"] == "external":
            external.setdefault(c["url"], []).append(place)
        elif c["kind"] == "local" and not c.get("outside"):
            first = c["path"].split("/", 1)[0]
            if first in UNPUBLISHED and "/" in c["path"]:
                unpublished.setdefault((first, value.strip()), []).append(place)

    for rel in site.pages():
        try:
            page = cs.parse_page(site.text(rel))
        except Exception:
            continue                      # check_site.py reports a page that does not parse
        for ref in page.refs:
            if ref["tag"] == "link" and re.search(r"\b(?:preconnect|dns-prefetch)\b", ref.get("rel", "")):
                continue                  # a host name for the browser, no page
            add(ref["value"], rel, "%s:%d" % (rel, ref["line"]))
    for rel in sorted(f for f in site.files if f.endswith((".js", ".css"))):
        if rel.startswith("scripts/"):
            continue                      # the tools are not part of the pages
        text = site.text(rel)
        for n, line in enumerate(text.splitlines(), 1):
            for m in re.finditer(r"""https?://[^\s"'`<>)\\]+""", line):
                add(m.group(0).rstrip(".,;"), rel, "%s:%d" % (rel, n))
    for e in publications(site):
        ident = e.get("id", "?")
        image = e.get("image")
        if isinstance(image, str) and image.strip():
            add(image, "publications.htm", "%s image" % ident)
        for link in e.get("links") or []:
            if isinstance(link, dict) and isinstance(link.get("url"), str) and link["url"].strip():
                add(link["url"], "publications.htm", "%s link '%s'" % (ident, link.get("label", "")))
    if "assets/search-index.json" in site.files:
        try:
            index = json.loads(site.text("assets/search-index.json"))
        except ValueError:
            index = None
        for title, address in cs.find_addresses(index):
            add(address, "index.html", "search-index '%s'" % title[:40])
    if "feed.xml" in site.files:
        try:
            feed = ET.fromstring(site.read("feed.xml"))
        except (ET.ParseError, LookupError, ValueError):
            feed = None
        for node in feed.iter() if feed is not None else []:
            name = node.tag.rsplit("}", 1)[-1]
            address = node.get("href") or (node.text or "").strip()
            if name in ("link", "guid", "url", "comments") and re.match(r"^https?://", address or ""):
                add(address, "index.html", "feed.xml <%s>" % name)
    for address in list(external):
        if host_of(address) in XML_NAMESPACE_HOSTS \
                and all(p.startswith("feed.xml") for p in external[address]):
            del external[address]
    return external, unpublished


# --------------------------------------------------------------------------
# Requests
# --------------------------------------------------------------------------

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


OPENER = urllib.request.build_opener(NoRedirect)


def to_uri(address):
    """An address that may contain spaces or letters outside ASCII, as a URI."""
    parts = urllib.parse.urlsplit(address.strip())
    host = parts.hostname or ""
    try:
        host = host.encode("idna").decode("ascii")
    except UnicodeError:
        pass
    netloc = host
    if parts.port:
        netloc += ":%d" % parts.port
    if parts.username:
        netloc = parts.username + (":" + parts.password if parts.password else "") + "@" + netloc
    safe = "/%:@!$&'()*+,;=~-._"
    path = urllib.parse.quote(parts.path, safe=safe)
    query = urllib.parse.quote(parts.query, safe=safe + "?")
    return urllib.parse.urlunsplit((parts.scheme, netloc, path or "/", query, ""))


def request_once(uri, method, timeout=TIMEOUT, jar=None):
    """One request without following redirects. Returns a dict with status or failure.

    `jar` keeps the cookies of one address between the steps of its redirects,
    as a browser does. Some sites set a cookie and redirect to the same address."""
    req = urllib.request.Request(uri, method=method, headers=HEADERS)
    if jar is not None:
        jar.add_cookie_header(req)
    try:
        with OPENER.open(req, timeout=timeout) as resp:
            if jar is not None:
                jar.extract_cookies(resp, req)
            body = b""
            if method == "GET":
                try:
                    body = resp.read(65536)
                except (OSError, http.client.HTTPException):
                    pass
            return {"status": resp.status, "headers": resp.headers, "body": body}
    except urllib.error.HTTPError as exc:
        headers = exc.headers
        if jar is not None:
            try:
                jar.extract_cookies(exc, req)
            except Exception:
                pass
        try:
            exc.close()
        except Exception:
            pass
        return {"status": exc.code, "headers": headers}
    except Exception as exc:              # the kinds are told apart in failure_kind
        return {"failure": failure_kind(exc), "detail": ("%s: %s" % (type(exc).__name__, exc))[:200]}


def page_title(answer):
    """The title of an HTML answer, as plain text of at most 150 characters."""
    body = answer.get("body") or b""
    if not body:
        return ""
    ctype = answer["headers"].get("Content-Type") or ""
    charset = re.search(r"charset=([\w-]+)", ctype, re.I)
    names = [charset.group(1)] if charset else []
    meta = re.search(br"charset=[\"']?([\w-]+)", body[:4096], re.I)
    if meta:
        names.append(meta.group(1).decode("ascii", "replace"))
    text = None
    for name in names + ["utf-8"]:
        try:
            text = body.decode(name)
            break
        except (LookupError, UnicodeDecodeError):
            continue
    if text is None:
        text = body.decode("utf-8", "replace")
    m = TITLE_RE.search(text)
    return " ".join(cs.html.unescape(m.group(1)).split())[:150] if m else ""


def failure_kind(exc):
    reason = getattr(exc, "reason", exc)
    text = ("%s %s" % (exc, reason)).lower()
    if isinstance(reason, ssl.SSLCertVerificationError):
        return "certificate"          # the text of this error names the host, which can contain any word
    if "tunnel connection failed" in text or "cannot connect to proxy" in text \
            or "proxy authentication" in text:
        return "blocked"
    if getattr(reason, "errno", None) == socket.EAI_AGAIN or "temporary failure in name resolution" in text:
        return "name lookup failed"   # the name server did not answer: this says nothing about the host
    if isinstance(reason, socket.gaierror) or "name or service not known" in text \
            or "nodename nor servname" in text or "no address associated" in text \
            or "name resolution" in text or "getaddrinfo failed" in text:
        return "unknown host"
    if isinstance(reason, (socket.timeout, TimeoutError)) or "timed out" in text:
        return "time-out"
    if isinstance(reason, ssl.SSLError) or "certificate" in text or "ssl" in text:
        return "certificate"
    return "connection"


_DNS = {}


def dns_works():
    """False on a machine that cannot resolve a well-known host name (a closed network)."""
    if "ok" not in _DNS:
        try:
            socket.getaddrinfo("github.com", 443)
            _DNS["ok"] = True
        except OSError:
            _DNS["ok"] = False
    return _DNS["ok"]


def follow(address, timeout=TIMEOUT, pause=0.0):
    """Request an address and follow its redirects. Returns the row of the report."""
    row = {"status": "", "final_address": "", "redirects": 0, "redirect_chain": "", "content_type": "",
           "page_title": "", "note": ""}
    chain = []
    try:
        uri = to_uri(address)
    except ValueError:
        row.update({"class": "error", "note": "the address does not parse"})
        return row
    method = "HEAD"
    seen = set()
    jar = http.cookiejar.CookieJar()      # the cookies of this address only
    while True:
        host = host_of(uri)
        answer = request_once(uri, method, timeout, jar)
        status = answer.get("status")
        if status is None and method == "HEAD" and answer["failure"] in ("connection", "time-out"):
            method = "GET"                # some servers drop a HEAD request
            continue
        if status is not None and method == "HEAD" and (status >= 400 or status in (204, 205)):
            method = "GET"                # some servers answer HEAD with an error and GET with the page
            time.sleep(min(pause, 1.0))
            continue
        if status is None:
            kind = answer["failure"]
            if kind == "unknown host" and not dns_works():
                kind = "blocked"          # this machine resolves no name at all
            row["note"] = join_notes(row["note"], kind + " (" + answer.get("detail", "") + ")")
            row["class"] = {"blocked": "blocked", "unknown host": "dead", "time-out": "refused"}.get(kind, "error")
            row["final_address"] = uri if row["redirects"] else ""
            row["status"] = ""            # the statuses of the redirects stay in redirect_chain
            return row
        row["status"] = status
        if status in (301, 302, 303, 307, 308):
            location = answer["headers"].get("Location") or ""
            if not location or row["redirects"] >= MAX_REDIRECTS:
                row.update({"class": "error", "final_address": uri,
                            "note": join_notes(row["note"], "redirect without a target or too many redirects")})
                return row
            # http.client reads a header as ISO-8859-1. The bytes of a target with
            # letters outside ASCII are restored here, as the standard library does.
            location = urllib.parse.quote(location, safe=string.punctuation, encoding="iso-8859-1")
            target = urllib.parse.urljoin(uri, location)
            try:
                target = to_uri(target)
                scheme = urllib.parse.urlsplit(target).scheme.lower()
            except ValueError:
                row.update({"class": "error", "final_address": target,
                            "note": join_notes(row["note"], "the target of the redirect does not parse")})
                return row
            if scheme not in ("http", "https"):
                row.update({"class": "error", "final_address": uri,
                            "note": join_notes(row["note"], "redirect to an address that is not http or https")})
                return row
            row["redirects"] += 1
            # The report is public, so the chain is stored without the values after "?".
            chain.append("%d %s" % (status, target.split("?", 1)[0] + ("?..." if "?" in target else "")))
            row["redirect_chain"] = " -> ".join(chain)
            target_host = host_of(target)
            if host in DOI_HOSTS and target_host not in DOI_HOSTS:
                # A DOI works when doi.org answers with a redirect. The publisher is not asked.
                row.update({"class": "ok", "final_address": target,
                            "note": join_notes(row["note"], "doi.org redirects to the publisher")})
                return row
            if (target, method) in seen:
                # The site sends a robot in a circle, with the cookies kept. A browser usually gets the page.
                row.update({"class": "refused", "final_address": target.split("?", 1)[0],
                            "note": join_notes(row["note"], "redirect loop")})
                return row
            seen.add((target, method))
            uri = target
            time.sleep(min(pause, 1.0))
            continue
        row["final_address"] = uri if row["redirects"] else ""
        row["content_type"] = (answer["headers"].get("Content-Type") or "").split(";")[0].strip().lower()
        if host in DOI_HOSTS and status == 404:
            row.update({"class": "dead", "note": join_notes(row["note"], "doi.org does not know this DOI")})
        elif status == 202:
            # "Accepted" with a page that asks the browser to wait: a wall against automatic requests.
            row.update({"class": "refused", "note": join_notes(row["note"], "answer 202 in place of the page")})
        elif 200 <= status < 300:
            row["class"] = "ok"
            if "html" in row["content_type"]:
                if method == "HEAD":
                    time.sleep(min(pause, 1.0))
                    answer = request_once(uri, "GET", timeout, jar)
                    second = answer.get("status")
                    # A browser sends GET, so its answer counts when the two differ.
                    if second in DEAD_STATUS or second in REFUSED_STATUS or second == 202 or (second or 0) >= 500:
                        row["status"] = second
                        row["class"] = ("dead" if second in DEAD_STATUS else
                                        "error" if second >= 500 else "refused")
                        row["note"] = join_notes(row["note"], "HEAD answers 200, and GET answers %d" % second)
                if answer.get("status") == 200:
                    row["page_title"] = page_title(answer)
                if row["class"] == "ok" and WALL_RE.search(row["page_title"]):
                    # The site answers a robot with a waiting page in place of the document.
                    row.update({"class": "refused",
                                "note": join_notes(row["note"], "answer 200 with a robot check page")})
        elif status in DEAD_STATUS:
            row["class"] = "dead"
        elif status in REFUSED_STATUS:
            row["class"] = "refused"
        else:
            row["class"] = "error"
        return row


def join_notes(*notes):
    return "; ".join(n for n in notes if n)


def official_pdf_links(root):
    """address -> ids, for the links that scripts/open_pdfs.py changed to an official free PDF (key 'local')."""
    found = {}
    for e in publications(cs.Site(root)):
        for link in e.get("links") or []:
            if isinstance(link, dict) and link.get("local") and isinstance(link.get("url"), str) \
                    and link["url"].strip():
                found.setdefault(link["url"].strip(), []).append(str(e.get("id", "?")))
    return found


def check_official_pdfs(rows, official, timeout=TIMEOUT, pause=PAUSE):
    """A link with a local copy must still answer with a PDF. Sets the key official_pdf of its row."""
    asked = False
    for address in sorted(a for a in official if a in rows):
        row = rows[address]
        if row["class"] != "ok":
            row["official_pdf"] = "no answer of the class ok"
        else:
            if asked:
                time.sleep(pause)       # the sorted addresses of one host follow each other
            asked = True
            try:
                answer = request_once(to_uri(row.get("final_address") or address), "GET", timeout)
            except ValueError:
                answer = {}
            body = answer.get("body") or b""
            if answer.get("status") == 200 and body.lstrip()[:5] == b"%PDF-":
                row["official_pdf"] = "pdf"
                continue
            ctype = ((answer.get("headers").get("Content-Type") if answer.get("headers") is not None else "")
                     or "").split(";")[0].strip().lower()
            row["official_pdf"] = "no PDF (status %s%s)" % (answer.get("status") or answer.get("failure", "none"),
                                                            ", " + ctype if ctype else "")
        row["note"] = join_notes(row.get("note", ""), "official PDF of a link with a local copy: "
                                 + row["official_pdf"])


def path_depth(uri):
    try:
        parts = urllib.parse.urlsplit(uri)
    except ValueError:
        return 0
    return len([p for p in parts.path.split("/") if p]) + (1 if parts.query else 0)


def soft_notes(address, row):
    """Remarks on an answer that is formally right and may still be wrong."""
    notes = []
    final = row.get("final_address") or ""
    if row.get("class") != "ok" or host_of(address) in DOI_HOSTS:
        return ""
    if final and path_depth(address) >= 1 and path_depth(final) == 0:
        notes.append("redirects to the home page of the host")
    if SOFT_404_RE.search(row.get("page_title") or ""):
        notes.append("the title of the page reads like an error page")
    try:
        path = urllib.parse.urlsplit(address).path.lower()
    except ValueError:
        path = ""
    ctype = row.get("content_type") or ""
    if path.endswith(".pdf") and ctype and "pdf" not in ctype and "octet-stream" not in ctype:
        notes.append("the address ends with .pdf, and the answer is %s" % ctype)
    return join_notes(*notes)


def archive_copy(address, timeout=TIMEOUT):
    """The newest stored copy of an address in the Internet Archive, or ''."""
    query = "https://archive.org/wayback/available?url=" + urllib.parse.quote(address, safe="")
    try:
        req = urllib.request.Request(query, headers={"User-Agent": CLIENT})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", "replace"))
        closest = (data.get("archived_snapshots") or {}).get("closest") or {}
        if closest.get("available") and closest.get("url"):
            return closest["url"].replace("http://web.archive.org/", "https://web.archive.org/", 1)
    except Exception:
        pass
    cdx = ("https://web.archive.org/cdx/search/cdx?output=json&limit=-1&filter=statuscode:200"
           "&fl=timestamp,original&url=" + urllib.parse.quote(address, safe=""))
    try:
        req = urllib.request.Request(cdx, headers={"User-Agent": CLIENT})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            rows = json.loads(resp.read().decode("utf-8", "replace") or "[]")
        if len(rows) >= 2:
            stamp, original = rows[-1][0], rows[-1][1]
            return "https://web.archive.org/web/%s/%s" % (stamp, original)
    except Exception:
        pass
    return ""


def check_host(addresses, pause, timeout, progress):
    """Check the addresses of one host, one after the other."""
    rows = {}
    silent = 0                            # addresses in a row without any answer of the host
    for n, address in enumerate(addresses):
        if silent >= SILENT_LIMIT:
            # Every further address would cost four time-outs, and the run has a time limit.
            rows[address] = {"class": "refused", "status": "", "final_address": "", "redirects": 0,
                             "content_type": "", "note": "not requested: the host did not answer %d "
                             "addresses in a row" % SILENT_LIMIT}
            progress()
            continue
        if n:
            time.sleep(pause)
        try:
            row = follow(address, timeout, pause)
        except Exception as exc:          # an address must never stop the whole check
            row = {"class": "error", "status": "", "final_address": "", "redirects": 0, "content_type": "",
                   "note": "the check failed (%s: %s)" % (type(exc).__name__, str(exc)[:120])}
        if row["class"] in ("refused", "error", "dead") and row.get("status") in ("", 429, 500, 502, 503, 504):
            time.sleep(max(pause, 5.0))   # one second attempt after a pause
            try:
                again = follow(address, timeout, pause)
            except Exception:
                again = row
            if again["class"] == "ok" or again.get("status") not in ("", 429, 500, 502, 503, 504):
                row = again
        timed_out = row.get("status") == "" and row.get("note", "").startswith("time-out")
        row["note"] = join_notes(row.get("note", ""), soft_notes(address, row))
        if address.lower().startswith("http://"):
            time.sleep(pause)
            try:
                secure = follow("https://" + address[7:], timeout, pause)
            except Exception:
                secure = {"class": "error", "status": "", "final_address": ""}
            if secure.get("page_title") and not row.get("page_title"):
                row["page_title"] = secure["page_title"]
            row["https_class"] = secure["class"]
            row["https_status"] = secure["status"]
            row["https_final"] = secure["final_address"] or ("https://" + address[7:] if secure["class"] == "ok" else "")
            if secure["class"] == "ok":
                timed_out = False         # the host answers, only its plain http form is silent
        silent = silent + 1 if timed_out else 0
        rows[address] = row
        progress()
    return rows


def run_check(external, pause, timeout, with_archive, out=sys.stderr):
    by_host = {}
    for address in sorted(external):
        by_host.setdefault(host_of(address), []).append(address)
    done = [0]
    lock = threading.Lock()

    def progress():
        with lock:
            done[0] += 1
            if done[0] % 25 == 0 or done[0] == len(external):
                print("  %d of %d addresses" % (done[0], len(external)), file=out, flush=True)

    rows = {}
    with ThreadPoolExecutor(max_workers=MAX_HOSTS_AT_ONCE) as pool:
        for result in pool.map(lambda h: check_host(by_host[h], pause, timeout, progress), sorted(by_host)):
            rows.update(result)
    if with_archive:
        for address in sorted(a for a, r in rows.items() if r["class"] in ("dead", "error")):
            rows[address]["archive"] = archive_copy(address, timeout)
            time.sleep(1.0)
    return rows


# --------------------------------------------------------------------------
# Report
# --------------------------------------------------------------------------

def md_cell(text):
    return str(text).replace("|", "\\|").replace("\n", " ")


def csv_cell(value):
    """A cell with text of another server. A spreadsheet program reads a cell
    that begins with =, +, - or @ as a formula, so such a cell begins with '."""
    text = str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@") else text


def write_report(folder, external, unpublished, rows, complete, now, remark="", official=None):
    os.makedirs(folder, exist_ok=True)
    day = now.strftime("%Y-%m-%d")
    counts = {c: 0 for c in CLASSES}
    for row in rows.values():
        counts[row["class"]] += 1
    with open(os.path.join(folder, "links.csv"), "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_FIELDS, lineterminator="\n")
        writer.writeheader()
        for address in sorted(rows):
            row = dict(rows[address])
            row.update({"address": address, "places": "; ".join(external[address]), "checked": day})
            for key in ("page_title", "note", "content_type"):
                row[key] = csv_cell(row.get(key, ""))
            writer.writerow({k: row.get(k, "") for k in CSV_FIELDS})
        for key in sorted(unpublished):
            writer.writerow({"address": key[1], "class": "unpublished", "checked": day,
                             "note": "file of the folder %s/, which is not on the site (not requested)" % key[0],
                             "places": "; ".join(unpublished[key])})
    folders = {name: sum(len(p) for key, p in unpublished.items() if key[0] == name) for name in UNPUBLISHED}
    plain_http = sorted(a for a in rows if a.lower().startswith("http://"))
    https_ready = [a for a in plain_http if rows[a].get("https_class") == "ok"]
    summary = {
        "checked": day,
        "checked_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "complete": bool(complete),
        "addresses": len(rows),
        "counts": counts,
        "plain_http": len(plain_http),
        "plain_http_with_https": len(https_ready),
    }
    if complete:
        summary["unpublished"] = folders  # a sample and a list from a file do not count these links
    official = {a: ids for a, ids in (official or {}).items() if a in rows}
    lost = sorted(a for a in official if rows[a].get("official_pdf") != "pdf")
    if official:
        summary["official_pdfs"] = {"links": len(official), "pdf": len(official) - len(lost)}
    server, repo, run_id = (os.environ.get(k, "") for k in ("GITHUB_SERVER_URL", "GITHUB_REPOSITORY", "GITHUB_RUN_ID"))
    if server and repo and run_id:
        summary["run"] = "%s/%s/actions/runs/%s" % (server, repo, run_id)
    if os.environ.get("GITHUB_SHA"):
        summary["commit"] = os.environ["GITHUB_SHA"]
    with open(os.path.join(folder, "link-check.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)
        fh.write("\n")

    lines = ["# Link check of %s" % day, ""]
    if not complete:
        lines += [remark or "This run checked a sample of the addresses (a test).", ""]
    lines += ["%d external addresses of the pages and of the list of publications were requested." % len(rows), "",
              "| Class | Addresses | Meaning |", "|---|---|---|",
              "| ok | %d | the address answers, or doi.org redirects to the publisher |" % counts["ok"],
              "| dead | %d | 404, 410, or a host name that does not exist |" % counts["dead"],
              "| refused | %d | the site refuses automatic requests (also with a waiting page or a circle of redirects), or did not answer in time. Probably alive |" % counts["refused"],
              "| error | %d | server error, broken certificate or dropped connection |" % counts["error"],
              "| blocked | %d | the network of the check refused the request. States nothing about the address |" % counts["blocked"],
              "",
              "%d addresses are plain `http://`. For %d of them the `https://` form answers." % (len(plain_http), len(https_ready)),
              ""]
    if complete:
        lines += ["Links into folders that are not on the site: %s. These links are not requested." %
                  ", ".join("`%s/` %d" % (n, folders[n]) for n in UNPUBLISHED), ""]
    lines += ["The file `links.csv` has one row per address, with every place of use.", ""]
    for cls, title in (("dead", "Dead addresses"), ("error", "Addresses with an error"),
                       ("refused", "Addresses that refused the request")):
        chosen = sorted(a for a, r in rows.items() if r["class"] == cls)
        if not chosen:
            continue
        lines += ["## %s (%d)" % (title, len(chosen)), ""]
        if cls in ("dead", "error"):
            lines += ["| Address | Status | Places | Copy in the Internet Archive |", "|---|---|---|---|"]
        else:
            lines += ["| Address | Status | Places |", "|---|---|---|"]
        for address in chosen:
            row = rows[address]
            status = row.get("status") or row.get("note", "").split(" (")[0]
            cells = [md_cell(address), md_cell(status), md_cell("; ".join(external[address]))]
            if cls in ("dead", "error"):
                cells.append(md_cell(row.get("archive") or ""))
            lines.append("| " + " | ".join(cells) + " |")
        lines.append("")
    soft = sorted(a for a, r in rows.items() if r["class"] == "ok" and
                  ("home page" in r.get("note", "") or "ends with .pdf" in r.get("note", "")
                   or "error page" in r.get("note", "")))
    if soft:
        lines += ["## Addresses that answer with another page (%d)" % len(soft), "",
                  "| Address | Final address | Remark | Places |", "|---|---|---|---|"]
        for address in soft:
            row = rows[address]
            lines.append("| " + " | ".join([md_cell(address), md_cell(row.get("final_address", "")),
                                            md_cell(row.get("note", "")),
                                            md_cell("; ".join(external[address]))]) + " |")
        lines.append("")
    if official:
        lines += ["## Official PDFs of links with a local copy (%d)" % len(official), "",
                  "%d link(s) of the list of publications replace a local file by the official free PDF. "
                  "%d of them answered with a PDF." % (len(official), len(official) - len(lost)), ""]
        if lost:
            lines += ["The addresses below did not answer with a PDF. `python3 scripts/open_pdfs.py revert ID` "
                      "restores the local link of an entry.", "",
                      "| Address | Class | Answer | Entries |", "|---|---|---|---|"]
            for address in lost:
                row = rows[address]
                lines.append("| " + " | ".join([md_cell(address), md_cell(row["class"]),
                                                md_cell(row.get("official_pdf", "")),
                                                md_cell(", ".join(official[address]))]) + " |")
            lines.append("")
    with open(os.path.join(folder, "links.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    return summary


# --------------------------------------------------------------------------
# Crossref
# --------------------------------------------------------------------------

def normalise_title(text):
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r"<[^>]+>", " ", text)
    return " ".join("".join(ch if ch.isalnum() else " " for ch in text.lower()).split())


def crossref_year(item):
    for key in ("published-print", "published-online", "published", "issued", "created"):
        parts = (item.get(key) or {}).get("date-parts") or []
        if parts and parts[0] and parts[0][0]:
            return int(parts[0][0])
    return None


def crossref_years(item):
    years = set()
    for key in ("published-print", "published-online", "published", "issued"):
        parts = (item.get(key) or {}).get("date-parts") or []
        if parts and parts[0] and parts[0][0]:
            years.add(int(parts[0][0]))
    return years


def crossref_search(title, rows=5, timeout=TIMEOUT, tries=4):
    """The works that Crossref finds for a title. The request contains the title alone.

    Crossref answers 429 when the requests come too fast. The function then waits
    (the time that the answer names, or 20, 40 and 60 seconds) and asks again."""
    query = urllib.parse.urlencode({
        "query.bibliographic": title, "rows": rows,
        "select": "DOI,title,author,issued,published-print,published-online,published,container-title,type"})
    req = urllib.request.Request("https://api.crossref.org/works?" + query,
                                 headers={"User-Agent": "site-check/1.0", "Accept": "application/json"})
    for attempt in range(1, tries + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8")).get("message", {}).get("items", [])
        except urllib.error.HTTPError as exc:
            if exc.code not in (429, 500, 502, 503, 504) or attempt == tries:
                raise
            wait = (exc.headers.get("Retry-After") or "").strip()
            time.sleep(min(120, int(wait)) if wait.isdigit() else 20 * attempt)
    return []


def find_dois(root, types, out_folder, pause, limit=None, ids=None, out=sys.stderr):
    site = cs.Site(root)
    entries = [e for e in publications(site) if e.get("type") in types and not e.get("doi")]
    if ids:
        entries = [e for e in entries if e.get("id") in ids]
    if limit:
        entries = entries[:limit]
    os.makedirs(out_folder, exist_ok=True)
    fields = ["id", "type", "year", "title", "verdict", "doi", "crossref_title", "crossref_first_author",
              "crossref_years", "crossref_container", "crossref_type", "searched_with"]
    counts = {}
    with open(os.path.join(out_folder, "doi_candidates.csv"), "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for n, e in enumerate(entries, 1):
            titles = [("title", e.get("title") or "")]
            if e.get("title_alt"):
                titles.append(("title_alt", e["title_alt"]))
            wanted = {normalise_title(t) for _, t in titles if normalise_title(t)}
            best = []
            failed = ""
            for which, title in titles:
                if not title.strip():
                    continue
                try:
                    items = crossref_search(title)
                except Exception as exc:
                    failed = "%s: %s" % (type(exc).__name__, exc)
                    items = []
                time.sleep(pause)
                for item in items:
                    found = [normalise_title(t) for t in item.get("title") or []]
                    years = crossref_years(item)
                    equal = any(f in wanted for f in found)
                    year = e.get("year")
                    if equal and year in years:
                        verdict = "equal"
                    elif equal and years and isinstance(year, int) and min(abs(year - y) for y in years) <= 1:
                        verdict = "equal title, year differs by one"
                    elif equal:
                        verdict = "equal title, other year"
                    else:
                        verdict = "other title"
                    author = (item.get("author") or [{}])[0]
                    best.append({
                        "id": e.get("id"), "type": e.get("type"), "year": year, "title": e.get("title"),
                        "verdict": verdict, "doi": item.get("DOI", ""),
                        "crossref_title": " / ".join(item.get("title") or []),
                        "crossref_first_author": author.get("family") or author.get("name") or "",
                        "crossref_years": " ".join(str(y) for y in sorted(years)),
                        "crossref_container": " / ".join(item.get("container-title") or []),
                        "crossref_type": item.get("type", ""), "searched_with": which})
            order = {"equal": 0, "equal title, year differs by one": 1, "equal title, other year": 2, "other title": 3}
            best.sort(key=lambda r: order[r["verdict"]])
            kept = [r for r in best if r["verdict"] != "other title"]
            seen, unique = set(), []
            for r in kept:
                if r["doi"].lower() not in seen:
                    seen.add(r["doi"].lower())
                    unique.append(r)
            if not unique:
                first = best[0] if best else {"id": e.get("id"), "type": e.get("type"), "year": e.get("year"),
                                               "title": e.get("title"), "doi": "", "crossref_title": ""}
                first = dict(first, verdict="request failed: " + failed if failed else
                             ("no candidate with this title" if best else "no answer"))
                unique = [first]
            for r in unique:
                writer.writerow({k: r.get(k, "") for k in fields})
                counts[r["verdict"].split(":")[0]] = counts.get(r["verdict"].split(":")[0], 0) + 1
            fh.flush()
            if n % 25 == 0 or n == len(entries):
                print("  %d of %d entries" % (n, len(entries)), file=out, flush=True)
    return counts


def read_addresses(path):
    """The addresses of a text file: one address per line. Empty lines and
    lines that start with # are left out. The place of use is the line."""
    chosen = {}
    with open(path, encoding="utf-8") as fh:
        for number, line in enumerate(fh, 1):
            address = line.strip()
            if not address or address.startswith("#"):
                continue
            if not re.match(r"https?://[^\s/]+", address):
                raise SystemExit("%s, line %d: not an http or https address: %s" % (path, number, address))
            chosen.setdefault(address, []).append("%s:%d" % (os.path.basename(path), number))
    if not chosen:
        raise SystemExit("%s contains no address" % path)
    return chosen


# --------------------------------------------------------------------------
# Commands
# --------------------------------------------------------------------------

def main(argv=None):
    parser = argparse.ArgumentParser(description="Check of the external addresses of the site.")
    parser.add_argument("--root", default=cs.ROOT, help="folder of the site (default: the repository)")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list", help="print every external address with its places of use")
    p_run = sub.add_parser("run", help="request every address and write the report")
    p_run.add_argument("--out", default="reports", help="folder for the report files (default: reports)")
    p_run.add_argument("--limit", type=int, default=0, help="check only this number of addresses (a test)")
    p_run.add_argument("--only", default="", help="check only the addresses that contain this text (a test)")
    p_run.add_argument("--addresses", default="", help="check the addresses of this text file, one per line, "
                       "in place of the addresses of the site (a test before a repair)")
    p_run.add_argument("--pause", type=float, default=PAUSE, help="seconds between two addresses of one host")
    p_run.add_argument("--timeout", type=float, default=TIMEOUT, help="seconds to wait for an answer")
    p_run.add_argument("--no-archive", action="store_true", help="do not ask the Internet Archive for copies")
    p_doi = sub.add_parser("dois", help="search Crossref by title for entries without a DOI")
    p_doi.add_argument("--out", default="reports", help="folder for doi_candidates.csv (default: reports)")
    p_doi.add_argument("--types", default="journal,conference", help="types of entry to search for")
    p_doi.add_argument("--pause", type=float, default=2.0, help="seconds between two requests")
    p_doi.add_argument("--limit", type=int, default=0, help="search only for this number of entries (a test)")
    p_doi.add_argument("--ids", default="", help="search only for these entries (ids separated by commas)")
    args = parser.parse_args(argv)

    if args.command == "dois":
        ids = {i.strip() for i in args.ids.split(",") if i.strip()}
        counts = find_dois(args.root, set(args.types.split(",")), args.out, args.pause, args.limit or None, ids)
        for verdict in sorted(counts):
            print("%-40s %d" % (verdict, counts[verdict]))
        return 0

    external, unpublished = collect(args.root)
    if args.command == "list":
        for address in sorted(external):
            print("%s\t%s" % (address, "; ".join(external[address])))
        print("%d external addresses, %d uses. %d addresses of unpublished folders."
              % (len(external), sum(len(p) for p in external.values()), len(unpublished)), file=sys.stderr)
        return 0

    chosen = dict(external)
    if args.addresses:
        chosen = read_addresses(args.addresses)
    if args.only:
        chosen = {a: p for a, p in chosen.items() if args.only in a}
    if args.limit:
        # A sample over many hosts: every n-th address of the sorted list.
        ordered = sorted(chosen)
        step = max(1, len(ordered) // args.limit)
        chosen = {a: chosen[a] for a in ordered[::step][:args.limit]}
    complete = not args.addresses and len(chosen) == len(external)
    if args.addresses:
        print("Checking %d addresses of %s" % (len(chosen), args.addresses), file=sys.stderr, flush=True)
    else:
        print("Checking %d of %d external addresses" % (len(chosen), len(external)), file=sys.stderr, flush=True)
    rows = run_check(chosen, args.pause, args.timeout, not args.no_archive)
    official = official_pdf_links(args.root)
    check_official_pdfs(rows, official, args.timeout, args.pause)
    now = datetime.datetime.now(datetime.timezone.utc)
    # A full run in which the network let (almost) no request out is no check. Its
    # report is not complete, and the command fails, so the workflow stores nothing.
    answered = sum(1 for r in rows.values() if r["class"] == "ok")
    blocked = sum(1 for r in rows.values() if r["class"] == "blocked")
    no_network = complete and (answered == 0 or blocked * 2 > len(rows))
    remark = ""
    if no_network:
        complete = False
        remark = ("The network of this run let too few requests out (%d of %d addresses answered, %d were "
                  "blocked), so this report does not count as a check." % (answered, len(rows), blocked))
    summary = write_report(args.out, chosen, unpublished if complete else {}, rows, complete, now, remark,
                           official)
    print(json.dumps(summary, indent=2))
    if no_network:
        print(remark, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
