import sys as _sys, os as _os
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from paths import REPO, SITE, DATA, SHOTS, DIST, ARCHIVE, og_image
from meta import HOME, ORG, WEBSITE, FEED_LINKS, ROBOTS, ld, crumbs, lastmod, save_lastmod
# -*- coding: utf-8 -*-
"""Launch metadata for the OpenEXA site: canonical + Open Graph + Twitter tags, manifest, icons, JSON-LD,
robots.txt, sitemap.xml and a branded 404 page (header/footer templated from index.html).
Also: each top-level page's schema.org graph (<script id="ld-page">; research.html's is build_research.py's), the feed
links and robots preview hint in every head, sitemap lastmod (data/lastmod.json, see meta.py), and /favicon.ico from the 512 px icon."""
import os, re, io, glob, html, json
from PIL import Image

ROOT = str(SITE)
SITE = "https://www.openexa.com/"
def read(p): return io.open(p, encoding="utf-8").read()
def write(p, s): io.open(p, "w", encoding="utf-8", newline="\n").write(s)

def meta(s, name, prop=False):
    m = re.search(r'<meta %s="%s" content="([^"]*)">' % ("property" if prop else "name", re.escape(name)), s)
    return m.group(1) if m else ""

KIND = {"company.html": "AboutPage", "access.html": "ContactPage"}
CRUMB = {"platform.html": "Security Architecture", "lifecycles.html": "Lifecycles", "evidence.html": "Proof", "trust.html": "Trust & governance",
         "company.html": "Company", "access.html": "Request access"}
def card_alt(s, name=""):
    """award a1: the share card's alt text describes the card (build_og.py): the page's headline, then its picture, the
    page's hero plate in the plate's own words (its aria-label), else the dotted globe of the mark. hc5 (integrate): the
    plate is read in the page's hero only (<section class="page-hero">), the plates build_og.py draws on a card: Home's §02
    now shows Platform's plate further down the page, and its card keeps the globe."""
    h1 = re.search(r"<h1[^>]*>(.*?)</h1>", s, re.S)
    # 1 Dec 2026: Home's headline is set on two lines with a <br>; a line break reads as a space ("Agents decide. Code executes.")
    h1 = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<br\s*/?>", " ", h1.group(1))))).replace("‐", "-").strip() if h1 else ""
    hero = re.search(r'<section\b[^>]*\bclass="[^"]*\bpage-hero\b[^"]*"[^>]*>.*?</section>', s, re.S)
    m = re.search(r'<figure class="hero-plate[^"]*"[^>]*\baria-label="([^"]*)"', hero.group(0)) if hero else None
    pic = html.unescape(m.group(1)).strip() if m else ""
    pic = "Beside it, the page’s plate: " + pic[0].lower() + pic[1:] if pic else STILL_PIC.get(name, "Beside it, the dotted globe of the OpenEXA mark")
    return (h1 + " " if h1 else "") + (pic if pic.endswith(".") else pic + ".")
# award a2: the cards of Research and Company carry their page's own still (build_og.py); Home and Access keep the globe
# rooms run (17 Dec 2026): the pages that are rooms of the hall carry a cut of their room's poster on the card
# (build_og.py PLATE_PAGES), so the words below say what that picture shows; Proof keeps its record strip
STILL_PIC = {"platform.html": "Beside it, a picture of the page’s room: a building in section at night, eight lit floors numbered 01 to 08, green gates on the line between the fourth and the fifth, a tall engraved brass column at its side. Schematic, illustrative.",
             "lifecycles.html": "Beside it, a picture of the page’s room: a brass gate marked 01 Signal over a lit track, an action on a sled under its lamp, a swarm of pale points inside it and the further gates beyond. Schematic, illustrative.",
             "trust.html": "Beside it, a picture of the page’s room: the Council’s brass ring around a green door, a row of engraved record slabs before it on one line, mirrored in the dark floor. Schematic, illustrative.",
             "research.html": "Beside it, a picture of the page’s room: a hall at night with the notes’ dark plates on brass stands in a row, the first showing note 01, and a lit green door at the far end. Schematic, illustrative.",
             "company.html": "Beside it, a picture of the page’s room: the hall seen from outside at night, lines of small lit points on the ground running to it, one green door under its lamps. Schematic, illustrative.",
             # hc4: Proof's hero is Fig. 1.1 (a chart, no plate); its card keeps the record strip (build_og OWN_PLATES)
             "evidence.html": "Beside it, ten sessions on one record line: one block per session, one tick per broker confirmation"}

pages = []
for path in sorted(glob.glob(os.path.join(ROOT, "*.html"))):
    name = os.path.basename(path)
    if name in ("404.html", "insights.html"): continue
    s = read(path); before = s
    s = re.sub(r'\n  <link rel="canonical".*?<link rel="manifest" href="site.webmanifest">', "", s, flags=re.S)  # idempotent
    s = re.sub(r'\n  <script type="application/ld\+json" id="ld-page">.*?</script>', "", s, flags=re.S)
    s = re.sub(r'\n  <script type="application/ld\+json">{"@context":"https://schema.org","@type":"Organization".*?</script>', "", s, flags=re.S)  # pre-graph home JSON-LD
    title = html.unescape(re.search(r"<title>(.*?)</title>", s, re.S).group(1)).strip()
    desc = meta(s, "description")
    url = SITE if name == "index.html" else SITE + name
    og_title = meta(s, "og:title", True) or title
    og_desc = meta(s, "og:description", True) or desc
    block = [
        f'<link rel="canonical" href="{url}">',
        f'<meta property="og:url" content="{url}">',
        '<meta property="og:site_name" content="OpenEXA">',
    ]
    if not meta(s, "og:type", True): block.append('<meta property="og:type" content="website">')
    if not meta(s, "og:title", True): block.append(f'<meta property="og:title" content="{html.escape(og_title, quote=True)}">')
    if not meta(s, "og:description", True): block.append(f'<meta property="og:description" content="{html.escape(og_desc, quote=True)}">')
    block += [
        f'<meta property="og:image" content="{og_image(url)}">',
        f'<meta property="og:image:alt" content="{html.escape(card_alt(s, name), quote=True)}">',
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        '<meta property="og:locale" content="en_US">',
        '<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:title" content="{html.escape(og_title, quote=True)}">',
        f'<meta name="twitter:description" content="{html.escape(og_desc, quote=True)}">',
        f'<meta name="twitter:image" content="{og_image(url)}">',
        f'<meta name="twitter:image:alt" content="{html.escape(card_alt(s, name), quote=True)}">',
        ROBOTS, *FEED_LINKS,
        '<link rel="apple-touch-icon" href="assets/img/apple-touch-icon.png">',
        '<link rel="manifest" href="site.webmanifest">',
    ]
    s, hits = re.subn(r'(<meta name="theme-color" content="#[0-9A-Fa-f]{6}">)', lambda m: m.group(1) + "\n  " + "\n  ".join(block), s, count=1)
    assert hits == 1, name
    if name != "research.html":  # build_research.py writes research.html's graph (CollectionPage + the ten notes)
        page = {"@type": KIND.get(name, "WebPage"), "@id": url + "#webpage", "url": url, "name": title, "description": html.unescape(desc),
                "isPartOf": WEBSITE, "primaryImageOfPage": og_image(url), "inLanguage": "en"}
        if name == "index.html":
            org = dict(ORG, legalName="OpenEXA Inc.", image=og_image(url), description="OpenEXA builds the "
                       "infrastructure on which swarms of domain-specific AI agents run a lifecycle, from first signal to auditable record. "
                       "Lifecycle 01 is live on real capital.",
                       address={"@type": "PostalAddress", "addressLocality": "Seattle", "addressRegion": "WA", "addressCountry": "US"})
            nodes = [org, dict(WEBSITE, inLanguage="en", publisher={"@id": ORG["@id"]}), dict(page, isPartOf={"@id": WEBSITE["@id"]}, about={"@id": ORG["@id"]})]
        else:
            nodes = [page, crumbs((CRUMB[name], url))]
        s = s.replace("</head>", "  " + ld(*nodes, id="ld-page") + "\n</head>", 1)
    if s != before: write(path, s); print("meta ->", name)
    pages.append(name)

# manifest · robots · sitemap
MANIFEST = {"id": "/", "name": "OpenEXA", "short_name": "OpenEXA", "description": "Infrastructure for agentic lifecycles.", "lang": "en",
            "start_url": "/", "scope": "/", "display": "standalone", "background_color": "#0E1512", "theme_color": "#0E1512",
            "icons": [{"src": "assets/img/icon-192.png", "sizes": "192x192", "type": "image/png"},
                      {"src": "assets/img/icon-512.png", "sizes": "512x512", "type": "image/png"},
                      # the globe sits inside the maskable safe zone (radius 40%) on a full-bleed ink tile
                      {"src": "assets/img/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}]}
write(os.path.join(ROOT, "site.webmanifest"), json.dumps(MANIFEST, indent=2) + "\n")
Image.open(os.path.join(ROOT, "assets", "img", "icon-512.png")).save(os.path.join(ROOT, "favicon.ico"), sizes=[(16, 16), (32, 32), (48, 48)])
write(os.path.join(ROOT, "robots.txt"), "User-agent: *\nAllow: /\n\nSitemap: https://www.openexa.com/sitemap.xml\n")
pages += sorted("research/" + os.path.basename(a) for a in glob.glob(os.path.join(ROOT, "research", "*.html")))
pages += ["blog/"] + sorted("blog/" + os.path.basename(a) for a in glob.glob(os.path.join(ROOT, "blog", "*.html")) if os.path.basename(a) != "index.html")
page_file = lambda p: os.path.join(ROOT, *(p + "index.html" if p.endswith("/") else p).split("/"))
urls = "".join(f"  <url><loc>{SITE if p == 'index.html' else SITE + p}</loc><lastmod>{lastmod(page_file(p))}</lastmod><changefreq>{'weekly' if p == 'index.html' else 'monthly'}</changefreq><priority>{'1.0' if p == 'index.html' else '0.7'}</priority></url>\n" for p in pages)
write(os.path.join(ROOT, "sitemap.xml"), '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urls + "</urlset>\n")
save_lastmod(page_file(p) for p in pages)

# 404 — header/footer from index.html; the plate (the lane carrying the address that was asked for): nf_plate.py
from nf_plate import plate as nf_plate
PLATE = nf_plate()
index = read(os.path.join(ROOT, "index.html"))
head_common = re.search(r'  <link rel="icon".*?<link rel="stylesheet" href="assets/css/site.css">\n', index, re.S).group(0)
NAV = re.search(r'  <header class="nav">.*?</header>\n  <div class="nav-menu">.*?</div>\n', index, re.S).group(0)  # this Home starts dark (16 Dec 2026), as these pages do
FOOTER = re.search(r'  <footer class="footer">.*?</footer>\n', index, re.S).group(0)
page404 = f'''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <title>Not found — OpenEXA</title>
  <meta name="description" content="Page not found.">
  <meta name="robots" content="noindex">
  <meta name="theme-color" content="#0E1512">
{head_common}  <link rel="stylesheet" href="assets/css/notfound.css">
  <link rel="stylesheet" href="assets/css/room-company.css">
  <script src="assets/js/turn.js" defer blocking="render"></script>
</head>
<body data-page="404" data-nav="dark-start">
  <a class="skip" href="#main">Skip to content</a>

{NAV}
  <main id="main">
    <section class="notfound is-dark grain rc" data-room="corridor" data-room-root="/">
      <div class="rc-stage">
        <div class="rc-view" aria-hidden="true">
          <picture><source media="(max-width: 760px)" srcset="/assets/room-company/corridor-0-p.webp"><img class="rc-poster" src="assets/room-company/corridor-0.webp" alt="" width="1600" height="1000" fetchpriority="high" decoding="async"></picture>
          <canvas class="rc-cv"></canvas>
        </div>
        <p class="rc-tag rc-tag--r" aria-hidden="true"><b>Rejected</b><i data-nf-path>this address</i></p>
      </div>
      <div class="container">
        <div class="nf-copy">
          <div class="nf-title">
            <h1 class="display-1">Page not found.</h1>
          </div>
          <div class="nf-next">
            <p class="lede">The address may be wrong, or&nbsp;the&nbsp;page may have&nbsp;moved.</p>
            <div class="row mt-3">
              <a class="btn" href="index.html">Go to the home page <svg class="arr" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true" focusable="false"><path d="M2 8h11M9 4l4 4-4 4"/></svg></a>
              <a class="btn btn--ghost" href="platform.html">The security architecture</a>
            </div>
            <nav class="nf-more" aria-label="More of the site">
              <ul>
                <li><a href="evidence.html">Proof</a></li>
                <li><a href="trust.html">Trust</a></li>
                <li><a href="research.html">Research</a></li>
                <li><a href="blog/index.html">Blog</a></li>
              </ul>
            </nav>
          </div>
        </div>
        <p class="notfound-log"><span>REJECTED</span>&nbsp;· gate&nbsp;04&nbsp;· reason:&nbsp;unknown&nbsp;route</p>
      </div>
      <div class="rc-foot">
        <p class="rc-cap"><span class="fc-h">Schematic&nbsp;· Illustrative</span></p>
        <button class="rc-motion" type="button" aria-pressed="false">Pause motion</button>
      </div>
    </section>
  </main>

{FOOTER}
  <script src="assets/js/site.js" defer></script>
  <script src="assets/js/notfound.js" defer></script>
  <script src="assets/js/room-company.js" defer></script>
</body>
</html>
'''
# Azure serves this page for any missing URL, at any depth (/blog/x/y), so every local link must be root-relative
page404 = re.sub(r'(href|src)="(?!https?:|mailto:|#|/)', r'\1="/', page404)
write(os.path.join(ROOT, "404.html"), page404)
print("wrote site.webmanifest, robots.txt, sitemap.xml, 404.html;", len(pages), "pages in sitemap")


