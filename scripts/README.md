# Scripts

This folder contains the check of the site and the two scripts of the migration of May 2026.

| File | Purpose |
|---|---|
| `check_site.py` | Checks the data files, the pages and the links of the site. |
| `check_limits.json` | The highest allowed value of each counter of `check_site.py`. |
| `protected_strings.txt` | Wording that must stay in the pages. |
| `shared_links_allow.txt` | Addresses of links and covers that more than one publication may use. |
| `parse_pubs.py`, `parse_profile.py` | The migration scripts, kept as a record. |

Day to day:

- To add a publication, edit `assets/publications.json`.
- To edit the CV, edit `profile.htm`, `ja/profile.htm` and `pl/profile.htm`.
- After an edit, run `python3 scripts/check_site.py`.

## check_site.py

The script needs Python 3.9 or later and no extra package. It changes no file unless it is called with `--lower-limits`, `--add-limit` or `--json`.

```bash
python3 scripts/check_site.py
```

The script prints every test with its result. The last line starts with `RESULT: pass` or `RESULT: FAIL`. The exit code is 0 for a pass and 1 for a failure. A wrong option or an unknown counter name ends the script with the exit code 2. GitHub runs the same script on every pull request and on every push to `main` and `improvement` (see `.github/workflows/check.yml`).

| Option | Effect |
|---|---|
| `--list` | Also prints the cases behind every counter. |
| `--list NAME` | Also prints the cases behind the counter `NAME`. |
| `--json FILE` | Also writes all results to `FILE`. |
| `--lower-limits` | Stores the present value of every counter that is below its limit. |
| `--add-limit NAME` | Stores the present value as the first limit of the counter `NAME`, which has no limit yet. `--add-limit all` does this for every such counter. |
| `--root DIR` | Checks the copy of the site in the folder `DIR`. |

The script reads the list of files from git (tracked files and new files outside the patterns of `.gitignore`). Outside a git clone, the script reads the folder itself and skips the test of the unpublished folders.

### Hard tests

A hard test must always pass.

- `assets/publications.json` parses. Every entry has the fields `id`, `type`, `year`, `authors`, `title`, `venue`, `image` and `links`. The list is not empty. Every id has the form `p0000` and is used once. Every type is one of `book`, `journal`, `conference`, `local`, `patent`, `dissertation` and `other`, which are the types that `publications.htm` draws. Every link has a `label` and a `url`. The counters read only the entries that pass this test.
- `assets/search-index.json` parses and contains at least one address.
- `feed.xml` parses and is an RSS feed with at least one item.
- Every HTML file is UTF-8, every tag that needs an end tag is closed, and every end tag has a start tag.
- Each of the pages `index.html`, `profile.htm`, `research.htm`, `demos.htm` and `contact.htm` exists in English, in `ja/` and in `pl/`. The same rule applies to every further page that one of the two language folders contains.
- `index.html` has one news list, with as many items as `feed.xml`.
- Every string of `protected_strings.txt` is present in its file. In an HTML file, a string inside a comment does not count.
- The repository tracks no file in the folders `data/` and `photos/`. These folders are not published, and a working copy can contain local files there.
- `check_limits.json` is readable.

A file that is not UTF-8 text, or an address that does not parse, stops the script with a message that states the file.

### Counters

A counter counts the cases of one known class of defect. Most classes come from the migration and are repaired step by step.

Counters over `assets/publications.json`:

| Counter | A case is |
|---|---|
| `shared_url` | an address that more than one entry uses and that is absent from `shared_links_allow.txt` |
| `shared_image` | a cover that more than one entry uses and that is absent from `shared_links_allow.txt` |
| `link_twice_in_entry` | an address that one entry lists more than once |
| `label_twice_in_entry` | a label that one entry gives to more than one link, so that the reader cannot tell the links apart |
| `venue_double_pipe` | an entry with `\|\|` in its venue |
| `venue_space_before_comma` | an entry with a space before a comma in its venue |
| `venue_link_words` | an entry whose venue contains a file size, a shop sentence ("Buy at", "Available at"), HTML, or a link word such as "paper", "slides" or "PDF" at the end of a part |
| `missing_year` | an entry without a year |
| `label_file_or_host` | a link whose label is a host name, a file name, or one word that equals the name of the linked file or of an image of the site. Ordinary link words such as "slides" or "PDF" are never counted (list `ORDINARY_LABELS` in the script). |
| `pub_http` | a link or an image with a plain `http://` address |
| `url_whitespace` | a link whose address contains white space |
| `url_empty` | a link whose address is empty or only `https://` |
| `badge_cover` | an entry whose image is a badge or a logo (`images/best.png`, `images/invited.png`, `images/invitedpaper.png`, `images/googlepatentslogo.png` or a DOI badge) |

Counters over the pages, the style sheets, the scripts, the search index and the feed:

| Counter | A case is |
|---|---|
| `missing_local_file` | a named local file that does not exist with exactly this letter case |
| `data_links` | a link into the unpublished folder `data/` |
| `photos_links` | a link into the unpublished folder `photos/` |
| `missing_anchor` | a link to an anchor (`page.htm#id`) whose page has no such id |
| `folder_without_index` | a link to a folder that has no `index.html` |
| `nested_links` | a link inside another link |
| `page_http` | a plain `http://` address in a page |
| `html_structure` | an id used twice, a reference to a missing id (`aria-labelledby`, `for`), or a page without doctype, `lang`, `<title>` or `<h1>` |

Counters that compare the language versions and the news:

| Counter | A case is |
|---|---|
| `lang_local_link_diff` | a local link that the English page has and the Japanese or Polish page lacks, or the reverse |
| `lang_id_diff` | an id that the English page has and the Japanese or Polish page lacks, or the reverse |
| `lang_external_link_diff` | an external address that one language version has and another lacks. Each language links its own Wikipedia articles, so only their number is compared. The parameter `hl` of an address is left out. KAKEN shows every project in English (`/en/`) and in Japanese (`/ja/`), so both forms count as the same address. |
| `news_feed_diff` | a news item whose date or text differs between `index.html` and `feed.xml`. The texts are compared without their markup. |
| `news_lang_diff` | a Japanese or Polish home page whose news dates differ from the English home page |

The script knows the ids that `publications.htm` creates when it loads: one heading `t-<type>` for each type that has an entry, and one card `bib-<id>` for each entry. Two cases with the same text count as two cases.

### The limits

`check_limits.json` stores the highest allowed value of each counter. The script fails when a counter is above its limit, so the number of cases of a class cannot rise above the stored limit. The script compares numbers. A new case therefore passes only when another case of the same class was repaired in the same change.

After a repair, lower the limits and commit the file together with the repair:

```bash
python3 scripts/check_site.py --lower-limits
```

`--lower-limits` writes only a lower value. It writes no value while a hard test fails or while `check_limits.json` is missing or unreadable, because the counters can be incomplete then.

A counter without a stored limit has the limit 0. A change that adds a new counter to the script stores its first limit once, with `--add-limit NAME`. This option leaves a counter unchanged that has a limit already.

When the check fails after an edit, `python3 scripts/check_site.py --list NAME` shows the cases of the counter `NAME`. Repair the new case. Do not raise the limit by hand.

### protected_strings.txt

The file lists wording that Michal Ptaszynski wrote into the pages himself. The check fails when one of these strings is missing from its file.

- A line `[path]` starts the section of a file. The path starts at the root of the repository.
- Every other line is one protected string.
- A string must occur in the source of its file after every run of white space is collapsed to one space. In an HTML file, the text inside comments is left out first.
- Lines that start with `#` are comments.

To change a protected wording on purpose, change the page and the list in the same commit.

### shared_links_allow.txt

The file lists the addresses that more than one publication may use, for example the page of one journal issue for each of its papers, or the cover of one book for each of its chapters. It holds the addresses of links and of covers, one address per line, written exactly as in `assets/publications.json`. Lines that start with `#` are comments. A comment above each address names the entries that share it and the reason.

## The migration scripts

`parse_pubs.py` and `parse_profile.py` converted the old `publications.htm` and `profile_utf.htm` into the present format in May 2026. They are kept as a record and are not needed again.

Both scripts stop with an explanation unless they are called with `--out FILE`. `FILE` must be a new file outside the folder of the site, so a run cannot overwrite a file of the site. `parse_profile.py` also writes the text of the sections to `FILE.dump.txt`, under the same rule.

The output of a new run lacks every correction made since the migration. `parse_pubs.py` also has a known fault: it copies the links and the cover of the neighbouring entry.

To study the output of a script, install `beautifulsoup4`, set the path of the old source file (`SRC`) in the script, and run:

```bash
python3 scripts/parse_pubs.py --out /tmp/publications_from_old_page.json
python3 scripts/parse_profile.py --out /tmp/profile_from_old_page.htm
```
