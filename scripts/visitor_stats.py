#!/usr/bin/env python3
"""Monthly copy of the visitor statistics (standard library only).

    python3 scripts/visitor_stats.py update              read the complete months that assets/visitors.json
                                                         lacks from the counter, and write them into the file
    python3 scripts/visitor_stats.py update --dry-run    the same, without writing the file
    python3 scripts/visitor_stats.py selftest            test the program against a small server on this computer

The counter is GoatCounter. Its code is counter.code of assets/site.json, and
counter.since is the day on which the count started. While the code is empty,
"update" does nothing and ends with success. The token of the API comes from the
variable GOATCOUNTER_TOKEN and is never printed. The program reads two routes of
the API: /api/v0/stats/total (the number of the month) and /api/v0/stats/hits
(the numbers per page, 100 pages per request).

A month is stored when it is complete (UTC). A stored month is never read again,
so the file keeps its numbers when the service loses them. Exit codes: 0 done,
1 a request or the answer of the service failed, 2 wrong use or settings.
"""
import argparse
import calendar
import datetime
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SETTINGS = "assets/site.json"
OUTPUT = "assets/visitors.json"
CODE_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
PATH_RE = re.compile(r"^/[A-Za-z0-9._~/%-]{0,199}$")
OTHER = "(other)"
PAGE_SIZE = 100            # the largest value that the API accepts
MAX_REQUESTS = 20          # per month: 2000 pages, the rest is added up under (other)
MAX_MONTHS = 36            # per run
PAUSE = 0.35               # the API allows 4 requests per second


class Failure(Exception):
    pass


def month_range(year, month):
    last = calendar.monthrange(year, month)[1]
    return ("%04d-%02d-01T00:00:00Z" % (year, month), "%04d-%02d-%02dT23:59:59Z" % (year, month, last))


def months_between(first, last):
    """The months from first to last, both (year, month), in order."""
    out = []
    year, month = first
    while (year, month) <= last:
        out.append((year, month))
        month += 1
        if month == 13:
            year, month = year + 1, 1
    return out


def months_to_read(stored, since, today):
    """The complete months that the file lacks: after the last stored month, or from the month of since."""
    last_complete = (today.year, today.month - 1) if today.month > 1 else (today.year - 1, 12)
    if stored:
        year, month = (int(x) for x in max(stored).split("-"))
        first = (year, month + 1) if month < 12 else (year + 1, 1)
    else:
        first = (since.year, since.month)
    todo = months_between(first, last_complete)
    return todo[:MAX_MONTHS]


def get(base, route, query, token, pause=PAUSE):
    url = base + route + "?" + urllib.parse.urlencode(query)
    for attempt in range(4):
        req = urllib.request.Request(url, headers={
            "Authorization": "Bearer " + token, "Content-Type": "application/json",
            "User-Agent": "visitor_stats.py (monthly copy of the statistics of a homepage)"})
        try:
            with urllib.request.urlopen(req, timeout=60) as fh:
                body = fh.read()
            time.sleep(pause)
            try:
                return json.loads(body.decode("utf-8"))
            except ValueError:
                raise Failure("%s: the answer is no JSON" % route)
        except urllib.error.HTTPError as exc:
            if exc.code == 429 and attempt < 3:
                wait = exc.headers.get("X-Rate-Limit-Reset") or "2"
                time.sleep(min(30, float(wait) + 1) if re.match(r"^\d+(\.\d+)?$", wait) else 3)
                continue
            if exc.code in (401, 403):
                raise Failure("%s: the service refused the token (HTTP %d). The token needs the permission "
                              "to read statistics." % (route, exc.code))
            raise Failure("%s: HTTP %d" % (route, exc.code))
        except (urllib.error.URLError, OSError) as exc:
            if attempt < 3:
                time.sleep(3 * (attempt + 1))
                continue
            raise Failure("%s: %s" % (route, getattr(exc, "reason", exc)))
    raise Failure("%s: no answer" % route)


def read_month(base, token, year, month, pause=PAUSE):
    """{"visits": n, "pages": {path: n}} of one month."""
    start, end = month_range(year, month)
    total = get(base, "/api/v0/stats/total", {"start": start, "end": end}, token, pause)
    visits = total.get("total") if isinstance(total, dict) else None
    events = total.get("total_events", 0) if isinstance(total, dict) else None
    if type(visits) is not int or type(events) is not int or visits < events or events < 0:
        raise Failure("stats/total of %04d-%02d has no usable number" % (year, month))
    visits -= events           # an event is no view of a page
    pages, seen = {}, []
    for _ in range(MAX_REQUESTS):
        query = {"start": start, "end": end, "limit": PAGE_SIZE}
        if seen:
            query["exclude_paths"] = ",".join(str(i) for i in seen)
        answer = get(base, "/api/v0/stats/hits", query, token, pause)
        hits = answer.get("hits") if isinstance(answer, dict) else None
        if not isinstance(hits, list):
            raise Failure("stats/hits of %04d-%02d has no list 'hits'" % (year, month))
        new = 0
        for hit in hits:
            if not isinstance(hit, dict) or type(hit.get("count")) is not int or hit["count"] < 0 \
                    or type(hit.get("path_id")) is not int or not isinstance(hit.get("path"), str):
                raise Failure("stats/hits of %04d-%02d has a row without count, path_id or path" % (year, month))
            if hit["path_id"] in seen:
                continue
            seen.append(hit["path_id"])
            new += 1
            if hit.get("event"):
                continue
            path = hit["path"] if PATH_RE.match(hit["path"]) else OTHER
            pages[path] = pages.get(path, 0) + hit["count"]
        if not answer.get("more") or not new:
            break
    listed = sum(pages.values())
    if listed > visits:
        # The two routes count at different moments. The pages are the finer record.
        visits = listed
    if visits > listed:
        pages[OTHER] = pages.get(OTHER, 0) + visits - listed
    ordered = dict(sorted(pages.items(), key=lambda kv: (kv[0] == OTHER, -kv[1], kv[0])))
    return {"visits": visits, "pages": ordered}


def load_json(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
        return json.load(fh)


def update(args):
    try:
        counter = load_json(SETTINGS).get("counter") or {}
        data = load_json(OUTPUT)
    except (OSError, ValueError) as exc:
        print("The settings or the file of the totals cannot be read: %s" % exc)
        return 2
    code, since = counter.get("code") or "", counter.get("since") or ""
    if not code:
        print("counter.code of %s is empty: the count is switched off, and there is nothing to copy." % SETTINGS)
        return 0
    if not CODE_RE.match(code):
        print("counter.code of %s has a wrong form." % SETTINGS)
        return 2
    try:
        since_day = datetime.date(*(int(x) for x in since.split("-")))
    except (ValueError, TypeError):
        print("counter.since of %s must be a day as YYYY-MM-DD." % SETTINGS)
        return 2
    token = os.environ.get("GOATCOUNTER_TOKEN", "").strip()
    if not token:
        print("The variable GOATCOUNTER_TOKEN is empty. Create an API token at the counter (permission "
              "to read statistics) and store it as the repository secret GOATCOUNTER_TOKEN.")
        return 1
    today = datetime.date(*(int(x) for x in args.today.split("-"))) if args.today \
        else datetime.datetime.now(datetime.timezone.utc).date()
    base = args.api_base or "https://%s.goatcounter.com" % code
    months = data.setdefault("months", {})
    todo = months_to_read(months, since_day, today)
    if not todo:
        print("The file has every complete month. Nothing to do.")
        return 0
    try:
        for year, month in todo:
            key = "%04d-%02d" % (year, month)
            months[key] = read_month(base, token, year, month, args.pause)
            print("%s: %d visits on %d pages" % (key, months[key]["visits"], len(months[key]["pages"])))
    except Failure as exc:
        print("The copy failed and the file is unchanged: %s" % exc)
        return 1
    data["months"] = dict(sorted(months.items()))
    data["updated"] = today.isoformat()
    if args.dry_run:
        print("--dry-run: the file is not written.")
        return 0
    with open(os.path.join(ROOT, OUTPUT), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    print("Wrote %s (%d months)." % (OUTPUT, len(data["months"])))
    return 0


def selftest():
    """The rules of the months, and the reading of one month from a server on this computer."""
    import http.server
    import threading

    d = datetime.date
    checks = []

    def check(name, got, want):
        checks.append((name, got == want, got, want))

    check("first run in the month after the start", months_to_read({}, d(2027, 1, 20), d(2027, 2, 2)), [(2027, 1)])
    check("first run in the month of the start", months_to_read({}, d(2027, 1, 20), d(2027, 1, 25)), [])
    check("after a stored month", months_to_read({"2027-01": {}}, d(2027, 1, 20), d(2027, 4, 2)),
          [(2027, 2), (2027, 3)])
    check("over the turn of a year", months_to_read({"2027-11": {}}, d(2027, 1, 20), d(2028, 2, 1)),
          [(2027, 12), (2028, 1)])
    check("nothing new", months_to_read({"2027-03": {}}, d(2027, 1, 20), d(2027, 4, 30)), [])
    check("range of a leap month", month_range(2028, 2), ("2028-02-01T00:00:00Z", "2028-02-29T23:59:59Z"))

    rows = [{"count": 250 - i, "path_id": i + 1, "path": "/page%d.htm" % i, "event": False} for i in range(230)]
    rows[5]["path"] = "/<script>"                 # an unusual form goes to (other)
    rows[7]["event"] = True                       # an event is no page
    seen_queries = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            query = urllib.parse.parse_qs(parsed.query)
            seen_queries.append((parsed.path, query, self.headers.get("Authorization")))
            if self.headers.get("Authorization") != "Bearer test-token":
                self.send_response(401)
                self.end_headers()
                return
            if parsed.path == "/api/v0/stats/total":
                body = {"total": sum(r["count"] for r in rows) + 40, "total_events": rows[7]["count"], "total_utc": 0}
            else:
                excluded = {int(x) for x in query.get("exclude_paths", [""])[0].split(",") if x}
                left = [r for r in rows if r["path_id"] not in excluded]
                limit = int(query["limit"][0])
                body = {"hits": left[:limit], "total": 0, "more": len(left) > limit}
            raw = json.dumps(body).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(raw)

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d" % server.server_port
    try:
        month = read_month(base, "test-token", 2027, 1, pause=0)
        page_sum = sum(r["count"] for r in rows) - rows[7]["count"]
        check("visits without the events", month["visits"], page_sum + 40)
        check("pages add up to visits", sum(month["pages"].values()), month["visits"])
        check("(other) holds the unusual path and the rest", month["pages"].get(OTHER), rows[5]["count"] + 40)
        check("(other) stands last", list(month["pages"])[-1], OTHER)
        check("228 pages and (other)", len(month["pages"]), 229)
        check("three requests for 230 rows", sum(1 for p, _, _ in seen_queries if p.endswith("/hits")), 3)
        check("the range of the month is sent", seen_queries[0][1].get("start"), ["2027-01-01T00:00:00Z"])
        try:
            read_month(base, "wrong", 2027, 1, pause=0)
            check("a refused token stops the run", "no failure", "failure")
        except Failure as exc:
            check("a refused token stops the run", "refused the token" in str(exc), True)
    finally:
        server.shutdown()
    failed = [c for c in checks if not c[1]]
    for name, ok, got, want in checks:
        print("  %s %s" % ("ok  " if ok else "FAIL", name) + ("" if ok else ": got %r, expected %r" % (got, want)))
    print("selftest: %d of %d passed" % (len(checks) - len(failed), len(checks)))
    return 1 if failed else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Monthly copy of the visitor statistics.")
    sub = parser.add_subparsers(dest="command")
    up = sub.add_parser("update", help="read the complete months that the file lacks")
    up.add_argument("--dry-run", action="store_true", help="do not write the file")
    up.add_argument("--today", help="the day of the run as YYYY-MM-DD (for a test)")
    up.add_argument("--api-base", help="another address of the API (for a test)")
    up.add_argument("--pause", type=float, default=PAUSE, help=argparse.SUPPRESS)
    sub.add_parser("selftest", help="test the program without the service")
    args = parser.parse_args(argv)
    if args.command == "update":
        return update(args)
    if args.command == "selftest":
        return selftest()
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
