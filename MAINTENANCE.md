# Maintenance of the homepage

This file describes the routine tasks of the site in the order in which they usually come up. `README.md` explains the structure of the site, and `scripts/README.md` describes every data file and every script in detail.

## Before every change on the Mac

Run `git pull` first. The admin page and the workflows commit to `main` on GitHub, so the clone on the Mac is often behind. Their commits change `assets/publications.json`, `assets/impact_factors.json` and `assets/visitors.json`. A local edit of one of these files without a pull leads to a conflict at the next push.

```bash
git pull
python3 -m http.server 8000        # preview of the source files at http://localhost:8000/
```

## Checks before a commit

```bash
python3 scripts/check_site.py
node scripts/bibtex_check.js
sh scripts/validate_html.sh
python3 scripts/build.py && python3 scripts/check_site.py --built _site
```

GitHub runs the same checks after every push to `main`. With the source "GitHub Actions", a failed check leaves the live site unchanged, and GitHub sends a message about the failed run.

## Adding a publication

There are two ways.

1. The admin page, `https://ptaszynski.github.io/admin/`. Sign in with a fine-grained personal access token that has the permission "Contents: Read and write" for this repository. Fill in the form and save. The page commits the new entry to `main`, and the entry is live after about two minutes. The browser keeps the token until the tab is closed.
2. By hand. Add the entry to `assets/publications.json` above the first entry of its type that is not newer. The entry receives the next free id, and an id is never changed or used again. The fields are described in `scripts/README.md`, part "The publication list". Then run the checks and push.

A journal paper shows an impact factor when its field `journal` has the name of a journal of `assets/impact_factors.json`. For a new journal, run `python3 scripts/impact_factors.py add "Name of the journal"` and enter the first value with `set` (see below).

A released PDF goes into `papers/` (papers) or `slides/` (slides and posters), with a name of the form `YYYY.MM.DD_<venue>_<firstauthor>.pdf`.

To show an entry among the selected publications of the home pages, give it the field `selected` with its place in the block. A new entry of the newest year should have the field `date`, so that the block "Newest publications" puts it in the right place.

## Adding a news item

Add the item at the top of `assets/news.json`, with its text in English, Japanese and Polish. Then run:

```bash
python3 scripts/build_news.py
```

The script writes the news lists of the three home pages and `feed.xml`. Commit all changed files.

## Editing a page

Edit the English page and make the same change in `ja/` and `pl/`. The check reports a link that one language version has and another lacks. A change of a profile page also changes the printed CV, which the build creates from the profile pages. `python3 scripts/build.py --cv` prints the three CV files into `_site/` (needs Chrome or Chromium on the computer). Look at their page breaks after a larger change.

Do not write a canonical link, a share tag or structured data into a page by hand. The build writes them from `assets/site.json` and stops when it finds a hand-written one.

## Adding a dataset or a code release

Add the item to `assets/datasets.json` and run:

```bash
python3 scripts/build_data_pages.py
```

The script writes the cards of the three Demos pages. After a deposit at Zenodo, enter `doi`, `concept_doi` and `url` in the item, and add a link `Data` to the related publications.

## Adding a course

Add the course to the section "Teaching" of the three profile pages first, then to `assets/teaching.json`, and run `python3 scripts/build_data_pages.py`.

## Students and press

The site has no page for students and no page for press items yet. Both were prepared and wait for the content. When the content exists, the pages are built in the same way as the teaching pages: one data file, and one script that writes the lists.

## Adding a photo gallery

The image files are kept in the second repository `ptaszynski/photos`, which GitHub Pages publishes at `https://ptaszynski.github.io/photos/`. The site repository contains only the list `assets/galleries.json`.

1. In a clone of `photos`, create the folder `<id>/` with the photos as `001.jpg`, `002.jpg` and so on, and the thumbnails as `thumbs/001.webp` and so on (280 px high). Remove all metadata from the files, and keep names of people out of the file names.
2. Add the gallery to `assets/galleries.json` with an empty list `photos`.
3. Run `python3 scripts/galleries.py scan <clone of photos>`, then `python3 scripts/galleries.py render`, then `python3 scripts/galleries.py check <clone of photos>`.
4. Push the repository `photos`, then commit and push `assets/galleries.json`, `photos.htm` and `assets/search-index.json`.

To remove a photo, delete the photo and its thumbnail in `photos`, and run the same three commands. A deleted file stays in the history of the repository `photos`.

## Impact factors, once a year

Clarivate publishes the new values in the second half of June. Between July and September:

1. Open the tab "Actions" of the repository on GitHub, choose "Update impact factors" and press "Run workflow". The workflow reads the pages of the publishers, commits the changed table to `main` and opens an issue with the changed values.
2. Read the issue. It lists the journals "that need a look". These are the journals whose publisher refuses requests of a program, and the journals whose new value failed a rule.
3. For each of them, read the value on the page of the journal and enter it on the Mac:

```bash
python3 scripts/impact_factors.py set "Applied Sciences" --jif 2.9 --year 2025 --source https://www.mdpi.com/journal/applsci
python3 scripts/check_site.py
```

4. Commit `assets/impact_factors.json`, push, and close the issue.

The workflow refuses a second update within 10 months of the last one. The box `run_anyway` of the form "Run workflow" overrides this lock. The box `test` reads pages until one confirms its stored value and changes no value.

## Citation counts

The counts come from the Google Scholar profile. Google Scholar refuses programs, so the update starts with a page that you save yourself.

1. Open the profile, press "Show more" until the button turns grey, and save the page as "Webpage, Complete".
2. Run:

```bash
python3 scripts/fetch_data.py citations --mode import --scholar-page <saved file>
python3 scripts/fetch_data.py citations --mode update
python3 scripts/fetch_data.py citations --mode report
python3 scripts/check_site.py
```

3. Commit `scripts/scholar_profile.json`, `scripts/citation_map.json` and `assets/citations.json`. The saved page itself stays outside the repository, because it contains the address of the signed-in account.

The report lists the records that the rules could not match to an entry. A match by hand is a row with `how: approved` in `scripts/citation_map.json`.

## The monthly link check

On the 2nd day of every month, the workflow "Check links" requests every external address of the site and stores its report on the branch `reports`. The publications page shows the date of the last check and links to the report (`links.md` on the branch `reports`).

In the report, `dead` means that the address answered 404 or 410, or that its host no longer exists. Replace a dead address with the present address of the same document, or with the copy in the Internet Archive that `links.csv` names. `refused` usually means that a publisher refuses programs, so open such an address in a browser before you change it. To start a check by hand, open "Actions", choose "Check links" and press "Run workflow" with both fields unchanged.

## Visitor statistics

The dashboard is at `https://ptaszynski.goatcounter.com`. On the 3rd day of every month, the workflow "Save visitor totals" copies the totals of the finished months into `assets/visitors.json`. The workflow needs the repository secret `GOATCOUNTER_TOKEN`. When the token expires, create a new one at GoatCounter and replace the secret under Settings, Secrets and variables, Actions.

## Workflows

| Workflow | File | Start |
|---|---|---|
| Publish site | `publish.yml` | Every push to `main`, and by hand |
| Check links | `links.yml` | 2nd day of every month, and by hand |
| Update impact factors | `impact-factors.yml` | By hand, once a year |
| Save visitor totals | `visitors.yml` | 3rd day of every month, and by hand |
| Search free PDFs | `open-pdfs.yml` | By hand, for single entries (`scripts/README.md`, part "open_pdfs.py") |

To start a workflow by hand, open the tab "Actions", choose the workflow in the left column and press "Run workflow" with the branch `main`.

GitHub switches a scheduled workflow off after 60 days without a commit in the repository. The two scheduled workflows switch themselves on again at the end of every run. If one is switched off anyway, its page in the tab "Actions" shows a notice with the button "Enable workflow".

## How the site is published

The setting is under Settings, Pages, Build and deployment, Source.

- With "GitHub Actions", every push to `main` starts the workflow "Publish site". The workflow tests the files, builds the site and publishes it after about two minutes. A failed test leaves the live site as it was.
- With "Deploy from a branch" (`main`, `/ (root)`), GitHub publishes the source files as they are after about one minute. The pages work in this state. The tags for search engines, the plain publication list, `sitemap.xml`, `robots.txt`, the lists of the home pages and the CV files are missing, because the build writes them.

To return to the build from the branch, choose "Deploy from a branch", `main` and `/ (root)` on the same settings page, and push a commit. To return to the workflow, choose "GitHub Actions" and start "Publish site" by hand.

## Security rules of the pages

Every page that runs a script states a content security policy in its `<head>`. Under this policy, the browser runs scripts of the site alone and refuses a script from another address. A page may load pictures from other sites, and it may read data only from the site itself. The publications page may also read the report of the link check from `raw.githubusercontent.com`, and the admin page may reach `api.github.com`.

A new page copied from `page-template.html` has the policy already. When a page needs data from a new host, add the host to `connect-src` of that page and to the function `check_policy` of `scripts/check_site.py`, and add a line to `scripts/third_party_allow.txt`. Do not add a script from another site. If a service offers only a script, link to the service in place of loading it, as the pages do for Ko-fi and Buy Me a Coffee.

## Google Search Console

The file `google33033307a0e2219a.html` in the root proves the ownership of the site to Google. Keep the file in place. The address of the sitemap is `https://ptaszynski.github.io/sitemap.xml`.
