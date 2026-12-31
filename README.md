# Homepage of Michal Ptaszynski

The source of <https://ptaszynski.github.io/>. The site consists of static HTML, CSS and JavaScript files, which GitHub Pages publishes from the branch `main` as they are.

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
| Colours and fonts | The variables at the top of `assets/site.css` |
| Lines of the site search | `assets/search-index.json` |
| A new page | Copy `page-template.html`, and add the page to `NAV_ITEMS` if the menu should show it |

`scripts/README.md` describes the fields of the data files and every script.

## Three languages

English is the source language. The home, profile, research, demos and contact pages also exist in Japanese (`ja/`) and in Polish (`pl/`). The publications page and the photos page exist once, for all languages. Make every change of an English page in its Japanese and Polish versions too. The check reports a link that one version has and another lacks.

## Preview on your computer

The pages read their data files over HTTP, so a page opened as a file stays partly empty. Start a local server in the folder of the site:

```bash
python3 -m http.server 8000
# then open http://localhost:8000/
```

## Checks before a commit

```bash
python3 scripts/check_site.py     # data files, pages, links, the three languages, protected wording, outside hosts
node scripts/bibtex_check.js      # the BibTeX record of every publication
sh scripts/validate_html.sh       # the HTML of every page (needs Node.js)
```

GitHub runs the same three checks on every pull request and on every push to `improvement` and `main` (`.github/workflows/check.yml`).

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
| `.github/workflows/` | The automatic checks, the weekly link check, the search for free PDFs and the update of the impact factors |
| `feed.xml` | The RSS feed of the news, written by `scripts/build_news.py` |
| `404.html` | The page for an address that does not exist |
| `.nojekyll` | Tells GitHub Pages to publish the files unchanged |

## Publication

A push to `main` changes the live site within about a minute. The admin page saves to `main` by default, so a saved publication appears on the live site at once. Larger changes are prepared on the branch `improvement` and merged into `main` after a review.
