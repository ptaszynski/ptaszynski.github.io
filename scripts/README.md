# Scripts

This folder contains the build of the published site, the two checks of the site, the check of the external addresses, the search for free PDFs, the program for the impact factors and the two scripts of the migration of May 2026.

| File | Purpose |
|---|---|
| `build.py` | Writes the published site to `_site/`: the source files, the tags in the `<head>` of every page, the plain publication list, `sitemap.xml`, `robots.txt` and `build.json`, the publication lists of the home pages and, with `--cv`, the three CV files. |
| `check_built.py` | The tests of a built site. `check_site.py --built _site` runs them. |
| `share-card.html`, `share_images.js` | The page and the program that draw the three share images in `images/share/`. |
| `check_site.py` | Checks the data files, the pages and the links of the site. |
| `check_limits.json` | The highest allowed value of each counter of `check_site.py`. |
| `protected_strings.txt` | Wording that must stay in the pages. |
| `shared_links_allow.txt` | Addresses of links and covers that more than one publication may use. |
| `third_party_allow.txt` | The hosts outside the site that a page loads from or that a script names, each with its reason. |
| `validate_html.sh`, `htmlvalidate.json` | The validation of the HTML of every page with html-validate. |
| `bibtex_check.js` | Builds the BibTeX record of every publication with `assets/bibtex.js` and tests the records. |
| `check_links.py` | Requests every external address of the site and writes a report. It also searches Crossref for missing DOIs. |
| `open_pdfs.py` | Searches for the free PDF of every paper, tests each candidate against five conditions, and replaces a local link by the official free PDF. |
| `pdf_sources.json` | The class of every host of the links, the venues with the form of their PDF addresses and their terms, the candidate addresses of single entries, and the hand checks. |
| `impact_factors.py` | The table of journals with their Journal Impact Factors: checks, entry of a value by hand, and the yearly update from the publishers' pages. |
| `impact_factor_samples.json` | Fragments of publishers' pages for the self-test of `impact_factors.py`. |
| `build_news.py` | Writes `feed.xml` and the news lists of the three home pages from `assets/news.json`. |
| `build_data_pages.py` | Writes the cards of the sections `#datasets` and `#code` of the three Demos pages from `assets/datasets.json`, and the list of courses of the three teaching pages from `assets/teaching.json`. |
| `terms.md` | One Japanese term per concept, for the Japanese pages. |
| `parse_pubs.py`, `parse_profile.py` | The migration scripts, kept as a record. |

Day to day:

- To add a publication, edit `assets/publications.json` or use the admin page (`admin/index.html`). The section "The publication list" below describes the fields.
- To edit the CV, edit `profile.htm`, `ja/profile.htm` and `pl/profile.htm`.
- To add a news item, edit `assets/news.json` and run `python3 scripts/build_news.py` (see "The news" below).
- After an edit, run `python3 scripts/check_site.py`. After an edit of a publication, also run `node scripts/bibtex_check.js`.
- To see the site as GitHub publishes it, run `python3 scripts/build.py` and serve the folder `_site/` (see "The build" below).

## The build

The pages of the repository are written by hand and work as they are. `build.py` copies the site to a folder (default `_site/`) and adds the parts that a program can derive from the pages and the data files. The script needs Python 3.9 or later and no extra package, and it changes no file of the repository.

```bash
python3 scripts/build.py                                   # writes _site/
python3 scripts/build.py --out /tmp/site                   # writes another folder
python3 scripts/build.py --base-url https://example.org    # builds once with another address
python3 scripts/check_site.py --built _site                # tests the built site
```

Two builds of the same commit are identical, byte for byte. The CV files of `--cv` are the exception: a PDF carries the time of its printing. The script refuses to write into a folder that contains files and no `build.json`, so a wrong `--out` cannot overwrite other work.

### assets/site.json

| Key | Content |
|---|---|
| `base_url` | The address of the site, without a slash at the end. Every generated address starts with this value. |
| `site_name` | The name of the site for shared links, per language. |
| `share_image` | The share image of each language (1200 x 630 px, PNG). |
| `person` | The name, the other spellings of the name, the position, the university, the portrait and the profile addresses (`sameAs`) for the structured data. |
| `kept_as_written` | Folders and files that the build copies unchanged (the old demo under `repository/demo/`, and the verification file of Google Search Console). |

### What the build writes

- Into the `<head>` of every page for search engines: the canonical address, the tags for shared links (Open Graph and Twitter), and, on a page with Japanese and Polish versions, the links between the language versions (`hreflang` for `en`, `ja`, `pl` and `x-default`, as absolute addresses). The title and the description come from the `<title>` and the description of the page itself.
- Into the six home and profile pages: structured data of the types `ProfilePage` and `Person` (JSON-LD). The date `dateModified` is the date of the last commit that changed the page.
- Into `publications.htm`: every publication as plain HTML, in the markup that the page script draws, and structured data with one node per publication (`ScholarlyArticle` for a journal or conference paper, `Thesis` for a dissertation, `CreativeWork` for the rest). The page script replaces the plain list with the interactive one. Without JavaScript, the plain list stays.
- Into a forwarding page (`links.htm`, `repository/*.htm`): the canonical address of the page that it forwards to.
- `sitemap.xml` with every page for search engines and the date of the last commit that changed the page or its data file, `robots.txt` with the address of the sitemap, and `build.json` with the commit, its time, the address and the counts.
- `feed.xml` and the address in `assets/bibtex.js`, with the address of `base_url`.
- Into the three home pages: the block "Selected publications" with the entries that have the field `selected`, in the order of their numbers, and the block "Newest publications" with the five newest books, journal papers and conference papers (by `year`, then by `date`, then by the place in the file). An entry stands in one block only. Without a marked entry, the first block is not written. Each line links to `publications.htm?id=...`. `build.json` lists the ids of both blocks under `home`.
- Into the three profile pages: a few lines that only print shows (the number of publications per type, the address of the list, the address of the contact page, and a last line with the address of the page and the date of the commit).
- With `--cv`: the folder `cv/` with `ptaszynski-cv-en.pdf`, `ptaszynski-cv-ja.pdf` and `ptaszynski-cv-pl.pdf`, and the button "Download CV (PDF)" on each profile page. The files are the built profile pages, printed on A4 by the Chrome of the machine with the print style of `assets/site.css`. The build looks for Chrome under the usual names; the variable `CHROME` names another program. The Japanese file needs a Japanese font on the machine. Without `--cv` the build writes no button and no file, so a machine without Chrome can still build and test the site. `build.json` lists the files under `cv`. A folder `cv/` in the repository stops the build.

The build leaves out `scripts/`, `.github/`, `page-template.html`, `README.md`, `CHANGELOG.md`, `MAINTENANCE.md` and the hidden files apart from `.nojekyll`.

### Slots

The build writes only into named places of a page. A slot is an HTML comment that starts with `build:` and the name of the slot. Every page for search engines has the slot `build:head` after its description. `publications.htm` also has `build:pubs-list` (closed by `build:end`) and `build:pubs-jsonld`. Each Demos page has `build:data-jsonld`. Each home page has `build:home-selected` and `build:home-newest`, and each profile page has `build:cv-button` and `build:cv-print`. The build stops when one of these is missing or stands twice. `page-template.html` contains the slot for a new page.

A page for search engines is every page without `<meta name="robots" content="noindex">` and outside the folders of `kept_as_written`. The build stops with a message when such a page lacks the slot, a title, a description or the `lang` attribute, or when it contains a canonical link, a `hreflang` link, a share tag or structured data written by hand. So these tags have one source.

### The tests of the built site

`python3 scripts/check_site.py --built _site` runs thirteen tests. Each one passes or fails, without limits:

1. `build.json` states the commit, the address and the counts, and the files that are not for the published site are left out.
2. No page contains an unfilled slot.
3. Every page for search engines has exactly one canonical address under `base_url`, a title, a description and the share tags, and is smaller than 1 MB.
4. The three share images are PNG files of 1200 x 630 px below 300 KB.
5. The three versions of a translated page list the same four `hreflang` addresses, and each address is the canonical address of its page.
6. `sitemap.xml` lists exactly the canonical addresses, and `robots.txt` states the sitemap.
7. Every block of structured data parses, the `Person` node is the same on the six home and profile pages, and the publications page has one node per entry with the right type, title, year and DOI.
8. The plain publication list has every entry of `assets/publications.json` with its title, authors, venue and link addresses.
9. No page links to a file that the build leaves out.
10. `feed.xml`, the BibTeX code and every generated tag use the address of `build.json`.
11. The three home pages show the selected publications in the order of their numbers, and no such block when no entry is marked. They show the same five newest publications, and each line links to its entry. The test computes both lists itself from the data file.
12. The profile pages have the lines for print. When the build has CV files, the button of each profile page leads to the file of its language, and each file is a PDF of A4 pages below 2 MB whose text contains the name and every section heading of the page. The Japanese file must contain Japanese characters. The text is read with `pdftotext` (package `poppler-utils`). With the option `--cv` the three files must exist and `pdftotext` must be installed.
13. Each of the three Demos pages has one JSON-LD node per dataset and code release of `assets/datasets.json` that states a licence, with a name, a description (50 to 5000 characters for a dataset), the creators, the licence, an address, and the DOI address as identifier where the item has a DOI. Each node belongs to a card of the page.

The counter `jsonld_authors_unsplit` of the source check counts the author lines that the build cannot split into names (a line with a bracket, a slash, "et al." or "with"). For such an entry, the structured data states the whole line as one name.

### The share images

`images/share/share-en.png`, `share-ja.png` and `share-pl.png` are stored in the repository. To draw them again, for example after a change of the portrait or the position, serve the repository and run the program (it needs Node.js with Playwright):

```bash
python3 -m http.server 8000 &
node scripts/share_images.js http://localhost:8000
```

The texts of the card are in `scripts/share-card.html`.

### The workflow publish.yml

| Job | What it does | When |
|---|---|---|
| `check` | `check_site.py`, `bibtex_check.js` and `validate_html.sh` on the source files, with Python 3.9 and with the newest Python | Every pull request, every push to `improvement` and `main`, and a start by hand |
| `build` | Installs a Japanese font and `pdftotext`, then `build.py --cv`, `check_site.py --built _site --cv`, and the HTML validation of the built pages | As above |
| `deploy` | Publishes `_site/` to GitHub Pages | Only on `main`, only after `check` and `build` passed, and only when the source of GitHub Pages is "GitHub Actions" |
| `verify` | Waits until `build.json` of the live site shows the commit of the run, then reads `sitemap.xml`, `robots.txt` and the three home pages | After `deploy` |

The workflow reads no secret and uses only actions of GitHub itself. Its default permission is `contents: read`. Only the job `deploy` can write, and only to GitHub Pages. `README.md`, part "Publication", describes the setting of the source and the way back.

## The publication list

`assets/publications.json` is the only source of the list on `publications.htm`. Every entry has these fields:

| Field | Content |
|---|---|
| `id` | Required. The permanent id of the entry, for example `p0102`. A new entry receives the next free number. An id is never changed and never used again. |
| `type` | Required. One of `book`, `journal`, `conference`, `local`, `talk`, `patent`, `dissertation` and `other`. The type `talk` is the section "Talks & Lectures". |
| `year` | Required. A whole number. The page sorts each type by year and offers the years as a filter. |
| `authors` | Required. The names as printed in the publication, in the printed order and script, separated by commas. The field may be empty for a standard. |
| `authors_alt` | Optional. The author line in the second script, for a publication that prints two. The page shows this line under the authors. |
| `title` | Required. The title in its printed capitals, without quotation marks around it. |
| `title_alt` | Optional. The parallel title in the other language. The page shows this title under the main title, and BibTeX receives it as `titleaddon`. |
| `venue` | Required. Bibliographic text only: journal or event, volume, issue, pages, date, place, publisher, ISBN. Links, link words, shop sentences and `\|\|` are kept out of this field. The text ends without a full stop. |
| `journal` | Optional, for the type `journal`. The name of the journal as `assets/impact_factors.json` writes it. The page shows the impact factor of that journal beside the entry (see "Yearly impact factor update" below). |
| `note` | Optional. Award, invited talk or paper, reprint, language of the paper. Two or more notes are separated by a semicolon and a space. The page shows each note as a small label, and BibTeX receives the notes as `note`. |
| `date` | Optional. The day or the month of the publication or of the event, as `YYYY-MM-DD` or `YYYY-MM` (the first day of an event of several days). Its year is the year of the entry. The home pages order the newest publications by this value. The list does not show it. |
| `selected` | Optional. A whole number from 1. Marks the entry as a selected publication. The number is the place of the entry in the block "Selected publications" of the home pages, and each number is used once. With a marked entry, the publications page offers the filter "Selected". |
| `doi` | Optional. The DOI without the address part, for example `10.1109/T-AFFC.2010.3`. BibTeX reads the DOI from this field only. |
| `image` | The cover of the book or of the journal issue, or a photograph, or `null`. A badge is never a cover. |
| `links` | A list of `{label, url}` with the links of the entry itself. A link that received the official free PDF in place of a local copy also has the keys `local`, `pdf_source` and `checked`, and sometimes `local_label` (see "The keys of a changed link" below). The page prints only `label` and `url`. |
| `bibtex` | Optional. A complete BibTeX record that replaces the generated one. |

The file is ordered by type, in the order of the list above, and by year inside a type, with the newest year first. The place of an entry in the file decides its place on the page among the entries of the same type and year. Put a new entry above the first entry of its type that is not newer. The admin page puts a new entry in this place and leaves every other entry where it is.

`publications.htm` reads four values from its address: a search (`?q=ainu`), a type (`?type=journal`), a year (`?year=2024`) and one entry (`?id=p0102`, which shows exactly this entry). The anchors `#t-journal` (a section) and `#p0102` (an entry) work as well. When the address names a type, a year or an id that the list does not have, the page says so in a remark and shows the list without this value.

The folders `papers/` and `slides/` hold the released files of the publication list: papers in `papers/`, slides and posters in `slides/`. A released file has a name of the form `YYYY.MM.DD_<venue>_<firstauthor>.pdf` in plain ASCII without spaces, with as much of the date as is known, and with one more word where two files would share a name. A file goes there only after Michal approved its release, and never into `data/`.

## The news

`assets/news.json` is the only source of the news. Each item has an `id` (small letters, digits and hyphens, never changed), a `date` (`YYYY-MM` or `YYYY`), a `title` (the title of the item in the feed, in English) and the text in three languages (`en`, `ja`, `pl`, as HTML). The newest item stands first.

```bash
python3 scripts/build_news.py           # writes feed.xml and the lists of the three home pages
python3 scripts/build_news.py --check   # changes nothing and reports a file that differs
```

The script writes the list between `<ul class="news-list">` and `</ul>` in `index.html`, `ja/index.html` and `pl/index.html`, and the whole of `feed.xml`. Each item of a page has the id `news-<id>`, and the feed links to this id. `assets/site.js` builds the same list from `assets/news.json` when the page is opened, so the lists in the pages serve visitors without JavaScript and search engines. A hard test of `check_site.py` fails when one of the four files differs from what the script writes.

## Datasets and code

`assets/datasets.json` is the only source of the cards in the sections `#datasets` and `#code` of the three Demos pages. Each item has an `id` (never changed), a `section`, a `type` (`Dataset`, `SoftwareSourceCode`, or `Link` for a card that is one link), the text of the card in three languages (`name`, `kind`, `description`), its `links`, and the facts for the catalogue: `url`, `creators`, `licence` (name and address, with `licence_source`), `version`, `doi`, `cite` (the id of the entry that the line "How to cite" shows) and `related` (ids of entries of `assets/publications.json`). The field `_schema` of the file describes every field.

```
python3 scripts/build_data_pages.py           # writes the cards of the Demos pages and the lists of the teaching pages
python3 scripts/build_data_pages.py --check   # changes nothing and reports a page that differs
```

The script writes the cards between the heading of a section and the end of its grid. Each card has the id `item-<id>`. The line "How to cite" is built from the entry in `assets/publications.json`, so a correction of the entry reaches the card with the next run. An address inside the site is written as in the English page (`repository/files/cvs.txt`), and the script adds `../` for the Japanese and the Polish page where the target exists once for all languages.

`scripts/build.py` writes one JSON-LD node per item into the three Demos pages (slot `build:data-jsonld`): `Dataset` with name, description, creators, licence, address, version and citation, and `SoftwareSourceCode` for code. An item without a licence keeps its card and gets no node, because a search engine expects a licence for a dataset. `check_site.py` names such items in a note.

After a deposit at Zenodo, write the version DOI into `doi` and the DOI for all versions into `concept_doi` (both without `https://doi.org/`), put the DOI address into `url`, and add a link `Data` with the DOI address to the related entries of `assets/publications.json`. Then run the script. Zenodo records are published by the owner of the site alone: a published record cannot be removed.

## The teaching pages

`assets/teaching.json` is the only source of the list of courses of `teaching.htm`, `ja/teaching.htm` and `pl/teaching.htm`. Each course has an `id` (never changed), `since` (the first year), and `name` and `description` in three languages. A course may have `syllabus`, the public address of its syllabus. The field `syllabus` of the file is the syllabus page of the university, which every teaching page shows below the list.

`scripts/build_data_pages.py` writes the list between the comments `data:teaching` and `data:end` of each page. A hard test of `check_site.py` fails when a name of the file is not a course of the section `#teaching` of the profile page of the same language, when the three pages show different courses, or when the pages exist without the file. To add a course, add it to the three profile pages first, then to the file, then run the script. The teaching pages stay outside the main menu. The home pages and the profile pages link to them.

## The photo galleries

`assets/galleries.json` is the only source of the photo galleries. `photos.htm` reads the file in the browser. The page shows one card per gallery, the thumbnails of a gallery at `photos.htm?g=<id>`, and one photo in the viewer at `photos.htm?g=<id>&p=<number>`.

The image files are stored outside the lists of this file, in the folder whose address is the value of `base` (as seen from `photos.htm`, with a closing slash). A photo is `<base><id>/<number>.jpg`, and its thumbnail is `<base><id>/thumbs/<number>.webp`, with three-digit numbers. The site repository never tracks a folder named `photos/`. The files are kept in the second repository `ptaszynski/photos`, with one folder per gallery at its top level. GitHub Pages publishes that repository at `https://ptaszynski.github.io/photos/`, so `base` is `photos/`. The photos are public from the moment at which that repository is public and its Pages are switched on.

The key `online` is `true` when the image files are published at the address of `base`. With `false`, `photos.htm` lists the galleries without links and states that the photos are not online. Set it to `true` and run `render` in the commit that follows the publication of the files.

| Field | Content |
|---|---|
| `id` | Permanent id of the gallery, `yyyy-mm-name` in ASCII, for example `2012-07-acl-wassa-jeju`. It is the name of the folder and never changes. |
| `kind` | `conference` or `laboratory`. |
| `title`, `place` | Name and place of the event. The place may be empty. |
| `from`, `to` | First and last day, `yyyy-mm-dd`. |
| `cover` | Number of the photo on the card, or `0` for a card without a photo. A cover shows a place or a hall, and no person who can be recognised. |
| `alt` | Optional. Replaces the title in the alternative texts of the photos, when the title contains names of people. |
| `photos` | One list `[number, width, height]` per photo. `scan` writes these lists. |
| `captions` | Optional. Texts under single photos in the viewer, as `{"<number>": "<text>"}`. A caption contains no name of a person. |
| `url` | Only for an album on another site: its `https://` address. Such an entry has no `cover` and no `photos`. |

```bash
python3 scripts/galleries.py scan <folder>    # reads the image files and writes the photo lists
python3 scripts/galleries.py render           # writes the gallery list of photos.htm and the lines of the site search
python3 scripts/galleries.py check            # tests the data file, photos.htm and the site search
python3 scripts/galleries.py check <folder>   # also tests the image files
```

`<folder>` is a local copy of the folder with the image files. `check` with a folder fails when a listed file is missing, when a file is not listed, when a size differs from the list, and when a photo or a thumbnail contains metadata (EXIF, XMP, IPTC or a comment). `check_site.py` runs `check` without a folder as a hard test.

### Adding a gallery

1. Prepare the files in `<folder>/<id>/`: the photos as `001.jpg`, `002.jpg` and so on, with all metadata removed, and the thumbnails as `thumbs/001.webp` and so on, 280 px high. File names contain no names of people.
2. Add an entry with `id`, `kind`, `title`, `place`, `from`, `to` and `cover` to `assets/galleries.json`, with an empty list as `photos`.
3. Run `scan <folder>`, then `render`, then `check <folder>`.
4. Publish the image files at the address of `base`, and commit `assets/galleries.json`, `photos.htm` and `assets/search-index.json`.

For an album on another site, add an entry with `id`, `kind`, `title`, `place`, `from`, `to` and `url`, and run `render`.

### Removing a photo

1. Delete the photo and its thumbnail from the folder with the image files. The numbers of the other photos stay as they are, so their addresses do not change.
2. Run `scan <folder>`, `render` and `check <folder>`. If the photo was a cover, set another `cover` first.
3. Publish both changes.

A deleted file stays in the history of a git repository. To remove a photo for good, the history of the repository with the image files must be written again without the file, or the repository must be created again from the present files.

## check_site.py

The script needs Python 3.9 or later and no extra package. It changes no file unless it is called with `--lower-limits`, `--add-limit` or `--json`.

```bash
python3 scripts/check_site.py
```

The script prints every test with its result. The last line starts with `RESULT: pass` or `RESULT: FAIL`. The exit code is 0 for a pass and 1 for a failure. A wrong option or an unknown counter name ends the script with the exit code 2. GitHub runs the same script on every pull request and on every push to `main` and `improvement` (see `.github/workflows/publish.yml`).

| Option | Effect |
|---|---|
| `--list` | Also prints the cases behind every counter. |
| `--list NAME` | Also prints the cases behind the counter `NAME`. |
| `--json FILE` | Also writes all results to `FILE`. |
| `--lower-limits` | Stores the present value of every counter that is below its limit. |
| `--add-limit NAME` | Stores the present value as the first limit of the counter `NAME`, which has no limit yet. `--add-limit all` does this for every such counter. |
| `--root DIR` | Checks the copy of the site in the folder `DIR`. |
| `--built DIR` | Tests the built site in the folder `DIR` in place of the source files (see "The build"). |
| `--cv` | With `--built`: the three CV files must be in the built site. |
| `--test-run` | For the test of a workflow on a work branch: skips the test of the push triggers, and allows `links.yml` and `open-pdfs.yml` the temporary trigger `push`. |

The script reads the list of files from git (tracked files and new files outside the patterns of `.gitignore`). Outside a git clone, the script reads the folder itself and skips the test of the unpublished folders.

### Hard tests

A hard test must always pass.

- `assets/publications.json` parses. Every entry has the fields `id`, `type`, `year`, `authors`, `title`, `venue`, `image` and `links`. The list is not empty. Every id has the form `p0000` and is used once. Every type is one of `book`, `journal`, `conference`, `local`, `talk`, `patent`, `dissertation` and `other`. Every link has a `label` and a `url`. A link has no further key apart from `local`, `local_label`, `pdf_source` and `checked`, each of which is filled with text when it is present, and a link without `local` has none of the other three. Each of the optional fields `authors_alt`, `title_alt`, `note`, `doi` and `bibtex` is either absent or filled with text. A `doi` has the form `10.1234/abc` and ends without a punctuation mark, and a `bibtex` value begins with a record such as `@article{`. The fields `authors`, `title` and `venue` begin and end without white space. White space includes the characters U+0085, U+200B and U+FEFF, which a copied text can contain. The admin page removes the same characters. A title and a parallel title stand without quotation marks around them. A title with two quoted words (`"Smile" and "Laugh"`) passes, and a quoted title that contains a quoted word in another kind of mark fails. A note has no empty part before or after a semicolon. An entry has no field outside the fields of the table above. The counters read only the entries that pass this test.
- `publications.htm` draws a section for every type of the list above (`TYPE_ORDER` in the page).
- `assets/site.js` names the same types in the same order (`PUB_TYPE_ORDER`). The search of the site and the list use this order.
- A `date` has the form `YYYY-MM-DD` or `YYYY-MM` and is a real day or month. A `selected` is a whole number from 1, and no two entries have the same number.
- `assets/search-index.json` parses and contains at least one address.
- `feed.xml` parses and is an RSS feed with at least one item.
- Every HTML file is UTF-8, every tag that needs an end tag is closed, and every end tag has a start tag.
- Each of the pages `index.html`, `profile.htm`, `research.htm`, `demos.htm` and `contact.htm` exists in English, in `ja/` and in `pl/`. The same rule applies to every further page that one of the two language folders contains.
- `index.html` has one news list, with as many items as `feed.xml`.
- The news lists of the three home pages and `feed.xml` are equal to what `scripts/build_news.py` writes from `assets/news.json`.
- `assets/datasets.json` has its required fields (three languages, a description of 50 to 5000 characters for a dataset, the form of a DOI, an `https` address of the licence, existing entries in `cite` and `related`), and the cards of the three Demos pages are equal to what `scripts/build_data_pages.py` writes from it.
- The teaching pages and `assets/teaching.json` exist together, the file has its required fields, every course is a course of the profile page of the same language, and the three pages show the same courses.
- Every string of `protected_strings.txt` is present in its file. In an HTML file, a string inside a comment does not count.
- `assets/galleries.json` is well formed, and the gallery list of `photos.htm` and the gallery lines of `assets/search-index.json` are equal to what `scripts/galleries.py render` writes. These are the tests of `galleries.py check` without the image files.
- The repository tracks no file in the folders `data/` and `photos/`. These folders are not published, and a working copy can contain local files there.
- A link with the key `local` has an `https://` address on a host of the class `official` in `pdf_sources.json`. Its `local` begins with `data/`, and the link has a `pdf_source` and a `checked` of the form `2026-12-26`. The test also fails when `pdf_sources.json` is missing or cannot be read.
- `.github/workflows/open-pdfs.yml` has the trigger `workflow_dispatch` alone and the permission `contents: write` alone at the top level. A job or a step sets no permissions of its own, and the word `secrets` appears only in comments.
- `.github/workflows/links.yml` has exactly the triggers `schedule` and `workflow_dispatch` and exactly the permissions `contents: write` and `actions: write` at the top level. A job or a step sets no permissions of its own, and the word `secrets` appears only in comments.
- A push starts a workflow only for the branches `improvement` and `main`. A workflow may be tested through a temporary push trigger for one work branch. That trigger is removed before the merge, and this test fails while the trigger exists. The option `--test-run` skips this one test.
- No file contains a string in the form of a GitHub token (`ghp_` and the related prefixes with 36 characters, or `github_pat_` with 22 or more characters). The test reads the files that git tracks and the files of `.github/workflows`. In a folder that is not a git clone, it reads only the workflow files.
- `publications.htm` contains the block of the link check (`id="link-check"`, with the places for the date, the link to the report and the link to the history), and `assets/site.js` contains the four strings of the block once per language and calls `bindLinkCheck()`. A block inside an HTML comment does not count.
- `.github/workflows/impact-factors.yml` has the trigger `workflow_dispatch` alone and exactly the permissions `contents: write`, `issues: write`, `pages: write` and `actions: write` at the top level. A job or a step sets no permissions of its own, and the word `secrets` does not appear outside a comment. The push of the table goes to the branch of the run, no push names a fixed branch of the site, and the steps that commit, ask for a build and open an issue have the condition that the run is on `main`.
- `.github/workflows/publish.yml` has the triggers `pull_request`, `push` and `workflow_dispatch`, the permission `contents: read` alone at the top level, and write permissions only for `pages` and `id-token` (job `deploy`). It uses only actions of GitHub itself with a version, the word `secrets` does not appear outside a comment, the job `deploy` runs only on `main` and only when GitHub Pages takes the site from the workflow, and its steps run the three source checks, the build and the tests of the built site.
- Every automatic row of `scripts/citation_map.json` holds again: the DOI of the record equals the DOI of the entry, or the titles are equal and the years are at most one apart (a record without a year needs the equal title only). `assets/citations.json` has a count only for an entry that the map names, and each address is a record of its source. `scripts/fetch_data.py` and `scripts/scholar_profile.json` contain no e-mail address.
- The table `assets/impact_factors.json` is well formed: every journal has the keys of the schema, every value has its year, its source address and the date of its check, and a value stands only on a journal with `in_jcr` `yes`. No venue contains impact factor text, an entry has no value of its own, and the field `journal` of an entry is written as the table writes the name. These are the tests of `impact_factors.py check`. Its warnings appear as notes.
- The three profile pages (`profile.htm`, `ja/profile.htm`, `pl/profile.htm`) have the same number of entries in every section, and in every year of the Professional Activities.
- No page (`.htm`, `.html`, `.xml`) and no `.json`, `.js` or `.css` file of `assets/` contains a damaged character: U+0080 to U+009F, an Arabic letter, or the replacement character U+FFFD. Such characters were left in the English profile by a faulty conversion of Japanese text.
- `check_limits.json` is readable.
- Every page that runs a script states the content security policy of the site once, before its first script (`check_policy`). `publications.htm` may also read data from `raw.githubusercontent.com`, and `admin/index.html` from `api.github.com`. The pages under `scripts/` are tools and are left out.

A file that is not UTF-8 text, or an address that does not parse, stops the script with a message that states the file.
- The visitor statistics: `counter` of `assets/site.json` is empty or complete (`service`, `code`, `since`), `assets/site.js` has the same code in `COUNTER_CODE` and still tests Do Not Track, Global Privacy Control, the pages under `admin/` and `localhost`, only `assets/site.js` names the host of the counter, and `assets/visitors.json` has its form (months in order, whole numbers, pages that add up to the visits of the month).
- `.github/workflows/visitors.yml` has the triggers `schedule` and `workflow_dispatch` only and the permission `contents: write` only, reads the secret `GOATCOUNTER_TOKEN` alone, adds `assets/visitors.json` alone, and commits only in a run on `main`.

### Counters

A counter counts the cases of one known class of defect. Most classes come from the migration and are repaired step by step.

Counters over `assets/publications.json`:

| Counter | A case is |
|---|---|
| `shared_url` | an address that more than one entry uses and that is absent from `shared_links_allow.txt` |
| `shared_image` | a cover that more than one entry uses and that is absent from `shared_links_allow.txt` |
| `link_twice_in_entry` | an address that one entry lists more than once |
| `date_year_differs` | an entry whose `date` lies in another year than its `year` |
| `jsonld_authors_unsplit` | an entry whose author line the build cannot split into names (see "The build") |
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
| `data_links_papers` | a link of the publication list to a paper in the unpublished folder `data/`. `open_pdfs.py` lowers this number when it replaces a local link by the official free PDF |
| `data_links_slides` | a link of the publication list to slides, a poster or a cover slide in `data/` (a label that begins with `Slides`, `Poster` or `Cover slide`) |
| `data_links_other` | a link into `data/` outside the publication list |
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
| `lang_external_link_diff` | an external address that one language version has and another lacks. Each language links its own Wikipedia articles, so only their number is compared. The parameter `hl` of an address is left out. KAKEN shows every project in English (`/en/`) and in Japanese (`/ja/`), so both forms count as the same address. The same rule holds for the two forms of a Google Patents page (`.../en` and `.../ja`). |
| `news_feed_diff` | a news item whose date or text differs between `index.html` and `feed.xml`. The texts are compared without their markup. |
| `news_lang_diff` | a Japanese or Polish home page whose news dates differ from the English home page |

The script knows the ids that `publications.htm` creates when it loads: one heading `t-<type>` for each type that has an entry, and for each entry one article with the id of the entry and one card `bib-<id>`. Two cases with the same text count as two cases.

### The limits

`check_limits.json` stores the highest allowed value of each counter. The script fails when a counter is above its limit, so the number of cases of a class cannot rise above the stored limit. The script compares numbers. A new case therefore passes only when another case of the same class was repaired in the same change.

After a repair, lower the limits and commit the file together with the repair:

```bash
python3 scripts/check_site.py --lower-limits
```

`--lower-limits` writes only a lower value. It writes no value while a hard test fails or while `check_limits.json` is missing or unreadable, because the counters can be incomplete then.

A counter without a stored limit has the limit 0. A change that adds a new counter to the script stores its first limit once, with `--add-limit NAME`. This option leaves a counter unchanged that has a limit already.

When the check fails after an edit, `python3 scripts/check_site.py --list NAME` shows the cases of the counter `NAME`. Repair the new case. Do not raise the limit by hand. The one exception is the limit `data_links_papers` after `open_pdfs.py revert` (see "After a scan").

### protected_strings.txt

The file lists wording that Michal Ptaszynski wrote into the pages himself. The check fails when one of these strings is missing from its file.

- A line `[path]` starts the section of a file. The path starts at the root of the repository.
- Every other line is one protected string.
- A string must occur in the source of its file after every run of white space is collapsed to one space. In an HTML file, the text inside comments is left out first.
- Lines that start with `#` are comments.

To change a protected wording on purpose, change the page and the list in the same commit.

### shared_links_allow.txt

The file lists the addresses that more than one publication may use, for example the page of one journal issue for each of its papers, or the cover of one book for each of its chapters. It holds the addresses of links and of covers, one address per line, written exactly as in `assets/publications.json`. Lines that start with `#` are comments. A comment above each address names the entries that share it and the reason.

## check_links.py and the monthly link check

`check_links.py` needs Python 3.9 or later and no extra package. It reads the site with the functions of `check_site.py`.

```bash
python3 scripts/check_links.py list
python3 scripts/check_links.py run --out reports
python3 scripts/check_links.py dois --out reports
```

The folder `reports/` in the folder of the site is named in `.gitignore`, so a local report is not committed by accident.

| Command | Effect |
|---|---|
| `list` | Prints every external address with the places that use it, and the number of addresses in `data/` and `photos/`. It sends no request. |
| `run` | Requests every external address (HEAD first, then GET) and follows the redirects. The pause is 2 seconds between two addresses of one host and at most 1 second between the requests for one address. An address without an answer, or with the answer 429 or 5xx, is requested a second time after 5 seconds. A plain `http://` address is also requested in its `https://` form. The cookies of a site are kept for the redirects of one address and then dropped. After 3 addresses in a row without any answer of a host, the other addresses of this host get the class `refused` without a request. `--limit N` checks a sample of N addresses, and `--only TEXT` checks the addresses that contain TEXT. `--addresses FILE` checks the addresses of a text file (one address per line) in place of the addresses of the site. Use it to test a new address before you put it on the site. |
| `dois` | Searches Crossref for the DOI of every journal and conference entry without one (`--types` names other types). The request contains the title of the entry alone and no name. |

`run` writes three files into the folder of `--out`:

| File | Content |
|---|---|
| `links.csv` | One row per address: the class, the status, the final address after the redirects, the title of the page, the result of the `https://` form of a plain `http://` address, a copy in the Internet Archive for a dead address, and the places that use the address. In a complete report, the addresses in `data/` and `photos/` have rows of the class `unpublished`. |
| `links.md` | The short report: the counts, the dead addresses with their places, and the official PDFs of links with a local copy that stopped answering with a PDF. |
| `link-check.json` | The date of the check, the counts, `official_pdfs` (the number of links with the key `local`, and how many of them answered with a PDF), and `complete` (false for a sample and for a list of addresses from a file). `publications.htm` reads this file. |

A link with the key `local` is an official PDF that took the place of a local copy. After the check of the addresses, `run` requests each of these addresses once more with GET and without cookies, with a pause of 2 seconds between two of these requests, and tests that the answer begins with `%PDF-`. An address that fails this test is listed in the part "Official PDFs of links with a local copy" of `links.md`, so the monthly report shows an official PDF that stopped being free. `python3 scripts/open_pdfs.py revert ID` then restores the local link. The restored link points into `data/` again, so raise the limit `data_links_papers` in `scripts/check_limits.json` by one in the same commit.

A full run in which no address answers, or in which the network blocks more than half of the addresses, is not a check. `run` then writes the report with `complete` false and ends with an error, and the workflow stores nothing. In `links.csv`, a cell with text of another server that begins with `=`, `+`, `-` or `@` begins with an apostrophe, so a spreadsheet program reads it as text. The column `redirect_chain` shows the addresses without the part after `?`.

The classes of an address:

| Class | Meaning |
|---|---|
| `ok` | The address answers with a page. A DOI counts as `ok` when doi.org answers with a redirect to the publisher. |
| `dead` | The answer is 404 or 410, or the host name does not exist. |
| `refused` | The server refuses the request (401, 403, 429 and similar answers), answers 200 with a waiting page for robots ("One moment, please..."), sends the request in a circle of redirects, or does not answer in time. Many publishers refuse automatic requests, so such an address is probably alive. Open it in a browser before changing it. |
| `error` | A server error (5xx), a broken certificate or a dropped connection. |
| `blocked` | The network of the machine that ran the check refused the request. Such a row states nothing about the address. |
| `unpublished` | A link into `data/` or `photos/`. These folders are not published, so the link fails on the live site. |

### Ways to start a check

1. The schedule. `.github/workflows/links.yml` runs on the 2nd day of every month at 03:17 UTC, on GitHub's network. It commits the three report files to the branch `reports`, which contains only the reports and shares no commit with the site. The commit has the name of the owner of the repository. A scheduled run uses the workflow file of `main`.
2. By hand on GitHub. Open the tab "Actions", choose "Check links" and press "Run workflow". Leave both fields as they are for a full check. The field `limit` checks a sample (a test), and a sample writes to the branch `reports-test` and never to `reports`.
3. On your own computer: `python3 scripts/check_links.py run --out /tmp/links`. The result describes the network of this computer. Some publishers answer a home network and refuse GitHub's network, or the other way round.

`publications.htm` shows the line "Links last checked" with the date of the last complete check, a link to `links.md` on the branch `reports`, and a link to the history of the runs. The page reads `link-check.json` from `raw.githubusercontent.com` and sends no request to `api.github.com`. The page has no button that starts a check.

GitHub switches a scheduled workflow off after 60 days without activity in the repository. Every run therefore ends by switching its own workflow on again.

### After a check

- Repair a `dead` address in `assets/publications.json` or in the page that `links.csv` names. Replace it with the current address of the same document, or with the copy in the Internet Archive that the column `archive` names. Do not remove a link without a replacement.
- Change a plain `http://` address to `https://` when the column `https_class` says `ok`.
- A DOI from `dois` is added only when the row says `equal` (equal normalised titles and the same year), the type of the Crossref record fits the entry, and the first author agrees. Add the DOI in the field `doi` and as a link with the label `DOI` and the address `https://doi.org/` followed by the DOI.

## open_pdfs.py and the search for free PDFs

`open_pdfs.py` needs Python 3.9 or later and no extra package. For the proof of a PDF, the script calls the programs `pdfinfo` and `pdftotext` of the package `poppler-utils`. Without these two programs, every PDF receives the verdict "not checked".

Two terms:

- An official free PDF is the PDF of the published paper that the publisher, the society or the conference offers on its own site, free of charge and without a login.
- A free copy elsewhere is a copy on arXiv, in a university repository or on another site. The report records such a copy. Such a copy replaces a local link only when the owner of the site says so.

```bash
python3 scripts/open_pdfs.py scan --out reports
python3 scripts/open_pdfs.py probe --out reports --addresses FILE
python3 scripts/open_pdfs.py list --report reports/open_pdfs.json
python3 scripts/open_pdfs.py apply --report reports/open_pdfs.json --dry-run
python3 scripts/open_pdfs.py apply --report reports/open_pdfs.json
python3 scripts/open_pdfs.py revert p0317
```

| Command | Effect |
|---|---|
| `scan` | Requests the candidate addresses of every entry of the types `book`, `journal`, `conference`, `local`, `dissertation` and `other`. It writes `open_pdfs.json` (every request with its answer) and `open_pdfs.md` (the short report) into the folder of `--out`. `--ids p0317,p0331` checks only these entries. With `--ids`, the option `--update OLD.json` writes a report in which the new records replace the records of these entries in the earlier report. Use this option for a second pass after a hand check. |
| `probe` | Requests the addresses of a text file (`--addresses FILE`) and writes `open_pdfs_probe.json` and `open_pdfs_probe.md` into the folder of `--out`. With an id before an address (`p0317 https://...`), the script reads the title and the page range for the proof from that entry. For a page, `probe` also requests the first three PDF addresses of the page (`--follow N` changes this number). The report lists the PDF addresses of the page, the start of the text of the page, the source around the title, and the source around the words "pdf" and "download". The script replaces every e-mail address in these texts by the word "(address)". Use `probe` for a hand check. |
| `list` | Prints the verdict of every paper of a report. `--verdict "not checked"` prints the papers with one verdict. `--csv FILE` also writes the rows to a file with the columns `id`, `year`, `type`, `title`, `venue`, `local`, `verdict`, `address`, `source`, `official_state`, `copy_elsewhere`, `by`, `open` and `evidence`. The script computes the verdicts from the report and from the present `pdf_sources.json`, so a host that you class after a scan changes the verdict without a new scan. |
| `apply` | Writes the official addresses into `assets/publications.json` (see "After a scan"). With `--dry-run`, the command prints the changes without writing the file. `--csv FILE` also writes the changes to a file, except in a dry run. |
| `revert ID` | Restores the local link of one entry from the key `local`, and prints the step for the limit `data_links_papers` (see "After a scan"). |

### Candidates and proof

For each entry, `scan` collects candidate addresses in this order:

1. The addresses that `pdf_sources.json` lists for the entry under `candidates`.
2. The address that the rule of the venue (`pdf_rule`) builds from the year and the paper number. The paper number is the name of the local file without its ending, for example `B2-4`, or the paper ID of the venue text. For an entry without a candidate after these two steps, the scan reads the index pages of the venue (`index`). On an index page, the scan uses the PDF link that stands beside the title of the entry, or in the table row under the title.
3. The entry's own links, except the links on a host of the class `never`, and its DOI. On each page, the scan reads the meta tag `citation_pdf_url` and the PDF links. Links with the labels of slides, posters, recordings, code and data are left out. Some sites answer a PDF address with a page in place of the file: the redirect ends on a page that sells the paper or asks for a login, and this page does not show the title. The scan does not follow the links of such a page, because they lead to help files of the platform.
4. For an entry with a DOI, the PDF addresses in the open record of Crossref.

The scan requests every candidate with GET and without cookies. It accepts a candidate as a free PDF only when five conditions are met:

1. The request ends with status 200 after at most five redirects.
2. The body starts with `%PDF-`.
3. The address is free of session tokens, and the request passed no login address. The class of a site stays the same when the site hands the request to a file store with a signed address, because every visitor receives such an address.
4. When the venue text of the entry states a page range, the PDF has at least as many pages as the range covers, and at most four more. The four pages allow for a cover sheet of the publisher. Without a page range, the scan does not test the number of pages.
5. The first two pages contain the title of the entry or its `title_alt`. The layout of a PDF often splits a title, so the scan also accepts a title of four or more words whose words all stand on these two pages. The evidence then says "title found (words)". Check such a PDF by hand before its address becomes a link, because the words of a title can also stand on the first pages of another paper.

A paywall often answers with status 200 and an HTML page, so the status alone is weak evidence. The scan stops for an entry as soon as a candidate on an official host has passed the proof. For one entry, the scan requests at most 14 candidate addresses, each with at most five redirects, and one more request can go to Crossref. A redirect to an address that is not http or https ends the request.

Each paper receives one verdict with its evidence:

| Verdict | Meaning |
|---|---|
| official free PDF | A candidate on a host of the class `official` met the five conditions. |
| free copy elsewhere | Only a copy on a host of the class `free copy elsewhere` met the five conditions. The report also states what the scan learned about the official source. |
| no free PDF | The scan read the official page of the paper. One of three cases applies to that page: the page sells the paper, the page shows no PDF and no download, or the PDF address of the page leads to a login or to a page that sells the paper. The scan does not return this verdict after a refused request. |
| not checked | Every other case: a refused request (401, 403, 429, a time-out, a waiting page for robots), an entry that has no address, a PDF whose text cannot be read (a scanned paper, or a PDF with fewer than 200 letters and digits on its first two pages), a PDF without the title on its first two pages, a page that offers a download without a PDF address, and a PDF on a host that is not classed. |

### The terms of the services

The scan sends the neutral client name `Mozilla/5.0 (compatible; site-pdf-check/1.0)`, no e-mail address and no key. The scan waits five seconds between two requests to one host and reads each index page of a venue once per run.

- Crossref: the page "Access and authentication" of its REST API (last updated on 2025-10-16, read on 2026-12-26) states that anyone can use the API without a registration. Requests without an e-mail address belong to the public pool, which has the lowest rate limit. The scan sends at most one request per entry with a DOI, and only when no earlier candidate passed the proof on an official host.
- OpenAlex: the announcement "API keys required starting Feb 13" of 2026 (mailing list `openalex-users`) states that its API requires a key. The scan sends no key and therefore omits OpenAlex.

### pdf_sources.json

| Key | Content |
|---|---|
| `hosts` | One item per host: `host`, `class`, `label` (the value of `pdf_source` for a PDF of this host), `site_of` (who runs the host), `source` and `date`. Each class was set by hand from the owner of the host. `source` states what the host answered to the scan and the probes of `date`, or that the scan sent no request to the host. A host name that begins with a dot stands for every host whose name ends with this text. `"resolver": true` marks a host that only redirects, such as `doi.org`. A host that is absent has the class `to review`. |
| `classes` | The four classes: `official`, `free copy elsewhere`, `never` (ResearchGate, Academia.edu, shops, video, code, patent databases, short addresses, and every address with a login or a session token) and `to review`. |
| `venues` | One item per venue of the papers that had a local copy: `papers` (the ids), `match` (a regular expression for the venue text), `pdf_rule` and `index` where the venue has them, `access` (the access to the PDFs) with `access_note` where the access needs a sentence, `pdf_form` (the form of the PDF address) for the venues that have one, and `terms` (the terms for a copy on the author's homepage) with `terms_note`, `terms_source` and the date of reading. `terms` is `unknown` where the searches found no source. |
| `candidates` | Addresses that were found by hand for single entries. The scan requests these addresses first and accepts an address only after the proof. |
| `hand_checks` | For an entry that the scan could not check: the verdict of a check by hand, with `method` and `date`, and with `address` where the check has one. `list` and the short report show this verdict and mark it as a hand check. `apply` does not use a verdict of a hand check. A hand check with the verdict `not checked` records a search that found no official source, or an address that a person still has to open. `list` shows this address in the column `open`. After a refused request of the scan, the verdict `no free PDF` of a hand check counts only when the key `page` names the official page that a person read. |

After a scan, class every host that the report lists as "not classed", and add the candidate addresses that a hand check found. Then run `scan` again only for the entries of these hosts and addresses, with `--ids` and `--update`. Such a pass also writes the short report again, with the hand checks of that moment.

### The workflow

`.github/workflows/open-pdfs.yml` ("Search free PDFs") runs the scan on GitHub's network and commits `open_pdfs.json` and `open_pdfs.md` to the branch `reports`. The workflow starts only by hand: open the tab "Actions", choose "Search free PDFs" and press "Run workflow". The workflow has no schedule for two reasons: a scan requests every paper again, and the monthly link check already watches the applied links.

| Field | Use |
|---|---|
| `ids` | A test: check only these entries. The report goes to the branch `reports-test`. |
| `addresses` | A hand check with `probe`: addresses separated by spaces, each with an id before it where the proof needs a title. The report goes to `reports-test`. |
| `update` | With `ids`: write `yes` for a second pass. The new records replace the records of these entries in the report of the branch `reports`. |
| `branch` | The branch that receives the report. Only `reports` and names that begin with `reports-` are accepted. |

Some publishers answer a home network and refuse GitHub's network. Their papers receive the verdict "not checked" and need a check by hand.

### After a scan

1. Read `open_pdfs.md`. Check by hand every paper with the verdict "not checked" that has a local copy: open the address that the report states, and compare the title and the number of pages with the local file.
2. Run `apply --dry-run` and read every change. Then run `apply`.
3. Run `python3 scripts/check_site.py --lower-limits`, which stores the lower number of paper links into `data/`.
4. When the monthly link check reports an official PDF that stopped being free, run `revert ID`. The restored link points into `data/` again, so the counter `data_links_papers` rises. Raise its limit in `scripts/check_limits.json` by one in the same commit. This is the one case in which a limit rises by hand.

`apply` changes a link only when the entry has one paper link into `data/` and the report shows an official free PDF that passed the five conditions of the scan. The link stays in its place in the entry. An entry with two paper links into `data/`, with another link that already has the official address, or with another link that already has the label `PDF` is left as it is. For such an entry, `apply` prints a note. After a second `apply` with the same report, the file is unchanged.

### The keys of a changed link

| Key | Content |
|---|---|
| `captions` | Optional. Texts under single photos in the viewer, as `{"<number>": "<text>"}`. A caption contains no name of a person. |
| `url` | The official address, an `https://` address on a host of the class `official`. |
| `label` | `PDF`. |
| `local` | The earlier address in `data/`. `revert` restores the link from this key. |
| `local_label` | The earlier label, when it was not `PDF` (for example `Thesis`). `revert` restores it. |
| `pdf_source` | The label of the official host, for example `ACL Anthology`. |
| `checked` | The date of the proof, in the form `2026-12-26`. |

The keys `local`, `local_label`, `pdf_source` and `checked` do not appear on `publications.htm` or on the BibTeX cards. The admin page preserves the four keys when it saves the file. The form of the admin page for a new entry omits the four keys.

## Yearly impact factor update

`assets/impact_factors.json` is the table of the journals of the publication list. A journal entry of `assets/publications.json` names its journal in the field `journal`, and `publications.htm` shows the label "IF 6.9 (2025)" of that journal beside the entry. The label is a link to the page on which the value was read. Because the value is stored once per journal, a journal shows the same label on all its papers, and the yearly update changes the table alone.

| Key of a journal | Content |
|---|---|
| `name`, `aliases` | The name as the field `journal` writes it, and other spellings. |
| `issn_print`, `issn_online`, `publisher` | The ISSNs and the publisher. |
| `in_jcr` | `yes`, `no` or `unknown`: whether the journal has a Journal Impact Factor in the Journal Citation Reports. The reason is written in `note`. Only a journal with `yes` shows a label. |
| `jif`, `jif_year` | The value as the source prints it, and the year of its data, as in "2025 Journal Impact Factor". |
| `source_url`, `checked` | The address of the official page that printed the value, and the date on which the page was read. |
| `page_url`, `reader` | The page that the command `update` requests, and the reader for its form. Both are `null` for a journal whose publisher refuses requests of a program. |
| `history` | The earlier values with their years. The program moves a replaced value here and deletes no value. |

### The calendar

Clarivate publishes the Journal Citation Reports in the second half of June, with the data of the year before. The publishers change their pages in the weeks after the release. The best time for the update is therefore between July and September. From 15 June on, the program expects the previous calendar year as the year of a new value.

### The rule for a new value

The function `judge()` of `impact_factors.py` contains the rule, and the commands `update` and `set` both call it.

- The label of the value is "Impact Factor", "Journal Impact Factor" or "JIF". A 5-year value, a CiteScore and every other metric are refused.
- The source prints the expected year beside the value. The program does not assume a year. A source without a year counts only when at least three of its journals changed in the same run. This case applies to the journal pages of `shop.elsevier.com`.
- The new value lies between half and twice the stored value.
- `update` does not accept the first value of a journal. A person reads the first value at its source and enters it with `set`.
- When a reading fails the rule, the stored value stays with its own year, so that the label remains true. The run lists the journal under "Journals that need a look".

### The commands

| Command | Use |
|---|---|
| `list` | Prints the table: journal, number of papers, `in_jcr`, value with year, date of the check. |
| `check` | The tests that `check_site.py` also runs. A venue with impact factor text and a value without year, source or date fail the check. A journal entry outside the table and a value that is two editions old produce a warning. |
| `set NAME --jif VALUE --year YEAR --source ADDRESS` | Enters a value that a person read at its source. `--checked DATE` states the date of the reading. `--in-jcr`, `--note`, `--page-url` and `--reader` change the other keys. |
| `add NAME` | Adds a journal without a value (`--issn-print`, `--issn-online`, `--publisher`, `--alias`, `--page-url`, `--note`). |
| `update` | Requests the pages of the journals that have a reader and applies the rule. `--dry-run` changes no file, `--all` also reads the journals that are already on the expected year, `--report FOLDER` writes the report, and `--test` reads until one page confirms its stored value. |
| `probe --out FOLDER` | Requests each page once and reports the status and what the page prints. `--addresses FILE` reads other addresses from a file with lines of the form journal, tab, address. |
| `issns` | Prints the ISSNs of the journals, one per line. |
| `strip-venues` | Removes a remark "(Impact factor X)" from the venues of `assets/publications.json`. |
| `import FILE` | Reserved for an export of the Journal Citation Reports. The reading of the columns is built when a first export exists. |
| `selftest` | Tests the rule, the readers against the fragments of `impact_factor_samples.json`, the lock and an update on a table in memory. |

### The workflow

`.github/workflows/impact-factors.yml` ("Update impact factors") runs `update` on GitHub's network. The workflow has no schedule. Once a year, open the tab "Actions", choose "Update impact factors" and press "Run workflow". GitHub shows this button only to an account with write access to the repository.

A run on the branch `main` commits the changed table with a message that starts with `data:`, publishes it, and opens an issue with the changed values and the journals that need a look. Before the commit, the workflow runs `selftest` and `check_site.py`. A push by a workflow starts no publication by itself. So the workflow reads the source of GitHub Pages: with "Deploy from a branch" it asks GitHub for a build of the pages, and with "GitHub Actions" it starts `publish.yml`. A run on another branch changes no file.

| Field | Use |
|---|---|
| `run_anyway` | Starts an update although the lock is closed. |
| `test` | A test: the run reads pages until one page confirms its stored value, writes the new date of the check for that journal, and opens an issue whose title starts with "Test". |

The lock: the key `update` of the table stores the date of the last update (`last_run`). When `lock_on` is `true`, the program refuses a new update for `lock_months` months (10) after that date, unless the box `run_anyway` is ticked. A refused run ends without a request and without a change.

### The journals that the program cannot read

In the probe of 2026-12-26, most publishers refused the requests from GitHub's network: MDPI, ScienceDirect, Taylor & Francis, Springer, Sage, Wiley, World Scientific, IGI Global and IEICE. The program reads the pages of J-STAGE, Inderscience, IEEE Access, the journal pages of `shop.elsevier.com` and the page of one society. For every other journal with `in_jcr` `yes`, the issue of the run states "no page that the program can read". For such a journal:

1. Open the home page of the journal at its publisher, and find the line with the Impact Factor and its year.
2. Enter the value: `python3 scripts/impact_factors.py set "Applied Sciences" --jif 2.9 --year 2025 --source https://www.mdpi.com/journal/applsci`.
3. Run `python3 scripts/check_site.py`, and commit `assets/impact_factors.json`.

A value comes only from the page of the publisher, of the society or of the journal itself. A site that collects values from other sources is not a source.

## Citation counts

`assets/citations.json` contains, for each entry of the publication list, how often other works cite the entry. `publications.htm` reads the file beside the list. An entry with a count shows the label "Cited by N", which is a link to the record of the paper at the source. Above the list, one line shows the citations, the h-index and the i10-index of the Google Scholar profile, a link to the profile, and the date of the data. The order "Most cited" lists the entries by their count. When the file is missing or broken, the page shows the list without the labels, the line and the order.

### The source

The counts come from the Google Scholar profile that the home page links. Google Scholar offers no interface for programs, and it refuses requests from the network of GitHub. Its file `robots.txt` forbids a program to page through the list of a profile. The owner of the profile therefore saves the profile page in a browser, and the program reads the saved file:

1. Open the profile on Google Scholar and press "Show more" at the end of the list until the button turns grey.
2. Save the page with the browser as "Webpage, Complete".
3. Run `python3 scripts/fetch_data.py citations --mode import --scholar-page FILE`, with the saved `.htm` or `.html` file as `FILE`.
4. Run `python3 scripts/fetch_data.py citations --mode update`, then `python3 scripts/check_site.py`, and commit the changed files.

The saved page contains the addresses of the signed-in Google account, so the page itself never enters the repository. Step 3 stores the public part as `scripts/scholar_profile.json`: per record the id, title, authors, venue, year and count, and the three totals of the profile. The date of the data is the date of the saved file, or the value of `--date`. The import refuses a page of another profile, a page whose button "Show more" is still active, and a page that states another number of articles than it contains.

The program can also read Semantic Scholar (`s2`) and OpenAlex (`openalex`). Both are switched off in the map. Semantic Scholar answers without a key (`S2_API_KEY` is optional), and OpenAlex has required a key since February 2026 (`OPENALEX_API_KEY`). The reader of OpenAlex has not been tested against the service. A request to these services contains the ORCID or the Semantic Scholar author id that the home page prints, the client name `site-citation-counts/1.0`, and no e-mail address. The program reads a key from the environment and never prints it.

### The map

`scripts/citation_map.json` ties each entry to its records at the source. A profile can contain works of other people and damaged copies of a record, so the page shows a count only for a record that the map ties to an entry.

| Key | Content |
|---|---|
| `sources` | The sources that a run reads: `scholar`, and after a later decision also `s2` or `openalex`. |
| `main` | The source whose count the label shows. The count of another source is in the tooltip of the label. |
| `entries` | Per entry id and per source, the list of records. A row has the `id` of the record, `how` it was matched, and the `title`, `year`, `doi` and `venue` of the record at the time of the match. |

The program accepts a match by itself in these cases:

- The DOI of the record equals the DOI of the entry (`how` is `doi`). Google Scholar shows no DOI, so this rule serves the other sources.
- The titles are equal and the years are at most one apart (`how` is `title`). For this comparison, a title loses its capitals, diacritics, punctuation and spaces. A record without a year and without a DOI belongs to the entry with the equal title.
- Where one title stands on two entries, for example a journal paper and the conference paper before it, the record goes to the entry of the same year. If the year does not decide, the record goes to the entry whose venue contains the page numbers of the record.

Google Scholar often lists one paper in a number of records. Each record with the title of an entry is tied to that entry, the label shows the sum of the counts, and the label links to the record with the highest count. The totals count a record once, also when two entries share the record.

The report lists every other case for a decision: a similar title, the same title with years further apart, and one record for two entries that the rules cannot tell apart. To accept such a pair, add a row with `how` set to `approved` to the map by hand. The program never changes or removes an approved row.

### The commands

| Command | Effect |
|---|---|
| `python3 scripts/fetch_data.py citations --mode import --scholar-page FILE` | Reads the saved profile page and writes `scripts/scholar_profile.json`. |
| `python3 scripts/fetch_data.py citations --mode report` | Prints the coverage report: entries found per type, totals, h-index, the ten most cited entries, and the cases for a decision. No file of the site changes. |
| `python3 scripts/fetch_data.py citations --mode update` | Adds the new automatic rows to the map and writes `assets/citations.json`. |
| `python3 scripts/fetch_data.py citations --mode selftest` | Tests the rules, the reading of a saved page, and an update that runs twice on the stored profile. |

Options: `--report FOLDER` writes the report as `citations_report.md` and `citations_report.json`, `--map FILE` and `--out FILE` name another map and another output file, `--date YYYY-MM-DD` sets the date of an import, and `--sources` limits a report to the named sources.

An update changes no file when the source no longer contains more than 10% of the records that the map names. The run then ends with an error, and the counts of the last run stay on the page.

No workflow updates the counts, because Google Scholar can only be read from a saved page. The counts are as old as the date in the line above the list.

## bibtex_check.js and assets/bibtex.js

`assets/bibtex.js` builds the BibTeX record of every entry. `publications.htm` shows the record on the BibTeX card of the entry, and the admin page shows the record in its preview. `bibtex_check.js` builds all records with the same file and tests them. The script needs Node and no package and changes no file unless it is called with `--dump`.

```bash
node scripts/bibtex_check.js
```

| Option | Effect |
|---|---|
| `--show ID` | Prints the record of the entry `ID`. |
| `--dump FILE` | Also writes all records to `FILE`. |
| `--root DIR` | Checks the copy of the site in the folder `DIR`. |

The last line starts with `RESULT: pass` or `RESULT: FAIL`. GitHub runs this check after `check_site.py`.

The button "Download .bib" of `publications.htm` writes the records of the entries that the list shows into one file, with the function `file()` of `assets/bibtex.js`. The file begins with comment lines for the source, the filter, the date and the number of entries. `bibtex_check.js` tests this file for the whole list and for one type.

The rules of the search (comparison without capitals, diacritics and hyphens, every word of the query must occur) are in `assets/site.js` as `window.sitePubs`. The list of `publications.htm` and the search of the site both use them. The search of the site loads `assets/publications.json` when it is first opened, shows up to eight matching publications after the pages, newest first, and one row that opens the publications page with the same query.

### How a record is built

- An entry of the type `journal` becomes `@article`, and an entry of the type `conference` or `local` becomes `@inproceedings`. A `book` becomes `@incollection` when its venue begins with "Chapter in" or "In:", and `@book` otherwise. A `dissertation` becomes `@phdthesis` or `@mastersthesis`. A `talk` or a `patent` becomes `@misc` with the venue in `howpublished`. An entry of the type `other` becomes `@article` when its venue has a volume, and `@misc` otherwise.
- The key consists of the family name of the first author, the year and the first content word of the title, for example `Ptaszynski2010Affect`. Articles, prepositions, question words, modal verbs and a few general words (`using`, `study`, `analysis`) are no content words. A word of two capital letters counts (`AI`). A word of two or three capital letters also counts when its small form is one of these words (`IT`, `WHO`), unless it is an article, a link word or a negation printed in capitals (`NOT`, `THE`), or half of the words of the title or more are printed in capitals. A name with a hyphen after a short or capital first part is joined (`ML-Ask` becomes `MLAsk`). Entries with the same key receive `-2`, `-3` in the order of their ids, so the key of an older entry stays the same when a new entry is added. When the title has no word in Latin letters, the word comes from the parallel title. When the parallel title has no such word either, the id of the entry stands in the place of the word. When the entry prints its first author in Japanese script, the family name comes from the table `KEY_FAMILY` in `assets/bibtex.js`, which contains the reading in Latin letters of 27 names (`Nakajima2021Development`, `Araki2016p0010`). Each reading was confirmed by the paper, by the record of the publisher, or by an entry of this list that prints the same person in Latin letters. `KEY_FAMILY_OF_ENTRY` contains the reading for one entry whose paper prints another reading than the table (p0316, `Ryu2016Shopping`). A name that is absent from the table has no confirmed reading, and its entry has its id as key (17 entries). p0371 has no author line and also has its id as key. Add a line to the table when a new first author appears in Japanese script.
- The authors stay as printed and are joined with `and`. A name in Japanese script stays whole, in braces. A family name in capitals (`PTASZYNSKI Michal`) becomes `Ptaszynski, Michal`. The list `FAMILY_FIRST` in `assets/bibtex.js` contains the names that some entries print with the family name first in ordinary letters (`Masui Fumito`). Add a name to this list when a new entry prints it in this order.
- Braces keep the capitals of a title when a BibTeX style lowers them. The braces stand around a word with a capital after its first letter (`PolEval`), around a name of the list `PROPER` in `assets/bibtex.js` (`Japanese`, `Ainu`, `Twitter`), around a capital word after `?`, `!`, a full stop or a dash, around a capital word that follows a quotation mark at the start of the title or after a colon, around a capital word before a version number that ends with `.0` (`Society 5.0`), around both words of a name of the lists `PROPER_AFTER` and `PROPER_BEFORE` (`Big Five`, `the Net`), and around the Latin words of a Japanese title. In a title of which at least half of the longer words begin with a small letter, every later word with a capital is taken as a name. The longer words are the words of four or more letters after the first word, and a text with fewer than three of them is not judged. A title and its subtitle can differ in case, so each part between colons and dashes is judged by itself (`Automatic Cyberbullying Detection: What we know after 10 years of research?` has a first part in title case). Two names joined by a slash receive braces each (`{IEEE}/{UL}`). Add a name to `PROPER` when a new title contains a proper name that the list lacks.
- The venue is split at its commas. The parts before the first part with a known form (volume, issue, pages, date, paper ID, ISBN) are the name of the journal or of the event. A place at the end of the venue becomes `address`. At the end of the name of an event, a part joins the address when the part after it is a country, a region or the letters of a state ("Kohala Coast, Hawai'i", "Chofu, Tokyo", "Montréal, QC, Canada"), or when the part itself is a town of the list `CITIES`. A part with a word for a hall, a host or a part of an event ("Hall", "University", "Posters", "Main Track", 会館) is no place. An event that was held only online has no `address`, and a hybrid event has the place that the venue names ("Poznan, Poland and ONLINE", "Hybrid, Tokyo, Japan"). A text beside the word "online" counts as a place only when each of its parts is a place or a university. Before the first date of the venue, the last part must also be a known place, so the name of a track such as "Virtual and Augmented Reality" stays whole. After the first date, a hall beside the word "online" ("Sapporo Convention Center & Online") is left out, and the town before it is the address. Pages in two forms ("pp. 30-49 (194-213)") give the pages of the volume, which stand in the brackets, when the two ranges have the same length. A book series and a publisher that the venue of a conference paper names become `series` and `publisher`.
- A journal paper with an article number ("paper ID: 4877, pp. 1-18") receives the article number as `pages` and the number of its pages as `numpages`.
- `title_alt` becomes `titleaddon`, and the notes become `note`. A record without a DOI receives an address as `url`: the page of the publisher where the entry links one, otherwise the first link of the entry. Links to slides, posters, certificates, models, datasets, the home page of a publisher and shops are never used. A video is used for a talk and for a podcast, and an announcement is used for a talk only. A link whose label is a part of the venue of a talk leads to the page of the host and is not used. An address inside the site is written as an absolute address.
- "(Impact factor …)" and "(to appear)" are left out of the record.

### Records written by hand

The generator cannot split the venue of every book into fields. Such an entry has a complete record in its field `bibtex`. At present these are 13 book entries. When you change the title, the year, the DOI or the authors of such an entry, change its `bibtex` value in the same edit. The check fails when the title, the year, the DOI or the number of names differs between the entry and its record.

### Tests

The check tests every record, generated or written by hand:

- The record parses, and its key is filled and unique. A key is the id of the entry or has the form family name, year and word (`Ptaszynski2010Affect`, `Ptaszynski2010CAO-2`), and its year is the year of the entry.
- The required fields of the record type are present, no field is empty, and the braces are balanced.
- The month is a BibTeX month (`jan` to `dec`) without braces.
- `url` is an absolute address, and `url` and `doi` contain no backslash and no white space.
- The characters `% # & $ _ ^ ~` are escaped in every other field.
- No field contains leaked text: `\|\|`, an impact factor, an HTML tag, a file size, a shop sentence or "(to appear)".
- `year`, `volume`, `number`, `pages`, `numpages` and `isbn` have their forms, and a journal or book title begins without "In:" or "Chapter in". An `address` contains no digit and no word that is no part of a place, such as "online", "Part II", "Main Track", "Hall", "University" or 会館. The check uses the word list of `assets/bibtex.js`, so the generator and the check cannot differ.
- The author and editor fields are split into names at `and`. A field ends without a stray separator and contains no `;` and no "et al". A name has letters of any script, is not the word "and", and has at most one comma and no word in capitals. The name of an organisation in double braces (`{{IEEE Standards Association}}`) and the suffixes `II`, `III` and `IV` are allowed. Every record, also a record written by hand, has as many names as the author line of its entry, so two persons that a record divides by a comma (`Michal Ptaszynski, Fumito Masui`) fail. In a generated record, one person has one family name in all records (`Chang, Zi Shen` in one record and `Zi Shen Chang` in another pass, `Shen, Chang Zi` fails). This comparison leaves out diacritics.
- The `doi` and the notes of the entry are in the record.

## Visitor statistics

The site counts page views with GoatCounter (https://www.goatcounter.com). The count is switched off while `counter.code` of `assets/site.json` is empty. In that state, a page sends no request to the service and the footer shows no note.

### How a page view is counted

`assets/site.js` sends one request per page view to `https://<code>.goatcounter.com/count`. The request is the documented counting address of the service, and the page loads no script from the service. The request contains the path of the page without its query (so a search on the publications page is not sent), the title, the width of the screen, and the page that the visitor came from when that page belongs to another site. The request sets no cookie. From the request, the service also derives the browser, the system, the language and the country.

A page sends no request in these cases:

- the browser sends Do Not Track or Global Privacy Control,
- the page is under `admin/`,
- the page is opened on `localhost`, on a private network address or from a file,
- the page is shown inside a frame,
- the visitor pressed "Do not count my visits" in the note of the footer. The browser then stores the key `skipgc` in its local storage, the key that the service itself uses for this purpose.

While the count is active, the footer of every page outside `admin/` shows the note "Visitor statistics" in the language of the page. The note states what is counted and by which service, and it contains the button that switches the count off for the browser. The texts are in `COUNTER_I18N` of `assets/site.js`.

The count is on since 2026-12-31 with the code `ptaszynski` (dashboard: https://ptaszynski.goatcounter.com). The steps below are the record of how the count is switched on.

### Switching the count on

1. Michal registers the site at GoatCounter himself and creates an API token with the permission to read statistics.
2. He stores the token as the repository secret `GOATCOUNTER_TOKEN` (Settings, Secrets and variables, Actions). The token never enters a file.
3. Write the code of the site (the part of its address before `.goatcounter.com`) into `counter.code` of `assets/site.json`, and the day of the start into `counter.since` (`YYYY-MM-DD`).
4. Write the same code into the line `const COUNTER_CODE = "";` of `assets/site.js`.
5. Add the line `<code>.goatcounter.com  load  one request per page view to the counter of the visitor statistics` to `scripts/third_party_allow.txt`.
6. The content security policy of the pages needs no change: its `img-src` allows a picture from every `https:` address, and the request to the counter is sent as a picture.

A hard test of `check_site.py` fails when the two codes differ, when the code is set without `counter.since` or without the line of step 5, when another file names the host of the counter, and when `assets/site.js` has lost one of its exceptions. To switch the count off again, empty the three places.

### The monthly copy

`scripts/visitor_stats.py update` reads the complete months (UTC) that `assets/visitors.json` lacks from the API of the service and writes them into the file: the number of visits of the month, and the number per page. A path with an unusual form, and the paths beyond the first 2000, are added up under `(other)`. A stored month is never read again, so the file keeps its numbers if the service loses them. The file is public, as every file of the repository. No page reads the file.

The workflow `.github/workflows/visitors.yml` runs the program on the 3rd day of every month and when it is started by hand. In a run on `main`, the workflow commits the file under the name of the owner of the repository, with a message that starts with `data: visitor totals`. A run on another branch uses `--dry-run` and commits no file. While the code is empty, the run ends with success and changes no file. With a code and without the secret, the run fails, so that a missing token is noticed.

    python3 scripts/visitor_stats.py selftest            # tests the program against a small server on this computer
    python3 scripts/visitor_stats.py update --dry-run    # needs GOATCOUNTER_TOKEN in the environment

### Google Search Console

Search Console adds no script to the pages. The site is verified there by the method "HTML file": the file `google33033307a0e2219a.html` in the root of the repository contains one line of text and must stay in place, because Google reads it again from time to time. The file is listed under `kept_as_written` in `assets/site.json`, so the build copies it unchanged, and `check_site.py` does not treat it as a page. The address of the sitemap for Search Console is `https://ptaszynski.github.io/sitemap.xml`.

## Outside hosts

A visitor's browser should load the site from the site itself. `third_party_allow.txt` lists every exception with its reason. A line has the host, the kind and the reason. The kind `load` means that a page loads something from the host without a click (a script, an image, a style sheet, data, or a request of a script). The kind `link` means that a script only writes an address on this host into a link or into text.

`check_site.py` fails in these cases:

- A page loads a script, an image, a frame, a style sheet, an icon or a font from a host that has no line of the kind `load`. The test reads the attributes `src`, `srcset`, `poster` and `data`, the `<link>` elements that load a file, and `url()` and `@import` in the style sheets and in `style` attributes.
- A cover in `assets/publications.json` is stored at a host without a line of the kind `load`.
- A script (a `.js` file outside `scripts/`, or a script inside a page) names an address on a host without a line. Structured data (`application/ld+json`) is left out, since it is text.
- A host of the list is no longer used.
- A page with the style sheet of the site lacks the script that sets the theme in its `<head>` before the style sheet, or the script differs between pages. This script applies the stored or the system theme before the page is drawn. `assets/site.js` stores a theme only after a click on the theme button.

A link in the HTML of a page (`<a href>`) needs no line, because the browser contacts its host only after a click.

## HTML validation

`sh scripts/validate_html.sh` validates every page of the repository, and `sh scripts/validate_html.sh _site` every page of a built site, with html-validate (version 11.30.0, fetched with `npx`) against the rules of the HTML standard (`htmlvalidate.json`). The old demo under `repository/demo/` is left out. The validation reads the files as they are stored, so it does not cover the parts that `assets/site.js` writes into a page.

## The migration scripts

`parse_pubs.py` and `parse_profile.py` converted the old `publications.htm` and `profile_utf.htm` into the present format in May 2026. They are kept as a record and are not needed again.

Both scripts stop with an explanation unless they are called with `--src OLD_FILE` and `--out FILE`. `OLD_FILE` is the old source page. `FILE` must be a new file outside the folder of the site, so a run cannot overwrite a file of the site. `parse_profile.py` also writes the text of the sections to `FILE.dump.txt`, under the same rule.

The output of a new run lacks every correction made since the migration. `parse_pubs.py` also has a known fault: it copies the links and the cover of the neighbouring entry.

To study the output of a script, install `beautifulsoup4` and run:

```bash
python3 scripts/parse_pubs.py --src ~/old_site/publications.htm --out /tmp/publications_from_old_page.json
python3 scripts/parse_profile.py --src ~/old_site/profile_utf.htm --out /tmp/profile_from_old_page.htm
```
