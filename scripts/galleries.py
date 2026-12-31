#!/usr/bin/env python3
"""Photo galleries of the site: one data file, one page.

    python3 scripts/galleries.py scan <folder>   read the image files and write the photo lists
    python3 scripts/galleries.py render          write the gallery cards into photos.htm
    python3 scripts/galleries.py check [folder]  test the data file, the page and, with a folder, the files

assets/galleries.json is the only source of the galleries. Its key "base" is
the address of the folder with the image files, as seen from photos.htm. The
image files are stored outside this repository (see scripts/README.md, "The
photo galleries"), so `scan` and the file tests of `check` need the path of a
local copy of that folder: <folder>/<gallery id>/001.jpg and
<folder>/<gallery id>/thumbs/001.webp.

The script uses only the Python standard library.
"""
import html
import json
import os
import re
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "assets", "galleries.json")
PAGE = os.path.join(ROOT, "photos.htm")
INDEX = os.path.join(ROOT, "assets", "search-index.json")
INDEX_KIND = "photos"
START = "<!-- galleries:start (written by scripts/galleries.py render) -->"
END = "<!-- galleries:end -->"
ID_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[a-z0-9]+(-[a-z0-9]+)*$")
DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
THUMB_HEIGHT = 280
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def load():
    with open(DATA, encoding="utf-8") as f:
        return json.load(f)


def save(data):
    """One line per photo list keeps the file readable and the diffs small."""
    text = json.dumps(data, ensure_ascii=False, indent="\t")
    text = re.sub(r"\[\s*(\d+),\s*(\d+),\s*(\d+)\s*\]", r"[\1, \2, \3]", text)
    text = re.sub(r"\],\s+\[(?=\d)", "], [", text)
    with open(DATA, "w", encoding="utf-8", newline="\n") as f:
        f.write(text + "\n")


def jpeg_facts(path):
    """Width, height and the metadata segments of a JPEG file."""
    with open(path, "rb") as f:
        data = f.read()
    if data[:2] != b"\xff\xd8":
        raise ValueError("not a JPEG file")
    i, size, meta = 2, None, []
    while i + 4 <= len(data):
        if data[i] != 0xFF:
            raise ValueError("damaged JPEG file")
        m = data[i + 1]
        if m == 0xFF:
            i += 1
            continue
        if m == 0xDA:
            break
        ln = struct.unpack(">H", data[i + 2:i + 4])[0]
        body = data[i + 4:i + 2 + ln]
        if m in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            h, w = struct.unpack(">HH", body[1:5])
            size = (w, h)
        elif m == 0xFE:
            meta.append("comment")
        elif 0xE1 <= m <= 0xEF:
            colour = (m == 0xE2 and body.startswith(b"ICC_PROFILE\0")) or (m == 0xEE and body.startswith(b"Adobe"))
            if not colour:
                meta.append("APP%d" % (m - 0xE0))
        i += 2 + ln
    if size is None:
        raise ValueError("no image size found")
    return size[0], size[1], meta


def webp_has_metadata(path):
    """True when a WebP file has an EXIF or XMP chunk."""
    with open(path, "rb") as f:
        data = f.read()
    if data[:4] != b"RIFF" or data[8:12] != b"WEBP":
        raise ValueError("not a WebP file")
    i, found = 12, False
    while i + 8 <= len(data):
        tag = data[i:i + 4]
        size = struct.unpack("<I", data[i + 4:i + 8])[0]
        found = found or tag in (b"EXIF", b"XMP ")
        i += 8 + size + (size & 1)
    return found


def thumb_width(w, h):
    return max(1, int(w * THUMB_HEIGHT / h + 0.5))


def local_galleries(data):
    return [g for g in data["galleries"] if not g.get("url")]


def cmd_scan(folder):
    data = load()
    total = 0
    for g in local_galleries(data):
        d = os.path.join(folder, g["id"])
        if not os.path.isdir(d):
            print("%s: no folder, photo list unchanged" % g["id"])
            total += len(g.get("photos", []))
            continue
        photos = []
        for name in sorted(os.listdir(d)):
            m = re.match(r"^([0-9]{3})\.jpg$", name)
            if not m:
                continue
            w, h, _ = jpeg_facts(os.path.join(d, name))
            photos.append([int(m.group(1)), w, h])
        g["photos"] = photos
        total += len(photos)
        print("%s: %d photos" % (g["id"], len(photos)))
    save(data)
    print("%d photos in %d local galleries" % (total, len(local_galleries(data))))
    return 0


def date_label(g):
    y1, m1, d1 = (int(x) for x in g["from"].split("-"))
    y2, m2, d2 = (int(x) for x in g["to"].split("-"))
    if (y1, m1, d1) == (y2, m2, d2):
        return "%d %s" % (d1, MONTHS[m1 - 1])
    if (y1, m1) == (y2, m2):
        return "%d–%d %s" % (d1, d2, MONTHS[m1 - 1])
    return "%d %s – %d %s" % (d1, MONTHS[m1 - 1], d2, MONTHS[m2 - 1])


def rendered(data):
    """The cards of the overview, as static HTML. The script of the page adds the
    covers and translates the dates, so the list also works without JavaScript."""
    e = html.escape
    out, year = [START], None
    galleries = sorted(data["galleries"], key=lambda g: g["from"], reverse=True)
    for g in galleries:
        y = g["from"][:4]
        if y != year:
            if year is not None:
                out.append("\t</ul>")
            out.append("")
            out.append('\t<h2 class="section-heading photo-year" id="y%s">%s</h2>' % (y, y))
            out.append('\t<ul class="gallery-cards">')
            year = y
        title = e(g["title"], quote=False)
        if g.get("place"):
            title += " — " + e(g["place"], quote=False)
        if g.get("url"):
            href, count = e(g["url"]), ""
        else:
            href = "photos.htm?g=" + g["id"] if data.get("online") else ""
            n = len(g.get("photos", []))
            count = " · %d photo%s" % (n, "" if n == 1 else "s")
        name = '<a href="%s">%s</a>' % (href, title) if href else title
        out.append('\t\t<li data-gallery="%s">%s · %s%s</li>' % (g["id"], name, date_label(g), count))
    if year is not None:
        out.append("\t</ul>")
    out.append("")
    out.append("\t" + END)
    return "\n".join(out)


def page_parts():
    with open(PAGE, encoding="utf-8") as f:
        text = f.read()
    a, b = text.find(START), text.find(END)
    if a < 0 or b < a:
        raise ValueError("photos.htm lacks the markers of the gallery list")
    return text[:a], text[a:b + len(END)], text[b + len(END):]


def index_lines(data):
    """One line of assets/search-index.json per gallery."""
    out = []
    for g in sorted(data["galleries"], key=lambda g: g["from"], reverse=True):
        if not g.get("url") and not data.get("online"):
            continue                           # no line for a gallery whose photos are not online
        if g.get("url"):
            snippet, url = "Photo album on another site, %s." % g["from"][:4], g["url"]
        else:
            where = (g["place"] + ", " if g.get("place") else "") + date_label(g) + " " + g["from"][:4]
            snippet = "Photo gallery: %s, %d photos." % (where, len(g.get("photos", [])))
            url = "photos.htm?g=" + g["id"]
        entry = {"kind": INDEX_KIND, "title": g["title"], "snippet": snippet, "url": url}
        out.append("\t\t" + json.dumps(entry, ensure_ascii=False, separators=(", ", ": ")).replace("{", "{ ", 1)[:-1] + " }")
    return out


def index_text(data):
    """assets/search-index.json with the gallery lines of the data file at its end."""
    with open(INDEX, encoding="utf-8") as f:
        lines = f.read().split("\n")
    marker = '"kind": "%s"' % INDEX_KIND
    lines = [ln for ln in lines if marker not in ln]
    end = max(i for i, ln in enumerate(lines) if ln.strip() == "]")
    last = max(i for i in range(end) if lines[i].strip())
    while end - 1 > last:                      # empty lines before the bracket
        del lines[end - 1]
        end -= 1
    new = index_lines(data)
    if new:
        lines[last] = lines[last].rstrip().rstrip(",") + ","
        lines[end:end] = [""] + [ln + "," for ln in new[:-1]] + [new[-1]]
    else:
        lines[last] = lines[last].rstrip().rstrip(",")
    return "\n".join(lines)


def cmd_render():
    data = load()
    before, _, after = page_parts()
    with open(PAGE, "w", encoding="utf-8", newline="\n") as f:
        f.write(before + rendered(data) + after)
    text = index_text(data)
    json.loads(text)
    with open(INDEX, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("photos.htm and assets/search-index.json: gallery list written")
    return 0


def problems(folder=None):
    """All faults of the data file and the page. With a folder, also the faults of the files."""
    out = []
    try:
        data = load()
    except (OSError, ValueError) as exc:
        return ["assets/galleries.json cannot be read: %s" % exc], (0, 0, 0)
    if not isinstance(data.get("base"), str) or not re.match(r"^([a-z0-9-]+/)+$|^https://[^\s\"'<>]+/$", data.get("base", "")):
        out.append("'base' must be a folder of the site with a closing slash, or an https address with a closing slash")
    elif data["base"].split("/")[0] in ("data",):
        out.append("'base' must not be the unpublished folder data/")
    if not isinstance(data.get("online"), bool):
        out.append("'online' must be true or false")
    seen, n_photos, n_external = set(), 0, 0
    for g in data.get("galleries", []):
        gid = g.get("id", "")
        where = gid or "(gallery without id)"
        if not ID_RE.match(gid):
            out.append("%s: the id must have the form yyyy-mm-name in ASCII" % where)
        if gid in seen:
            out.append("%s: the id is used twice" % where)
        seen.add(gid)
        for key in ("title", "from", "to", "kind"):
            if not isinstance(g.get(key), str) or not g[key].strip():
                out.append("%s: '%s' is missing" % (where, key))
        if g.get("kind") not in ("conference", "laboratory"):
            out.append("%s: 'kind' must be conference or laboratory" % where)
        if not (DATE_RE.match(g.get("from", "")) and DATE_RE.match(g.get("to", "")) and g["from"] <= g["to"]):
            out.append("%s: 'from' and 'to' must be dates yyyy-mm-dd in this order" % where)
        elif gid[:7] != g["from"][:7]:
            out.append("%s: the id does not start with the year and month of 'from'" % where)
        if g.get("url"):
            n_external += 1
            if not g["url"].startswith("https://"):
                out.append("%s: the address of an external album must start with https://" % where)
            if g.get("photos"):
                out.append("%s: an external album has no photo list" % where)
            continue
        photos = g.get("photos", [])
        numbers = [p[0] for p in photos if isinstance(p, list) and len(p) == 3]
        if len(numbers) != len(photos) or any(not all(isinstance(v, int) and v > 0 for v in p) for p in photos):
            out.append("%s: every photo is a list [number, width, height] of positive whole numbers" % where)
            continue
        if not photos:
            out.append("%s: the gallery has no photo" % where)
        if numbers != sorted(set(numbers)) or any(n > 999 for n in numbers):
            out.append("%s: the photo numbers must rise, without a repeated number, up to 999" % where)
        cover = g.get("cover", 0)
        if not isinstance(cover, int) or (cover and cover not in numbers):
            out.append("%s: 'cover' must be 0 or the number of a listed photo" % where)
        captions = g.get("captions", {})
        if not isinstance(captions, dict) or any(
                not (k.isdigit() and int(k) in numbers and str(int(k)) == k and isinstance(v, str) and v.strip() == v and v)
                for k, v in captions.items()):
            out.append("%s: 'captions' maps the number of a listed photo to a text" % where)
        n_photos += len(photos)
        if folder:
            out.extend(file_problems(folder, g, photos))
    if folder:
        known = {g["id"] for g in local_galleries(data)}
        for name in sorted(os.listdir(folder)):
            if os.path.isdir(os.path.join(folder, name)) and not name.startswith(".") and name not in known:
                out.append("%s: the folder is no gallery of assets/galleries.json" % name)
    try:
        if page_parts()[1] != rendered(data):
            out.append("photos.htm: the gallery list differs from assets/galleries.json "
                       "(run python3 scripts/galleries.py render)")
    except (OSError, ValueError) as exc:
        out.append("photos.htm: %s" % exc)
    try:
        with open(INDEX, encoding="utf-8") as f:
            if f.read() != index_text(data):
                out.append("assets/search-index.json: the gallery lines differ from assets/galleries.json "
                           "(run python3 scripts/galleries.py render)")
    except (OSError, ValueError) as exc:
        out.append("assets/search-index.json: %s" % exc)
    return out, (len(data.get("galleries", [])) - n_external, n_external, n_photos)


def file_problems(folder, g, photos):
    out = []
    d = os.path.join(folder, g["id"])
    if not os.path.isdir(d):
        return ["%s: the folder is missing" % g["id"]]
    listed = set()
    for n, w, h in photos:
        jpg, thumb = "%03d.jpg" % n, os.path.join("thumbs", "%03d.webp" % n)
        listed.update((jpg, thumb))
        try:
            fw, fh, meta = jpeg_facts(os.path.join(d, jpg))
            if (fw, fh) != (w, h):
                out.append("%s/%s: the file has %dx%d, the list has %dx%d" % (g["id"], jpg, fw, fh, w, h))
            if meta:
                out.append("%s/%s: the file contains metadata (%s)" % (g["id"], jpg, ", ".join(sorted(set(meta)))))
        except (OSError, ValueError) as exc:
            out.append("%s/%s: %s" % (g["id"], jpg, exc))
        try:
            if webp_has_metadata(os.path.join(d, thumb)):
                out.append("%s/%s: the thumbnail contains metadata" % (g["id"], thumb))
        except (OSError, ValueError) as exc:
            out.append("%s/%s: %s" % (g["id"], thumb, exc))
    for base, _, files in os.walk(d):
        for name in files:
            rel = os.path.relpath(os.path.join(base, name), d)
            if rel not in listed and not name.startswith("."):
                out.append("%s/%s: the file is not listed" % (g["id"], rel))
    return out


def cmd_check(folder=None):
    found, (local, external, photos) = problems(folder)
    for line in found:
        print("  " + line)
    print("%d local galleries, %d external albums, %d photos%s"
          % (local, external, photos, "" if folder else " (the image files were not read: no folder given)"))
    print("RESULT: %s" % ("FAIL (%d problems)" % len(found) if found else "pass"))
    return 1 if found else 0


def main(argv):
    if len(argv) >= 2 and argv[1] == "scan" and len(argv) == 3:
        return cmd_scan(argv[2])
    if len(argv) == 2 and argv[1] == "render":
        return cmd_render()
    if len(argv) in (2, 3) and argv[1] == "check":
        return cmd_check(argv[2] if len(argv) == 3 else None)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
