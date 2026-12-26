#!/usr/bin/env python3
"""Search for the free PDF of every paper of the list (standard library only, Python 3.9 or later).

    python3 scripts/open_pdfs.py scan --out reports            request the candidates of every paper
    python3 scripts/open_pdfs.py scan --out reports --ids p0317,p0331   the same for a few entries (a test)
    python3 scripts/open_pdfs.py scan --out reports --ids p0317 --update OLD.json   a second pass: replace
                                                                        the records of these entries in a report
    python3 scripts/open_pdfs.py probe --out reports --addresses FILE   prove single addresses (a hand check)
    python3 scripts/open_pdfs.py list --report reports/open_pdfs.json   print the verdict of every paper
    python3 scripts/open_pdfs.py apply --report reports/open_pdfs.json --dry-run
    python3 scripts/open_pdfs.py apply --report reports/open_pdfs.json  write the official addresses
    python3 scripts/open_pdfs.py revert p0317                           restore the local link of one entry

Two terms. An official free PDF is the PDF of the published paper that the
publisher, the society or the conference offers on its own site, free of charge
and without a login. A free copy elsewhere is a copy on arXiv, in a university
repository or on another site. The file scripts/pdf_sources.json states the
class of every host: official, free copy elsewhere, never, or to review.

`scan` reads the entries of the types book, journal, conference, local,
dissertation and other. For each entry it collects candidate addresses in this
order: the addresses that scripts/pdf_sources.json lists for the entry, the
address rule of the venue (or, without one, the PDF link beside the title on the
index page of the venue), the meta tag citation_pdf_url and the PDF links on
the entry's own official pages, and the open record of Crossref for an entry
with a DOI. It requests every candidate without cookies and accepts a candidate
as a free PDF only when five conditions are met:

    1. the request ends with status 200 after at most five redirects
    2. the body starts with %PDF-
    3. the address is free of session tokens, and the request passed no login
       address. A site that hands the request to a file store with a signed
       address keeps its class, because every visitor receives such an address
    4. the PDF has at least as many pages as the page range of the entry covers,
       and at most EXTRA_PAGES more
    5. the first two pages contain the title of the entry. The title counts as
       found when its letters and digits stand there in one run, or, for a title
       of four or more words, when every word of the title stands somewhere on
       the two pages (the layout of a PDF often splits a title). The evidence
       then says "title found (words)"

The number of pages and the text come from the programs pdfinfo and pdftotext
(package poppler-utils). Each paper receives one verdict with its evidence:

    official free PDF     a candidate on an official host met the five conditions
    free copy elsewhere   only a copy on another host met them
    no free PDF           the official page of the paper was read, and it sells
                          the paper, or it shows no PDF and no download, or the
                          PDF address that it names leads to a login or to a
                          page that sells the paper. This verdict is never given
                          after a refused request: a check by hand can then set
                          it only when it names the official page that was read
    not checked           every other case: a refused request, no address, a PDF
                          whose text cannot be read, a PDF without the title on
                          its first two pages, a page that offers a download
                          without a PDF address, a host that is not classed

`scan` writes open_pdfs.json (every request with its answer) and open_pdfs.md
(the short report) into the folder of --out. It sends a neutral client name, no
e-mail address and no key, and it waits five seconds between two requests to one
host. The workflow .github/workflows/open-pdfs.yml runs it on GitHub's network
and commits the two files to the branch `reports`.

`apply` reads a report. For a paper with the verdict "official free PDF" and a
paper link into data/, the link keeps its place: `url` becomes the official
address, `label` becomes PDF, and the link receives the keys `local` (the old
address), `pdf_source` and `checked`. A second `apply` changes nothing.
`revert` puts the address of `local` back.
"""

import argparse
import datetime
import html
import html.parser
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = "assets/publications.json"
SOURCES = "scripts/pdf_sources.json"

CLIENT = "Mozilla/5.0 (compatible; site-pdf-check/1.0)"
HEADERS = {
    "User-Agent": CLIENT,
    "Accept": "application/pdf,text/html;q=0.9,application/xhtml+xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en,ja;q=0.8,pl;q=0.7",
}
TIMEOUT = 40
PAUSE = 5.0                 # seconds between two requests to one host
MAX_REDIRECTS = 5
MAX_PAGE_BYTES = 4 * 1024 * 1024
MAX_PDF_BYTES = 80 * 1024 * 1024
MAX_REQUESTS_PER_ENTRY = 14
MAX_PDF_LINKS_PER_PAGE = 6
EXTRA_PAGES = 4             # cover sheets that a repository or a publisher adds
WORKERS = 8
SCAN_TYPES = ("book", "journal", "conference", "local", "dissertation", "other")
VERDICTS = ("official free PDF", "free copy elsewhere", "no free PDF", "not checked")
CLASSES = ("official", "free copy elsewhere", "never", "to review")

# Labels of links that lead to material beside the paper. Such a link is never a
# candidate and never a paper link into data/.
MATERIAL_RE = re.compile(
    r"^(?:slides|cover slide|poster|infographics|recording|video|brochure|certificate|title page|"
    r"model @|dataset @|zenodo|huggingface|github|pypi|online demo|code|data|announcement|lecture announcement)",
    re.I)
# A session token or a login in an address.
TOKEN_RE = re.compile(
    r"(?:[?&;](?:token|access_token|authtoken|auth|session|sessionid|session_id|sid|phpsessid|jsessionid|"
    r"expires|expiry|signature|sig|hmac|key-pair-id|policy|casa_token|ticket|wpnonce|download_token|"
    r"x-amz-[a-z0-9-]+|__cf_chl[a-z_]*)=|;jsessionid=)", re.I)
LOGIN_RE = re.compile(r"/(?:login|sblogin|signin|sign-in|sso|idp|authorize|shibboleth|wayf)(?:[/?.]|$)", re.I)
# Titles of the waiting pages that some sites send to a robot with the status 200 or 202.
WALL_RE = re.compile(r"^\s*(?:one moment, please|just a moment|checking your browser|"
                     r"making sure you.re not a bot|attention required|access denied|"
                     r"are you a robot|robot check|validate user|radware)", re.I)
# Words of a page that sells the paper.
SELLS_RE = re.compile(
    r"\b(?:purchase (?:this )?(?:article|chapter|pdf|access)|buy (?:this )?(?:article|chapter|pdf|ebook)|"
    r"get access|access through your institution|log in via an institution|subscribe to (?:this )?journal|"
    r"rent this article|price excludes vat|pay per view|purchase instant access|buy now)\b|"
    r"購入する|有料|ご購入", re.I)
# Words of a page that offers a file or the full text. A page with such a word
# and without a PDF address goes to the hand check: the address can come from a
# button that a program of the page builds.
OFFERS_RE = re.compile(
    r"\bpdf\b|open[- ]access|free access|full[- ]text|\bdownload|creative commons|\bcc[- ]by\b|"
    r"オープンアクセス|フリーアクセス|全文|本文|ダウンロード|pełny tekst|pobierz", re.I)
# Files beside the paper that a page of a publisher offers.
NOT_PAPER_RE = re.compile(
    r"flyer|brochure|order[ _%20-]*form|ordering[ _%20-]*form|copyright[ _%20-]*form|"
    r"instructions?[ _%20-]*(?:for|to)[ _%20-]*authors|guidelines|template|media[ _-]?kit|price[ _-]?list", re.I)
REFUSED_STATUS = {202, 401, 402, 403, 406, 407, 409, 418, 429, 451, 999}


# --------------------------------------------------------------------------
# The sources file and the classes of hosts
# --------------------------------------------------------------------------

def read_json(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def write_data(path, data):
    """The data file in its written form: two spaces, letters outside ASCII kept, no final line end."""
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(json.dumps(data, ensure_ascii=False, indent=2))


def is_login(address):
    try:
        return bool(LOGIN_RE.search(urllib.parse.urlsplit(address).path or ""))
    except ValueError:
        return False


def host_of(address):
    try:
        return (urllib.parse.urlsplit(address).hostname or "").lower()
    except ValueError:
        return ""


class Sources:
    def __init__(self, data):
        self.data = data
        self.hosts = [h for h in data.get("hosts", []) if isinstance(h, dict) and h.get("host")]
        self.venues = [v for v in data.get("venues", []) if isinstance(v, dict)]
        self.candidates = data.get("candidates", {})
        self.hand_checks = data.get("hand_checks", {})

    def host_entry(self, host):
        """The entry of a host: the exact name first, then the longest entry that ends the name."""
        host = (host or "").lower()
        best = None
        for h in self.hosts:
            name = h["host"].lower()
            if host == name:
                return h
            if name.startswith(".") and host.endswith(name) and (best is None or len(name) > len(best["host"])):
                best = h
        return best

    def host_class(self, address):
        """The class of the host of an address."""
        h = self.host_entry(host_of(address))
        return h["class"] if h and h.get("class") in CLASSES else "to review"

    def class_of(self, address):
        """The class of an address: the class of its host, and "never" for a token or a login."""
        if TOKEN_RE.search(address) or is_login(address):
            return "never"
        return self.host_class(address)

    def class_of_answer(self, address, final):
        """The class of a request from the address that was asked and the address that answered.

        A resolver (doi.org) takes the class of the host that answered. A site
        that passes the request to a file store without a class keeps its own
        class, because the address that a link receives is the address that was
        asked. A signed address of such a store is no session token of the
        visitor: every visitor without a login receives one."""
        final = final or address
        if self.class_of(address) == "never" or is_login(final):
            return "never"
        asked, answered = self.host_class(address), self.host_class(final)
        if self.is_resolver(address):
            return answered
        if host_of(final) == host_of(address) or answered == "to review":
            return asked
        return answered

    def label_of(self, address):
        h = self.host_entry(host_of(address))
        return (h or {}).get("label") or host_of(address)

    def is_resolver(self, address):
        """True for a host that only redirects (doi.org). Its address is never the address of a file."""
        return bool((self.host_entry(host_of(address)) or {}).get("resolver"))

    def venue_of(self, entry):
        venue = entry.get("venue") or ""
        for v in self.venues:
            try:
                if v.get("match") and re.search(v["match"], venue, re.I):
                    return v
            except re.error:
                continue
        return None


# --------------------------------------------------------------------------
# Requests
# --------------------------------------------------------------------------

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


# No cookie handler: every request is a request without cookies.
OPENER = urllib.request.build_opener(NoRedirect)
_HOST_LOCK = threading.Lock()
_HOST_NEXT = {}
_HOST_BUSY = {}


def wait_for_host(host, pause):
    """Keep `pause` seconds between the starts of two requests to one host."""
    with _HOST_LOCK:
        lock = _HOST_BUSY.setdefault(host, threading.Lock())
    lock.acquire()
    try:
        with _HOST_LOCK:
            start = max(time.monotonic(), _HOST_NEXT.get(host, 0.0))
            _HOST_NEXT[host] = start + pause
        delay = start - time.monotonic()
        if delay > 0:
            time.sleep(delay)
    finally:
        lock.release()


def to_uri(address):
    """An address that may contain spaces or letters outside ASCII, as a URI."""
    parts = urllib.parse.urlsplit(address.strip())
    host = parts.hostname or ""
    try:
        host = host.encode("idna").decode("ascii")
    except UnicodeError:
        pass
    netloc = host + (":%d" % parts.port if parts.port else "")
    safe = "/%:@!$&'()*+,;=~-._"
    path = urllib.parse.quote(parts.path, safe=safe)
    query = urllib.parse.quote(parts.query, safe=safe + "?")
    return urllib.parse.urlunsplit((parts.scheme, netloc, path or "/", query, ""))


def failure_kind(exc):
    reason = getattr(exc, "reason", exc)
    text = ("%s %s" % (exc, reason)).lower()
    if "tunnel connection failed" in text or "cannot connect to proxy" in text or "proxy authentication" in text:
        return "blocked"
    if "certificate" in text:
        return "certificate"
    if "name or service not known" in text or "nodename nor servname" in text or "name resolution" in text \
            or "no address associated" in text or "getaddrinfo failed" in text:
        return "unknown host"
    if "timed out" in text or isinstance(reason, TimeoutError):
        return "time-out"
    if "ssl" in text:
        return "certificate"
    return "connection"


def fetch(address, pause=PAUSE, timeout=TIMEOUT):
    """GET an address without cookies and follow at most MAX_REDIRECTS redirects.

    Returns a dict: address, chain (every address requested), final_address,
    status or failure, content_type, body (bytes), truncated."""
    out = {"address": address, "chain": [], "final_address": "", "status": None, "failure": "",
           "content_type": "", "body": b"", "truncated": False}
    try:
        uri = to_uri(address)
    except ValueError:
        out["failure"] = "the address does not parse"
        return out
    if not re.match(r"^https?://", uri, re.I):
        out["failure"] = "no http address"
        return out
    for _ in range(MAX_REDIRECTS + 1):
        out["chain"].append(uri)
        out["final_address"] = uri
        wait_for_host(host_of(uri), pause)
        req = urllib.request.Request(uri, method="GET", headers=HEADERS)
        try:
            with OPENER.open(req, timeout=timeout) as resp:
                out["status"] = resp.status
                out["content_type"] = (resp.headers.get("Content-Type") or "").split(";")[0].strip().lower()
                out["charset"] = (re.search(r"charset=([\w-]+)", resp.headers.get("Content-Type") or "", re.I)
                                  or [None, ""])[1]
                head = resp.read(1024)
                limit = MAX_PDF_BYTES if head.lstrip()[:5] == b"%PDF-" else MAX_PAGE_BYTES
                chunks, size = [head], len(head)
                deadline = time.monotonic() + 240
                while size < limit:
                    if time.monotonic() > deadline:
                        out["truncated"] = True
                        break
                    chunk = resp.read(min(262144, limit - size))
                    if not chunk:
                        break
                    chunks.append(chunk)
                    size += len(chunk)
                else:
                    out["truncated"] = bool(resp.read(1))
                out["body"] = b"".join(chunks)
                return out
        except urllib.error.HTTPError as exc:
            status = exc.code
            location = exc.headers.get("Location") if exc.headers else None
            try:
                exc.close()
            except Exception:
                pass
            if status in (301, 302, 303, 307, 308) and location:
                try:
                    uri = to_uri(urllib.parse.urljoin(uri, location.strip()))
                except ValueError:
                    out["failure"] = "a redirect to an address that does not parse"
                    return out
                if not re.match(r"^https?://", uri, re.I):
                    out["failure"] = "a redirect to an address that is not http or https"
                    return out
                continue
            out["status"] = status
            return out
        except Exception as exc:                     # the kinds are told apart in failure_kind
            out["failure"] = failure_kind(exc)
            out["detail"] = ("%s: %s" % (type(exc).__name__, exc))[:160]
            return out
    out["failure"] = "more than %d redirects" % MAX_REDIRECTS
    return out


# --------------------------------------------------------------------------
# Reading a page and a PDF
# --------------------------------------------------------------------------

def norm(text):
    """Letters and digits only, in small letters, in one Unicode form."""
    text = unicodedata.normalize("NFKC", text or "").casefold()
    return "".join(ch for ch in text if ch.isalnum())


def words_of(text):
    text = unicodedata.normalize("NFKC", text or "").casefold()
    return [w for w in re.findall(r"[^\W_]+", text) if len(w) >= 3]


def titles_of(entry):
    return [(name, entry[name]) for name in ("title", "title_alt")
            if isinstance(entry.get(name), str) and len(norm(entry[name])) >= 8]


def title_in(entry, text):
    """How the title of the entry stands in a text: "title", "title_alt", "words", or ""."""
    plain = norm(text)
    if not plain:
        return ""
    for name, title in titles_of(entry):
        if norm(title) in plain:
            return name
    # A title that the layout of a PDF splits: every word of the title stands in the text.
    have = set(words_of(text))
    for name, title in titles_of(entry):
        need = words_of(title)
        if len(need) >= 4 and all(w in have for w in need):
            return "words"
    return ""


def page_range(entry):
    """The number of pages that the page range of the venue covers, or None."""
    found = list(re.finditer(r"(?<![A-Za-z])(pp?)\.?\s*(\d{1,5})\s*[-–—~〜]\s*(\d{1,5})",
                             entry.get("venue") or ""))
    if not found:
        return None
    # "Sep. 12-14" is no page range: a letter before the p rules a match out, and "pp" comes first.
    m = next((x for x in found if x.group(1).lower() == "pp"), found[0])
    first, last = int(m.group(2)), int(m.group(3))
    return last - first + 1 if 0 < last - first + 1 <= 400 else None


class PageParser(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta = {}
        self.links = []          # (href, text or type)
        self.title = ""
        self.text = []
        self._in_title = False
        self._skip = 0
        self._a = None

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag in ("script", "style", "noscript"):
            self._skip += 1
        elif tag == "title":
            self._in_title = True
        elif tag == "meta":
            name = (a.get("name") or a.get("property") or "").lower()
            if name and a.get("content"):
                self.meta.setdefault(name, []).append(a["content"].strip())
        elif tag == "link":
            if "alternate" in a.get("rel", "").lower() and "pdf" in a.get("type", "").lower() and a.get("href"):
                self.links.append((a["href"], "link type pdf"))
        elif tag == "a" and a.get("href"):
            self._a = [a["href"], ""]

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript") and self._skip:
            self._skip -= 1
        elif tag == "title":
            self._in_title = False
        elif tag == "a" and self._a:
            self.links.append((self._a[0], " ".join(self._a[1].split())[:80]))
            self._a = None

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        if self._skip:
            return
        self.text.append(data)
        if self._a is not None:
            self._a[1] += data


def decode(body, charset=""):
    names = [charset] if charset else []
    meta = re.search(br"charset=[\"']?([\w-]+)", body[:4096], re.I)
    if meta:
        names.append(meta.group(1).decode("ascii", "replace"))
    for name in names + ["utf-8"]:
        try:
            return body.decode(name)
        except (LookupError, UnicodeDecodeError):
            continue
    return body.decode("utf-8", "replace")


PDF_HREF_RE = re.compile(r"\.pdf(?:[?#]|$)|/pdf(?:[/?#]|$)|/_pdf|/bitstream/|/article/download/|"
                         r"viewcontent\.cgi|/download/|downloadpdf|/pdfft|type=printable", re.I)


def read_page(answer, entry, probe=False):
    """The facts of an HTML page: its title, whether it is the page of the paper, its PDF addresses.

    For a hand check (probe) the result names up to 40 PDF addresses and the start of the text."""
    text = decode(answer["body"], answer.get("charset") or "")
    parser = PageParser()
    try:
        parser.feed(text)
    except Exception:
        pass
    title = " ".join(html.unescape(parser.title).split())[:160]
    visible = " ".join(parser.text)
    meta_titles = " ".join(sum((parser.meta.get(k, []) for k in
                                ("citation_title", "dc.title", "og:title", "twitter:title")), []))
    found = title_in(entry, meta_titles + " " + title) or title_in(entry, visible)
    base = answer["final_address"]
    pdfs, seen = [], set()
    cut = False

    def add(href, how):
        try:
            full = urllib.parse.urljoin(base, href.strip())
        except ValueError:
            return
        full = full.split("#", 1)[0]
        if re.match(r"^https?://", full, re.I) and full not in seen:
            seen.add(full)
            pdfs.append({"address": full, "how": how})

    for value in parser.meta.get("citation_pdf_url", []):
        add(value, "citation_pdf_url")
    for href, how in parser.links:
        if how == "link type pdf":
            add(href, "link of the type PDF")
    for href, how in parser.links:
        if how != "link type pdf" and (PDF_HREF_RE.search(href) or re.search(r"\bpdf\b", how, re.I)):
            if NOT_PAPER_RE.search(href) or NOT_PAPER_RE.search(how):
                continue
            if len(pdfs) < (40 if probe else MAX_PDF_LINKS_PER_PAGE) + len(parser.meta.get("citation_pdf_url", [])):
                add(href, "link '%s'" % (how or "PDF")[:40])
            else:
                cut = True
    sells = SELLS_RE.search(visible)
    offers = OFFERS_RE.search(visible)
    out = {"title": title, "wall": bool(WALL_RE.match(title)) or answer.get("status") == 202,
           "paper_page": found, "pdf_addresses": pdfs, "more_pdf_links": cut,
           "sells": sells.group(0)[:40] if sells else "",
           "offers": " ".join(offers.group(0).split())[:40] if offers else "",
           "licence": (parser.meta.get("dc.rights") or parser.meta.get("citation_license") or [""])[0][:120]}
    if probe:
        # For the hand check. Addresses of people are left out of the report.
        out["text_head"] = without_addresses(" ".join(visible.split()))[:400]
        out["context"] = without_addresses(context_of(text, entry))
        out["hints"] = [without_addresses(h) for h in hints_of(text)]
    return out


def without_addresses(text):
    """A text without e-mail addresses. A value that is no string comes back unchanged."""
    return re.sub(r"\S+@\S+", "(address)", text) if isinstance(text, str) else text


def hints_of(text, limit=12, width=110):
    """For a hand check: short pieces of the source of a page around the words pdf and download.

    A button that a program of the page builds stands in the source and not among the links."""
    out, last = [], -width
    for m in re.finditer(r"(?i)pdf|download", text):
        if m.start() - last < width:
            continue
        last = m.start()
        out.append(" ".join(text[max(0, m.start() - width):m.end() + width].split()))
        if len(out) >= limit:
            break
    return out


def context_of(text, entry, before=500, after=1300):
    """For a hand check: the source of a page around the first place that shows the start of the title."""
    for _, title in titles_of(entry):
        start = " ".join(title.split())[:12]
        at = text.find(start)
        if at < 0:
            at = text.find(html.escape(start))
        if at >= 0:
            return " ".join(text[max(0, at - before):at + after].split())
    return ""


BLOCK_TAGS = ("tr", "li", "dd", "p", "div", "table")


def pdf_beside_title(text, base, entry):
    """The PDF address that stands in the same table row, list item or paragraph as the title.

    The search goes from the smallest block to the largest, and a block counts
    only when it names exactly one PDF address. Some programmes print the file
    in the table row under the row of the title, so for a title row without a
    PDF address the next row of the same table counts as well. The proof of the
    PDF itself decides in every case whether the file is the paper."""
    wanted = [norm(title) for _, title in titles_of(entry)]
    if not wanted:
        return ""

    def pdf_hrefs(block):
        hrefs = []
        for href in re.findall(r"""(?i)href\s*=\s*["']?([^"'\s>]+)""", block):
            href = html.unescape(href)
            if PDF_HREF_RE.search(href) and href not in hrefs:
                hrefs.append(href)
        return hrefs

    for tag in BLOCK_TAGS:
        blocks = re.split(r"(?i)<%s\b" % tag, text)[1:]           # [0] is the text before the first block
        for at, block in enumerate(blocks):
            plain = norm(html.unescape(re.sub(r"<[^>]*>", " ", block)))
            if not any(w in plain for w in wanted):
                continue
            hrefs = pdf_hrefs(block)
            if not hrefs and tag == "tr" and at + 1 < len(blocks) and not re.search(r"(?i)</table", block):
                hrefs = pdf_hrefs(blocks[at + 1])
            if len(hrefs) == 1:
                try:
                    return urllib.parse.urljoin(base, hrefs[0]).split("#", 1)[0]
                except ValueError:
                    return ""
    return ""


def read_index_page(answer, entry):
    """The facts of the index page of a venue: whether it lists the title, and the PDF link beside it."""
    text = decode(answer["body"], answer.get("charset") or "")
    m = re.search(r"(?is)<title[^>]*>(.*?)</title>", text)
    title = " ".join(html.unescape(m.group(1)).split())[:160] if m else ""
    visible = norm(html.unescape(re.sub(r"(?is)<(script|style)\b.*?</\1>|<[^>]*>", " ", text)))
    listed = next((name for name, t in titles_of(entry) if norm(t) in visible), "")
    pdf = pdf_beside_title(text, answer["final_address"], entry) if listed else ""
    return {"title": title, "wall": bool(WALL_RE.match(title)) or answer.get("status") == 202,
            "paper_page": listed, "index": True, "more_pdf_links": False, "sells": "", "licence": "",
            "pdf_addresses": [{"address": pdf, "how": "link beside the title"}] if pdf else []}


_INDEX_LOCK = threading.Lock()
_INDEX = {}


def index_answer(address, pause):
    """The answer of an index page. One run requests the page once, however many entries use it."""
    with _INDEX_LOCK:
        slot = _INDEX.setdefault(address, {"lock": threading.Lock(), "answer": None})
    with slot["lock"]:
        if slot["answer"] is None:
            slot["answer"] = fetch(address, pause=pause)
        return slot["answer"]


def have_poppler():
    return bool(shutil.which("pdfinfo") and shutil.which("pdftotext"))


def read_pdf(body, entry, keep_text=False):
    """The facts of a PDF: number of pages, the size of the text of its first two pages, the title."""
    out = {"bytes": len(body), "pages": None, "text_chars": None, "title_found": "", "note": ""}
    if not have_poppler():
        out["note"] = "the programs pdfinfo and pdftotext are not installed"
        return out
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as handle:
        handle.write(body)
        name = handle.name
    try:
        info = subprocess.run(["pdfinfo", name], capture_output=True, timeout=120)
        m = re.search(br"^Pages:\s+(\d+)", info.stdout, re.M)
        if m:
            out["pages"] = int(m.group(1))
        else:
            out["note"] = "pdfinfo could not read the file"
        text = subprocess.run(["pdftotext", "-l", "2", "-enc", "UTF-8", "-q", name, "-"],
                              capture_output=True, timeout=120)
        plain = text.stdout.decode("utf-8", "replace")
        out["text_chars"] = len(norm(plain))
        out["title_found"] = title_in(entry, plain)
        if keep_text or not out["title_found"]:
            # For the hand check. Addresses of people are left out of the report.
            out["text_head"] = without_addresses(" ".join(plain.split()))[:200]
    except (OSError, subprocess.SubprocessError) as exc:
        out["note"] = "pdfinfo or pdftotext failed: %s" % type(exc).__name__
    finally:
        try:
            os.unlink(name)
        except OSError:
            pass
    return out


def request_row(address, origin, entry, sources, pause, keep_text=False, index=False):
    """One request with everything that the verdict needs. The body is not kept."""
    answer = index_answer(address, pause) if index else fetch(address, pause=pause)
    row = {"address": address, "origin": origin, "final_address": answer["final_address"],
           "redirects": max(0, len(answer["chain"]) - 1), "status": answer["status"],
           "failure": answer["failure"], "detail": answer.get("detail", ""),
           "content_type": answer["content_type"], "kind": "",
           "class": sources.class_of_answer(address, answer["final_address"]),
           "token": bool(TOKEN_RE.search(address)),
           "login": any(is_login(u) for u in answer["chain"])}
    body = answer["body"]
    if answer["failure"]:
        row["kind"] = "failure"
    elif answer["status"] != 200:
        row["kind"] = "refused" if answer["status"] in REFUSED_STATUS else "status"
    elif body.lstrip()[:5] == b"%PDF-":
        row["kind"] = "pdf"
        row["pdf"] = read_pdf(body, entry, keep_text)
        row["pdf"]["truncated"] = answer["truncated"]
        row["pdf"]["range_pages"] = page_range(entry)
    elif b"<" in body[:2048]:
        row["kind"] = "page"
        row["page"] = read_index_page(answer, entry) if index else read_page(answer, entry, probe=keep_text)
        if row["page"]["wall"]:
            row["kind"] = "refused"
    else:
        row["kind"] = "other"
    return row


def pdf_state(row):
    """"ok" when the five conditions are met, otherwise the reason in plain words."""
    if row.get("kind") != "pdf":
        return "no PDF"
    if row.get("token"):
        return "the address contains a session token"
    if row.get("login"):
        return "the request passed a login address"
    if row.get("redirects", 0) > MAX_REDIRECTS:
        return "more than %d redirects" % MAX_REDIRECTS
    pdf = row["pdf"]
    if pdf.get("truncated"):
        return "unreadable: the file is larger than the limit of the scan"
    if pdf.get("pages") is None or pdf.get("text_chars") is None:
        return "unreadable: " + (pdf.get("note") or "the PDF could not be read")
    if pdf["text_chars"] == 0:
        return "unreadable: the first two pages contain no text (a scanned paper)"
    if pdf["text_chars"] < 200:
        return "unreadable: the first two pages contain too little text for the title check (%d characters)" \
            % pdf["text_chars"]
    if not pdf.get("title_found"):
        return "the first two pages do not contain the title"
    need = pdf.get("range_pages")
    if need and pdf["pages"] < need:
        return "the PDF has %d pages, while the entry covers %d" % (pdf["pages"], need)
    if need and pdf["pages"] > need + EXTRA_PAGES:
        return "the PDF has %d pages, while the entry covers %d (perhaps a whole volume)" % (pdf["pages"], need)
    return "ok"


def in_place_of_file(row):
    """True for the page that a site shows in place of a file: a redirect ended on a page that
    sells the paper or asks for a login, and the page does not show the title of the paper.

    Such a page is the form for subscribers of the platform. Its links lead to
    help files of the platform and not to the paper."""
    page = row.get("page") or {}
    return bool(row.get("kind") == "page" and not page.get("paper_page") and row.get("redirects", 0) > 0
                and (page.get("sells") or row.get("login") or is_login(row.get("final_address") or "")))


# --------------------------------------------------------------------------
# Candidates of one entry
# --------------------------------------------------------------------------

def local_path(url):
    return re.sub(r"^(?:\./)+", "", (url or "").strip())


def is_data_link(link):
    return isinstance(link, dict) and local_path(link.get("local") or link.get("url") or "").startswith("data/")


def is_paper_label(label):
    return not MATERIAL_RE.match((label or "").strip())


def paper_links_into_data(entry):
    """The links of an entry that lead to the paper itself in data/ (not slides, posters or cover slides)."""
    return [l for l in entry.get("links") or [] if isinstance(l, dict)
            and local_path(l.get("url") or "").startswith("data/") and is_paper_label(l.get("label"))]


def venue_rule_address(entry, venue):
    """The address that the rule of a venue gives for an entry, or ''.

    {year} is the year of the entry, and {paper} is the paper number: the name of
    the local file without its ending, or the paper ID of the venue text."""
    rule = (venue or {}).get("pdf_rule") or ""
    if not rule:
        return ""
    paper = ""
    for link in paper_links_into_data(entry) + [l for l in entry.get("links") or [] if isinstance(l, dict) and l.get("local")]:
        stem = os.path.splitext(os.path.basename(local_path(link.get("local") or link.get("url"))))[0]
        if re.fullmatch((venue or {}).get("paper_form") or r"[A-Z]{1,2}\d{1,2}-\d{1,2}", stem):
            paper = stem
            break
    if not paper:
        m = re.search(r"paper ID:\s*([A-Za-z0-9-]+)", entry.get("venue") or "")
        if m and re.fullmatch((venue or {}).get("paper_form") or r"[A-Z]{1,2}\d{1,2}-\d{1,2}", m.group(1)):
            paper = m.group(1)
    if "{paper}" in rule and not paper:
        return ""
    return rule.replace("{year}", str(entry.get("year") or "")).replace("{paper}", paper)


def crossref_addresses(doi, pause):
    """The PDF addresses and the licences of the Crossref record of a DOI."""
    address = "https://api.crossref.org/works/" + urllib.parse.quote(doi, safe="/")
    answer = fetch(address, pause=pause)
    out = {"address": address, "status": answer["status"], "failure": answer["failure"], "links": [], "licences": []}
    if answer["status"] != 200:
        return out
    try:
        message = json.loads(answer["body"].decode("utf-8", "replace")).get("message", {})
    except ValueError:
        return out
    for link in message.get("link") or []:
        url = (link.get("URL") or "").strip()
        if url and ("pdf" in (link.get("content-type") or "").lower() or PDF_HREF_RE.search(url)):
            out["links"].append(url)
    for lic in message.get("license") or []:
        out["licences"].append({"address": lic.get("URL") or "", "version": lic.get("content-version") or ""})
    return out


def scan_entry(entry, sources, pause):
    eid = entry.get("id")
    rows, seen = [], set()
    queue = []          # (address, origin, True for the index page of a venue)

    def push(address, origin, index=False):
        address = (address or "").strip()
        if address and re.match(r"^https?://", address, re.I) and address not in seen:
            seen.add(address)
            queue.append((address, origin, index))

    for item in sources.candidates.get(eid, []):
        if isinstance(item, dict):
            push(item.get("url"), "listed in scripts/pdf_sources.json")
    venue = sources.venue_of(entry)
    push(venue_rule_address(entry, venue), "address rule of the venue")
    if not queue:
        for template in (venue or {}).get("index") or []:
            push(template.replace("{year}", str(entry.get("year") or "")), "index page of the venue", True)
    for link in entry.get("links") or []:
        if not isinstance(link, dict) or not isinstance(link.get("url"), str):
            continue
        if not is_paper_label(link.get("label")) or not re.match(r"^https?://", link["url"].strip(), re.I):
            continue
        if sources.class_of(link["url"]) == "never":
            continue
        push(link["url"], "link '%s' of the entry" % link.get("label", ""))
    doi = entry.get("doi") if isinstance(entry.get("doi"), str) else ""
    if doi:
        push("https://doi.org/" + doi, "DOI of the entry")
    crossref = None
    stop = False
    while queue and len(rows) < MAX_REQUESTS_PER_ENTRY and not stop:
        address, origin, index = queue.pop(0)
        if sources.class_of(address) == "never":
            rows.append({"address": address, "origin": origin, "kind": "never", "class": "never",
                         "final_address": address, "status": None, "failure": "", "redirects": 0, "token": False})
            continue
        row = request_row(address, origin, entry, sources, pause, index=index)
        rows.append(row)
        if index and row["kind"] == "page" and row["page"]["paper_page"]:
            queue = [q for q in queue if not q[2]]      # the title is listed here: the other index pages are not needed
        if row["kind"] == "page" and not in_place_of_file(row):
            for item in row["page"]["pdf_addresses"]:
                push(item["address"], "%s on %s" % (item["how"], row["final_address"]))
        if row["kind"] == "pdf" and pdf_state(row) == "ok" and row["class"] == "official":
            stop = True
        if not queue and doi and crossref is None and not stop:
            crossref = crossref_addresses(doi, pause)
            for url in crossref["links"]:
                push(url, "Crossref record of the DOI")
    result = {"id": eid, "type": entry.get("type"), "year": entry.get("year"), "title": entry.get("title"),
              "checked": today(), "venue_rule": (venue or {}).get("venue", ""), "requests": rows,
              "local": [l.get("url") for l in paper_links_into_data(entry)],
              "left_out": [a for a, _, _ in queue]}
    if crossref is not None:
        result["crossref"] = {k: crossref[k] for k in ("status", "failure", "links", "licences")}
    return result


# --------------------------------------------------------------------------
# The verdict
# --------------------------------------------------------------------------

def verdict_of(result, sources):
    """The verdict of one paper from its requests. Returns a dict with verdict, address and evidence.

    The classes are read from the sources file at this moment, so a host that is
    classed after a scan changes the verdict without a new scan."""
    rows = result.get("requests", [])
    for row in rows:
        row["class"] = sources.class_of_answer(row.get("address") or "", row.get("final_address") or "")
    # An answer to a link of the page that a site shows in place of a file does
    # not count (a report of an earlier scan can hold such answers), unless the
    # answer met the five conditions.
    forms = [r["final_address"] for r in rows if in_place_of_file(r)]
    rows = [r for r in rows if pdf_state(r) == "ok"
            or not any(r.get("origin", "").endswith(" on " + f) for f in forms)]
    good = [r for r in rows if pdf_state(r) == "ok"]

    def describe(r):
        pdf = r["pdf"]
        return "%s: status 200, %%PDF-, %d page(s)%s, title found (%s)" % (
            r["address"], pdf["pages"],
            " for %d of the entry" % pdf["range_pages"] if pdf.get("range_pages") else "", pdf["title_found"])

    official = [r for r in good if r["class"] == "official"]
    elsewhere = [r for r in good if r["class"] == "free copy elsewhere"]
    review = [r for r in good if r["class"] == "to review"]
    refused = [r for r in rows if r.get("kind") in ("refused", "failure")
               or (r.get("kind") == "status" and (r.get("status") or 0) >= 500)]
    unreadable = [r for r in rows if r.get("kind") == "pdf" and pdf_state(r).startswith("unreadable")]
    pages = [r for r in rows if r.get("kind") == "page" and r["class"] == "official"
             and r["page"].get("paper_page") and not r["page"].get("index")]
    # An index page that lists the title without a PDF link goes to the hand check,
    # because the link can stand in another block of the page than the title.
    listed = [r for r in rows if r.get("kind") == "page" and r["page"].get("index")
              and r["page"].get("paper_page") and not r["page"].get("pdf_addresses")]
    out = {"id": result.get("id"), "verdict": "not checked", "address": "", "source": "", "evidence": "",
           "by": "scan", "official_state": "not checked",
           "copy_elsewhere": elsewhere[0]["address"] if elsewhere else ""}
    if official:
        best = official[0]
        out.update(verdict="official free PDF", address=best["address"], official_state="free",
                   source=sources.label_of(official_address(best, sources) or best["address"]),
                   evidence=describe(best))
        return out
    incomplete = bool(result.get("left_out")) or any(r["page"].get("more_pdf_links") for r in pages)
    # "no free PDF" needs positive evidence: the official page was read, and it
    # sells the paper, or it names no file and no download at all, or the PDF
    # address that it names leads to a page that sells the paper or to a login.
    # A PDF address that answers with a file whose title the scan did not find
    # goes to the hand check.
    if pages and not refused and not unreadable and not review:
        named = [r for r in rows if any(r.get("origin", "").endswith(" on " + p["final_address"]) for p in pages)]
        selling = next((p for p in pages if p["page"].get("sells")), None)
        walls = [r for r in named if (r.get("kind") == "page" and r["page"].get("sells")) or r.get("login")
                 or (r.get("kind") == "never" and is_login(r.get("address") or ""))]
        why, page = "", pages[0]
        if any(r.get("kind") == "pdf" for r in named):
            why = ""
        elif selling:
            page, why = selling, "The page shows \"%s\"." % selling["page"]["sells"]
        elif walls:
            wall = walls[0]
            why = "Its PDF address %s leads to %s." % (
                wall["address"], "a page that shows \"%s\"" % wall["page"]["sells"]
                if wall.get("kind") == "page" else "a login")
        elif not incomplete and not any(p["page"].get("pdf_addresses") or p["page"].get("offers") for p in pages):
            why = "The page shows no PDF and no download."
        if why:
            out["official_state"] = "no free PDF"
            evidence = "The scan read the official page %s (title \"%s\"). %s" % (
                page["final_address"], page["page"].get("title", "")[:80], why)
            if elsewhere:
                out.update(verdict="free copy elsewhere", address=elsewhere[0]["address"],
                           source=sources.label_of(elsewhere[0]["final_address"]),
                           evidence=describe(elsewhere[0]) + ". " + evidence)
            else:
                out.update(verdict="no free PDF", evidence=evidence)
            return out
    reasons = []
    if elsewhere:
        out.update(verdict="free copy elsewhere", address=elsewhere[0]["address"],
                   source=sources.label_of(elsewhere[0]["final_address"]), evidence=describe(elsewhere[0]))
    for r in review:
        reasons.append("a free PDF on a host that is not classed: %s" % r["address"])
    for r in unreadable:
        reasons.append("%s: %s" % (r["address"], pdf_state(r)))
    for r in refused:
        reasons.append("%s: %s" % (r["address"], r.get("failure") or
                                  ("a waiting page for robots" if r.get("kind") == "refused" and r.get("status") == 200
                                   else "status %s" % r.get("status"))))
    for r in rows:
        if r.get("kind") == "pdf" and r["class"] in ("official", "to review") and pdf_state(r) not in ("ok",) \
                and not pdf_state(r).startswith("unreadable"):
            reasons.append("%s: %s" % (r["address"], pdf_state(r)))
    for r in rows:
        if r["class"] == "never" and r.get("kind") in ("pdf", "never"):
            address = r.get("address") or ""
            reasons.append("%s: %s" % (address, "an address with a session token or a login"
                                      if TOKEN_RE.search(address) or is_login(address)
                                      else "a host of the class \"never\""))
    for r in listed:
        reasons.append("the index page %s lists the title, but the scan found no PDF link beside it"
                       % r["final_address"])
    for r in rows:
        if r.get("kind") == "status" and r not in refused:
            reasons.append("%s: status %s" % (r["address"], r.get("status")))
    for r in pages:
        if not r["page"].get("pdf_addresses") and r["page"].get("offers"):
            reasons.append("the official page %s shows \"%s\", but the scan found no PDF address on it"
                           % (r["final_address"], r["page"]["offers"]))
            break
    if incomplete and pages:
        reasons.append("the official page %s has more PDF addresses than the scan requests for one paper"
                       % pages[0]["final_address"])
    if result.get("error"):
        reasons.append("the scan of this entry ended with a fault (%s)" % result["error"])
    elif not rows:
        reasons.append("the entry has no address of an official page and no address rule for its venue")
    elif not reasons and not pages and all(r["class"] == "free copy elsewhere" for r in rows):
        reasons.append("the entry has no address of an official page and no address rule for its venue")
    elif not reasons and not pages:
        reasons.append("no request reached the official page of the paper (%s)" % ", ".join(
            "%s: %s" % (r["address"], "status %s" % r.get("status") if r.get("kind") == "status" else
                        "a page that does not show the title" if r.get("kind") == "page" else
                        pdf_state(r) if r.get("kind") == "pdf" else r.get("kind"))
            for r in [r for r in rows if r["class"] != "free copy elsewhere"][:4]))
    elif not reasons:
        reasons.append("the scan read the official page, but its search for the PDF is incomplete")
    if out["verdict"] == "not checked":
        out["evidence"] = ". ".join(reasons)[:900]
    elif reasons:
        out["evidence"] += ". Official source not checked: " + ". ".join(reasons)[:500]
    return with_hand_check(out, sources, refused=bool(refused))


def with_hand_check(out, sources, refused=False):
    """The verdict after the hand check of scripts/pdf_sources.json, where the scan left the official source open.

    A hand check never replaces a verdict that the scan proved. It is recorded
    with its method and its date, and `apply` does not use it: a link changes
    only after the proof of the scan. A hand check with the verdict "not
    checked" records a search that found no official source, or an address
    that a person still has to open. After a refused request of the scan, a
    hand check sets "no free PDF" only when its key `page` names the official
    page that was read by hand. The evidence then shows that page."""
    hand = sources.hand_checks.get(out.get("id"))
    if not isinstance(hand, dict) or hand.get("verdict") not in VERDICTS or out["official_state"] != "not checked":
        return out
    note = "hand check of %s: %s" % (hand.get("date", ""), hand.get("method", ""))
    scan = out["evidence"]
    if hand["verdict"] == "not checked":
        out["open"] = hand.get("address", "")
    elif hand["verdict"] == "official free PDF":
        out.update(verdict="official free PDF", address=hand.get("address", ""), official_state="free",
                   source=sources.label_of(hand.get("address", "")) if hand.get("address") else "")
    elif hand["verdict"] == "no free PDF":
        if refused and not hand.get("page"):
            out["open"] = hand.get("address", "")
            note += (" (not used for the verdict: a request of the scan was refused, and this check names no "
                     "official page that was read by hand)")
        else:
            out["official_state"] = "no free PDF"
            if out["verdict"] == "not checked":
                out["verdict"] = "no free PDF"
            if refused:
                note += ". Official page read by hand: %s" % hand["page"]
                scan = ""
    elif hand["verdict"] == "free copy elsewhere":
        if out["verdict"] == "not checked":
            out.update(verdict="free copy elsewhere", address=hand.get("address", ""),
                       source=sources.label_of(hand.get("address", "")) if hand.get("address") else "")
        out["copy_elsewhere"] = out["copy_elsewhere"] or hand.get("address", "")
        if hand.get("official") == "no free PDF":
            out["official_state"] = "no free PDF"
    out["by"] = "hand check"
    out["evidence"] = (note + (". The scan: " + scan if scan else ""))[:1200]
    return out


# --------------------------------------------------------------------------
# Commands
# --------------------------------------------------------------------------

def load(root):
    data = read_json(os.path.join(root, DATA))
    sources = Sources(read_json(os.path.join(root, SOURCES)))
    return data, sources


def today():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")


def write_report(out_dir, name, report, sources, title):
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, name + ".json"), "w", encoding="utf-8") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=1)
    verdicts = [verdict_of(r, sources) for r in report["papers"]]
    lines = ["# %s of %s" % (title, report["checked"]), ""]
    lines.append("%d paper(s) were checked. The file `%s.json` contains every request with its answer." %
                 (len(verdicts), name))
    lines += ["", "| Verdict | Papers |", "|---|---|"]
    for v in VERDICTS:
        lines.append("| %s | %d |" % (v, sum(1 for x in verdicts if x["verdict"] == v)))
    with_local = {r["id"] for r in report["papers"] if r.get("local")}
    lines += ["", "Papers with a paper link into `data/`: %d. Of these: %s." % (
        len(with_local), ", ".join("%s %d" % (v, sum(1 for x in verdicts if x["verdict"] == v and x["id"] in with_local))
                                   for v in VERDICTS))]
    by_hand = sum(1 for x in verdicts if x.get("by") == "hand check")
    if by_hand:
        lines += ["", "%d verdict(s) come from a hand check that `scripts/pdf_sources.json` records "
                      "with its method and its date." % by_hand]
    if not report.get("poppler"):
        lines += ["", "The programs pdfinfo and pdftotext were not installed, so no PDF could be read."]
    for v in VERDICTS:
        rows = [x for x in verdicts if x["verdict"] == v]
        if not rows:
            continue
        lines += ["", "## %s (%d)" % (v[0].upper() + v[1:], len(rows)), "", "| Id | Address | Evidence |", "|---|---|---|"]
        for x in rows:
            lines.append("| %s | %s | %s |" % (x["id"], x["address"], x["evidence"].replace("|", "/")[:600]))
    with open(os.path.join(out_dir, name + ".md"), "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")
    return verdicts


def safe_scan(entry, sources, pause):
    """The scan of one entry. A fault in one entry must not end the scan of the others."""
    try:
        return scan_entry(entry, sources, pause)
    except Exception as exc:                                  # pragma: no cover
        return {"id": entry.get("id"), "type": entry.get("type"), "year": entry.get("year"),
                "title": entry.get("title"), "checked": today(), "venue_rule": "", "requests": [],
                "local": [l.get("url") for l in paper_links_into_data(entry)], "left_out": [],
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}


def cmd_scan(args):
    data, sources = load(args.root)
    entries = [e for e in data["publications"] if isinstance(e, dict) and e.get("type") in SCAN_TYPES]
    if args.ids:
        wanted = {i.strip() for i in args.ids.split(",") if i.strip()}
        entries = [e for e in data["publications"] if isinstance(e, dict) and e.get("id") in wanted]
        missing = wanted - {e.get("id") for e in entries}
        if missing:
            print("Unknown id: %s" % ", ".join(sorted(missing)))
            return 2
    if not have_poppler():
        print("note: pdfinfo and pdftotext are not installed. Every PDF will be \"not checked\".")
    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        papers = list(pool.map(lambda e: safe_scan(e, sources, args.pause), entries))
    report = {"checked": today(), "client": CLIENT, "pause_seconds": args.pause, "poppler": have_poppler(),
              "seconds": round(time.monotonic() - started), "papers": papers}
    if args.update:
        # A second pass: the new records take the place of the records of the same ids in an earlier report.
        earlier = read_json(args.update)
        fresh = {p["id"]: p for p in papers}
        merged = [fresh.pop(p.get("id"), p) for p in earlier.get("papers", [])]
        report["papers"] = merged + list(fresh.values())
        report["updated"] = sorted(p["id"] for p in papers)
        report["first_scan"] = earlier.get("first_scan") or earlier.get("checked")
        report["poppler"] = report["poppler"] and earlier.get("poppler", True)
    verdicts = write_report(args.out, "open_pdfs", report, sources, "Search for free PDFs")
    for v in VERDICTS:
        print("%-22s %d" % (v, sum(1 for x in verdicts if x["verdict"] == v)))
    print("requests: %d, seconds: %d" % (sum(len(p["requests"]) for p in papers), report["seconds"]))
    return 0


def cmd_probe(args):
    """Prove single addresses. The file lists addresses, separated by spaces or line ends.

    An id before an address (p0001 https://...) names the entry whose title and
    page range the proof uses. A line that begins with # is a comment."""
    data, sources = load(args.root)
    by_id = {e.get("id"): e for e in data["publications"] if isinstance(e, dict)}
    jobs, eid = [], ""
    with open(args.addresses, encoding="utf-8") as handle:
        for line in handle:
            if line.lstrip().startswith("#"):
                continue
            for token in line.split():
                if re.fullmatch(r"p\d{4}", token):
                    eid = token                     # the id names the entry of the next address
                else:
                    jobs.append((eid, token))
                    eid = ""

    def run(job):
        eid, address = job
        entry = by_id.get(eid, {"id": eid, "title": "", "venue": ""})
        rows = [request_row(address, "probe", entry, sources, args.pause, keep_text=True)]
        if rows[0]["kind"] == "page" and args.follow:
            for item in rows[0]["page"]["pdf_addresses"][:args.follow]:
                rows.append(request_row(item["address"], "%s on %s" % (item["how"], rows[0]["final_address"]),
                                        entry, sources, args.pause, keep_text=True))
        return {"id": eid or address, "type": entry.get("type"), "year": entry.get("year"),
                "title": entry.get("title"), "requests": rows, "local": [], "left_out": []}

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        papers = list(pool.map(run, jobs))
    report = {"checked": today(), "client": CLIENT, "pause_seconds": args.pause, "poppler": have_poppler(),
              "papers": papers}
    write_report(args.out, "open_pdfs_probe", report, sources, "Proof of single addresses")
    for p in papers:
        for r in p["requests"]:
            print("%s | %s | %s | %s" % (p["id"], r["address"], r.get("status") or r.get("failure"),
                                         pdf_state(r) if r.get("kind") == "pdf" else r.get("kind")))
    return 0


def official_address(row, sources):
    """The address that a link receives: an https address on an official host, without a token."""
    for address in (row["address"], row.get("final_address") or ""):
        if address.lower().startswith("https://") and sources.class_of(address) == "official" \
                and not sources.is_resolver(address):
            return address
    return ""


def planned_changes(data, report, sources):
    """The changes that `apply` makes: one item per paper link into data/ of a paper with an official PDF."""
    by_id = {e.get("id"): e for e in data["publications"] if isinstance(e, dict)}
    plan, notes = [], []
    for result in report["papers"]:
        entry = by_id.get(result.get("id"))
        if not entry or entry.get("type") not in SCAN_TYPES:
            continue
        v = verdict_of(result, sources)
        if v["verdict"] != "official free PDF":
            continue
        links = paper_links_into_data(entry)
        if not links:
            continue
        row = next((r for r in result["requests"] if r["address"] == v["address"] and pdf_state(r) == "ok"), None)
        if v.get("by") != "scan" or row is None:
            notes.append("%s: the official PDF %s was confirmed by hand and not by the scan. A link changes only "
                         "after the proof of the scan" % (entry["id"], v["address"]))
            continue
        address = official_address(row, sources)
        if not address:
            notes.append("%s: the official PDF has no https address on an official host (%s)" % (entry["id"], v["address"]))
            continue
        if len(links) > 1:
            notes.append("%s: %d paper links into data/. Decide by hand which one the official PDF replaces"
                         % (entry["id"], len(links)))
            continue
        link = links[0]
        others = [l for l in entry["links"] if l is not link and isinstance(l, dict)]
        if any((l.get("url") or "").strip() == address for l in others):
            notes.append("%s: another link of the entry already has the official address %s. Decide by hand"
                         % (entry["id"], address))
            continue
        if any((l.get("label") or "").strip() == "PDF" for l in others):
            notes.append("%s: another link of the entry already has the label PDF. Decide by hand" % entry["id"])
            continue
        plan.append({"id": entry["id"], "link": link, "old_label": link.get("label"), "old_url": link.get("url"),
                     "new_url": address, "pdf_source": v["source"],
                     "checked": result.get("checked") or report["checked"],
                     "pages": row["pdf"]["pages"], "range_pages": row["pdf"].get("range_pages"),
                     "title_found": row["pdf"]["title_found"], "status": row["status"]})
    return plan, notes


def cmd_apply(args):
    data, sources = load(args.root)
    report = read_json(args.report)
    plan, notes = planned_changes(data, report, sources)
    for item in plan:
        print("%s: '%s' %s -> PDF %s (source %s, %d page(s), title %s)" % (
            item["id"], item["old_label"], item["old_url"], item["new_url"], item["pdf_source"],
            item["pages"], item["title_found"]))
    for note in notes:
        print("note: " + note)
    print("%d link(s) %s." % (len(plan), "would change" if args.dry_run else "changed"))
    if args.dry_run or not plan:
        return 0
    for item in plan:
        link = item["link"]
        link["local"] = item["old_url"]
        link["url"] = item["new_url"]
        link["label"] = "PDF"
        link["pdf_source"] = item["pdf_source"]
        link["checked"] = item["checked"]
        if item["old_label"] != "PDF":
            link["local_label"] = item["old_label"]
    write_data(os.path.join(args.root, DATA), data)
    if args.csv:
        import csv
        with open(args.csv, "w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["id", "old_label", "local", "new_url", "pdf_source", "checked", "status", "pdf",
                             "pages", "pages_of_entry", "title_found"])
            for item in plan:
                writer.writerow([item["id"], item["old_label"], item["old_url"], item["new_url"], item["pdf_source"],
                                 item["checked"], item["status"], "%PDF-", item["pages"], item["range_pages"] or "",
                                 item["title_found"]])
    return 0


def cmd_revert(args):
    data, _ = load(args.root)
    done = 0
    for entry in data["publications"]:
        if not isinstance(entry, dict) or entry.get("id") != args.id:
            continue
        for link in entry.get("links") or []:
            if isinstance(link, dict) and link.get("local"):
                link["url"] = link.pop("local")
                link["label"] = link.pop("local_label", "PDF")
                link.pop("pdf_source", None)
                link.pop("checked", None)
                done += 1
    if not done:
        print("%s has no link with the key 'local'." % args.id)
        return 1
    write_data(os.path.join(args.root, DATA), data)
    print("%s: %d link(s) restored." % (args.id, done))
    print("The restored link points into data/ again. Raise the limit data_links_papers in "
          "scripts/check_limits.json by %d in the same commit, so that scripts/check_site.py passes." % done)
    return 0


def cmd_list(args):
    data, sources = load(args.root)
    report = read_json(args.report)
    by_id = {e.get("id"): e for e in data["publications"] if isinstance(e, dict)}
    rows = []
    for result in report["papers"]:
        v = verdict_of(result, sources)
        entry = by_id.get(result.get("id"), {})
        local = [l.get("local") or l.get("url") for l in entry.get("links") or []
                 if is_data_link(l) and is_paper_label(l.get("label")) or (isinstance(l, dict) and l.get("local"))]
        rows.append({"id": v["id"], "year": entry.get("year"), "type": entry.get("type"),
                     "title": entry.get("title"), "venue": entry.get("venue"), "local": ", ".join(local),
                     "verdict": v["verdict"], "address": v["address"], "source": v["source"],
                     "official_state": v["official_state"], "copy_elsewhere": v["copy_elsewhere"],
                     "by": v.get("by", "scan"), "open": v.get("open", ""), "evidence": v["evidence"]})
    if args.verdict:
        rows = [r for r in rows if r["verdict"] == args.verdict]
    if args.csv:
        import csv
        with open(args.csv, "w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]) if rows else ["id"])
            writer.writeheader()
            writer.writerows(rows)
    for r in rows:
        print("%s | %s | %s | %s" % (r["id"], r["verdict"], r["address"], r["evidence"][:200]))
    print("%d row(s)." % len(rows))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Search for the free PDF of every paper of the list.")
    parser.add_argument("--root", default=ROOT, help="the folder of the site (default: the folder above scripts/)")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("scan", help="request the candidates of every paper and write the report")
    p.add_argument("--out", required=True)
    p.add_argument("--ids", default="", help="check only these entries, separated by commas (a test)")
    p.add_argument("--update", default="", help="with --ids: an earlier report. Its records of these entries "
                                                "are replaced, and the others are kept (a second pass)")
    p.add_argument("--pause", type=float, default=PAUSE)
    p.add_argument("--workers", type=int, default=WORKERS)
    p = sub.add_parser("probe", help="prove single addresses (a hand check)")
    p.add_argument("--out", required=True)
    p.add_argument("--addresses", required=True, help="a file with addresses. An id before an address names its entry")
    p.add_argument("--follow", type=int, default=3, help="also request this number of PDF addresses of a page")
    p.add_argument("--pause", type=float, default=PAUSE)
    p.add_argument("--workers", type=int, default=WORKERS)
    p = sub.add_parser("apply", help="write the official addresses into the data file")
    p.add_argument("--report", required=True)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--csv", default="", help="also write the changes to this file")
    p = sub.add_parser("revert", help="restore the local link of one entry")
    p.add_argument("id")
    p = sub.add_parser("list", help="print the verdict of every paper of a report")
    p.add_argument("--report", required=True)
    p.add_argument("--verdict", default="", choices=("",) + VERDICTS)
    p.add_argument("--csv", default="")
    args = parser.parse_args(argv)
    return {"scan": cmd_scan, "probe": cmd_probe, "apply": cmd_apply, "revert": cmd_revert,
            "list": cmd_list}[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
