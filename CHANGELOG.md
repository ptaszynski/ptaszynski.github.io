# Changelog

All notable changes to the personal homepage.

## 2026-12-31: Answers after the final review

- Profile, memberships: AFNLP and AAR are current ("since"), and AISB
  (2012–2013), IACAP (2012–2013), ANLP (2008–2023) and IPSJ (2015–2020)
  have their end years, in the three languages.
- Japanese and Polish profile: the note under the title is shortened to
  its first sentence.
- p0400: the link to the lecture file is labelled "Slides". p0038: the
  pages are 38-47.
- qWALS card of the demos page: the journal is abbreviated MAKE.
- Eight old CAO files without a link are removed from
  `repository/files/`. The research page links the current release of
  CAO on GitHub and PyPI.

## 2026-12-31: Final review, security fixes and maintenance guide

- Buy Me a Coffee and Ko-fi are plain links. The pages load no script
  and no button picture from these two sites.
- Admin page: the GitHub token stays in the browser tab and is forgotten
  when the tab closes. The option "Remember on this computer" is gone,
  and a token that an earlier version saved is removed.
- Every page that runs a script has a Content Security Policy, which
  refuses scripts from other sites. A new hard test of
  `scripts/check_site.py` compares the policy of every page.
- New file `MAINTENANCE.md`: the routine tasks of the site step by step.
- `README.md` and `scripts/README.md` describe the policy, and the link
  check is named as monthly.
- The build leaves `MAINTENANCE.md` out of the published site.
- `assets/impact_factors.json`: the lock of the yearly update is switched
  on (`lock_on`). After the first full run, the next full run is possible
  in the following year.
- Corrections of the final review: one Polish sentence of the research
  page, the language mark of the publications card on the Japanese and
  the Polish home page, and the wave dash in the venue of p0438.

## 2026-12-31: Photo galleries switched on

- Photos page: the cards, the thumbnails and the viewer are switched on
  for all 25 galleries with 1,373 photos (key `online` of
  `assets/galleries.json`), and the site search finds the galleries again.
- The image files are kept in the second repository `ptaszynski/photos`,
  which GitHub Pages publishes at `/photos/`. The photos appear once that
  repository is public.
- The viewer shows a caption under 202 photos of three galleries. The
  captions come from the file names of the old homepage, and captions
  with a name of a person are left out (key `captions`).
- The sentence that offered the removal of a photo on request is gone
  from the page.
## 2026-12-31: Visitor statistics switched on, and the file for Search Console

- The count of page views is switched on with the code of the site at
  GoatCounter. Every page outside `admin/` sends one request per page
  view, and the footer shows the note on the visitor statistics.
- New file `google33033307a0e2219a.html`: the verification file of
  Google Search Console. The build copies it unchanged.

## 2026-12-31: Visitor statistics, prepared and switched off

- The pages can count page views with GoatCounter. The count stays
  switched off until the code of the site is entered in
  `assets/site.json` and `assets/site.js`. Until then, no page sends a
  request to the service.
- With a code, a page view sends one request without a cookie and
  without a script of the service. The request contains the path of
  the page without its query. A browser that sends Do Not Track or
  Global Privacy Control, the admin page and a local preview are not
  counted.
- While the count is active, the footer shows a note in English,
  Japanese and Polish with a button that switches the count off for
  the browser.
- New workflow `visitors.yml` and program `scripts/visitor_stats.py`:
  once a month, the totals per page of the complete months are copied
  into `assets/visitors.json`, so that the numbers stay if the service
  closes.
- Checks: two new hard tests (the settings of the count, and the
  workflow).
- Demos pages: the structured data of the ML-Ask emotion lexicon names
  the four further authors of the paper on its expansion of 2024 as
  creators.

## 2026-12-31: Teaching pages

- New pages `teaching.htm`, `ja/teaching.htm` and `pl/teaching.htm`:
  the 14 courses that the profile pages mark as current, with their
  first year and description, and a link to the syllabus page of the
  university. The pages stay outside the main menu. The home pages and
  the section "Teaching" of the profile pages link to them, and the
  site search finds them.
- Data: `assets/teaching.json` contains the courses in three languages.
  `scripts/build_data_pages.py` writes the list of each page.
- Checks: a hard test fails when a course of the file is missing from
  the profile page of the same language, or when the three pages show
  different courses.

## 2026-12-31: Catalogue of datasets and code

- Demos pages: the cards of the sections "Datasets & lexicons" and
  "Code releases" now come from one data file. Each card shows the
  licence, the DOI where the resource has one, and a line "How to cite"
  with the paper to cite and links to its entry in the publication
  list. The cards exist in English, Japanese and Polish.
- New card: the Polish cyberbullying dataset (CC BY 4.0), with its
  record at Zenodo (DOI 10.5281/zenodo.7188178), the copy at Hugging
  Face and the model trained on it.
- Data: `assets/datasets.json` contains the nine items with their
  texts, links, creators, licence, version, DOI and related entries.
  `scripts/build_data_pages.py` writes the cards from the file.
- Search engines: the build writes structured data (JSON-LD) for each
  dataset and code release that states a licence: `Dataset` or
  `SoftwareSourceCode` with name, description, creators, licence,
  address, version and citation. The YACIS card states no licence, so
  it keeps its card and gets no structured data.
- Checks: a hard test for the data file (required fields, description
  of 50 to 5000 characters, form of a DOI, address of a licence,
  existing entries) and for the cards, and a test of the structured
  data in the built pages.
- Site search: entries for the Polish dataset and for the catalogue.

## 2026-12-31: Citation counts

- Publications page: an entry with a record on the Google Scholar
  profile shows the label "Cited by N", which links to that record. An
  entry without a record, or with a count of 0, shows no label. One line
  above the list shows the citations, the h-index and the i10-index of
  the profile, a link to the profile, and the date of the data. The new
  order "Most cited" lists the entries by their count. The strings exist
  in English, Japanese and Polish.
- Data: `assets/citations.json` contains the counts,
  `scripts/citation_map.json` ties each entry to its records, and
  `scripts/scholar_profile.json` contains the public data of the saved
  profile page. A record is tied to an entry by an equal title with the
  year at most one apart, or by a row that was approved by hand.
- Program: `scripts/fetch_data.py citations` reads the profile page that
  the owner saves in a browser, because Google Scholar refuses programs.
  `scripts/README.md` describes the four steps of an update.
- Publications: the official titles of two journal papers (p0053,
  p0071) and the DOIs of three entries (p0009, p0053, p0071), from the
  records of the publishers.
- Checks: tests of the map, of the counts and of the stored profile.

## 2026-12-31: Features for visitors

- Home pages: a block "Newest publications" with the five newest books,
  journal papers and conference papers, in the three languages. A second
  block, "Selected publications", shows the entries that carry the new
  field `selected`. It appears once an entry is marked. Each line links
  to its entry in the list.
- Publications page: the button "Download .bib" saves the BibTeX records
  of the entries that the list shows at the moment (all, one type, one
  year, a search, or one entry). The filter "Selected" appears once an
  entry is marked.
- Search of the site: from every page, the search now also finds
  publications by title, author, venue, year and type. Pages come first,
  then up to eight publications, newest first, then one row that opens
  the full list of matches.
- CV: each profile page has the button "Download CV (PDF)" in the
  published site. The three files are the profile pages printed on A4,
  written by the build (`scripts/build.py --cv`). The print style of the
  profile pages hides the bars, fixes the portrait and adds the number of
  publications per type with the address of the list.
- Data: the new optional fields `date` and `selected` of an entry. The
  entries of 2025 and 2026 have their date. The admin page has both
  fields.
- Checks: tests of the new fields, of the lists of the home pages and of
  the CV files.

## 2026-12-31: Generator, publishing workflow and search engines

- Build: `scripts/build.py` copies the hand-written site to `_site/` and
  adds what a program can derive from it. The source files stay the place
  of every edit, and they still work without the build. `_site/` is never
  committed. Two builds of one commit are identical.
- Search engines: every page has a canonical address and tags for shared
  links (Open Graph and Twitter), written by the build from the title and
  the description of the page. Before, only the three home pages had share
  tags. The translated pages name their three language versions with
  absolute addresses. The build also writes `sitemap.xml`, `robots.txt`
  and `build.json`.
- Structured data: the six home and profile pages describe the same
  person (`ProfilePage` and `Person`), and the publications page has one
  node for each of the 440 publications.
- Publications page: the built page contains the whole list as plain
  HTML, so a search engine or a visitor without JavaScript reads all 440
  entries. With JavaScript, the page works as before.
- Share images: one image of 1200 x 630 px per language in
  `images/share/`, with the name, the position, the university and the
  portrait.
- One source for the address of the site: `base_url` in
  `assets/site.json`. The head tags that were written by hand are
  removed from the pages (the links between the language versions on 17
  pages, the share tags and the structured data on the three home pages,
  the canonical links of the nine forwarding pages). The language switch
  computes its three addresses from the address of the page.
- Workflow: `publish.yml` replaces `check.yml`. The jobs `check` and
  `build` test the source files and the built site on every pull request
  and every push to `improvement` and `main`. The jobs `deploy` and
  `verify` publish and verify the built site from `main`, once the source
  of GitHub Pages is set to "GitHub Actions". Until then GitHub publishes
  the branch as before. `README.md`, part "Publication", describes the
  setting and the way back.
- Checks: `check_site.py --built _site` runs ten tests on the built site.
  The source check has one more hard test (the publishing workflow) and
  one more counter (`jsonld_authors_unsplit`).
- Admin page: after a save to `main`, the page waits until the live site
  shows the saved commit and then reports "Published". After five
  minutes without that, it links to the runs of the workflow.
- Impact factor workflow: after its commit it asks for a build of the
  pages or starts `publish.yml`, according to the source of GitHub Pages.

## 2026-12-31: Code and accessibility

- Phones: the header has two rows (89 px, before 135 px), and the menu can
  be scrolled sideways up to its last item. A section that an address
  names (`#awards`, `#mlask`, `#t-journal`) stops below the sticky bars.
- Theme: the page sets the theme in its `<head>`, so a dark page no
  longer starts with a light flash. The site stores a theme only after a
  click on the theme button. Until then the pages follow the system.
- Without JavaScript, every page shows a plain menu, and the publications
  page names Google Scholar, ORCID and the data file.
- Search: the search is a modal dialog. It closes after the choice of a
  result on the same page, shows the results as soon as the index has
  arrived, and reports when the index cannot be loaded. On a Japanese or
  Polish page the results lead to the pages of that language.
- Portrait on the home and profile pages: a button pauses and starts the
  change of the picture. The pictures are small files now (10 files, 345
  KB, before 1.87 MB), and the change is paused for visitors who asked
  their system for reduced motion.
- Speed: a home page loads about 195 KB on a first visit (before 6.6 MB).
  The icons have the size in which they are shown (`images/icons/`),
  every image has its width and height, and images further down the page
  load when the visitor reaches them.
- Ko-fi button: the script of Ko-fi no longer blocks the page. When a
  blocker stops the script, a plain link in the look of the button stays.
  The text of the button is dark for a readable contrast.
- Accessibility: darker grey for small text in the light theme, readable
  primary buttons on the admin page and a readable skip link in the dark
  theme. The filter buttons of the publications page state which one is
  selected, and a screen reader hears the number of shown entries, not
  the whole list. The menu has the name "Main menu" in three languages.
  Japanese text on the English and Polish pages is marked as Japanese.
  `404.html` has a main heading. The BibTeX card fits its box.
- Admin page: the browser keeps the token until the tab is closed, or
  longer with the tick "Remember on this computer". Before a save, the
  form checks the required fields, the addresses of the links, and a
  second entry with the same DOI or title. When the file changed on
  GitHub in the meantime, the form reads the file again and repeats the
  save. Messages are written as text. A note beside "Branch" states that
  a save to `main` changes the live site.
- Outside hosts: `scripts/third_party_allow.txt` lists every host
  outside the site from which a page loads something, with the reason.
  `scripts/check_site.py` fails for a host that is missing in the list.
- Checks: the workflow also validates the HTML of every page
  (`scripts/validate_html.sh`).
- `page-template.html` asks search engines not to index it. `README.md`
  is a short guide to the files. The two migration scripts take the old
  source file as the argument `--src`.

## 2026-12-31: Photo galleries

- Photos page: one card per gallery under the year headings, with the
  event, the place, the dates and the number of photos. A card opens the
  thumbnails of the gallery (`photos.htm?g=<id>`), and a thumbnail opens
  the photo in a viewer (`photos.htm?g=<id>&p=<number>`) with buttons,
  arrow keys, swipe and a counter. The 25 links into the old gallery
  folders, which never worked on this site, are gone.
- `assets/galleries.json` is the only source of the galleries (25
  galleries, 1,373 photos), and `scripts/galleries.py` writes the photo
  lists, the gallery list of the page and the lines of the site search.
- The image files have no metadata, and search engines are asked not to
  index them. The page offers the removal of a photo on request.
- The image files are not published yet. Until then, the page lists the
  galleries without links and states that the photos are not online
  (key `online` of `assets/galleries.json`).

## 2026-12-27: Michal's answers after Sessions 6, 7 and 9

- Publications: four new entries (the book of 2027 with CRC Press, in
  press, the paper of the Curling Science Symposium 2026, the poster of
  the CAFFE Symposium 2026, and the special lecture at LAU 2026), 440
  entries in total. Nine links `Recording` to the talks of LAU 2026, the
  place of one conference, and the DOIs and full titles of the two Ainu
  papers in Information (2019).
- Impact factors: eight values that Michal read on the publishers' pages
  (29 of 47 journals have a value now), and four journals marked as
  journals without an impact factor.
- Profile: eight courses, two grants (2024 and 2026), the memberships in
  one list, and eight activities of 2026.
- Home pages: the lede names natural-language processing for Japanese
  and for low-resource languages such as Ainu, in Michal's wording for
  Japanese and Polish. Four news items of 2026.
- Japanese terms: 少資源言語, 感情分析, 感情表現 and 感情要素 on all
  Japanese pages (`scripts/terms.md`). Polish: "języki o małych zasobach".
- Research pages: the corrected history of the cyberbullying research
  (the start in 2009, the data source, the state of 2015), the corrected
  sentence on the evaluation of conversational agents, the current
  releases of ML-Ask and CAO (GitHub, PyPI, online demo), closed blocks
  with the version histories, the slides and more references, one key
  reference for each of the five projects that had no reference, the line
  "SPEC is available on request", and a new section "Current work".
- Demos pages: a card for the CAO online demo, cards for ML-Ask Official
  and CAO Official, and the two cards of the old CAO files removed.
- Contact pages: the laboratory name opens the official page of the
  laboratory, with a link to the mirror site.

## 2026-12-27: Home, research, demos and contact

- Profile, after Michal's answers to Session 8: activities of 2026 (3
  entries) and 2025 (28 entries), three grants (2024 to 2026), memberships
  in two lists (current: ACL, AAAI, IEEE; former: 11), the link of
  Japonica Creativa, and corrected facts: BICA 2019 (August 16-19), the
  4th CAME 2017, "Society for Tourism Informatics", COLING'2020 and
  LaCATODA 2020 (online), the Graduate School of Engineering of
  Hokkai-Gakuen University, three Japanese course names, "Poznan" on the
  English page and "Poznań" on the Polish page.
- Home pages: the Japanese and the Polish role line name the Faculty of
  Engineering. The three pages show the same profile links (Academia.edu
  in Japanese, researchmap in Polish, the Facebook icon in Japanese) and
  the same list of projects on the Research card. The name of the
  university is a link again, on the home pages and the contact pages.
- News: `assets/news.json` is the only source. `scripts/build_news.py`
  writes `feed.xml` and the lists of the three home pages, and
  `assets/site.js` builds the same list when a home page is opened. The
  feed has Michal's wording of 2026-06-20, and each item has its own
  address (`#news-<id>`).
- Demos pages: the support banner of the Research pages (the Gumroad
  account is the right one), the two qWALS cards without a link inside a
  link, and the ids `live`, `datasets` and `code`. The lexicon of 2024 has
  about 3,600 entries, the file of negation structures has 72 of the 108,
  and the link "all emoticons" is named after its content (unique
  triplets).
- POST-AL: the link of the Research pages opens the form, and the form is
  labelled as an archived copy whose tagger does not run on this site.
- Research pages: the citations of ML-Ask start with the papers of 2024
  and 2017, as the newest release asks. Each citation opens its entry
  (`publications.htm?id=...`). The patent is stated as granted (Japanese
  Patent No. 6301119). Eight download files have a link again (older
  versions of ML-Ask, the original lexicon, the benchmarks, two files of
  CAO), and the licence is a link to its text.
- Old addresses: the eight project pages under `repository/` and
  `links.htm` forward to their new places.
- Contact: the English page has the section about invitations. Japanese:
  講演 without ご for Michal's own talks, 怖 in the ten emotion classes.
  Polish: two sentences of the contact page.
- `404.html` works for a missing address in any folder (`<base href="/">`).
- Site search: the entries of the Demos page lead to their sections.
- `scripts/terms.md` records one Japanese term per concept.
- `scripts/check_site.py`: one new hard test (the news come from
  `assets/news.json`).

## 2026-12-27: Profile and CV

- Professional Activities of 2022: the list has its 56 entries of the old
  profile again (6 before).
- English profile: nine damaged characters in five Japanese titles and names
  are repaired. Corrected facts: the places and dates of ICONIP 2012 and
  ICMLA 2012 (they were swapped), LTC'13 (December 7-9, 2013), the 31st and
  the 30th JSAI conference (2017, 2016), CIHLI 2016. Three events that
  stood twice in one year stand once. Thirteen conferences of 2023 that
  also stood under 2024, and three conferences of 2024 that also stood
  under 2023, stand only under their own year (2024: 68 entries, 2023: 77). Spelling: "Committee" (31 places),
  "Japan Society for the Promotion of Science", "funded", "Special",
  "Programming", "Nano-Electronics", "Virginia".
- The Japanese and the Polish profile have the same activity entries as the
  English one for every year. Only the role in brackets is translated.
- The tea ceremony course is an entry of its own under Courses &
  Certificates, as on the old profile.
- Links: the LinkedIn paragraph opens the group, the Japonica Creativa
  paragraph uses the names and links of the Education section, and the
  link to the list of ANLP delegates is back.
- Polish profile: all course titles are in Polish. Japanese profile: the
  book title in "Elsewhere" is whole again.
- A CV printed from the dark theme has dark text on white paper.
- `scripts/check_site.py`: two new hard tests (equal numbers of entries in
  the three profile pages, no damaged character).

## 2026-12-26: Impact factors from one table

- New table `assets/impact_factors.json` with the 47 journals of the
  publication list. A journal paper shows one label, for example
  "IF 2.9 (2025)", with the latest Journal Impact Factor of its journal and
  the year of its data. The label opens the page that prints the value.
  21 journals have a value in the first table.
- The 87 journal entries have the new field `journal` with the name of the
  journal in the table. The remark "(Impact factor X)" is removed from 56
  venues, where one journal had appeared with different values.
- New program `scripts/impact_factors.py` with the rule for a new value and
  its tests, and new workflow "Update impact factors", which runs only when
  it is started by hand. See `scripts/README.md`, part "Yearly impact
  factor update".
- The admin page has the field "Journal" for journal papers.

## 2026-12-26: Released papers and slides, and the answers after the search for free PDFs

- New folders `papers/` (40 files) and `slides/` (91 files of slides and
  posters): the files behind the links of the publication list that opened
  an address in the unpublished folder `data/`, and the slides of p0209.
  Each file has a new name of the form
  `YYYY.MM.DD_<venue>_<firstauthor>.pdf`, with as much of the date as is
  known. 131 links of the publication list
  now open a file of these folders, and no link of the list opens an address
  in `data/`. The folder `data/` itself stays outside the repository.
- 52 entries received a link `PDF` to the free official PDF that the scan of
  `scripts/open_pdfs.py` proved. p0099, p0181 and p0344 received a second
  link `PDF (HUSCAP)`, p0130, p0135, p0136, p0141 and p0147 a link `arXiv`,
  and p0356 a link `PDF` to the copy in HUSCAP.
- The link `PDF` of p0079 and p0080 opens the PDF of the journal, and the
  earlier address stands in the key `local`. The only link of p0173, which
  opened a placeholder, is deleted.
- Ten entries follow their official records in authors, pages or venue
  (p0072, p0078, p0085, p0113, p0115, p0148, p0171, p0234, p0240, and p0112
  with a new title and its DOI). p0079, p0187 and p0227 have corrected
  pages, p0330 and p0357 corrected titles, p0380 and p0386 the volume and
  date of the SAFER report.
- p0334, p0335, p0344 and p0360 state in a note who holds the copyright of
  the released paper.
- New entry p0406 (IPSJ SIG Technical Report, 2024).
- 29 new entries for the work of 2026 from the finished folders (p0407 to
  p0435): 3 journal papers, 7 conference papers, 12 papers at meetings in
  Japan, and 7 talks and lectures. The list has 436 entries.
- `assets/bibtex.js`: the reading "Zhang" for 張月出, so the key of p0256 is
  `Zhang2025p0256`. The key of p0112 is now `Takano2024Predicting`.
- Profile pages in three languages: the years of the memberships in HUMAINE
  (2010–2013) and in the Design & Emotion Society (2009–2016).

## 2026-12-26: Official free PDFs, and the answers after the link check

- New `scripts/open_pdfs.py` with the commands `scan`, `probe`, `list`,
  `apply` and `revert`: searches for the free PDF of every paper of the list
  on the site of its publisher, society or conference. A candidate counts as
  a free PDF only when five conditions are met: status 200, a body that
  starts with `%PDF-`, an address without a session token, a plausible number
  of pages where the entry states a page range, and the title on the first
  two pages. Each paper receives one verdict with its evidence: official free
  PDF, free copy elsewhere, no free PDF, or not checked.
- New `scripts/pdf_sources.json`: the class of 118 hosts with a source and a
  date, 34 venues of the papers that had a local copy, the candidate
  addresses of 41 entries, and 43 checks by hand with their method and date.
  A venue record states the access to the PDFs, the form of the PDF address
  for the 13 venues that have one, and what the session found about the
  terms for a copy on the author's homepage (for 17 venues).
- New `.github/workflows/open-pdfs.yml` ("Search free PDFs"): runs the scan
  on GitHub's network when it is started by hand in the tab "Actions", and
  commits `open_pdfs.json` and `open_pdfs.md` to the branch `reports`.
- The scan of 2026-12-26 covered the 386 entries of the types book, journal,
  conference, local, dissertation and other. With the 43 checks by hand, 108
  have an official free PDF (107 by the scan, and 1 by hand because the PDF
  is a scanned paper), 16 have a free copy elsewhere, 6 have no free PDF (1
  by the scan and 5 by hand), and 256 are not checked.
- Of the 256 papers that are not checked, 127 have no address of the paper.
  For 97, the entry has an address, but no PDF passed the proof. In 51 of
  these cases the site refused the request from GitHub's network or the
  request failed, in 18 the site was not available (17 of them at Springer),
  in 9 the DOI ended on a forwarding page, in 9 the official page showed no
  PDF address, in 6 a PDF on an official host did not pass the test of the
  title or of the number of pages, and in 4 the entry links only a record on
  researchmap or a copy in the Internet Archive. The other 32 are papers
  with a local copy. For 26 of them, the official source did not answer, is
  gone or was not found. For 4, the society offers the proceedings only as
  one zip file. For 2, GitHub's network refuses the certificate of the site.
- `assets/publications.json`: 28 links to a paper in the unpublished folder
  `data/` now open the official free PDF: 16 in the proceedings of the ANLP
  meetings, 5 on J-STAGE, 2 on ijcai.org, 2 at AAAI, and 1 each in the ACL
  Anthology, in the ISBS Proceedings Archive and on the site of an IJCAI
  workshop. The old address of each of these links is stored in the new key
  `local`, beside `pdf_source` and `checked`, so
  `python3 scripts/open_pdfs.py revert <id>` can restore the old link. 42
  paper links and 91 links to slides and posters still point into `data/`.
- Answers of the owner of the site after the link check: p0121, p0133,
  p0139, p0347 and p0382 are talks now and stand in "Talks & Lectures".
  p0010 loses its link HMV. The links of p0072, p0086, p0090, p0091, p0195,
  p0214, p0229, p0264, p0384, p0387, p0396 and p0397 follow the addresses
  that he named, and p0229 also receives the page of the ACM Digital
  Library, which the session proposed. 15 entries receive the pages of their
  official records. p0181 loses the placeholder "pp. ??-??". p0336 receives
  its Japanese title and its DOI. The names in p0050, p0163, p0319 and p0369
  are corrected.
- p0187 receives the DOI 10.1109/CIG.2015.7317911, which a web search by
  title found. The Crossref record of this DOI agrees with the entry in the
  title, the year and the first author.
- `assets/bibtex.js`: 14 more readings of first authors in Japanese script
  are confirmed, so the BibTeX keys of 16 entries now begin with the family
  name and the year (for example `Tamori2025p0251` in place of `p0251`).
- `photos.htm`: the dead item of 2007 is removed, so the earliest year of
  the page is 2008. `profile.htm` in the three languages: the links of HUMAINE and of
  the Design & Emotion Society are removed, and the line of HUMAINE receives
  the note "now AAAC".
- `scripts/check_site.py`: two new hard tests (17 in place of 15). They
  check the keys of a link (`local`, `local_label`, `pdf_source`,
  `checked`) and the new workflow. The counter `data_links` is split into
  `data_links_papers` (limit 42), `data_links_slides` (limit 91) and
  `data_links_other` (limit 0), so the script has 28 counters in place of
  26. `scripts/protected_strings.txt` receives the 12 addresses that the
  owner of the site named in his answers.
- `scripts/check_links.py`: a link with the key `local` must still answer
  with a PDF, so the monthly check shows an official PDF that stopped being
  free. `link-check.json` reports the number of these links.
- `admin/index.html` preserves the four keys of a link when it saves the
  file.

## 2026-12-25: Links: monthly check, repaired addresses and DOIs

- New `scripts/check_links.py`: requests every external address of the site
  and writes the report files `links.csv`, `links.md` and
  `link-check.json`. A row has the class `ok`, `dead`, `refused`, `error`,
  `blocked` or `unpublished`. For a dead address, the report names a copy in
  the Internet Archive when one exists. The command `dois` searches Crossref
  for the DOI of an entry by its title.
- New `.github/workflows/links.yml`: runs the check on the 2nd day of every
  month on GitHub's network and commits the report to the branch `reports`,
  which contains only the reports. The check can also be started by hand in
  the tab "Actions". The first full check covered 345 addresses: 191 ok, 22
  dead, 99 refused, 33 with an error. The last check after the repairs
  covered 434 addresses: 336 ok, 2 dead, 69 refused, 27 with an error. The
  DOI links are the main reason for the higher number of addresses. The 2
  dead addresses have no successor and no usable copy in the Internet
  Archive, so they stay.
- `publications.htm`: a line below the list shows the date of the last
  complete check, with a link to the report and a link to the history of the
  runs. `assets/site.js` contains the text of the line in the three
  languages, and `publications.htm` exists in English only. The page has no
  button that starts a check, and it sends no request to `api.github.com`.
- Addresses: 153 uses of 108 addresses are changed, 91 in
  `assets/publications.json` and 62 in 12 pages. 88 uses change to
  `https://` or to the current form of the same address (doi.org, ACL
  Anthology). 25 uses follow a document to its new address. 7 uses of a dead
  address become the DOI address of the paper: 2 links to a file, 4 pages of
  the former JSAI repository and 1 book page of the publisher. 18 uses change
  to a copy in the Internet Archive, because the page is gone or the domain
  has a new owner. 7 uses change to another source of the same document
  (Google Patents, HUSCAP). 5 uses pointed to another page than the one that
  the label names (IOS Press, Gumroad). 2 short Amazon addresses are written
  in full, and 1 Google redirect is replaced by the address inside it. The
  permanent link of the JSAI repository moves from p0392 to p0391, because it
  opens the article of p0391.
- Evidence for the new addresses: the reports of the link checks show the
  page or the file itself at 71 of the 108 new addresses, and the redirect of
  doi.org to the publisher at 15 DOI addresses. The other 22 did not show
  their page to GitHub's network. 16 addresses are refused or get no answer
  (403, 429, 202, a robot check page, a time-out). Springer
  answers 503 for 3 addresses, the runner does not accept the certificate
  chain of 2 hosts, and 1 shop shows a maintenance notice. Each of these 22
  is the old address with `https://`, the target to which the old address
  redirects, the address inside the old Google redirect, or the page of the
  publisher under a DOI whose Crossref record agrees with the entry.
- 3 plain `http://` addresses remain: a host without `https://`, a dead
  short address of slides, and a photo album on a server that does not answer.
  The limits in `scripts/check_limits.json` fall from 78 to 2 (`pub_http`)
  and from 51 to 1 (`page_http`).
- DOIs: 97 entries receive the field `doi` and a first link with the label
  `DOI`. For 86 of the entries, Crossref has a record with an equal title and
  the same year. The other 11 DOIs come from the official J-STAGE records of
  the papers. For p0097, the page of the record shows the main title without
  the subtitle, and the DOI opens the same J-STAGE article as the PDF link of
  the entry. 125 of the 406 entries have a DOI now (28 before). In 6
  hand-written BibTeX records, the line `doi` replaces the line `url`.
- "Talks & Lectures": 5 invited lectures without a paper move here from the
  lists of conference papers. The type has 12 entries now, in the order of the
  lecture dates.
- Single facts are corrected from checked sources in 13 entries: the pages
  (3 entries), the note "(to appear)" of a paper that is in the proceedings
  archive, the year or the date of the issue (2 entries), the first authors
  of 2 entries, which the data file had swapped, the form of a name
  (2 entries), the name of a meeting, the spelling of a word in a venue and a
  comma.
- BibTeX keys: a first author who is printed in Japanese script has the
  romanised family name in the key, from a table of 27 names in
  `assets/bibtex.js`. 50 keys change in this way. One of them, p0316, has the
  reading that its own paper prints, from a second table. 2 more keys change
  through the corrected year of p0084: p0084 is now
  `Ptaszynski2014Automatically`, and `Ptaszynski2013Automatically` is now the
  key of p0206 (before: `Ptaszynski2013Automatically-2`). 17 entries without
  a confirmed reading keep their id as the key, and so does p0371, which has
  no author line.
- `scripts/check_site.py`: new hard tests for the workflows (the triggers,
  the permissions at the top level alone, the word `secrets` in comments
  alone), for strings in the form of a GitHub token and for the block of the
  link check. The two language forms of a Google Patents
  page count as one address in the comparison of the language versions.
- `scripts/README.md` describes `check_links.py`, the report files, the
  classes of an address and the three ways to start a check. `.gitignore`
  names the folder `reports/` of a local check.

---

## 2026-12-25: Publications: fields, notes and BibTeX

- `assets/publications.json`: the text fields of the 406 entries are cleaned
  against the old homepage (590 changes in 401 entries). In the field `venue`,
  the separator `||` (70 entries), the space before a comma (371 entries), the
  link words that the migration had left in the text (54 entries) and the final
  full stop are removed. Every entry has a year now (16 entries had none), and
  the year of 6 entries is corrected.
- New fields. `title_alt` contains the parallel title in the second language
  (41 entries), and `authors_alt` the author line in the second script
  (2 entries). `note` contains the marks of the old homepage, such as
  "Best Paper Award", "Invited talk", "In Japanese" and "Reprint" (37 entries).
  `doi` contains the DOI (28 entries). `bibtex` contains a record written by
  hand (13 book entries).
- Titles and author lines: 19 titles and 7 author lines differ from the old
  homepage, each for a listed reason (a typing error, a label that was part of
  the field, a remark that moved to `note`). Titles are stored without
  quotation marks around them. The word "and" before the last author is back
  in the 8 entries where the old homepage prints it.
- New type `talk` ("Talks & Lectures") with 7 entries, which were listed under
  "Other" before. "Other" has 23 entries, and the list has 406 entries as before.
- `publications.htm`: titles appear as they are written, and the page shows the
  parallel title, the second author line and the notes. The search covers every
  field and ignores accents and hyphens. A year filter is added. The address
  forms `?q=`, `?type=`, `?year=` and `?id=` open the list with that search,
  type, year or single entry, and `#p0102` scrolls to an entry. Every value of
  the data file is escaped before it is written into the page.
- New `assets/bibtex.js`: the page, the admin page and the check build the
  BibTeX records with the same code. A record has the entry type of the
  publication type, separate fields for the journal or book title, volume,
  number, pages, publisher, address and month, the DOI, and a key that is
  unique in the list (family name, year, title word). Before, 79 entries shared
  25 keys, and 74 keys began with `Anon`.
- New `scripts/bibtex_check.js`: checks that all 406 records have a key of the
  right form, that no key appears twice, that every record has the fields of
  its type, and that the author names, the address and the numbers have their
  forms. `.github/workflows/check.yml` runs this check after
  `scripts/check_site.py`.
- `scripts/check_site.py`: the test of the entries knows the new fields and
  fails for an unknown field, for a title in quotation marks, for a DOI with a
  final punctuation mark, for a note with an empty part and for `||` outside
  the venue. `scripts/check_limits.json` has the limit 0 for `||` in the venue,
  a space before a comma, link words in the venue and a missing year.
- `admin/index.html`: the form has the type "Talk / lecture" and the new fields.
  A new entry is placed by type and year, the fields are saved in the order of
  the file, and the preview shows the BibTeX record.
- `scripts/README.md` describes the fields of the data file, the address forms
  and the two new files.

---

## 2026-12-25: Publications: every entry has only its own links and cover

- `assets/publications.json`: every entry lists only its own links, in the order
  of the old homepage. During the migration, links of other entries had been
  copied into 204 entries. The data file had 712 links and has 427 now.
  266 entries have links (before: 288).
- Every link has a label that states what the reader receives: `PDF` for the file
  of the paper, the name of the service for a landing page (for example
  `IEEE Xplore`, `SpringerLink`, `ScienceDirect`), and `Slides`, `Poster`, `Video` or
  `Certificate` for the other kinds. Host names and file names no longer appear
  as labels.
- The addresses that the old homepage attached to a cover (certificates, pages of
  books, journal issues) are links of their entry now. Four addresses with a
  wrong form are repaired: a space in a file name (2), a line break inside an
  address, and a missing folder.
- Covers: 35 entries show an image (before: 67). The badges "best", "invited" and
  "invited paper" and the covers of neighbouring entries no longer appear as
  covers. 12 entries show their own certificate, poster, photograph or issue
  cover again, which a badge or a logo had replaced.
- `publications.htm`: when a cover fails to load, the box shows the sign of the
  publication type. Before, the handler stopped with an error and left an empty
  grey box. The `url` field of a BibTeX record is an address of the publication.
  Five entries have only links to a certificate or a poster image, so their
  records have no `url` field.
- `ja/profile.htm`: the seven KAKEN links open the Japanese pages of the grants.
  Four courses have their present names (アドバンストデータサイエンス特論 I and II,
  データサイエンス特論 I and II), with a note on the former name of one course.
- `scripts/check_site.py`: three new counters (a cover used by more than one
  entry, an address listed twice in one entry, a label used twice in one entry).
  `scripts/shared_links_allow.txt` lists the two addresses and the two covers
  that entries really share. `scripts/check_limits.json` has lower limits: 0 for
  shared addresses, badges as covers, labels that are a file or host name, and
  empty addresses or addresses with white space.

---

## 2026-12-25: Profile edits in three languages and a check of the site

- `profile.htm`: links to the KAKEN pages of seven grants, with the corrected
  project number 10F00358. "Faculty of Engineering" in the professorship,
  "High-Tech Research Center" at Hokkai-Gakuen University, and "Sapporo" in the
  three positions at Hokkaido University. Changed course texts, and the end
  year 2026 of Communication Literacy II. The corrected "Hokkaido University,
  Sapporo" in the scholarship of 2004 – 2005.
- `ja/profile.htm` and `pl/profile.htm`: the same changes in Japanese and in Polish.
- New `scripts/check_site.py`: checks the data files, the pages, the links, the
  language versions, the news and the protected wording. `scripts/check_limits.json`
  stores the highest allowed value of each counter, so the number of counted
  defects cannot rise. `.github/workflows/check.yml` runs the check on every
  pull request and on every push to `main` and `improvement`.
- New `scripts/protected_strings.txt` (219 strings) and `scripts/shared_links_allow.txt`.
- `scripts/parse_pubs.py` and `scripts/parse_profile.py` stop unless they are
  called with `--out FILE`, and they cannot overwrite a file of the site.
- `README.md` and `scripts/README.md` describe the present site and the check.

---

## 2026-05-20 — Phase 8.5: Icon fixes (Bluesky swap, Reddit/GitHub theming)

- **Bluesky theme variants swapped** — they were inverted on screen.
  Light theme now uses `bluesky-social-white.png`, dark theme uses
  `bluesky-social-dark.png` (re-copied the updated `bluesky-social-white.png`).
- **Reddit** now theme-aware: light theme `reddit-logo-dark.webp`,
  dark theme `Reddit_light.webp` (new).
- **GitHub** now theme-aware: light theme `github-logo-square.webp`,
  dark theme `github-light.png` (new).
- Applied across all three home pages; two new image assets added.

---

## 2026-05-20 — Phase 8.4: Profile refresh from 2025 CV

Refreshed `profile.htm` (+ JA/PL) from `Ptaszynski_CV_academic-official_2025.pdf`,
adding only the new entries in two sections.

### Courses & Certificates

- Added **2023 — IEEE Ethics Champion** (newest entry, top of the list).

### Professional Activities

- Added two new year sections, **2024** and **2023**, ahead of the
  existing 2022 (kept separate per request, even though the CV's two
  lists are near-identical ongoing roles — IEEE memberships/councils,
  ACL/IEEE standards & ethics committees, ~50 journal reviewer/editorial
  roles, plus that cycle's conference PCs: ACL 2023, AIGC 2023, ASEC
  2024, AUSDM'23, BICA*AI 2023, CTIEEM 2023, EMNLP 2023, ICCIT 2023,
  ICNLP 2024, ICON 2023, LREC-COLING 2024, LTC'23 / EDO 2023, MetaACES
  2023, WOAH 2023, FedCSIS 2023, IEEE ICALT 2024 DIGITEL).
- Applied to all three language profiles (entries are English proper
  nouns, kept verbatim per the academic-CV convention). OCR artifacts
  from the PDF cleaned (`4?6`→`4-6`, `6 ?10`→`6-10`, `17?20`→`17-20`,
  `Pozna?`→`Poznań`, `3nd`→`3rd`); same-venue dual roles shown as
  separate lines as in the CV.

---

## 2026-05-20 — Phase 8.3: Icon theming, eYou, profile bullet cleanup

### "Find me on" icons

- **Thinner border**: the icon tiles' hairline now mixes the line color
  ~55% toward the surface (`color-mix`), so it reads as a lighter, thinner
  edge in both themes.
- **Theme-aware variants**: seven icons now swap light/dark with the
  palette via paired `<img class="theme-img-light/​dark">` + a small CSS
  toggle. Mapping (light theme → dark theme):
  - Semantic Scholar: `Semantic_scholar_logo-square.jpeg` → `semantic-scholar-icon-dark.png`
  - DBLP: `dblp-300x300.png` → `dblp-300x300-dark.png`
  - researchmap: `icon_researchmap.png` → `icon_researchmap-dark.png`
  - Scopus: `scopus.png` → `scopus-dark.png`
  - X / Twitter: `twitterlogo.png` → `twitterlogo-dark.avif`
  - Bluesky: `bluesky-social-dark.png` → `bluesky-social-white.png`
  - ResearchGate: `rg-dark.avif` → `rg-white.png`
  - (`twitterlogo-light` and `rg-dark.png` from the request didn't exist;
    used the real files `twitterlogo-dark.avif` and `rg-dark.avif`.)
  - Ten new image assets added to the repo.
- **New eYou (fediverse) icon** added to the Social group on all three
  home pages: `eYou-logo-neutral.png` → `https://eyou.social/u/ptaszynski`
  (`rel="me"`).

### Profile

- Removed the redundant leading `・` from list items (research interests
  had a double bullet against the CSS `::before "•"`; the activities rows
  had inconsistent `・` prefixes already marked by their left border).
  ~166 per language. Internal `・` (names like ミハウ・プタシンスキ,
  compounds like 攻撃的・暴言的) preserved.

---

## 2026-05-20 — Phase 8.2: Header fit + smartphone pass

### Header / search

- The labeled "Search" pill from 8.1 widened the utility cluster and
  squeezed the centered nav, clipping it on both ends at medium widths.
  Reverted the trigger to a **compact icon button** (same footprint as
  the theme toggle). Clicking still opens the overlay — now with an
  **expand/fade entrance animation** so it reads as "growing" from the
  icon (respects `prefers-reduced-motion`).
- Nav no longer clips on both sides: it's **left-aligned** (overflow now
  only scrolls off the right, the natural affordance), with slightly
  smaller item padding/font and a tighter header gap. Brand name
  truncates with an ellipsis instead of forcing the row wider.

### Smartphone pass

- Base font drops to **16px under 600px**; page padding and big
  headings tightened for phones.
- **Secondary sticky bars go static on mobile** (≤820px): the
  publications toolbar and profile TOC would otherwise tuck under the
  taller two-row mobile header. They now scroll with the page, and the
  sticky-only compress behavior is neutralized there. (`#main`-scoped
  overrides so they beat the per-page inline base rules.)
- Larger tap targets on phones: icon buttons 34 → 38px, bigger
  language-switcher and nav hit areas; tip-jar buttons go full-width.
- `html { overflow-x: clip }` guards against any stray horizontal
  scroll without breaking the sticky header.

---

## 2026-05-20 — Phase 8.1: UX polish, rotating portrait, tip-jar, contact

### Publications

- **BibTeX hover-card now opens rightward** and is viewport-aware:
  `positionBibCard()` measures the card and flips it left (or pins it
  within the viewport) only when opening right would overflow — fixes
  the off-screen-left clipping when the button sat near the left edge.
- **Year dividers**: within each type group, entries are now grouped
  under year sub-headings (pill style), sorted newest-first.
- **Toolbar compresses on scroll**: past 150 px the sticky toolbar
  collapses its filter chips + count (re-expands near the top or while
  the search box is focused), reclaiming vertical space on phones.

### Profile

- **TOC fixed**: background was translucent (`--accent-bg`) so text
  bled through — now opaque `--surface` with a stronger border + shadow.
  Compresses on scroll (hides the label, single scrollable row of links)
  via shared `bindProfileToc()` in `site.js`.

### Rotating portrait (Home + Profile)

- Reinstated the original site's rotating-photo effect with a cross-fade:
  the canonical `ptaszynski.jpg` alternates with `IMG_2645–2650.JPG` and
  `stablediffusion01–04.webp` every 3.6 s. Preloads all frames; honors
  `prefers-reduced-motion`. Lives in `bindPortraitRotator()` (`site.js`),
  targets `.hero__portrait img` and `.profile-meta img` on all languages.

### Support / tip-jar placeholders

- New `.support` component (shared CSS). Home gains a "Support me on /
  応援する / Wesprzyj mnie" group; Research + Demos gain a top banner
  ("Like my research? Buy me a coffee ☕️" / localized). Links to
  Buy Me a Coffee, Ko-fi, Patreon, Gumroad, Patronite — **placeholder
  URLs** (`/ptaszynski`), flagged with HTML comments to update once the
  accounts exist.

### Icons

- researchmap → `images/icon_researchmap.png` (replaces the
  `researchmap_icon.png` + onerror text fallback; JA home now shows the
  icon instead of a text link).
- Google Developers → `images/google-developers.svg` (was `GoogleDev.svg`).
- Both new image assets added to the repo.

### Search discoverability

- The header search trigger is now a labeled pill (magnifier + "Search"
  + `/` key hint) instead of an icon-only button — collapses back to an
  icon under 600 px. (The overlay + `/` hotkey were already there since
  Phase 8; they just weren't obvious.)

### Contact

- Updated affiliation across EN / JA / PL: title **Ph.D., Professor**;
  **Text Information Processing Laboratory**; **Division of Information
  and Communication Engineering, Faculty of Engineering**; phone
  normalized to `+81-157-26-9327` (JA: `0157-26-9327`).

### Decided against

- **Impact-factor refresh** — declined to touch; current IF values are
  embedded inline in venue strings and can't be verified without
  fabricating numbers. Left as-is per the user's call.
- **Google Programmable Search** — kept the built-in offline overlay
  (no Google dependency / tracking); made its trigger more visible
  instead.

---

## 2026-05-19 — Phase 8: Slim pages, hover BibTeX, search, RSS, JA/PL expansion

### Slim down across all pages

- Global `site.css` tightened: body line-height 1.7 → 1.55, h1/h2/h3
  smaller and with tighter margins, `.page` padding 2.5/4 → 1.5/2.5,
  `.page-title` 2.4 → 2 rem, `.page-lede` margin 2.25 → 1.25 rem.
- Hero: gap 2.5 → 1.75, margin 1/3 → 0.35/1.5, portrait 160 → 130 px,
  title 2.6 → 2.15 rem, lede line-height 1.7 → 1.55.
- Entry-point cards padding 1.35/1.2 → 0.95/1.0, h2 1.1 → 1.02 rem.
- News-list rows: 1 rem padding → 0.55 rem, time + p tighter.
- Header padding 0.9 → 0.65 rem; footer margin-top 4 → 2.5 rem.
- Per-page tightening on profile (timeline gap 0.9 → 0.45, dd
  padding 0.9 → 0.45), research (project margin 4 → 2 rem,
  cover 130 → 95 px, project__body p line-height 1.7 → 1.5),
  demos (card padding 1.0/1.1 → 0.65/0.85, kind 0.68 → 0.65 rem),
  publications (toolbar padding 1.0/1.1 → 0.6/0.9, pub-section
  margin 2 → 1.25 rem). photos.htm list rows tightened too.

### Hover-cards on `publications.htm`

- Replaced the row-expansion BibTeX block with a hover-card popover.
  Hovering / focusing the BibTeX button now reveals a floating
  preview to the right; clicking the button copies the entry to
  the clipboard (with a "✓ copied to clipboard" flash). No row
  re-flow, no second copy button. Works with keyboard focus as well.

### Deep-link research → publications

- Each `<em>` in `.project__cites` on `research.htm` (EN / JA / PL)
  is auto-wrapped at runtime with a "→ in Publications" chip that
  points to `publications.htm?q=<first-5-words-of-title>`.
- `publications.htm` now reads `?q=` (and `?type=`) on load,
  pre-fills the search box, and renders the filtered view.

### News-section RSS feed

- New `feed.xml` (RSS 2.0) at site root with the 3 current Latest
  items, ISO pub-dates. Each language home (EN / JA / PL) has a
  `<link rel="alternate" type="application/rss+xml">` for autodiscovery
  and a visible "RSS" chip beside the *Latest / 最新情報 / Aktualności*
  heading.

### Site-wide search

- New `assets/search-index.json` — ~30-entry hand-maintained index
  covering page roots, research projects, demos, and profile sections.
- Magnifier button in the header; `/` keystroke (when not in an
  input) and `⌘/Ctrl+K` open a centered overlay panel with live
  filtering, ↑/↓ to navigate, Enter to open. Fallback "search
  Publications for …" link appears when nothing else matches.
- Search overlay i18n strings added to `I18N` in `site.js`.

### JA / PL translations: profile, research, demos

- New `ja/profile.htm`, `ja/research.htm`, `ja/demos.htm`.
- New `pl/profile.htm`, `pl/research.htm`, `pl/demos.htm`.
- Standard academic-CV practice followed: page chrome (titles,
  section headings, page lede, descriptions, intro paragraphs)
  fully translated; CV listings (institution names, conference
  names, paper titles, grant titles) kept in original form with
  a note explaining the policy.
- Terminology calibrated for naturalness:
  - JA: 感情情報処理, ネットいじめ, 情緒素/情緒表現, 覚醒–沈静,
    低資源言語, 顔文字, 学校裏サイト, 言語復興技術.
  - PL: obliczenia afektywne, cyberprzemoc, wyrażenia emotywne,
    walencja × pobudzenie, języki o niskich zasobach,
    technologie rewitalizacji języków.
- `TRANSLATED_PAGES` in `site.js` extended to include the three
  new translated pages — language switcher now keeps the user in
  the same content section.
- EN pages (`profile.htm`, `research.htm`, `demos.htm`) now declare
  `<link rel="alternate" hreflang="ja">` and `hreflang="pl">`.
- `ja/index.html` and `pl/index.html` entry-point cards updated:
  Research no longer marked as EN-only; intra-page references now
  point to the same-language sibling files (`research.htm#...`,
  `profile.htm#...`).

### Header layout

- Header padding tightened (0.9 → 0.65 rem) to claw back a bit
  more vertical space; sticky-toolbar offsets in Publications
  + Profile TOC bumped from 64 → 60 px to match.

---

## 2026-05-19 — Phase 7: Compact publications, Demos page, profile cleanup

### Publications page — compact + structured BibTeX

- Layout tightened ~40 % vertically: cover 70 → 44 px, padding
  1.1 → 0.55 rem, title 1 → 0.92 rem, author 0.92 → 0.82, venue
  0.88 → 0.78. Empty-cover placeholder no longer pads to 90 px tall.
- BibTeX block: smaller font + tighter padding when expanded.
- New `parseVenue()` extracts **journal / booktitle, volume, number,
  pages, month, address, ISBN, DOI** as separate BibTeX fields —
  matching Scholar's export convention rather than dumping the whole
  venue string into one blob.
- Cite-key generator now CJK-aware (Japanese names: surname first);
  detects ALL-CAPS surname tokens.
- Author splitter handles "X, Y, **and** Z" form so the leading
  "and " no longer becomes part of a surname.
- Stripped 58 residual full-width colons (`Araki：`) from author
  strings — legacy parser artefact.
- BibTeX output verified against CrossRef for four high-profile DOIs
  (IP&M 2026, JORS 2017 ML-Ask, IEEE TAC 2010 CAO, MLKE 2026
  Polyglots) — journal name, volume, number, year all match.

### New Demos page

- `demos.htm`: three sections —
  - **Live demos:** ML-Ask Streamlit, qWALS Streamlit + PyPI,
    POST-AL in-browser, Hugging Face profile.
  - **Datasets & lexicons:** ML-Ask 2024 emotion lexicon, CVS
    structures, CAO emoticon database (with eye/mouth stats), YACIS.
  - **Code releases:** GitHub profile, qWALS repo, ML-Ask 4.3 Perl,
    standalone emoticon detector.
- Added to main nav as **Demos / デモ / Dema**.

### Links page removed

- `links.htm` deleted; its three substantive items (Computational
  Linguistics LinkedIn group, Japonica Creativa, *Hokkaido* book)
  folded into a new **"Elsewhere"** section at the bottom of
  `profile.htm`.

### Profile cleanup

- **Mojibake fix:** `ftfy.fix_text` applied across `profile.htm`
  (text only, tags preserved). ~43 k characters affected, file
  shrank 54 → 52 KB. Japanese in Honours & Awards readable again.
- **Honours & Awards layout fix:** year promoted from a sea of
  `&nbsp;` inside `<dd>` to the proper `<dt>` column.
- **Professional Activities restructured:** 165 flat `<p>` rows
  with sporadic "year ・" prefixes → 15 year-grouped sections with
  proper `<h3>` headings and clean `<ul>` lists. New
  `.activities-year` / `.activities-list` styling with a
  hoverable left border.

### Header nav fix

- The 7-item nav (Home / Profile / Research / Publications / Demos /
  Photos / Contact) was wrapping "Contact" to a second line on
  widths between ~820–1040 px. Now `flex-wrap: nowrap` with a
  hidden-scrollbar horizontal-scroll fallback. Brand subtitle
  ("Affective Computing · NLP · HCI") hides below 820 px to
  free room for the nav.

---

## 2026-05-19 — Phase 6: BibTeX, admin, research-merge, link cleanup

### Publications data cleanup

- Identified and documented a parser bug in the original `parse_pubs.py`
  (lines 148-153 prepended links from `find_previous_sibling()` of each
  `<ul>`, causing every entry to inherit its predecessor's links).
- **62 cross-pub leaked links removed** by signature-confident matching
  (DOI / ISBN / paper-ID / journal-code in URL vs venue).
- **142 venue strings cleaned** of trailing parser-junk like
  `… paper , slides , PyPI , ONLINE DEMO`.
- **116 author strings cleaned** of trailing colons (`Masui:` →
  `Masui`).
- **344 link labels improved** — generic "paper" / "pdf" replaced with
  domain-derived labels: MDPI, DOI, Springer, IEEE, ACL Anthology,
  Hugging Face, GitHub, etc.
- Pre-cleanup snapshot saved as `assets/publications.original.json`
  (gitignored later if desired).

### Spot-checked headline publications

- **p0095 (CAO IEEE TAC 2010):** replaced stale `computer.org/portal`
  URL with canonical IEEE Xplore link + DOI `10.1109/T-AFFC.2010.3`.
- **p0091 (Cyber-Bullying IJCLR 2010):** removed a *wrong* link to
  `cscjournals.org IJCL Vol 2 Issue 1` (a different paper); added
  HUSCAP institutional-repository link and the arXiv preprint.
- **p0222 (PACLING-09 "Affecting Corpora"):** removed a 404 AAAI FSS09
  link (also wrong paper).
- **~10 other pubs** sanity-checked against DBLP / Scholar — no
  further changes needed.

### Publications page UI

- New BibTeX-per-entry: an automatically generated BibTeX entry is
  available behind a `BibTeX` button on every publication. Click to
  toggle, then **Copy** to clipboard. Cite key follows
  `AuthorYearWord` convention; entry type maps from `p.type`
  (book → `inbook`, journal → `article`, conference / local →
  `inproceedings`, dissertation → `phdthesis`, etc.).
- Per-entry override: add a `bibtex` field to any pub in
  `publications.json` and it'll be used instead of the auto-generated
  one.

### Admin form (new `/admin/`)

- Static page at `admin/index.html`, **not linked** from the public
  site — bookmark the URL.
- Authenticates with a GitHub fine-grained Personal Access Token
  scoped to *Contents: Read &amp; Write* on the homepage repo. Token
  stays in `localStorage`; the page only talks to `api.github.com`.
- Friendly form with type / year / title / authors / venue / cover /
  multi-row links, plus an optional BibTeX override field.
- "Preview JSON" shows the entry that will be appended; "Save to
  GitHub" calls the Contents API to commit. Returns a link to the
  commit.

### Research + Repository merger

- Old `repository/*.htm` (eight sub-pages, partly stubs, partly
  ISO-8859-1 mojibake) → deleted.
- New `research.htm` rewritten as a single blog-style page:
  highlights grid up top → eight long-form project sections, each
  with hero image, 2-4 paragraphs of substance, downloads /
  demo / patent links, and preferred citations.
- `repository/files/`, `repository/demo/`, `repository/style.css`,
  `repository/table-images/` retained (referenced from
  `research.htm`).

### Visual polish

- Hero treatment refined: radial accent bloom, larger portrait with
  scale-on-hover.
- Card hover: subtle accent underline animation, gentler lift.
- News list rows now highlight on hover.
- Section heading: short accent underline.
- Profile-icon scale-on-hover, larger touch target.
- Print stylesheet untouched.

### i18n polish

- JA: a few card descriptions polished
  (`英語のみ` → `英語版のみ`, smoother phrasings on the contact
  speaker-invite section).
- All non-translated root pages now declare self-referential `<link
  rel="alternate" hreflang="en">` + `x-default` so the language
  switcher behaves consistently.
- `site.js`: added `data-site-depth` attribute support so the shared
  header works correctly from subdirectories like `/admin/`.

### TODO carried forward

- Zenodo migration of `data/*.pdf` (per user instruction, untouched).
- Photo migration (per user instruction, untouched).
- 302 of the originally-364 duplicate URLs left untouched because
  no single pub signature-matched; the new admin tool makes
  per-entry fixes a 30-second job.

---

## 2026-05-19 — Full modernization

Migration from 2010-era XHTML / Word-exported HTML to a modern, multilingual,
GitHub-Pages-hosted static site.

### Foundation (Phase 1)

- New `assets/site.css` — CSS variables, dark mode (auto + manual toggle),
  responsive layout, print stylesheet. Restyle the site by editing the
  variables at the top.
- New `assets/site.js` — injects shared header / nav / footer into every
  page via `<div data-include="…">`, manages dark-mode and theme persistence,
  keeps © year fresh.
- New `index.html` — hero, three entry-point cards, **Latest** news list,
  about paragraph, grouped social profile grid. UTF-8, OpenGraph,
  JSON-LD Person schema.
- Migrated `contact.htm`, `research.htm`, `links.htm`, `photos.htm` to the
  new template.
- New `page-template.html` — copy this to create new pages.

### Publications (Phase 2)

- New `assets/publications.json` — **406 entries** extracted by Python parser
  from the legacy 223 KB `publications.htm`. Edit this JSON to add a paper
  (one object per entry, newest first within each type).
- New `publications.htm` — data-driven renderer with live search box,
  type-filter chips (Books / Journals / Conferences / etc.), author
  self-highlighting, cover-image fallback to emoji placeholder.

### Profile (Phase 3)

- New `profile.htm` — clean HTML (192 KB Word soup → 57 KB), 9 sections
  (Interests, Education, Positions, Teaching, Grants, Awards, Certificates,
  Memberships, Activities). Timeline + bullet layouts. URLs auto-linkified.
- Mojibake repaired (e.g. `ÃÂ¢ÃÂÃÂ` → `'`); a few legacy entries may
  still need manual cleanup.
- Restored the 2025 promotion to Professor (the most recent
  `profile.htm` was 2025-04 but the parser used `profile_utf.htm` from
  2024-02 which still said "Associate Professor — present").

### GitHub Pages migration (Phase 4)

- `.gitignore` excludes `data/` (526 MB of paper PDFs), `photos/` (138 MB),
  `templety/`, `ccount/`, `.DS_Store`, and all `*_backup*` files.
- `.nojekyll` so Pages serves files as-is, no Jekyll build.
- `README.md` with edit + deploy instructions.
- `404.html` in the site style.
- Deployed to <https://ptaszynski.github.io/>.

### Hybrid translations (Phase 5)

- `/ja/index.html` + `/ja/contact.htm` — Japanese versions.
- `/pl/index.html` + `/pl/contact.htm` — Polish versions.
- Decision: keep `research / profile / publications` English-only
  (academic convention; avoids triple maintenance). Google Translate widget
  rejected — quality is poor on academic content and browsers do this
  natively now.
- Language switcher reads `<link rel="alternate" hreflang>` tags from each
  page's `<head>` to know which languages are available; unavailable
  buttons are disabled with a localized tooltip.
- `site.js` is now lang-aware — brand subtitle, nav labels, theme-toggle
  aria, copyright, and Othello citation switch on `<html lang>`.

### Parsing scripts archived

- `scripts/parse_pubs.py`, `scripts/parse_profile.py`, `scripts/README.md`.
  Not needed day-to-day; kept in case a legacy backup ever needs re-parsing.

---

## Known TODO for future sessions

### Carry-over from earlier phases

| Item | Why | Priority |
|---|---|---|
| Move `data/` (526 MB of paper PDFs) to Zenodo / OSF; bulk-update URLs in `assets/publications.json` | PDF links currently point at `data/*.pdf` paths that don't exist on github.io | **High** |
| Move `photos/` (138 MB) to Google Photos / Flickr / Zenodo; update `photos.htm` links | Per-event links currently 404 on github.io | Medium |
| Native-speaker review of JA / PL translations | Translations are AI-generated and need polish (PL especially — you're the authority) | Medium |
| Manual fix of ~12 residual Japanese characters lost in original encoding round-trip (e.g. `観堉` → `観光`, `案冠` → `案内`) | `ftfy` recovered ~99 % of the mojibake but a handful of multi-byte sequences were truncated in the source | Medium |
| Keep the **Latest** section on `index.html` (+ JA/PL home) fresh | Currently 3 entries spanning 2023-2026 | Ongoing |

### New from Phase 7

| Item | Why | Priority |
|---|---|---|
| Continue auditing the 302 remaining "duplicate-URL across pubs" cases | The structural-cleanup heuristic only confidently fixed 62 of 364; the rest need eyeballs — the new `/admin/` tool makes per-entry edits a 30-second job | Medium |
| Add explicit `bibtex` overrides for CJK-only / irregular-venue entries where the auto-generator produces a weak result (e.g. p0010 *心を交わす人工知能*) | The generator falls back to `Anon2016Paper`-style keys when no Latin surname is parseable | Low |

### Creative ideas worth doing next

| Idea | Sketch | Effort |
|---|---|---|
| **Talks / Keynotes page** | A new `talks.htm` listing invited talks, keynotes, panel appearances — venue, date, topic, slides/video link. Pair with a strong "want me to talk?" CTA. You're advertising availability now; a real list adds credibility | Medium |
| **Students / Lab page** | Standard for academic CVs: list of supervised PhD / MSc / BSc students with thesis title and current position. Helps recruitment + shows lineage | Medium |
| **Press / Media coverage page** | Especially around the cyberbullying-detection patent and the Ainu NLP work — journalism / podcasts / interviews collected in one spot | Low |
| **Standalone Datasets catalog with DOIs** | Deposit ML-Ask lexicon, CVS, CAO emoticon DB and YACIS to Zenodo so each has its own DOI; current Demos page links to ZIPs but they aren't independently citable. Solves the `data/` migration problem AND makes the artefacts properly findable | High once you start the Zenodo migration |
| **JSON-LD `ScholarlyArticle` markup** on `publications.htm` | Better Google Scholar / Semantic Scholar indexing of the on-site list. Roughly one extra `<script type="application/ld+json">` per render | Low |
| ~~**News-section RSS feed**~~ | ✅ Done in Phase 8 — `feed.xml` + autodiscovery on all home pages. | — |
| ~~**Site-wide search**~~ | ✅ Done in Phase 8 — `/` overlay + `assets/search-index.json`. | — |
| ~~**Hover-cards on `publications.htm`**~~ | ✅ Done in Phase 8 — hover shows BibTeX, click copies. | — |
| ~~**Deep-link from research.htm citations into publications.htm filtered view**~~ | ✅ Done in Phase 8 — `?q=` chip on every citation. | — |
| **Custom domain + HTTPS-CNAME** if desired (currently `ptaszynski.github.io`) | Custom domain ≠ free domain. Need to buy a domain at a registrar (~$10–15/yr), add 4 A-records + 1 www CNAME, drop a `CNAME` file in repo root with the domain on one line, tick "Enforce HTTPS" in Pages settings. Let's Encrypt cert auto-provisioned. | Trivial (if domain owned) |

### How to deploy any of these

```bash
# from this worktree:
git add <files> && git commit -m "..."

# then from the main worktree:
cd /Users/michalptaszynski/nlp/strona_backup
git merge --ff-only claude/inspiring-varahamihira-33f01a
git push origin main
# GitHub Pages republishes in ~30–60 s.
```
