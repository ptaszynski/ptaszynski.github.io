# Homepage of Michal Ptaszynski

The source of <https://ptaszynski.github.io/>. The site consists of static HTML, CSS and JavaScript files. You edit these files by hand. Before publication, the program `scripts/build.py` copies them to the folder `_site/` and adds what a program can derive from them: the tags for search engines and shared links in the `<head>` of every page, the publication list as plain HTML, `sitemap.xml` and `robots.txt`. The part "Publication" below describes how the site reaches GitHub Pages.

## Which file to edit

| Change | File |
|---|---|
| Add or correct a publication | `assets/publications.json`, or the form on the admin page (`admin/index.html`) |
| CV | `profile.htm`, `ja/profile.htm`, `pl/profile.htm` |
| Home page | `index.html`, `ja/index.html`, `pl/index.html` |
| News | `assets/news.json`, then `python3 scripts/build_news.py` |
| Research projects | `research.htm`, `ja/research.htm`, `pl/research.htm` |
| Demos, datasets and code | `demos.htm`, `ja/demos.htm`, `pl/demos.htm` |
| Contact details | `contact.htm`, `ja/contact.htm`, `pl/contact.htm` |
| Photo galleries | `assets/galleries.json`, then `python3 scripts/galleries.py render` |
| Journal impact factors | `assets/impact_factors.json` with `python3 scripts/impact_factors.py` |
| Menu, header, footer, search, wording of buttons | `assets/site.js` (`NAV_ITEMS`, `I18N`, `renderHeader()`, `renderFooter()`) |
| Address of the site, name and profile links for search engines, share images | `assets/site.json` (see `scripts/README.md`, part "The build") |
| Colours and fonts | The variables at the top of `assets/site.css` |
| Lines of the site search | `assets/search-index.json` |
| A new page | Copy `page-template.html`, and add the page to `NAV_ITEMS` if the menu should show it |

`scripts/README.md` describes the fields of the data files and every script. `MAINTENANCE.md` lists the routine tasks step by step: a new publication, news, a gallery, the yearly impact factors, the citation counts, and the workflows.

## Three languages

English is the source language. The home, profile, research, demos and contact pages also exist in Japanese (`ja/`) and in Polish (`pl/`). The publications page and the photos page exist once, for all languages. Make every change of an English page in its Japanese and Polish versions too. The check reports a link that one version has and another lacks.

## Preview on your computer

The pages read their data files over HTTP, so a page opened as a file stays partly empty. Start a local server in the folder of the site:

```bash
python3 -m http.server 8000
# then open http://localhost:8000/
```

This server shows the source files. They work without the build: the page script draws the menu, the language switch and the publication list. To see the site as GitHub publishes it, build it first and serve the folder `_site/`:

```bash
python3 scripts/build.py                          # writes _site/ (about one second)
python3 -m http.server 8000 --directory _site
```

The build needs Python 3.9 or later and no extra package. The folder `_site/` is never committed (`.gitignore`).

## Checks before a commit

```bash
python3 scripts/check_site.py     # data files, pages, links, the three languages, protected wording, outside hosts
node scripts/bibtex_check.js      # the BibTeX record of every publication
sh scripts/validate_html.sh       # the HTML of every page (needs Node.js)
python3 scripts/build.py && python3 scripts/check_site.py --built _site     # the built site
```

GitHub runs the same checks on every pull request and on every push to `improvement` and `main` (`.github/workflows/publish.yml`, jobs `check` and `build`).

Every page that runs a script states a content security policy, which lets the browser run scripts of the site alone. `MAINTENANCE.md`, part "Security rules of the pages", describes the policy and how to extend it.

Two lists belong to the checks. `scripts/protected_strings.txt` contains wording that must stay on the pages. `scripts/third_party_allow.txt` contains every host outside the site from which a page loads something. When a page needs a new outside host, add a line with the reason.

## Folders

| Folder or file | Content |
|---|---|
| `assets/` | Style sheet, scripts and data files of the site |
| `images/` | Portraits, logos, icons and covers. `images/icons/` and `images/portrait/` contain the small versions that the pages load. |
| `flags/` | The flags of the language switch |
| `papers/`, `slides/` | Released PDFs of papers, slides and posters |
| `repository/` | Download files and demo pages of the tools |
| `admin/` | The form that adds a publication through GitHub |
| `scripts/` | The checks and the programs that write derived files |
| `.github/workflows/` | The checks and the publication (`publish.yml`), the monthly link check, the search for free PDFs, the update of the impact factors and the monthly copy of the visitor totals |
| `feed.xml` | The RSS feed of the news, written by `scripts/build_news.py` |
| `_site/` | The built site, written by `scripts/build.py`. Not in the repository. |
| `404.html` | The page for an address that does not exist |
| `.nojekyll` | Tells GitHub Pages to publish the files unchanged |

## Publication

The live site is the branch `main`. The admin page saves to `main` by default. Larger changes are prepared on the branch `improvement` and merged into `main` after a review.

GitHub Pages can take the site from two sources. The setting is in the repository on GitHub under Settings, Pages, Build and deployment, Source.

| Source | What GitHub publishes | Time after a push to `main` |
|---|---|---|
| "Deploy from a branch" (`main`, folder `/`) | The source files as they are, without the build | About one minute |
| "GitHub Actions" | The built site `_site/`, written and tested by the workflow `publish.yml` | About two minutes |

With the source "GitHub Actions", every push to `main` starts the workflow `publish.yml`. Its jobs `check` and `build` test the source files and the built site. The job `deploy` publishes `_site/` only when both passed, so a failed check leaves the live site unchanged. The job `verify` then reads the live site and compares the commit in `build.json` with the commit of the run. After a save, the admin page waits for the same file and reports "Published".

With the source "Deploy from a branch", the workflow runs `check` and `build` and skips `deploy` and `verify`. The live site then shows the source files: the pages work, and they lack the tags for search engines, the plain publication list, `sitemap.xml` and `robots.txt`.

To switch, choose the other source on the settings page. The switch to "GitHub Actions" takes effect with the next run of `publish.yml` on `main`: push a commit, or start the workflow "Publish site" by hand on the Actions page. The way back is the same setting: choose "Deploy from a branch", `main`, `/ (root)`, and GitHub publishes the source files again with the next push.

### A new address

The address of the site is stored once, as `base_url` in `assets/site.json`. For a move to another address, change this value and commit. The build then writes the new address into every canonical link, every link between the language versions, the share tags, the structured data, `sitemap.xml`, `robots.txt`, `feed.xml` and the BibTeX records. Run `python3 scripts/build_news.py` after the change, because `feed.xml` is stored in the repository. `python3 scripts/build.py --base-url https://example.org` builds once with another address and changes no file of the repository.
