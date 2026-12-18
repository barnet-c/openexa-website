# OpenEXA — website

The source of the OpenEXA website: an AI agentic company building the end-to-end infrastructure on which swarms of
domain-specific AI agents run the world's high-value lifecycles.

- **Live:** <https://www.openexa.com> (Azure Static Web Apps; origin
  <https://thankful-mushroom-0dd42611e.3.azurestaticapps.net/>). Every push to `main` deploys it; there is no other
  deploy step.
- `site/` is byte-for-byte what is deployed. Running the builders in `tools/` reproduces it exactly.
- Earlier versions (v1–v17, when the site was on Netlify) are archived in
  [barnet-c/openexa-website-versions](https://github.com/barnet-c/openexa-website-versions); from here on, this repo's
  history is the record.

## Layout

```
site/     the website: static HTML/CSS/JS, no build step, no framework, no tracking
docs/     site-history.md: what changed in each version and why
tools/    Python scripts that generate parts of site/ and verify it
data/     their inputs: the old openexa.com blog and team (scraped), the research posts, v1 portraits
```

## Preview

```
python tools/serve.py
# open http://127.0.0.1:8125/
```

`serve.py` behaves like Azure: it applies `site/staticwebapp.config.json` (security headers including the
Content-Security-Policy, cache headers, redirects, clean URLs, the 404 page), so a policy violation shows up in the
browser console locally rather than first in production.

## Rebuild the generated parts

Most pages are hand-written. These are generated; edit the script or its data, not the output:

| Script | Writes | From |
|---|---|---|
| `tools/build_blog.py` | `site/blog/`, blog images, `site/staticwebapp.config.json` (Azure routes), `data/blog_summary.json` | `data/oldblog/` (old openexa.com blog) |
| `tools/build_research.py` | `site/research.html`, `site/research/01-…10-*.html` | `data/openexa-research-blogs.md`, `data/blog_summary.json` |
| `tools/build_team.py` | team section of `site/company.html`, `site/assets/img/team/` | `data/oldteam/` (old About page), `data/v1-team/` |
| `tools/launch_meta_v9.py` | the canonical / Open Graph / feed / JSON-LD block of each top-level page's head, `site/sitemap.xml` (dates from `data/lastmod.json`), `robots.txt`, `site.webmanifest`, `favicon.ico`, `404.html` | the pages in `site/` |
| `tools/build_og.py` | `site/assets/img/og/*.jpg`, one 1200×630 share card per page (cached in `data/og_cards.json`) | each page's `<h1>` and description |

Run them in that order (the research page reads the blog summary; the cards read the finished pages):

```
python tools/build_blog.py
python tools/build_research.py
python tools/build_team.py
python tools/launch_meta_v9.py
python tools/build_og.py
```

`build_blog.py` also writes `site/blog/feed.xml` and `site/staticwebapp.config.json` (redirects, security headers,
cache rules); `build_research.py` writes `site/research/feed.xml`. Shared pieces live in `tools/meta.py` (schema.org,
feeds, lastmod) and `tools/paths.py`. `tools/vendor_fonts.py` is run once, to update the self-hosted fonts in
`site/assets/fonts/` and the `@font-face` block at the top of `site.css`.

Requirements: Python 3.12, `pip install -r tools/requirements.txt` and `playwright install chromium` for the checks.

## Check

```
python tools/linkcheck_tree.py          # every internal link and anchor resolves
python tools/check_static.py            # content rules, h1/canonical/JSON-LD/share image on every page, sitemap, feeds
python tools/verify_v9.py               # all key pages at 1440 and 390 in a real browser (needs tools/serve.py running)
python tools/verify_editorial.py        # research figures, articles, company modes (needs tools/serve.py running)
python tools/verify_live.py <url>        # a deploy is byte-identical to site/
python tools/verify_redirects.py <url>   # every old openexa.com URL and moved page is handled correctly
python tools/probe_routes.py <url>       # quick routing probe: clean URLs, moved blog, legacy URLs, 404s
python tools/smoke_live.py <url>         # browser smoke test of a deploy
```

Every pull request runs these on GitHub (`.github/workflows/checks.yml`): the generators are rerun and must reproduce
the committed files, then the link check, `check_static.py`, and the two browser suites against `serve.py`. The browser
suites are heavy (software WebGL); prefer letting CI run them.

## Deploy

Push to GitHub; Azure Static Web Apps does the rest (`.github/workflows/azure-static-web-apps-thankful-mushroom-0dd42611e.yml`
uploads `dist/site`, which `tools/build_deploy.py` writes from `site/` in the same job: the same files, with the CSS
minified, the scripts' comments out, and every stylesheet and script also at a content-hashed address that the pages
name and browsers keep for a year. `site/` stays the readable source every check reads; `python tools/build_deploy.py &&
python tools/serve.py 8140 --root dist/site` shows the deployed form locally).

- **Push to `main`** → deploys the live site.
- **Open a pull request into `main`** → Azure builds a separate preview site for it (its URL appears on the PR and in
  the workflow log) and removes it when the PR closes. Use this to check a change before it goes live.

Routing lives in `site/staticwebapp.config.json` (generated by `tools/build_blog.py`): redirects for the old
openexa.com URLs and for `/research/blog/` (the blog's home until 2026-09-30), and `404.html` for missing pages.
Azure serves `/company` as `company.html` and `/blog/` as `blog/index.html` by itself.

## Content rules

- No exchange, broker or clearing-house names (NASDAQ, NYSE, TradeStation, Interactive Brokers, DTCC) anywhere.
- People's names and photos appear only on the Company page (team and advisors) and in blog bylines (the Research
  page repeats, word for word, the byline of the paper's post it features: `FEATURED` in `tools/rules.py`). No phone
  numbers, office address or personal email. Barnet Sherman is a customer, not part of the team.
- The 2023–24 crypto/token-product posts of the old blog are held back (`EXCLUDE` in `tools/build_blog.py`).
- Native cursor; every object readable without JavaScript and without WebGL.

`tools/rules.py` holds these rules; `check_static.py` (every page) and `verify_v9.py` (in a browser) enforce them.
- Everything is same-origin (fonts are self-hosted, no CDNs, no tracking), which is what lets the Content-Security-Policy
  be strict. Adding any third-party script, style, font, image or frame needs a matching change to `CSP` in
  `tools/build_blog.py`.
