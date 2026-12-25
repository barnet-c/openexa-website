"""Build blog/ from the old openexa.com blog (scraped by scrape_oldblog.py into oldblog/posts.json).

Curation: the research and AI posts are imported; the 2023-24 crypto/token-product posts (OXA, AUT, stable credit,
wallets, NFTs, a crypto margin account) are held back - they describe a business OpenEXA no longer runs. Held-back posts
are listed in EXCLUDE and redirected to the blog index; flip one out of EXCLUDE to publish it.
Posts keep their old openexa.com slugs at /blog/<slug>. Redirects and routes for Azure Static Web Apps are written to
site/staticwebapp.config.json (old site pages, held-back posts, trailing slashes, and the earlier /research/blog/ location).
"""
import sys as _sys, os as _os
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from paths import REPO, SITE, DATA, SHOTS, DIST, ARCHIVE, og_image
from meta import HOME, ORG, FEED_LINKS, ROBOTS, ld, crumbs, atom
from blog_plates import PLATES, plate_svg, collection_svg, library_svg, rings_tall, phone_fit, stamp, ILLUSTRATIVE, genai_figure
import html as H, io, json, os, re, shutil
from datetime import datetime
from pathlib import Path
import ftfy

FILES = Path(str(DATA))
OLD = FILES / "oldblog"
ROOT = Path(str(SITE))
OUT = ROOT / "blog"
IMG = ROOT / "assets" / "img" / "blog"
SCHOLAR = "https://scholar.google.com/citations?user=P40aOHIAAAAJ"

EXCLUDE = {  # crypto / token-product era - held back pending review
    "now-is-the-right-time-for-cryptocurrency-to-emerge", "the-critical-role-of-liquidity",
    "what-is-an-oxa-stable-credit-tokens-and-how-you-can-mint-one", "6-great-cryptowallets-you-should-try-to-keep-your-crypto-assets-secure",
    "is-crypto-secure-what-factors-to-consider-if-yo-will-start-investing-in-crypto", "what-is-an-nft-non-fungible-tokens-and-how-you-can-buy-one",
    "the-new-cryptocurrency-x-crypto-debit-card-is-live-here-is-how-to-claim-yours-now", "the-new-cryptocurrency-x-2-0-app-is-now-available-to-download-on-ios-and-android",
    "5-new-interesting-ethereum-tokens-you-should-pay-attention-to-in-2024", "unidirectional-swaps-how-unidirectional-swaps-expand-the-circulation-of-tokens-in-the-market",
    "aut-and-oxa-are-better-than-bitcoin-and-ether-as-a-collateral-for-crypto-lending", "network-effect-the-economic-engine-of-oxa-that-will-drive-the-adoption-of-oxa",
    "how-chatgpt-can-change-the-future-of-cryptocurrency", "five-generative-ai-technologies-in-cryptocurrency", "history-of-ai-and-cryptocurrency",
}
COLLECTIONS = [  # key, label, lede
    # ai's lede prints only on Research §03's card (blog_summary.json); r4-copy point 5 (VOICE 6.1): no dash pivot, C-141 as strong
    ("ai", "AI & agents", "The first notes on AI copilots, guardrails and autonomous agents in financial markets. The thinking in them became OpenEXA's agentic infrastructure."),
    ("markets", "Financial markets research", "Summaries of peer-reviewed research in computational finance: ETF price dynamics and drawdown risk, optimal execution, futures portfolios, sparse mean-reverting portfolios and multiscale signal processing."),
    ("economics", "Market structure & economics", "Summaries of academic research on how financial markets shape real decisions — information, contracting, credit, automation and the labor share."),
]
# Collection 04 "Municipal markets & commentary" (Barnet Sherman's columns and two OpenEXA posts) was removed on
# 2026-09-29: Barnet is now a customer rather than part of the team. Its posts redirect to the blog index.
REMOVED_COLLECTIONS = {"munis"}
# short names for the phone bar's chapter readout (data-chapter-short; site.js uses them only where the label does not fit).
# Each must fit the readout line at 360 px (126 px), or the whole bar falls back to '§NN / 03'
SHORT = {"ai": "AI & agents", "markets": "Markets", "economics": "Economics"}
def collection(p):
    a = p["author"]
    if a.startswith("Ajit"): return "ai"
    if a.startswith("Tim Leung"): return "markets"
    if a.startswith("Philip Bond"): return "economics"
    return "munis"
AUTHOR = {"OpenEXA": "OpenEXA"}  # display names are taken from the old byline otherwise

# rules that apply site-wide: no exchange or broker names
FIXES = [
    (r"the Nasdaq ETF \(QQQ\)", "the QQQ ETF"), (r"Nasdaq ETF \(QQQ\)", "QQQ ETF"),
    (r"from multiple market sources including NYSE Arca ETF market data, Cboe BZX ETF market data, NASDAQ ETF market data, Coinbase spot market data, CF Benchmarks'[^.,;]*",
     "from multiple exchange and market-data sources"),
    (r",? such as Interactive Brokers,?", ""),
]
FORBIDDEN = re.compile(r"NASDAQ|NYSE|TradeStation|Interactive Brokers|DTCC", re.I)
# descriptions broken in the old site's data (they feed the cards, meta descriptions and feeds), replaced with each
# post's own words: one cut off mid-word, one copied from another post, one that was just the book's title
DESC = {
    "buying-high-and-selling-low-stock-repurchases-and-persistent-asymmetric-information":
        "Analyzes a dynamic version of Myers and Majluf's classic model. Equilibria feature repurchases, even though all firms want to raise cash.",
    "the-real-effects-of-financial-markets":
        "An essential topic in financial economics is investigating whether financial markets exert an influence on the actual economy.",
    "employee-stock-options-exercise-timing-hedging-and-valuation":
        "Employee stock options (ESOs) are an integral component of compensation in the US. In fact, almost all S&P 500 companies grant options to their top executives.",
    # v2x (30 Oct, PAGES B-05 / E-9): the old CMS gave the Gen-AI series cards their own titles back as excerpts, a
    # pipe-joined headline and a superlative; one markets card lost the start of its sentence. Each now opens with its
    # post's own first sentence (asserted against the body below).
    "in-search-gen-ai-business-model":
        "Over the past year, generative AI's ability to create content has dominated headlines, showcasing its potential to instantly generate text, images, and videos.",
    "rel-val-a-new-approach-to-relative-value-analysis-of-securities-and-cryptocurrencies":
        "In today's investment landscape, traditional methods of analyzing company fundamentals may overlook key drivers of value.",
    "tearsheet-how-to-use-tearsheet-in-the-face-of-volatile-crypto-and-bond-markets-as-a-means-of-capital-preservation-and-asset-appreciation":
        "In financial markets, there are two main variables: your strategy and the unpredictable nature of the market.",
    "empowering-the-future-ai-copilots-and-autonomous-intelligent-agents-leading-the-way":
        "Creating a Copilot or AI agent for financial markets is a complex and challenging endeavor.",
    "modern-trends-in-financial-engineering":
        "This new book series, Modern Trends in Financial Engineering, publishes monographs on important contemporary topics in theory and practice of Financial Engineering.",
}
# award a3 (a3-dev 12): a meta description is at most 160 characters. One excerpt is the post's own 164-character
# sentence; its meta (description, og:, twitter:) drops "new", a word dated by the post (May 2022; no claim gets stronger). The
# card text, the feed and JSON-LD keep the sentence as the post has it
META_DESC = {"modern-trends-in-financial-engineering":
    "This book series, Modern Trends in Financial Engineering, publishes monographs on important contemporary topics in theory and practice of Financial Engineering."}
assert all(len(v) <= 160 for v in META_DESC.values())
# v2x: the two hero images that are screenshots of the author's own 2024 work (the relative-value map; the create and
# redeem loop) stay in their articles as the first figure. Every other hero image (stock photos, a 3D render, a logo,
# clip-art) leaves the page: cards and post heroes are drawn as plates (blog_plates.py). The files stay in assets.
KEEP_HERO = {"rel-val-a-new-approach-to-relative-value-analysis-of-securities-and-cryptocurrencies",
             "tearsheet-how-to-use-tearsheet-in-the-face-of-volatile-crypto-and-bond-markets-as-a-means-of-capital-preservation-and-asset-appreciation"}
ALT = json.load(open(DATA / "blog_alt.json", encoding="utf-8")) if (DATA / "blog_alt.json").exists() else {}  # body-image alt text, written by looking at each image
# The old site's stand-in hero for research summaries: clip-art (a cap, a book and stars) over a misspelled
# 'RESERCH IN FINANCE · BY OUR TEAM' (legacy content, as scraped). It is never published: those cards are drawn as
# plates instead (.blog-card--plate: the collection label over the collection's mark), and those posts open on their
# article hero with no image. Images inside article bodies are untouched.
PLACEHOLDER = {"blog-028-649e320f57bee709f474e657-research-0fc3c7b1.webp"}

def read(p): return io.open(p, encoding="utf-8").read()
def write(p, s):
    p.parent.mkdir(parents=True, exist_ok=True)
    io.open(p, "w", encoding="utf-8", newline="\n").write(s)
def esc(s): return H.escape(s, quote=True)
def plain(s): return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", s))).strip()

# ---------------- load, repair, curate ----------------
posts = json.load(open(OLD / "posts.json", encoding="utf-8"))
kept, removed = [], []
for p in posts:
    if p["slug"] in EXCLUDE: continue
    for k in ("title", "description", "author", "body_html"):
        p[k] = ftfy.fix_text(p[k], unescape_html=False)
    p["dt"] = datetime.strptime(p["date"], "%B %d, %Y")
    p["col"] = collection(p)
    (removed if p["col"] in REMOVED_COLLECTIONS else kept).append(p)
assert len(kept) + len(removed) + len(EXCLUDE) == len(posts), (len(kept), len(removed), len(EXCLUDE), len(posts))
REMOVED = {p["slug"] for p in removed}
assert not any(re.search(r"Barnet|Sherman|Braintree", p["author"] + p["title"]) for p in kept)
for p in kept: p["stub_raw"] = len(plain(p["body_html"]).split()) < 40
SLUGS = {p["slug"]: p for p in kept}
# 2026-12-01: Ajit's 2026 posts are written by hand, not scraped, so they are not in oldblog/posts.json. Each page is
# kept as written in data/blog_2026/<slug>.html and copied into blog/ (only its "All N posts" count is set here); the
# index's cards for them are in the AI collection below (k == "ai"). They count wherever the blog counts its posts and
# get a feed entry, a JSON-LD entry and a /blog/<slug> route like the scraped posts. Newest first.
HAND_DIR = FILES / "blog_2026"
HAND = [
    {"slug": "agents-decide-code-executes", "date": "2026-11-18", "author": "Ajit K Dubey",
     "title": "Agents Decide, Code Executes: Containing LLM Errors in Long-Horizon Autonomous Workflows",
     "summary": "The abstract of our paper on containing LLM errors in long-horizon autonomous workflows, with the full paper to download."},
    {"slug": "let-ai-propose-let-proven-systems-act", "date": "2026-11-11", "author": "Ajit K Dubey",
     "title": "Let AI Propose, Let Proven Systems Act",
     "summary": "Probabilistic agents may propose; only deterministic, auditable systems may act."},
]
assert all((HAND_DIR / f'{h["slug"]}.html').is_file() and h["slug"] not in SLUGS for h in HAND)
TOTAL = len(kept) + len(HAND)  # every post the blog shows
HAND_YEARS = [int(h["date"][:4]) for h in HAND]

def clean_body(p):
    b = p["body_html"]
    for pat, rep in FIXES: b = re.sub(pat, rep, b)
    b = re.sub(r'\s(id|class|style|data-[a-z-]+)="[^"]*"', "", b)
    b = re.sub(r"<(/?)h[1-2]>", r"<\1h2>", b)
    b = re.sub(r"<(/?)h[4-6]>", r"<\1h3>", b)
    b = re.sub(r"<br\s*/?>\s*</p>", "</p>", b)
    b = re.sub(r"<p>\s*(&nbsp;|\u00a0|<br\s*/?>)?\s*</p>", "", b)
    b = re.sub(r"<(/?)div>", "", b)
    b = re.sub(r'<a href="(https?://[^"]+)"[^>]*>', lambda m: f'<a href="{m.group(1)}" target="_blank" rel="noopener">', b)
    def internal(m):  # the old site's cross-links between posts
        s = m.group(1)
        if s in EXCLUDE or s not in SLUGS: return 'href="index.html"'
        q = SLUGS[s]
        return f'href="{q["source"]}" target="_blank" rel="noopener"' if q["stub_raw"] else f'href="{s}.html"'
    b = re.sub(r'href="/blog/([^"/#?]+)/?"', internal, b)
    assert not re.search(r'href="/', b), (p["slug"], re.findall(r'href="(/[^"]*)"', b))
    def img(m):
        src = m.group(1); alt = (re.search(r'alt="([^"]*)"', m.group(0)) or [None, ""])[1]
        if alt == "__wf_reserved_inherit": alt = ""  # a Webflow placeholder, not a description: screen readers read it out
        name = src.rsplit("/", 1)[-1]
        alt = smart(alt or ALT.get(name, ""))   # award a3: the alt text's apostrophes and quotes as the page sets them
        shutil.copyfile(OLD / "img" / name, IMG / name) if (OLD / "img" / name).exists() else None
        if duo(name):  # hc22: the picture in the palette (duo_file), under a new name; the old file stays beside it
            stem = name.rsplit(".", 1)[0]
            return f'<img class="duo" src="../assets/img/blog/{stem}{DUO}.webp"{body_srcset(name, DUO)} alt="{esc(alt)}"{size(name)}{body_cap(name)} loading="lazy" decoding="async">'
        return f'<img src="../assets/img/blog/{name}"{body_srcset(name)} alt="{esc(alt)}"{size(name)}{body_cap(name)} loading="lazy" decoding="async">'
    b = re.sub(r'<img[^>]*src="(/graphics/[^"]+)"[^>]*>', img, b)
    b = re.sub(r"<figure>\s*(<img[^>]+>)\s*</figure>", r"<figure>\1</figure>", b)
    b = re.sub(r"<p>\s*(<img[^>]+>)\s*</p>", r"<figure>\1</figure>", b)
    b = re.sub(r"(?<!<figure>)(<img[^>]+>)(?!</figure>)", r"<figure>\1</figure>", b)
    # award a3 (4K inspector): a picture capped at its own pixels (body_cap) names its cap on its figure, so the caption
    # under it starts on the picture's edge, not the mat's
    b = re.sub(r'<figure><img([^>]*) style="max-width:(\d+px)"', r'<figure style="--cap:\2"><img\1 style="max-width:\2"', b)
    levels = [int(n) for n in re.findall(r"<h([2-6])[\s>]", b)]
    if levels and min(levels) > 2:  # no h2 under the page's h1: shift the post's headings up, class keeps the old look
        k = min(levels) - 2
        assert not re.search(r"<h[3-6]\s", b), (p["slug"], "heading with attributes")
        b = re.sub(r"<h([3-6])>", lambda m: f'<h{int(m.group(1)) - k} class="h{m.group(1)}">', b)
        b = re.sub(r"</h([3-6])>", lambda m: f"</h{int(m.group(1)) - k}>", b)
    return b.strip()

def dims(name):
    """(width, height) of a blog image as optimise() will leave it (at most 1800 px wide), or None."""
    from PIL import Image
    if not (OLD / "img" / name).exists(): return None
    w, h = Image.open(OLD / "img" / name).size
    return (1800, round(h * 1800 / w)) if w > 1800 else (w, h)
def size(name):
    """width/height attributes for a blog image, so the page reserves its box."""
    d = dims(name)
    return f' width="{d[0]}" height="{d[1]}"' if d else ""
# v2x r1 (r1-mobile 15): an 800 px copy of every wide in-body figure (new names, written after optimise() below), so a
# phone and a 1x screen stop loading the 1800 px original into a ~330-603 px exhibit. The mat holds the image at most
# 39.2rem - 24px (603 px) wide from 961 px, 36rem - 24px (552 px) on tablets (r2: the notes' reading column); on phones it
# is the column less the gutters and the mat.
BODY_W = 800
# award a1 (4K inspector, art director, a1-dev): from 1921 px the root grows with the window (site.css: 100vw / 120), so
# the mat is 39.2rem = 32.67vw and the picture in it 37.7rem = 31.4vw (1,206 px at 3840): 4K and 1920 at 2x now load
# the 1,800 px file instead of stretching the 800 px copy 1.5 times
BODY_SIZES = "(min-width: 1921px) 31.4vw, (max-width: 660px) calc(100vw - 64px), (max-width: 960px) 552px, 603px"
BODY_COPIES = set()
def body_srcset(name, sfx=""):
    """sfx: hc22, the recoloured copy's suffix (DUO): its own 800 px copy and full file"""
    d = dims(name)
    if not d or d[0] <= BODY_W * 1.1: return ""
    BODY_COPIES.add(name)
    stem = name.rsplit(".", 1)[0]; src = "../assets/img/blog/"
    full = f"{stem}{sfx}.webp" if sfx else name
    return f' srcset="{src}{stem}{sfx}-{BODY_W}w.webp {BODY_W}w, {src}{full} {d[0]}w" sizes="{BODY_SIZES}"'
def fig_cap(name):
    """the cap of body_cap() on its figure, for the caption (award a3)"""
    m = re.search(r"max-width:(\d+px)", body_cap(name) if name else "")
    return f' style="--cap:{m.group(1)}"' if m else ""
def body_cap(name):
    """award a1 (4K inspector): a picture is never drawn wider than its pixels. Its widest file in CSS px (so a 1x screen
    never stretches it: the 700 px Medium figures at 2560 and 3840); a macOS screenshot (a 2x capture) at half its
    captured width, the size its interface had (the two tall tearsheet tables: 368 and 364 px, not 603). Centred on its
    mat. Nothing for a picture that fills the mat up to a 5K screen"""
    d = dims(name)
    if not d: return ""
    w = d[0]
    if "screenshot-" in name:
        from PIL import Image
        w = min(w, Image.open(OLD / "img" / name).size[0] // 2)
    return f' style="max-width:{w}px"' if w < 1400 else ""
# card-size copies of each hero image for the blog cards' srcset: a card is ~440 px wide, a hero up to 1800
THUMB_W = (480, 800)
# one sizes value for the cards and the (smaller) series rail, so a post shown in both loads the same file once
CARD_SIZES = "(max-width: 640px) calc(100vw - 40px), (max-width: 1080px) calc(50vw - 40px), min(440px, 31vw)"
def card_widths(name):
    """Widths of the card-size copies made for a hero: none for transparent images (a lossy copy comes out larger than
    the original) or for images wider than the 16:9 card (object-fit: cover crops them, so they need full width)."""
    from PIL import Image
    d = dims(name)
    if not d: return []
    im = Image.open(OLD / "img" / name)
    if im.mode in ("RGBA", "LA", "P") or d[0] / d[1] > 16 / 9 * 1.02: return []
    return [t for t in THUMB_W if t < d[0]]
def thumb(name, sizes):
    d = dims(name); stem = name.rsplit(".", 1)[0]
    ws = card_widths(name)
    src = f"{PFX}assets/img/blog/"
    if not ws: return f'<img src="{src}{name}" alt=""{size(name)} loading="lazy" decoding="async">'
    srcset = ", ".join([f"{src}{stem}-{t}w.webp {t}w" for t in ws] + [f"{src}{name} {d[0]}w"])
    return f'<img src="{src}{stem}-{ws[-1]}w.webp" srcset="{srcset}" sizes="{sizes}" alt=""{size(name)} loading="lazy" decoding="async">'
# Hill climb hc22 (design director, item 4.3, colour; the owner's 8 Nov "full freedom", point 2): the pictures in the post
# bodies were the site's last pixels outside its palette (purple-to-cyan diagrams, navy dashboards, matplotlib blue).
# - The Gen-AI introduction's four figures are drawn in the site's chart grammar instead (DRAWN; blog_plates.genai_figure).
# - Every other body picture is shown as a duotone in the palette (duo_file): its luminance from ink #0E1512 through
#   build_team's portrait mid-tone to paper #F5F2EC, the page's own background mapped to an end (a dark dashboard's panel
#   to ink, a light chart's page to paper; a mid-tone graphic keeps its whole range so dark words stay on it), set on the
#   paper-2 mat as a print (blog.css: no multiply). Where a chart tells two series apart by hue alone, the hue goes to the
#   palette first (DUO_HUES): the tearsheet's strategy (cyan) to the green, the heatmap's best month to green and worst to
#   ink, so its legend still reads true.
# - KEEP_COLOUR: two charts whose authors' captions name their colours ("SPY in green ... GLD in blue", "shaded in
#   blue"): recoloured, the post's own words would describe what the picture no longer shows. They stay as published.
# New names (<stem>-duo.webp and its 800 px copy); the old files stay in assets/img/blog beside them, so the owner can
# have any picture back by taking its name out of duo() (or a figure out of DRAWN).
DUO = "-duo"
DRAWN = {"blog-095", "blog-096", "blog-097", "blog-098"}   # blog_plates.genai_figure draws them
KEEP_COLOUR = {"blog-071", "blog-072"}
DUO_INK, DUO_MID, DUO_PAPER = (14, 21, 18), (112, 112, 104), (245, 242, 236)   # build_team's portraits: ink, mid-tone, paper
SIGNAL, SIGNAL_BRIGHT = (0x1E, 0x7A, 0x5A), (0x4F, 0xCB, 0x93)                 # site.css --signal, --signal-bright
DUO_HUES = {k: ((170, 215, SIGNAL_BRIGHT),) for k in ("blog-080", "blog-081", "blog-083", "blog-084", "blog-087")}
DUO_HUES["blog-086"] = ((60, 160, SIGNAL), (340, 15, DUO_INK))
DUO_FILES = set()
def duo(name):
    """a body picture shown recoloured (everything but the drawn four and KEEP_COLOUR); records it for duo_file"""
    if name[:8] in DRAWN or name[:8] in KEEP_COLOUR or name in PLACEHOLDER: return False
    DUO_FILES.add(name); return True
def duo_file(im, hues=()):
    """the duotone (see above). Deterministic: the same pixels in, the same pixels out"""
    import numpy as np
    from PIL import Image
    im = im.convert("RGBA"); im = Image.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, 255)), im).convert("RGB")
    a = np.asarray(im).astype(np.float64) / 255
    lum = a @ np.array([0.2126, 0.7152, 0.0722])
    k = max(2, round(min(lum.shape) * .02))
    edge = np.median(np.concatenate([lum[:k].ravel(), lum[-k:].ravel(), lum[:, :k].ravel(), lum[:, -k:].ravel()]))
    if edge < .3: lo, hi, g = np.percentile(lum, 30), np.percentile(lum, 99.8), 1.0      # a dashboard: its panel is ink
    elif edge > .7: lo, hi, g = np.percentile(lum, .3), np.percentile(lum, 60), 1.15     # a chart on a page: the page is paper
    else: lo, hi, g = np.percentile(lum, .3), np.percentile(lum, 99.8), 1.25            # a mid-tone graphic: all of it
    t = np.clip((lum - lo) / max(hi - lo, .05), 0, 1) ** g
    ink, mid, paper = (np.array(c, np.float64) for c in (DUO_INK, DUO_MID, DUO_PAPER))
    lowr = t[..., None] < .5
    out = np.where(lowr, ink + (mid - ink) * (t[..., None] * 2), mid + (paper - mid) * (t[..., None] * 2 - 1))
    if hues:
        mx, mn = a.max(-1), a.min(-1); c = mx - mn; r, gr, b = a[..., 0], a[..., 1], a[..., 2]; dv = np.where(c == 0, 1, c)
        h = np.where(mx == r, ((gr - b) / dv) % 6, np.where(mx == gr, (b - r) / dv + 2, (r - gr) / dv + 4)) * 60
        for h0, h1, tgt in hues:
            band = ((h >= h0) & (h <= h1)) if h0 <= h1 else ((h >= h0) | (h <= h1))
            w = (np.clip((c - .12) / .18, 0, 1) * band)[..., None]
            out = out * (1 - w) + np.array(tgt, np.float64) * w
    return Image.fromarray(np.clip(out + .5, 0, 255).astype(np.uint8))
# The plates (v2x, 30 Oct 2026; tools/blog_plates.py draws them). Every card and every post hero carries its post's own
# engraved plate instead of a stock photo, the CMS's 3D art or a WebGL formation borrowed from Research (EVOLVE, Blog):
# the plate draws what the post says in its own words, schematically. Market structure & economics keeps v2's mark
# (six inclined rings, one green), turned a few degrees from card to card so a row reads as one family (PG-R2-8).
# The old image files stay in assets/img/blog/ (the owner may want them back); only the markup stops using them.
def pos_in_col(p): return [q["slug"] for q in by_col[p["col"]]].index(p["slug"])
def turn(p): return (-8, -2, 4, 10)[pos_in_col(p) % 4]
CARD_ACCENT = re.compile(r'<(path|circle|ellipse) class="pg"(?=[^>]*pathLength="1")')
def plate(p, cls="blog-thumb"):
    """A card's plate: the drawing alone (cut, 1 Nov: the 'Plate · <name>' label over it went; the title names the
    post). aria-hidden: the card's h3 names the post.
    Hill climb hc3 (director, item 10): the plate is the site's [data-draw] plate (site.js, site.css .dm): its one green
    line draws as the card arrives, and again, once, 400 ms, when the card is pointed at or focused, as every card's plate
    does on the site (it was blog.css's own 1.1 s redraw on hover, and no draw on arrival).
    Hill climb hc26r (BLOG-1; SYSTEM.md 13, SYS-2): the drawing itself (the svg, not its paper box) is the card's .vt-src,
    so it travels with the page turn into the post's hero drawing (post_plate's data-vt-dest)"""
    s, n = CARD_ACCENT.subn(r'<\1 class="pg dm dm--line"', plate_svg(p["slug"], p["col"], turn(p)))
    assert n == 1, f"{p['slug']}: a card's plate has one green line to draw ({n})"
    s = vt_src(s)
    return f'<div class="{cls} blog-plate" data-draw aria-hidden="true">{s}</div>'
SVG_CLASS = re.compile(r'<svg class="bp-art[^"]*"')  # build_og.still() reads a post's first <svg class="bp-art...: the class leads
def vt_src(s, ident=""):
    """hc26r (SYS-2): mark a plate's svg as a travelling drawing: .vt-src inside a card's link, or an id that a register's
    row names (data-vt-src) where the drawing stands beside the list (the markets panel)"""
    m = SVG_CLASS.match(s)
    assert m, s[:40]
    return (s[:m.end()] + f' id="{ident}"' if ident else s[:m.end() - 1] + ' vt-src"') + s[m.end():]
SERIF_HY = re.compile(r"(?<=[^\W\d_])-(?=[^\W\d_])")
# v2x lab (blog-editorial, 31 Oct): typography on the page, never words (VOICE §7; r1-art M8, r1-copy 31). The old CMS
# kept typewriter marks: straight quotes and apostrophes, a spaced hyphen for a dash, three dots. What the page shows
# is set with the real characters, and so are a post's <title> and share text (r4-copy); feeds and JSON-LD keep the
# ASCII the CMS had.
OPENERS = set(" \t\n ([{‘“—–-/")
def smart(t, prev=" "):
    """one run of text: ’ ‘ “ ” by the character before (prev carries it across tags), a spaced hyphen as the house
    dash (no-break space before), ... as …"""
    t = re.sub(r" +-{1,2} +", " — ", t.replace("...", "…")).replace(" —", " —")
    out = []
    for i, ch in enumerate(t):
        before = out[-1] if out else prev
        after = t[i + 1] if i + 1 < len(t) else " "
        if ch == '"': ch = "“" if before in OPENERS else "”"
        elif ch == "'": ch = "’" if before.isalnum() or before in ".,;:!?”’)" else ("‘" if after.isalnum() else "’")
        out.append(ch)
    return "".join(out)
SKIP_TAGS = re.compile(r"<(code|pre|script|style)\b.*?</\1>", re.S)
def smart_html(h):
    """smart() over the text of an HTML fragment: tags, attributes and code untouched; the character before a run is
    the last one written before it, so a quote that closes after </a> still closes"""
    parts, prev = re.split(r"(<[^>]+>)", h), " "
    out, skip, head_, quote_ = [], 0, 0, 0
    for part in parts:
        if part.startswith("<"):
            if re.match(r"<(code|pre|script|style)\b", part): skip += 1
            elif re.match(r"</(code|pre|script|style)>", part): skip = max(0, skip - 1)
            # the article sets headings and blockquotes in Instrument Serif, whose U+002D reads 'Gen - AI'. In both the
            # ASCII hyphen stays (find-in-page matches a typed '-') inside span.hy, which takes the bearings in (site.css;
            # SYSTEM.md §3, r2: never U+2010, which the serif's file lacks, so it fell back to a system serif). site.js
            # does the same to h1-h3 at load; written here, they read right without JS too
            if re.match(r"<(h2|h3)\b", part): head_ += 1
            elif re.match(r"</(h2|h3)>", part): head_ = max(0, head_ - 1)
            if re.match(r"<blockquote\b", part): quote_ += 1
            elif re.match(r"</blockquote>", part): quote_ = max(0, quote_ - 1)
            if re.match(r"</?(p|li|h[1-6]|blockquote|figure|figcaption|br|div|td|th|ul|ol)\b", part): prev = " "  # a block starts afresh
            out.append(part); continue
        if not part or skip: out.append(part); continue
        # entities stay entities: decode for the decision, write back what the CMS wrote otherwise
        txt = H.unescape(part)
        s = smart(txt, prev)
        # r5: an article's headings are display lines too; they bind their function words as the titles do (post_title)
        # award a1: in the article's serif lines (blockquotes at the heading step since a1, and its heads) a hyphenated
        # compound is never split at its hyphen ("The Next Phase of Gen- / AI's" at 390): it is one unbreakable word
        out.append(keep_compounds(tight_hy(esc_text(bind(s) if head_ else s))) if head_ or quote_ else esc_text(s)); prev = s[-1] if s else prev
    return "".join(out)
def tight_hy(escaped):
    """a serif line: the ASCII hyphen between letters (still found by find-in-page), set tight (site.css .hy)"""
    return SERIF_HY.sub('<span class="hy">-</span>', escaped)
def esc_text(s): return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
COMPOUND = re.compile(r"[^\W\d_][\w’']*(?:<span class=\"hy\">-</span>[^\W\d_][\w’']*)+")
def keep_compounds(h):
    """a tight_hy() line's hyphenated words in site.css .nowrap (short words in the article's serif lines only; titles
    keep their break opportunities, where a long compound must still fit a phone's column)"""
    return COMPOUND.sub(lambda m: f'<span class="nowrap">{m.group(0)}</span>', h)
def serif(s):
    """escaped text for a serif line: real quotes and dashes, and the hyphen between letters in span.hy (Instrument
    Serif draws U+002D as 'Domain – Specific'; SYSTEM.md §3, r2). Feeds and JSON-LD keep plain ASCII."""
    return tight_hy(esc(smart(s)))
# r5-art (minor): a post title on the page never ends a line on a short function word ("Contracting in the / presence
# of judicial agency"): the word is bound to the one after it with a no-break space, the rule research's titles take in
# r5, so text-wrap: balance can only break by sense ("Contracting / in the presence of judicial agency"). Typography
# only: same words; find-in-page and copying read a space. <title>, meta, JSON-LD and the feed keep plain spaces
BIND = re.compile(r"(?<![\w’'‐-])(a|an|the|of|on|in|to|for|and|or|as|at|by|is|via|with|from|under) +(?=[^\s—–-])", re.I)
# A sentence inside a title also keeps its last word with the one before it, so no line opens on "System. Why Banks
# Exist?" (r5 probe: that post's H1 at 1440, 1024 and 390, its card at 320). The longest chain this makes, "in the
# Financial System.", is 253 px in the H1 at 320 (column 280): measured, no overflow at any width
INNER_END = re.compile(r" (?=[^\s]+[.?!] [A-Z])")
# The titles' compound terms are never split across lines ("Optimal Execution for High / Frequency Trading", "Price /
# Dynamics"), a typesetter's keep-together list, as an exception list is for hyphenation. A term whose chain would run
# past a phone's 280 px column in its H1 stays off the list ("and Portfolio Concentration", ~285 px at 35 px). So the
# list holds "High Frequency", not "High Frequency Trading": bound to its "for", the whole term ran 10 px past the H1's
# column at 320 (r5 probe p6); at 320 alone the title takes a third line ("Trading"), at every other width it is two
CHAIN_MAX = 24  # characters in one bound run: "in the Financial System." (24) is 253 px in the H1 at 320, the widest that fits
KEEP = ("High Frequency", "Generative AI","Drawdown Risk", "Price Dynamics", "Exercise Timing", "True Potential", "Relative Value Analysis",
        "Volatility Asymmetry", "Storage Cost Model", "Value Creation")
KEEP_RE = re.compile(r"\b(" + "|".join(re.escape(k) for k in KEEP) + r")\b")
def bind(t):
    t = INNER_END.sub("\u00a0", BIND.sub(lambda m: m.group(1) + "\u00a0", t))
    return KEEP_RE.sub(lambda m: m.group(1).replace(" ", "\u00a0"), t)
def post_title(s):
    """a post's title as a display line (index cards, the register, the series rail, the H1, the pager).
    hill climb hc7: a hyphenated word in a title no longer breaks at its hyphen ("frictions, and the long- / run labor
    share" at 390 and 320; work/blog/hc7/hyprobe.py) where its bound run (the words bind() ties to it) is at most
    COMPOUND_RUN characters. A longer run keeps the break, as before: kept whole, "in a Regime-Switching" (21) took the
    H1 at 320 to four lines with "Portfolio" and "Market" alone. Typography only: the same characters"""
    t = bind(smart(s))
    t = TITLE_COMPOUND.sub(lambda m: "\ue000" + m.group(0) + "\ue001" if len(run_at(t, m)) <= COMPOUND_RUN else m.group(0), t)
    return tight_hy(esc(t)).replace("\ue000", '<span class="nowrap">').replace("\ue001", "</span>")
TITLE_COMPOUND = re.compile(r"[^\W\d_][\w’']*(?:-[^\W\d_][\w’']*)+")
COMPOUND_RUN = 18  # hc7: "and the long-run" (16) is kept whole; "in a Regime-Switching" (21) is not (see post_title)
def run_at(t, m):
    """the unbreakable run (between plain spaces) holding match m of text t"""
    return t[t.rfind(" ", 0, m.start()) + 1:(t.find(" ", m.end()) + 1 or len(t) + 1) - 1]
# r5-copy (minor): JSON-LD now sets a title and an excerpt as the page does (’, the house dash), as r4 did for <title> and
# the share text, with plain spaces (a no-break space is for line breaking, which structured data has none of). The feed
# alone keeps the text as published (every subscriber's copy of an entry would change)
def ld_text(s): return smart(s).replace("\u00a0", " ")
def prose(s): return esc(smart(s))
def hang(h):
    """a paragraph that opens on a quote mark hangs it in the margin, so the text's left edge stays straight (also when
    the mark opens an italic quotation: marks_in_em)"""
    return re.sub(r'<p( class="[^"]*")?>(<em>)?([“‘])', r'<p\1>\2<span class="hang">\3</span>', h)
def marks_in_em(h):
    """award a3 (4K inspector): a quotation set in italic between quote marks (“<em>...</em>”) takes its marks into the
    italic, so they are drawn in the quotation's face (Instrument Serif italic, blog.css), not in upright Inter beside it,
    where the closing mark read as a straight one. Typography only: the same characters in the same order"""
    return re.sub(r"</em>”", "”</em>", re.sub(r"“<em>", "<em>“", h))
def bare_marks(h):
    """award a4 (blog's own find): the CMS left bold or italic round a lone mark: a bold comma in the Gen-AI introduction,
    an italic full stop, italic and bold spaces, bold zero-width joiners (6 posts). Since a3 an italic is Instrument Serif
    at 1.08em, so such a mark showed in another face. The tags go; the characters stay, in the same order"""
    return re.sub(r"<(strong|b|em|i)>([^<\w]*)</\1>", r"\2", h)
def link_spaces(h):
    """hill climb hc3 (blog's own find, 390): the CMS closed a link after a space ("... Marketing and Sales.” </a>"), so
    the link's underline ran on under the space. The space moves out after the link: the same characters in the same
    order"""
    return re.sub(r"(\s+)</a>", r"</a>\1", h)
QUOTED_MIN = 25  # words: longer than two lines of the 39.2rem column
def quoted(h):
    """hill climb hc3 (design director, item 8): a paragraph the author set wholly in italic, longer than two lines, is a
    quotation from another writer (the Introduction's 89 words from a16z). In Instrument Serif italic at 20 px over seven
    lines the face thins out; it is set as a quoted passage instead (blog.css p.pq: Inter, upright, the body's size, a
    hairline rule). Its italic tags go (it is no longer set in italic, and so the post neither preloads the italic face
    nor is held to: sets_italic, check_static own_preloads); the characters stay, in the same order"""
    def one(m):
        inner = m.group(1)
        outside = plain(re.sub(r"<(em|i)\b[^>]*>.*?</\1>", " ", inner, flags=re.S)).strip("  ")
        if outside or not re.search(r"<(em|i)\b", inner) or len(plain(inner).split()) < QUOTED_MIN: return m.group(0)
        return '<p class="pq">' + re.sub(r"</?(?:em|i)\b[^>]*>", "", inner) + "</p>"
    return re.sub(r"<p>(.*?)</p>", one, h, flags=re.S)
def lead(h):
    """the post's lead (larger, with the notes' drop initial): its first paragraph, unless a heading or list comes
    first. Jury (blog): a label line is not a lead. A one-line bold subhead ('Regime-Switching Market') passes the lead
    to the paragraph after it; a short first paragraph ('Book Title: ...') means the post has none.
    hill climb hc7: a lead the author set wholly in bold (Part 3's 74 words, 13 bold lines on a phone) is set as every
    other lead: the drop initial alone marks it (blog.css a1), so the one wrapper goes; the characters stay, in order"""
    blocks = list(re.finditer(r"<(p|h2|h3|ul|ol)\b([^>]*)>(.*?)</\1>", h, re.S))[:2]
    for i, m in enumerate(blocks):
        if m.group(1) != "p" or m.group(2): return h
        inner = m.group(3).strip()
        if len(re.sub(r"<[^>]+>", " ", inner).split()) >= 15:
            whole = re.fullmatch(r"<(strong|b)>((?:(?!</?(?:strong|b)\b).)*)</\1>", inner, re.S)
            if whole: return h[:m.start()] + '<p class="lead">' + whole.group(2) + "</p>" + h[m.end():]
            return h[:m.start()] + '<p class="lead">' + h[m.start() + 3:]
        if i or not re.fullmatch(r"<strong>[^<]*</strong>", inner): return h
    return h
STANDFIRST_MAX = 30  # words: a deck, not a quoted passage
def standfirst(h):
    """hill climb hc9 (council, hierarchy): an article that opens on a short blockquote (only the Introduction: "In Search
    of the Gen-AI Business Model. The Next Phase of …") opens on its standfirst (blog.css: set as a research note's
    p.dek, the text's face, size and leading over a hairline), not on a second title. Each of its two sentences is a
    line of its own (span.sf, balanced on its own), so it reads as a deck, not as a paragraph broken mid-phrase ("The
    Next / Phase" at 1440 and up). The characters stay, in order"""
    m = re.match(r"\s*<blockquote>(.*?)</blockquote>", h, re.S)
    if not m or len(plain(m.group(1)).split()) > STANDFIRST_MAX: return h
    parts = re.split(r"(?<=[.?!]) (?=[A-Z])", m.group(1))
    if len(parts) != 2 or min(len(plain(s).split()) for s in parts) < 4: return h
    return h[:m.start(1)] + " ".join(f'<span class="sf">{x}</span>' for x in parts) + h[m.end(1):]
def said(p):
    """the post's own text, normalised for quoting: tags out, entities decoded, whitespace collapsed, no space before
    punctuation (the old CMS left 'Engineering , publishes')"""
    t = re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", p["body"])))
    return re.sub(r"\s+([,.;:)])", r"\1", t)

if IMG.exists(): shutil.rmtree(IMG)  # rebuilt from the scraped originals every time
IMG.mkdir(parents=True, exist_ok=True)
for p in kept:
    # body images referenced but not yet downloaded
    for src in re.findall(r'src="(/graphics/[^"]+)"', p["body_html"]):
        name = src.rsplit("/", 1)[-1]
        if not (OLD / "img" / name).exists():
            import urllib.request
            req = urllib.request.Request("https://www.openexa.com" + src, headers={"User-Agent": "Mozilla/5.0 openexa-archive/1.0"})
            (OLD / "img" / name).write_bytes(urllib.request.urlopen(req, timeout=40).read())
    p["body"] = clean_body(p)
    p["description"] = DESC.get(p["slug"], p["description"])
    if p["slug"] in KEEP_HERO or p["slug"] in ("in-search-gen-ai-business-model", "empowering-the-future-ai-copilots-and-autonomous-intelligent-agents-leading-the-way", "modern-trends-in-financial-engineering"):
        assert p["description"] in said(p), (p["slug"], "the card's excerpt must be the post's own sentence")
    p["title"] = re.sub(r"\s+", " ", p["title"]).strip()
    for pat, rep in FIXES: p["title"] = re.sub(pat, rep, p["title"]); p["description"] = re.sub(pat, rep, p["description"])
    assert not FORBIDDEN.search(p["body"] + p["title"] + p["description"]), (p["slug"], FORBIDDEN.findall(p["body"]))
    if p.get("hero_file") in PLACEHOLDER: p["hero_file"], p["plate"] = None, True
    if p.get("hero_file"):
        shutil.copyfile(OLD / "img" / p["hero_file"], IMG / p["hero_file"])
    words = len(plain(p["body"]).split())
    p["stub"] = words < 40  # link-only posts (e.g. a column hosted elsewhere) become outbound cards
    # award a1 (a1-ux 22, C-146): the read time is counted from the words on the page (220 a minute), for every post; the
    # old CMS's minutes understated the long posts (the Gen-AI introduction, ~1,380 words, said 3) and overstated the
    # excerpts (5-6 for ~160-330 words). Claim-level: listed for the owner's second sign-off
    p["cms_minutes"] = int(re.sub(r"\D", "", p["minutes"]) or 0)
    p["minutes"] = max(1, round(words / 220))
    ex = p["description"] or plain(p["body"])
    p["excerpt"] = (ex[:190].rsplit(" ", 1)[0] + "…") if len(ex) > 190 else ex
    if p["stub"]: p["excerpt"] = "Published on " + re.sub(r"^www\.", "", re.search(r"//([^/]+)", p["source"]).group(1)) + "."

by_col = {k: sorted([p for p in kept if p["col"] == k], key=lambda p: p["dt"], reverse=True) for k, _, _ in COLLECTIONS}
order = [p for k, _, _ in COLLECTIONS for p in by_col[k]]

# ---------------- shared chrome (from the live homepage) ----------------
index_html = read(ROOT / "index.html")
NAV = re.search(r'  <header class="nav">.*?</header>\n  <div class="nav-menu">.*?\n  </div>\n', index_html, re.S).group(0)  # this Home starts dark (16 Dec 2026), as these pages do
FOOTER = re.search(r'  <footer class="footer">.*?</footer>\n', index_html, re.S).group(0)
# decorative arrows: hidden from assistive technology (the link's words name it), as the chrome's (a11y r1 m1)
ARROW = '<svg class="arr" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true" focusable="false"><path d="M2 8h11M9 4l4 4-4 4"/></svg>'
OUTB = '<svg class="arr" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true" focusable="false"><path d="M5 11L11 5M6 5h5v5"/></svg>'
PFX = "../"
def chrome():
    nav = NAV.replace('href="', f'href="{PFX}').replace(f'href="{PFX}#', 'href="#')
    foot = FOOTER.replace('href="', f'href="{PFX}').replace(f'href="{PFX}http', 'href="http').replace(f'href="{PFX}mailto', 'href="mailto')
    # award budgets: the section mark site.js set at start (aria-current="true" on Research, in the bar and the sheet)
    nav = nav.replace(f'<a href="{PFX}research.html">Research</a>', f'<a href="{PFX}research.html" aria-current="true">Research</a>')
    return nav, foot
# award a1 (system's request, ~18:00): the share card's alt says what the card shows, as launch_meta_v9's card_alt() does
# for the top pages: the page's H1 (plain spaces), then its picture; og:locale too.
# award a2 (system's request, ~23:30): build_og.py now draws the blog index's card with its open book (svg.lib-art) and
# each post's with its own plate (the post's first svg.bp-art), not the globe. The book has one leaf per post, filed in
# its three collections (library_svg), so the alt says "one leaf for each post" (system's draft: "each collection")
# rooms run (17 Dec 2026): the index's card is cut from the reading room's still at the head of the page (build_og.py)
CARD_PIC = {"index": "Beside it, the two posts of the Operational Boundary Series as printed covers on a brass ledge, the reading hall behind them. Schematic, illustrative.", "post": "Beside it, the post’s engraved plate."}
def card_alt(h1, pic):
    t = re.sub(r"\s+", " ", h1.replace(" ", " ")).strip()
    return t + ("" if t[-1:] in ".?!" else ".") + " " + CARD_PIC[pic]  # a title without closing punctuation still ends its sentence
# award budgets (the guard's big item for the post, system's lines): a post whose article sets text in em/i (blog.css a3:
# Instrument Serif italic) preloads that face as Home and Company do. Found in the CSS during layout, it loaded at
# VeryHigh at the end of the render chain (site.css -> the face), +300 ms on mobile FCP and LCP. Only where it is used:
# a preload nobody uses is a warning and 23 KB of a phone's first second
# owner, 16 Nov: no serif italic any more. An article's emphasis is IBM Plex Sans italic, inline in running text and
# never the first paint's largest text, so no post preloads it
ITALIC_PRE = ""
def sets_italic(article):
    return bool(re.search(r"<(em|i)\b[^>]*>(?:\s|<[^>]*>)*[^\s<]", article))  # an em or i with something to set
# award budgets: the scripts start after the first paint (system's afterpaint.js: site.js at the paint, then the rest on
# oxa:loaded), as Lifecycles, Trust and Research do. As defer tags their download and evaluation were counted into
# Lighthouse's simulated first paint. Without JavaScript nothing changes; with it the first screen is the same
# the head of the index and of a post: a still of the hall Research stands in (tools/room_research_stills.py makes it). It
# carries no words, no figure and no motion of its own, so it needs no line and no control; it is placed if its file exists
def rr_art():
    if not (ROOT / "assets" / "room-research" / "hall-1600.webp").exists(): return ""
    return (f'<div class="rr-art" aria-hidden="true"><picture><source media="(max-width: 960px)" srcset="{PFX}assets/room-research/hall-780.webp" width="780" height="1688">'
            f'<img src="{PFX}assets/room-research/hall-1600.webp" alt="" width="1600" height="900" decoding="async" fetchpriority="low"></picture></div>')
# the bar marks Research and the footer marks Blog: the crumb over the title says how the two belong together
CRUMB = f'<a href="{PFX}research.html">Research</a><i aria-hidden="true">/</i><a href="index.html">Blog</a>'
def after_paint(scripts):
    return f'  <script src="{PFX}assets/js/afterpaint.js" defer data-after-paint="{" ".join(PFX + "assets/js/" + n for n in scripts)}"></script>'
# turn.js (18 Dec 2026), the first deferred script, render-blocking: the page turn's opt-in is in force before the first frame
def head(url, title, desc, kind="article", extra="", h1="", links="", pic="post", italic=False):
    alt = esc(card_alt(h1 or title, pic))
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(desc)}">
  <meta name="theme-color" content="#0E1512">
  <link rel="canonical" href="{url}">
{links}  <meta property="og:url" content="{url}">
  <meta property="og:site_name" content="OpenEXA">
  <meta property="og:type" content="{kind}">
  <meta property="og:title" content="{esc(title)}">
  <meta property="og:description" content="{esc(desc)}">
  <meta property="og:image" content="{og_image(url)}">
  <meta property="og:image:alt" content="{alt}">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:locale" content="en_US">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{esc(title)}">
  <meta name="twitter:description" content="{esc(desc)}">
  <meta name="twitter:image" content="{og_image(url)}">
  <meta name="twitter:image:alt" content="{alt}">
  {ROBOTS}
  {FEED_LINKS[0]}
  {FEED_LINKS[1]}
  <link rel="apple-touch-icon" href="{PFX}assets/img/apple-touch-icon.png">
  <link rel="manifest" href="{PFX}site.webmanifest">
  <link rel="icon" type="image/svg+xml" href="{PFX}assets/img/favicon.svg">
  <link rel="preload" href="{PFX}assets/fonts/newsreader-var-latin.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="preload" href="{PFX}assets/fonts/ibm-plex-sans-var-latin.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="preload" href="{PFX}assets/fonts/instrument-serif-400-latin.woff2" as="font" type="font/woff2" crossorigin>
{ITALIC_PRE if italic else ""}  <link rel="stylesheet" href="{PFX}assets/css/site.css">
  <link rel="stylesheet" href="{PFX}assets/css/blog.css">
  <link rel="stylesheet" href="{PFX}assets/css/room-research.css">
  <script src="{PFX}assets/js/turn.js" defer blocking="render"></script>
{extra}</head>'''
span = lambda a, b: f"{a}" if a == b else f"{a}–{b}"
fmt = lambda d: d.strftime("%b %-d, %Y") if os.name != "nt" else d.strftime("%b %#d, %Y")
LABEL = {k: l for k, l, _ in COLLECTIONS}
FIG = {"ai": "swarm", "markets": "horizon", "economics": "council", "munis": "ledger"}  # figure.js formations
BASE = "https://www.openexa.com/blog/"
BLOG_LD = {"@type": "Blog", "@id": BASE + "#blog", "name": "OpenEXA Blog", "url": BASE}
# v2x: each byline lands on its person on Company (company.html gives everyone an anchor since 30 Oct)
PEOPLE_ID = {"Ajit K Dubey": "ajit-dubey", "Tim Leung": "tim-leung", "Philip Bond": "philip-bond"}
assert all(f'id="{i}"' in read(ROOT / "company.html") for i in PEOPLE_ID.values()), "company.html lost a person's anchor"
def person(byline):
    """schema.org author for a byline ("Tim Leung, Ph.D." -> a Person with the credential as honorificSuffix)."""
    if byline == "OpenEXA": return ORG
    m = re.match(r"^(.*?), *(Ph[.]D[.])$", byline)
    name = m.group(1) if m else byline
    who = {"@type": "Person", "name": name, "url": HOME + "company.html#" + PEOPLE_ID.get(name, "team")}
    if m: who["honorificSuffix"] = m.group(2)
    return who
def shown(byline):
    """the name a reader sees: one name per person (VOICE 5.9, r2-copy), the form Company uses ('Tim Leung, Ph.D.' ->
    'Dr. Tim Leung'). JSON-LD keeps the name and the credential apart (person()); the feed keeps the byline as published"""
    m = re.match(r"^(.*?), *Ph[.]D[.]$", byline)
    return f"Dr. {m.group(1)}" if m else byline
assert all(shown(a) in read(ROOT / "company.html") for a in ("Ajit K Dubey", "Tim Leung, Ph.D.", "Philip Bond, Ph.D.")), "a byline's name is not the one Company uses"
def href(p): return p["source"] if p["stub"] else f'{p["slug"]}.html'

# the 2024 Gen-AI series (Ajit): an introduction and a three-part finance series that cross-link one another
# award a1: "Business model" (was "The business model"): the four short names in one form, none with an article
SERIES = [("in-search-gen-ai-business-model", "Introduction", "Business model"),
          ("rel-val-a-new-approach-to-relative-value-analysis-of-securities-and-cryptocurrencies", "Part 1", "Relative value"),
          ("tearsheet-how-to-use-tearsheet-in-the-face-of-volatile-crypto-and-bond-markets-as-a-means-of-capital-preservation-and-asset-appreciation", "Part 2", "Guardrails & tearsheets"),
          ("empowering-the-future-ai-copilots-and-autonomous-intelligent-agents-leading-the-way", "Part 3", "AI agents")]
SERIES_NAME = "The Gen-AI series"
SERIES_POS = {s: i for i, (s, _, _) in enumerate(SERIES)}
def part_name(i):
    """award a2 (a2-ux 16: one post carried three names, "Introduction" in the crumb, "Business model" in the rails, and
    "Part 1" in the pager for the post the rail calls "Relative value"): on a post, the series rail and the pager name a
    part by both, "Part 1 · Relative value", so the crumb's word and the index rail's word are each in it. The part leads
    in the small step's grey (span.ps-p), the name follows in the link's colour"""
    return f'<span class="ps-p">{esc(SERIES[i][1])}</span> · {esc(SERIES[i][2])}'
assert all(s in SLUGS and not SLUGS[s]["stub"] for s, _, _ in SERIES)
assert all(any(k in p["title"] for p in kept) for k in KEEP), [k for k in KEEP if not any(k in p["title"] for p in kept)]  # a stale keep-together term
_runs = [(max(bind(smart(p["title"])).split(" "), key=len), p["slug"]) for p in kept]
assert all(len(r) <= CHAIN_MAX for r, _ in _runs), [(r, s) for r, s in _runs if len(r) > CHAIN_MAX]  # a bound run too wide for a phone's H1

# ---------------- index ----------------
# v2x (30 Oct 2026): every post appears once. The Gen-AI series is AI & agents' own lead (it is four of the
# collection's five posts), drawn as a dated rail; v2 showed it as a featured band and then again as four cards of the
# AI grid. The chips stick only over the collections (a wrapper ends them before the closing band and the footer).
nav, foot = chrome()
assert nav.count('aria-current="true"') == 2, "the bar and the sheet each mark Research once"
# the index is the footer's Blog page (site.js marked it at start, as the footer marks its own page everywhere)
foot_index = foot.replace(f'<a href="{PFX}blog/index.html">Blog</a>', f'<a href="{PFX}blog/index.html" aria-current="page">Blog</a>', 1)
assert foot_index != foot
def iso(p): return p["dt"].strftime("%Y-%m-%d")
# cut (1 Nov, the owner: "so many words everywhere"; the index's budget is 250 words and the 29 titles alone are 242):
# a card is its plate and its title. The dateline, the excerpt and the read time left the index (each post page keeps
# its date and read time; the excerpt stays the post's meta description and feed summary). A collection says its
# author and years once, in its head
day = lambda d: d.strftime("%b %-d") if os.name != "nt" else d.strftime("%b %#d")
def card(p, lead=False, kicker="", row=False):
    """lead (award a1, art director + a1-ux 16): a collection's newest post leads its grid, two columns by two rows, its
    plate drawn larger; the rest stay compact. Same plate, same title: no new words. kicker: a line over the title (the
    fifth AI post's "Also in AI & agents"); a post with a short name (SHORT_TITLE) shows it, as the rail's parts do.
    row (hill climb hc15, the director's 4.6): the card carries the registers' arrow, shown where it is set as a row
    (tablets since hc29; the rail's fifth tile from 1081 px has none, as the parts have none)"""
    ext = ' target="_blank" rel="noopener"' if p["stub"] else ""
    k = f'<span class="k">{esc(kicker)}</span>' if kicker else ""
    t = esc(SHORT_TITLE[p["slug"]]) if p["slug"] in SHORT_TITLE else post_title(p["title"])
    arr = f'<span class="br-min">{OUTB if p["stub"] else ARROW}</span>' if row else ""
    out = " " + OUTB if p["stub"] and not row else ""
    return f'''          <a class="blog-card{' blog-card--lead' if lead else ''}" href="{esc(href(p))}"{ext}>
            {plate(p)}<div class="blog-card-body">{k}<h3>{t}{out}</h3>{arr}</div>
          </a>'''
# award a1 (art director, a1-ux 21): the AI collection's fifth post sat under the series rail with no word saying what it
# was. It is marked as S-42 signed it off ("Also in AI & agents"), and the index names it by the question its own title
# and its slug lead with (as the rail names the series' parts; its page's H1 keeps the full title). 13 words -> 3 + 4
SHORT_TITLE = {"why-banks-exist-unveiling-the-vital-role-of-credit-in-the-financial-system": "Why Banks Exist?"}
assert all(v in SLUGS[k]["title"] for k, v in SHORT_TITLE.items()), "a short title must be the post's own words"
ALSO_AI = "Also in AI & agents"
PANEL_ID = lambda i: f"bpn-{i + 1}"
def register(posts, col, after=None, panel=False):
    """posts as the lines of a register (both research collections since award a2): the year, the title, the arrow.
    award a2 (a2-ux 8: "give every card its year"; the index has a 250-word budget): the year is said once, at the head of
    its rows, as an archive sets it (Financial markets research: 3 years for 15 rows, not 15; Market structure &
    economics: 6 for 8), and a new year opens on a darker rule. The rows under it keep their date for machines (an
    empty <time datetime>) and are described by it (aria-describedby), so a list of links still says each post's year.
    after: the year said just above the list (the markets lead's): on a phone the lead is the list's first row, so a first
    year equal to it is not shown twice there (.br-cont: still read out)
    panel (hc26r, SYS-2): the list stands beside a plate that shows the row's own drawing (the markets panel): each row
    names its drawing there (data-vt-src, PANEL_ID), so the drawing travels into the post's hero with the page turn"""
    out, last = [], None
    for i, p in enumerate(posts):
        y = p["dt"].year; first = y != last; last = y
        yid = f"y-{col}-{y}"
        ext = ' target="_blank" rel="noopener"' if p["stub"] else ""
        vt = f' data-vt-src="{PANEL_ID(i)}"' if panel and not p["stub"] else ""
        cont = ' br-cont' if not i and y == after else ''
        when = (f'<time class="br-date{cont}" id="{yid}" datetime="{iso(p)}">{y}</time>' if first
                else f'<time class="br-date" datetime="{iso(p)}"></time>')
        out.append(f'''          <li{' class="br-g"' if first and i else ''}><a class="blog-card blog-row" href="{esc(href(p))}"{ext}{'' if first else f' aria-describedby="{yid}"'}{vt}>
            {when}
            <h3>{post_title(p["title"])}</h3>
            <span class="br-min">{OUTB if p["stub"] else ARROW}</span>
          </a></li>''')
    return "\n".join(out)
def lead_card(p):
    """award a2: Financial markets research opens on its newest post as a card across the collection, its plate on the
    register's seven columns and its year and title beside it (a1's two-by-two lead, kept as the lead; the grid it led
    is now the register below)"""
    return f'''        <a class="blog-card blog-lead" href="{esc(href(p))}" data-reveal>
          {plate(p)}<div class="blog-card-body"><time class="br-date" datetime="{iso(p)}">{p["dt"].year}</time><h3>{post_title(p["title"])}</h3><span class="br-min">{OUTB if p["stub"] else ARROW}</span></div>
        </a>
'''
rail = []
for i, (s, part, short) in enumerate(SERIES):
    p = SLUGS[s]
    # the rail names each part by the series' own short name (the post's full title is its page's H1); the date on its
    # node (the year is in the head); the first node filled: start here
    rail.append(f'''          <li><a class="series-card blog-card" href="{s}.html">
            <span class="sr-date"><time datetime="{iso(p)}">{day(p["dt"])}</time></span>{plate(p)}
            <h3>{esc(short)}</h3>
          </a></li>''')
series_minutes = sum(SLUGS[s]["minutes"] for s, _, _ in SERIES)
# hill climb hc6 (SYSTEM.md "The hedge stamp (hc6: one rule)"; was "Schematic · no data plotted" under every drawn plate
# and the index's book): a plate's stamp is blog_plates.stamp(), "Illustrative" where it simulates data, else none
in_series = {s for s, _, _ in SERIES}
# cut (1 Nov): the series' two-line head, its paragraph, "Start with the introduction", the "Featured series" row and
# the "Also in AI & agents" label went. The head is the series' name; the rail says the rest (four dated nodes, the
# first filled)
SERIES_BLOCK = f'''        <div class="blog-series" id="series" data-blog-series>
          <ol class="series-rail" role="list" aria-label="{SERIES_NAME}, in order" data-reveal>
{chr(10).join(rail)}
          </ol>
        </div>
'''
# hill climb hc2: the head is the site's chapter head (site.css .ch-head, .ch-title): the byline, one short line, stands
# under the name at every width (it hung alone at the far right on desks, an 800 px jump: the director's orphan lede)
# the collection's one head: its name (the series' name for AI & agents), then its author and years on one line. The
# author is the collection's (collection() assigns by author); Tim Leung's name leads to his papers on Google Scholar
# (v2x's "The papers on Google Scholar" link), the others to their place on Company, as a post's byline does
HEADS = {"ai": SERIES_NAME + ".", "markets": "Financial markets research.", "economics": "Market structure & economics."}
def byline_link(author):
    name = person(author)["name"]
    if name == "Tim Leung":
        return f'<a href="{SCHOLAR}" target="_blank" rel="noopener">{esc(shown(author))} {OUTB}</a>'
    return f'<a href="{PFX}company.html#{PEOPLE_ID[name]}">{esc(shown(author))}</a>' if name in PEOPLE_ID else esc(shown(author))
sections = []
for n, (k, label, lede) in enumerate(COLLECTIONS, 1):
    span_ = span(by_col[k][-1]["dt"].year, by_col[k][0]["dt"].year)
    authors = {p["author"] for p in by_col[k]}
    assert len(authors) == 1, (k, authors)  # collections are assigned by author: the head can carry the byline once
    # award a1: the phone's markets head plate (collection_svg) went: the lead card's own plate heads the list on a phone
    # as on a desk, so the collection opens on one post's drawing everywhere
    shead = f'''        <div class="blog-head ch-head" data-reveal><h2 class="display-2 ch-title">{serif(HEADS[k])}</h2><p class="blog-by">{byline_link(authors.pop())}<span>{span_}</span></p></div>
'''
    if k == "ai":
        # 2026-12-01 (owner's request): Ajit's two 2026 posts are not part of the Gen-AI series. They lead the AI
        # collection under their own head ("The Operational Boundary Series.", named 1 Dec 2026), as a two-card rail at
        # the series' tile size; the Gen-AI series follows under its own head with the 2024 byline, as before.
        # Neither 2026 post is in data/oldblog: their pages are hand-written (HAND, data/blog_2026), and the paper's PDF
        # sits in site/assets/papers. Their cards (and plates, drawn in the blog's plate vocabulary) are kept here.
        NEW_2026 = [
            ("let-ai-propose-let-proven-systems-act.html", "2026-11-11", "Nov 11", "Let AI Propose, Let Proven Systems Act",
             '<svg class="bp-art vt-src" viewBox="0 0 800 450" fill="none" focusable="false" aria-hidden="true"><path class="pr" d="M80 372l640 0M80 392l640 0M80 372l0 20M720 372l0 20"/><path class="po" d="M400 113l0 69M400 218l0 40M160 258l480 0M160 258l0 28M320 258l0 28M480 258l0 28M640 258l0 28"/><circle class="po" cx="400" cy="95" r="18"/><circle class="po" cx="400" cy="200" r="18"/><circle class="po" cx="160" cy="300" r="14"/><circle class="po" cx="320" cy="300" r="14"/><circle class="po" cx="480" cy="300" r="14"/><circle class="po" cx="640" cy="300" r="14"/><path class="pd" d="M160 314l0 36M320 314l0 36M480 314l0 36M640 314l0 36"/><g class="pk"><circle cx="400" cy="200" r="4.4"/><circle cx="160" cy="300" r="4.4"/><circle cx="320" cy="300" r="4.4"/><circle cx="480" cy="300" r="4.4"/><circle cx="640" cy="300" r="4.4"/></g><path class="pg dm dm--line" d="M418 95l282 0 0 277" pathLength="1"/><g class="pq"><circle cx="400" cy="95" r="4.8"/><circle cx="700" cy="372" r="4.8"/></g></svg>'),
            ("agents-decide-code-executes.html", "2026-11-18", "Nov 18", "Agents Decide, Code Executes",
             '<svg class="bp-art vt-src" viewBox="0 0 800 450" fill="none" focusable="false" aria-hidden="true"><path class="pr" d="M80 250l640 0M80 266l640 0M80 250l0 16M720 250l0 16"/><path class="po" d="M146 120l76 0M254 120l76 0M362 120l76 0M470 120l76 0M578 120l76 0"/><circle class="po" cx="130" cy="120" r="16"/><circle class="po" cx="238" cy="120" r="16"/><circle class="po" cx="346" cy="120" r="16"/><circle class="po" cx="454" cy="120" r="16"/><circle class="po" cx="562" cy="120" r="16"/><circle class="po" cx="670" cy="120" r="16"/><path class="pd" d="M130 136l0 92M238 136l0 92M346 136l0 92M454 136l0 92"/><path class="pa" d="M116 316l28 0 0 28-28 0zM224 316l28 0 0 28-28 0zM332 316l28 0 0 28-28 0zM440 316l28 0 0 28-28 0zM548 316l28 0 0 28-28 0zM656 316l28 0 0 28-28 0z"/><path class="pc" d="M144 330l80 0M252 330l80 0M360 330l80 0M468 330l80 0M576 330l80 0"/><g class="pk"><circle cx="130" cy="120" r="4.4"/><circle cx="238" cy="120" r="4.4"/><circle cx="346" cy="120" r="4.4"/><circle cx="454" cy="120" r="4.4"/><circle cx="562" cy="120" r="4.4"/><circle cx="670" cy="120" r="4.4"/></g><path class="pg dm dm--line" d="M562 136l0 180" pathLength="1"/><g class="pq"><circle cx="562" cy="120" r="4.8"/><circle cx="562" cy="330" r="4.8"/></g></svg>'),
        ]
        # quality round (22 Dec 2026): these two stood as two large, near-identical drawings under a first screen that
        # named no post at all. They are the newest and the first to read, so they stand in the first screen (HERO_NEW,
        # below) and the collection opens on the Gen-AI series. Kind, date and byline are each post's own, from its source
        def sheet(h, d, t, svg):
            m = re.search(r'<p class="post-byline"[^>]*><a[^>]*>(.*?)</a><span><time[^>]*>(.*?)</time></span><span>(.*?)</span></p>', read(HAND_DIR / h), re.S)
            assert m, (h, "no byline to read")
            by, when, what = m.groups(); by = by.replace("4&nbsp;co-authors", '<span class="nowrap">4&nbsp;co-authors</span>')
            return f'''            <li><a class="rs-sheet blog-card" href="{h}">
              <span class="rs-sheet-k"><span>{what[0].upper() + what[1:]}</span><time datetime="{d}">{when}</time></span>
              <h3 class="rs-sheet-h">{t}</h3>
              <span class="blog-thumb blog-plate" aria-hidden="true">{svg}</span>
              <span class="rs-sheet-m"><span>{by}</span></span>
            </a></li>'''
        cards = "\n".join(sheet(h, d, t, svg) for h, d, _, t, svg in reversed(NEW_2026))
        HERO_NEW = f'''<div class="blog-new" data-reveal style="--d:160ms">
          <h2 class="blog-new-h">{serif("The Operational Boundary Series")}<span>Newest, November 2026</span></h2>
          <ol class="blog-shelf" role="list">
{cards}
          </ol>
        </div>'''
    if k == "economics":
        # v2x lab (blog-editorial): eight cards carried one mark eight times (r1-art M6, r1-mobile 9). The collection
        # is set as a register, the way Research lists its notes, beside its plate, shown once.
        # award a2 (art director, medium): the plate stands at the register's full height, the rings risen on a diagonal
        # to fill it (blog_plates.rings_tall); tablets and phones keep the wide mark over the list. blog.js turns the
        # rings a step for each paper pointed at, focused or read (v2's hover turn, per row)
        body = f'''        <div class="blog-reg blog-econ" data-blog-turn>
          <ol class="blog-register" role="list" data-reveal>
{register(by_col[k], k)}
          </ol>
          <div class="blog-econ-plate" aria-hidden="true"><div class="blog-econ-art">{rings_tall(len(by_col[k]))}{collection_svg(k)}</div></div>
        </div>
'''
    elif k == "ai":
        # hill climb hc29 (director 11, layout: hc15's hairline row left "one title stranded bottom-left, an arrow in
        # mid-field and a thumbnail far right"). The rail and the fifth post share one row (.blog-ai): from 1081 px the
        # post is the rail's fifth tile (its label where the parts carry their dates, no node, off the series' line);
        # on tablets a compact row under the rail, its plate left at the tile size, its words and arrow beside it at the
        # plate's foot (the markets lead's form); phones as before (blog.css)
        rest = [p for p in by_col[k] if p["slug"] not in in_series]
        body = '        <div class="blog-ai">\n' + SERIES_BLOCK + f'''        <div class="blog-grid blog-grid--wide" data-reveal>
{chr(10).join(card(p, kicker=ALSO_AI, row=True) for p in rest)}
        </div>
        </div>
'''
    else:
        # award a2 (art director, medium: the grid ended on an orphan card with ~70% of its row empty; a2-ux 8: fifteen
        # title-only cards ran ~3.5 screens at 1440 with no years). The lead card stays; the other fifteen are the
        # economics register's pattern (year, title, arrow) beside one plate that shows the drawing of the post pointed
        # at, focused or read (blog.js; Research's sticky figure, in the blog's plates). Every post's own plate is still
        # on the index, drawn larger than its card was; without JavaScript the plate shows the first row's. Phones and
        # tablets: the lead's plate heads the list, as the phone did since a1
        lead_p, rest_ = by_col[k][0], by_col[k][1:]  # not "lead": that name is the posts' lead() below
        # hc26r (SYS-2): each drawing carries the id its row names (register(panel=True)), so the one shown travels
        panel = "".join(f'<div class="bpn{" is-on" if i == 0 else ""}">{vt_src(plate_svg(p["slug"], p["col"]), PANEL_ID(i))}</div>' for i, p in enumerate(rest_))
        # hill climb hc6: the index's one stamp, under the figure that follows the list (as Research's index figure says
        # it); the cards' plates, as every card's on the site, carry none. aria-hidden with its drawing (the margin plate's way)
        assert any(stamp(p["slug"], p["col"]) for p in rest_)
        body = lead_card(lead_p) + f'''        <div class="blog-reg blog-mkt" data-blog-follow>
          <ol class="blog-register" role="list" data-reveal>
{register(rest_, k, after=lead_p["dt"].year, panel=True)}
          </ol>
          <div class="blog-panel" aria-hidden="true"><div class="blog-panel-art">{panel}</div><p class="pp-h">{ILLUSTRATIVE}</p></div>
        </div>
'''
    # chapters for the nav readout come from the section's own attributes (site.js), as on Home since the cut: no
    # numbered row over the head
    sections.append((k, f' data-blog-collection="{k}"', label, SHORT[k], shead + body))
# 2026-12-02 (owner's request): the video series, a section of its own after the AI collection's two series and before
# Markets (so the papers below it alternate one step later). Six films of youtube.com/@openexa (the 1:34 duplicate
# of the intro is left out, as asked; "Video for OpenEXA Website", rWZRWuI7M1g, was removed on YouTube and left on 2 Dec), each a still (site/assets/img/videos, from YouTube's own thumbnail) that
# opens the player in a pop-up when asked for (blog.js; nothing loads from YouTube before). Tiles at the series' size,
# five to a row. It is not a post collection: no data-blog-collection, no leaf in the book, not in the post count.
VIDEOS = [  # id, title (the film's own, without the channel's "OpenEXA -" prefix), length
    ("oNPQXXVmIqQ", "Intro: Agents decide. Code executes.", "2:07"),  # 3 Dec 2026: the recoloured cut (on YouTube: "Security & Authority."); it replaced Ah7TSOb90Q0 here and in Home's hero
    ("b5dFvIxZ3s4", "Lifecycles drive productivity in modern businesses.", "1:33"),
    ("4bwzBHM48YQ", "Lifecycle patterns", "1:18"),
    ("M40nkVDLPnE", "Lifecycles LC-01", "1:16"),
    ("QTTKOmxw3xg", "Autonomy", "1:49"),
    ("0RBgxeGbwV4", "Control that lives outside. 107/120 tripwire", "1:05"),
]
YT_CHANNEL = "https://www.youtube.com/@openexa"
PLAY = '<span class="vid-play" aria-hidden="true"><svg viewBox="0 0 16 16" width="16" height="16" focusable="false"><path d="M5.5 3.5v9l7-4.5z" fill="currentColor"/></svg></span>'
def video(i, v):
    vid, title, length = v
    assert all((ROOT / "assets" / "img" / "videos" / f"{vid}-{w}.webp").is_file() for w in (480, 960)), vid
    m, sec = length.split(":")
    img = f"{PFX}assets/img/videos/{vid}"
    return f'''          <li class="vid"><figure>
            <a class="vid-media" href="https://www.youtube.com/watch?v={vid}" data-yt="{vid}" data-yt-title="{esc(title)}" target="_blank" rel="noopener" aria-label="Play the film: {esc(title)} ({int(m)} min {int(sec)} s)">
              <img src="{img}-480.webp" srcset="{img}-480.webp 480w, {img}-960.webp 960w" sizes="(max-width: 600px) 46vw, 30vw" alt="" width="960" height="540" loading="lazy" decoding="async">
              {PLAY}<span class="vid-len" aria-hidden="true">{length}</span>
            </a>
            <figcaption><span class="vid-n">{i:02d}</span><h3>{esc(smart(title))}</h3></figcaption>
          </figure></li>'''
VIDEO_BODY = f'''        <div class="blog-head ch-head" data-reveal><h2 class="display-2 ch-title">The Video Series.</h2><p class="blog-by"><a href="{YT_CHANNEL}" target="_blank" rel="noopener">OpenEXA on YouTube {OUTB}</a><span>{len(VIDEOS)} short films</span><span>2026</span></p></div>
        <ol class="vid-grid" role="list" data-reveal>
{chr(10).join(video(i, v) for i, v in enumerate(VIDEOS, 1))}
        </ol>
'''
SHORT["videos"] = "Videos"
_at = [k for k, *_ in sections].index("ai") + 1
sections.insert(_at, ("videos", "", "Videos", SHORT["videos"], VIDEO_BODY))
SECTION_KEYS = [k for k, *_ in sections]  # the page's order: the links under the H1 follow it
sections = [f'''    <section class="section{' is-paper-2' if n % 2 else ''} blog-collection{' blog-videos' if k == 'videos' else ''}" id="{k}"{attr} data-chapter="{esc(label)}" data-n="{n:02d}" data-chapter-short="{esc(short)}">
      <div class="container">
{inner}      </div>
    </section>''' for n, (k, attr, label, short, inner) in enumerate(sections, 1)]
years = sorted([p["dt"].year for p in kept] + HAND_YEARS)
# lab blog-moment: the hero's plate is the blog itself (blog_plates.library_svg): one leaf per post, filed by
# collection, the Gen-AI series in green; v2/v2x borrowed Research's WebGL library ("ten leaves, two lit"), which on
# this page drew the wrong library. The leaf counts come from the collections, so a new post adds a leaf.
assert sum(1 for p in by_col["ai"] if p["slug"] in in_series) == 4
# cut (1 Nov): the plate's title ("The library") and its sentence went (the drawing shows it: three bundles, the
# series in green; since award a3 the collections' names are links under the H1, HERO_INDEX). Hill climb hc6: its
# hedge went too ("Schematic · no data plotted" under a drawing of the blog itself, the HC6 director's label noise): the
# book is a conceptual drawing (SYSTEM.md's stamp rule); the page says "Illustrative" under the markets figure instead
# award a1 (art director, a1-ux 15): "The blog." was the site's last template headline. The H1 says what the blog is,
# with its count bound to the posts (C-139). One text box (verify_v9 reflow_400 reads phrase spans that wrap as crossing
# boxes): the count keeps its noun and bind() its function words, so it breaks only by sense ("29 posts on AI / and
# markets." from 1024 up)
INDEX_H1 = (f"{TOTAL} posts", "on AI and markets.")
LIBRARY = f'''<figure class="lib-plate">
          <div class="lib-stage">{library_svg(tuple(len(by_col[k]) + (len(HAND) if k == "ai" else 0) for k in ("markets", "ai", "economics")), sum(1 for p in by_col["ai"] if p["slug"] in in_series))}</div>
        </figure>'''
# award a3 (a3-ux 6: "a 29-post page whose hero offers no way in"; the plate's lettering looked like tabs and did nothing):
# the collections' short names (SHORT, the bar's readout words) as links under the H1, in the page's order, the first
# stops after the skip link and the bar. They replace the plate's lettering, so each name is on the page once there.
# Under the H1, not the plate: the plate files Markets left, AI & agents at the spine, Economics right; a row in the
# page's order under it would put each name under another bundle. Hovering or focusing a name lights its bundle (CSS)
def idx_size(k):   # what stands behind each name: how many, and from when
    if k == "videos": return f"{len(VIDEOS)} short films"
    n = len(by_col[k]) + (len(HAND) if k == "ai" else 0)
    return f'{n} posts, {span(by_col[k][-1]["dt"].year, max([by_col[k][0]["dt"].year] + (HAND_YEARS if k == "ai" else [])))}'
HERO_INDEX = (f'<nav class="blog-idx" aria-label="Collections" data-reveal style="--d:120ms">'
              + "".join(f'<a href="#{k}"><b>{esc(SHORT[k])}{ARROW}</b><span>{idx_size(k)}</span></a>' for k in SECTION_KEYS) + "</nav>")
desc = f"The OpenEXA blog: {TOTAL} posts from {years[0]} to {years[-1]} on AI agents in finance, financial markets research and market structure."
blog_ld = ld(dict(BLOG_LD, description=desc, inLanguage="en", publisher=ORG, blogPost=[
    {"@type": "BlogPosting", "headline": h["title"], "url": BASE + h["slug"] + ".html", "datePublished": h["date"], "author": person(h["author"])}
    for h in HAND] + [
    {"@type": "BlogPosting", "headline": ld_text(p["title"]), "url": BASE + p["slug"] + ".html", "datePublished": p["dt"].strftime("%Y-%m-%d"),
     "author": person(p["author"])} for p in sorted(kept, key=lambda p: p["dt"], reverse=True) if not p["stub"]]),
    crumbs(("Blog", BASE)))
page = head(BASE, "Blog — OpenEXA", desc, "website", f"  {blog_ld}\n", h1=" ".join(INDEX_H1), pic="index").replace('<meta charset="utf-8">\n', '<meta charset="utf-8">\n  <base href="/blog/">\n', 1) + f'''
<body data-page="blog" data-nav="dark-start" class="blog-page">
  <a class="skip" href="#main">Skip to content</a>

{nav}
  <main id="main">
    <!-- the first screen helps a reader pick: the two newest posts, named, on a ledge in Research's hall, and the four
         collections with their size and years -->
    <section class="page-hero page-hero--dark is-dark blog-hero">
      {rr_art()}
      <div class="container blog-hero-grid">
        <div class="blog-hero-copy">
          <p class="post-crumb" data-reveal><a href="{PFX}research.html">Research</a><i aria-hidden="true">/</i><span>Blog</span></p>
          <h1 class="display-1 blog-h1" data-reveal>{esc(bind(INDEX_H1[0].replace(" ", chr(0xA0)) + " " + INDEX_H1[1]))}</h1>
          {HERO_INDEX}
        </div>
        {HERO_NEW}
      </div>
    </section>

{chr(10).join(sections)}

    <section class="cta-band is-dark grain">
      <div class="container">
        <h2 class="display-2" data-reveal data-split>Ten notes behind&nbsp;the&nbsp;swarm.</h2>
        <div class="row" data-reveal style="--d:120ms">
          <a class="btn" href="{PFX}research.html">Read the research {ARROW}</a>
        </div>
      </div>
    </section>
  </main>

{foot_index}
{after_paint(("site.js", "blog.js"))}
</body>
</html>
'''
# hc27 (director item 5): the close no longer repeats Research's H1; it names what the link holds, so it must stay true
assert len(list((ROOT / "research").glob("[0-9][0-9]-*.html"))) == 10, "the index's close says Ten notes"
# hc26r (SYS-2): every card's drawing travels (.vt-src inside its link), and every markets row names its own drawing
assert page.count(' vt-src"') == page.count('class="blog-thumb blog-plate"') > 0 and all(f'id="{PANEL_ID(i)}"' in page for i in range(page.count(' data-vt-src="'))), "the index's travelling drawings"
if OUT.exists(): shutil.rmtree(OUT)
if (ROOT / "research" / "blog").exists(): shutil.rmtree(ROOT / "research" / "blog")  # the blog lived here until 2026-09-30
write(OUT / "index.html", page)
# rooms (17 Dec 2026): a hand-written post gets the head every post has (the room's still, its sheet and its loader)
# as it is written out; its source in data/blog_2026 stays as its author wrote it
def hand_room(html):
    for old, new in (
        ('  <link rel="stylesheet" href="../assets/css/blog.css">\n', '  <link rel="stylesheet" href="../assets/css/blog.css">\n  <link rel="stylesheet" href="../assets/css/room-research.css">\n  <script src="../assets/js/turn.js" defer blocking="render"></script>\n'),
        ('<section class="page-hero page-hero--dark is-dark grain article-hero blog-post-hero">\n', '<section class="page-hero page-hero--dark is-dark grain article-hero blog-post-hero">\n      ' + rr_art() + '\n'),
        ('<p class="post-crumb" data-reveal><a href="index.html">Blog</a>', f'<p class="post-crumb" data-reveal>{CRUMB}')):
        assert html.count(old) == 1, old
        html = html.replace(old, new)
    return html
for h in HAND:  # the hand-written 2026 posts, as written (their pager's count is the blog's)
    write(OUT / f'{h["slug"]}.html', hand_room(re.sub(r"All \d+ posts", f"All {TOTAL} posts", read(HAND_DIR / f'{h["slug"]}.html'))))

# ---------------- posts ----------------
# v2x: the dark hero carries the post's plate and a sentence from the post that it draws (no WebGL formation: v2 paired
# a research note's figure with each collection, e.g. a decaying curve over a grains-futures summary). The CMS's hero
# image leaves the top of the article, except the two 2024 screenshots of the author's own work (KEEP_HERO), which stay
# as the article's first figure. Figures keep their own captions (cut, 1 Nov: the added 'Fig. N' labels went).
HOST_WHOLE = 24  # hc7: the longest host (characters) kept whole on one line; see host_html
def host_html(h):
    """hill climb hc6: the source line's host keeps its arrow (it stood alone on the next line on 11 posts from 1920 px and
    on phones): the last two labels and the arrow never part; a longer host may break after its other dots (at 961 px
    "timleungresearch.medium.com" and the arrow are wider than the column). The same characters.
    hc7: a host that fits the narrowest column whole never breaks: it was split after its first dot ("faculty." /
    "washington.edu") on 46 page-widths, 3840 and 390 among them, where the whole host fit on the next line
    (work/blog/hc7/hostprobe.py). Measured at 961 px (the column at its narrowest, 205 px): the 23-character
    "corpgov.law.harvard.edu" is 176 px with its arrow, the 27-character "timleungresearch.medium.com" 215 px; so a host of
    up to HOST_WHOLE characters is one unbreakable unit, a longer one keeps the hc6 breaks"""
    if len(h) <= HOST_WHOLE: return f'<span class="nowrap">{esc(h)}{OUTB}</span>'
    *head, a, b = h.split(".")
    return "".join(esc(x) + ".<wbr>" for x in head) + f'<span class="nowrap">{esc(a)}.{esc(b)}{OUTB}</span>'
def post_plate(p):
    """cut (1 Nov): the plate's title line and the quoted sentence under it went (the drawing is the post's idea; the
    title says what the post is). hc6: a plate that simulates data says "Illustrative" (blog_plates.stamp); a conceptual
    drawing and the economics collection's mark (rings) say nothing"""
    st = stamp(p["slug"], p["col"])
    cap = f'\n          <figcaption class="pp-h">{st}</figcaption>' if st else ""
    art = plate_svg(p["slug"], p["col"], turn(p), lettering=True)
    # hill climb hc26r (BLOG-1; SYSTEM.md 13, SYS-2): the drawing is the page's one data-vt-dest, so a card's drawing (or
    # the markets panel's) lands on it with the page turn; its registration marks arrive with the page
    m = SVG_CLASS.match(art)
    assert m, art[:40]
    dest = art[:m.end()] + " data-vt-dest" + art[m.end():]
    # hill climb hc2: on a phone the drawing fills its 5:2 frame (blog_plates.phone_fit, placed by blog.css at <= 640 px)
    return f'''<figure class="post-plate" id="plate">
          <div class="post-plate-art" style="{phone_fit(art)}" aria-hidden="true">{dest}{REG}</div>{cap}
        </figure>'''
# award a3 (4K inspector, polish; AWARD_BAR L7): the post's hero plate was the site's one box-framed hero plate. It takes
# the hero plates' registration marks (site.css .hp-reg, the same four corners; blog.css places them on the old box)
REG = '<span class="hp-reg" aria-hidden="true"><i></i><i></i><i></i><i></i></span>'
# a long read: words, and a figure as about 150 words of column (the 8 longest posts; the others end within about a screen)
LONG_READ = 600
def long_read(p): return len(plain(p["body"]).split()) + 150 * p["body"].count("<figure") >= LONG_READ
def margin_plate(p):
    """award a3 (art director, medium: "at 1920 the body runs 31-64% with the right 36% empty for about nine screens"):
    on a long read (long_read), from 1440 px the reading grid has three parts, as a note's: the post's wayfinding
    (columns 1-3), the text (4-9) and, sticky beside it, the post's own plate (10-12) on the index's sheet (the same plate
    as the hero's, the same stamp under it, or none, as in the hero). aria-hidden: the hero's plate
    and hedge are the ones read out. It starts half a screen down the column and rises with the text until it sticks
    (blog.css), so one screen never shows the hero's drawing and this one together. A short post ends within about a
    screen: no plate, its a2 layout"""
    if not long_read(p): return ""
    st = stamp(p["slug"], p["col"])
    cap = f'<p class="pp-h">{st}</p>' if st else ""
    return f'''
          <div class="post-mp" aria-hidden="true"><div class="post-mp-in"><div class="post-mp-art">{plate_svg(p["slug"], p["col"], turn(p))}</div>{cap}</div></div>'''
DRAWN_FIG = re.compile(r'<figure(?: style="[^"]*")?><img src="\.\./assets/img/blog/(blog-09[5-8])[^"]*"[^>]*?\balt="([^"]*)"[^>]*>(<figcaption>.*?</figcaption>)?</figure>', re.S)
def drawn(article):
    """hc22: the Gen-AI introduction's four figures, drawn (blog_plates.genai_figure) in place of their pictures; each
    keeps the post's own caption. data-draw: the figure's one green element draws as it arrives (site.js, site.css .dm)"""
    def one(m):
        inner = genai_figure(m.group(1), m.group(2))
        cap = m.group(3) or ""
        # 18 Dec 2026: the two stage diagrams are drawings of an idea and say so; the two bar charts
        # plot published figures and name their source, so they carry no stamp
        if 'class="bpc' not in inner:
            st = f' <span class="fc-h">{ILLUSTRATIVE}</span>'
            cap = cap.replace("</figcaption>", st + "</figcaption>") if cap else f"<figcaption>{st.strip()}</figcaption>"
        return f'<figure class="bp-fig"{" data-draw" if " dm" in inner else ""}>{inner}{cap}</figure>'
    return DRAWN_FIG.sub(one, article)
for p in order:
    if p["stub"]: continue
    if p["col"] != "economics":
        assert p["slug"] in PLATES, (p["slug"], "no plate")
        assert PLATES[p["slug"]][2] in said(p), (p["slug"], "the plate's quote is not the post's own sentence")
    sib = [q for q in by_col[p["col"]] if not q["stub"]]
    i = sib.index(p); prev = sib[i - 1] if i else None; nxt = sib[i + 1] if i + 1 < len(sib) else None
    src_host = re.sub(r"^www\.", "", re.search(r"//([^/]+)", p["source"]).group(1)) if p["source"] else ""
    url = BASE + p["slug"] + ".html"
    post_ld = {"@type": "BlogPosting", "@id": url + "#article", "headline": ld_text(p["title"]), "description": ld_text(p["excerpt"]), "url": url,
               "mainEntityOfPage": url, "datePublished": p["dt"].strftime("%Y-%m-%d"), "inLanguage": "en", "image": [og_image(url)],
               "author": person(p["author"]), "publisher": ORG, "isPartOf": BLOG_LD, "articleSection": LABEL[p["col"]],
               "timeRequired": f"PT{p['minutes']}M"}
    if p["source"]: post_ld["isBasedOn"] = p["source"]
    # cut (1 Nov): the side column went (its links repeated the crumb, the pager and the article end: "N posts in this
    # collection", "All 29 posts", "The original on <host>", "The papers on Google Scholar", and the series list, which
    # the crumb and the pager now carry)
    hero_img = ""
    if p.get("hero_file") and p["slug"] in KEEP_HERO:  # hc22: in the palette, as the body's pictures are (duo)
        hf = p["hero_file"]; hd = duo(hf)
        hsrc, hcls = (hf.rsplit(".", 1)[0] + DUO + ".webp", ' class="duo"') if hd else (hf, "")
        hero_img = (f'<figure class="blog-hero-img"{fig_cap(hf)}><img{hcls} src="{PFX}assets/img/blog/{hsrc}"{body_srcset(hf, DUO if hd else "")} alt=""{size(hf)}{body_cap(hf)} decoding="async"></figure>\n            ')
    # the pager: where it goes and the title (cut: the dates under the titles, and the end cards' second lines)
    pcard = lambda cls, url, k, h: f"<a class='pager-card {cls}' href='{url}'><span class='k'>{k}</span><h3>{h}</h3></a>"
    pager = "".join([
        pcard("prev", f"{prev['slug']}.html", "← Newer", post_title(prev["title"])) if prev else pcard("prev", "index.html", "← The blog", f"All {TOTAL} posts"),
        pcard("next", f"{nxt['slug']}.html", "Older →", post_title(nxt["title"])) if nxt else pcard("next", f"{PFX}research.html", "Research →", "The thinking behind the swarm."),
    ])
    # the crumb: the way back to the blog; a series post names its series and its place in it there (the rail's words)
    crumb = ""
    if p["slug"] in SERIES_POS:
        j = SERIES_POS[p["slug"]]; part = SERIES[j][1]
        crumb = f' · <a href="index.html#series">{SERIES_NAME}</a> · {esc(part)}'
        sp = SLUGS[SERIES[j - 1][0]] if j else None; sn = SLUGS[SERIES[j + 1][0]] if j + 1 < len(SERIES) else None
        pager = "".join([
            pcard("prev", f"{sp['slug']}.html", f"← {part_name(j - 1)}", post_title(sp["title"])) if sp else pcard("prev", "index.html#series", "← The blog", serif(f"{SERIES_NAME}.")),
            pcard("next", f"{sn['slug']}.html", f"{part_name(j + 1)} →", post_title(sn["title"])) if sn else pcard("next", f"{PFX}research.html", "Research →", "The thinking behind the swarm."),
        ])
        post_ld["isPartOf"] = [BLOG_LD, {"@type": "CreativeWorkSeries", "name": f"{SERIES_NAME} — OpenEXA Blog", "url": BASE + "#series"}]
        post_ld["position"] = j + 1
    # cut (1 Nov): "Originally published on openexa.com, <date>." (C-147: likely false for the pre-2023 posts) and the
    # separate "The original on <host>" link. A post that summarises work published elsewhere keeps saying so, with the link
    original = (f'<p class="ps-src">A summary of work first published on <a href="{esc(p["source"])}" target="_blank" rel="noopener">{host_html(src_host)}</a>.</p>'
                if p["source"] else "")
    # award a1 (art director, big; AWARD_BAR post 2): the reading column's left side carries the post's wayfinding, as a
    # note's "In this note" does, so posts and notes are one long-read template. The bodies have no section heads to
    # list (one h2 in 29 posts), so: the Gen-AI series as an upright rail (the index rail's grammar: a node per part,
    # the part being read filled green), on the series' four posts and on Ajit's fifth (no part filled there); and where
    # the post summarises work published elsewhere, that line, moved here from the article's end so it is read first.
    # In the source it follows the article (keyboard order = reading order); placed beside it from 961 px and sticky;
    # on tablets and phones the line follows the article as before and the rail is left to the crumb and the pager
    side = ""
    if p["col"] == "ai":
        rail_ = "".join(
            (f'<li class="is-on"><span aria-current="page">{part_name(i)}</span></li>' if s == p["slug"]
             else f'<li><a href="{s}.html">{part_name(i)}</a></li>') for i, (s, _, _) in enumerate(SERIES))
        side += f'<nav class="ps-series" aria-label="{SERIES_NAME}"><p class="ps-k">{SERIES_NAME}</p><ol class="ps-rail" role="list">{rail_}</ol></nav>'
    side += original
    # (a post whose column holds the series alone shows nothing there on tablets and phones: no empty row after the text)
    side = f'''
          <div class="post-side{'' if original else ' post-side--nav'}"><div class="ps-in">{side}</div></div>''' if side else ""
    byline = f'<a href="{PFX}company.html#{PEOPLE_ID[person(p["author"])["name"]]}">{esc(shown(p["author"]))}</a>' if person(p["author"]).get("name") in PEOPLE_ID else esc(shown(p["author"]))
    # r4-copy (r3 point 12): what search results and link previews show is set as the H1 is (’, and the house dash with a
    # no-break space before it); JSON-LD and the feed keep the title as published
    # award a1 (a1-dev 23): the series is a sequence for crawlers too: rel prev / next between its four parts (isPartOf
    # is already the CreativeWorkSeries, with its position)
    rel_links = ""
    if p["slug"] in SERIES_POS:
        j = SERIES_POS[p["slug"]]
        if j: rel_links += f'  <link rel="prev" href="{BASE}{SERIES[j - 1][0]}.html">\n'
        if j + 1 < len(SERIES): rel_links += f'  <link rel="next" href="{BASE}{SERIES[j + 1][0]}.html">\n'
    article = drawn(standfirst(hero_img + lead(hang(quoted(marks_in_em(bare_marks(link_spaces(smart_html(p["body"])))))))))
    # award a4 (a4-ux medium, a4-design polish): a long read with figures loads blog.js for one thing, the margin
    # plate's rest while a figure is on screen (blog.js; the other posts load no script of their own)
    post_js = ("site.js",) + (("blog.js",) if long_read(p) and "<figure" in article else ())
    page = head(url, f'{smart(p["title"])} — OpenEXA Blog', smart(META_DESC.get(p["slug"], p["excerpt"])), "article", f'  {ld(post_ld, crumbs(("Blog", BASE), (ld_text(p["title"]), url)))}\n',
                h1=ld_text(p["title"]), links=rel_links, italic=sets_italic(article)) + f'''
<body data-page="post" data-nav="dark-start" class="article-page blog-post">
  <a class="skip" href="#main">Skip to content</a>

{nav}
  <main id="main">
    <section class="page-hero page-hero--dark is-dark grain article-hero blog-post-hero">
      {rr_art()}
      <div class="container post-hero">
        <div class="post-hero-copy">
          <p class="post-crumb" data-reveal>{CRUMB}{crumb}</p>
          <h1 class="display-2 article-title blog-title" data-reveal>{post_title(p["title"])}</h1>
          <p class="post-byline" data-reveal>{byline}<span><time datetime="{iso(p)}">{fmt(p["dt"])}</time></span><span>{p["minutes"]}&nbsp;min read</span></p>
        </div>
        {post_plate(p)}
      </div>
    </section>

    <section class="section article-body-section">
      <div class="container">
        <div class="grid{' has-mp' if long_read(p) else ''}">
          <article class="col-7 article blog-article">
            {article}
            <div class="article-end"><span class="mark" aria-hidden="true"></span></div>
          </article>{side}{margin_plate(p)}
        </div>
      </div>
    </section>

    <section class="section is-paper-2 section--tight">
      <div class="container"><h2 class="sr-only">More posts</h2><div class="pager">{pager}</div></div>
    </section>
  </main>

{foot}
{after_paint(post_js)}
</body>
</html>
'''
    assert page.count(" data-vt-dest") == 1, (p["slug"], "one landing for a travelling drawing per post (SYS-2)")
    write(OUT / f'{p["slug"]}.html', page)
atom(OUT / "feed.xml", "OpenEXA Blog", "AI agents in finance, financial markets research and market structure.", BASE,
     [{"url": BASE + h["slug"] + ".html", "title": h["title"], "published": h["date"], "updated": h["date"], "author": h["author"], "summary": h["summary"]} for h in HAND] +
     [{"url": BASE + p["slug"] + ".html", "title": p["title"], "published": p["dt"].strftime("%Y-%m-%d"), "updated": p["dt"].strftime("%Y-%m-%d"),
       "author": p["author"], "summary": p["excerpt"]} for p in sorted(kept, key=lambda p: p["dt"], reverse=True) if not p["stub"]])

# ---------------- summary for the research index ----------------
json.dump({"total": TOTAL, "years": [years[0], years[-1]],
           "series": {"name": SERIES_NAME, "first": SERIES[0][0], "count": len(SERIES), "minutes": series_minutes},
           "collections": [{"key": k, "label": l, "count": len(by_col[k]) + (len(HAND) if k == "ai" else 0),
                            "years": [by_col[k][-1]["dt"].year, max([by_col[k][0]["dt"].year] + (HAND_YEARS if k == "ai" else []))], "lede": lede} for k, l, lede in COLLECTIONS]},
          open(FILES / "blog_summary.json", "w", encoding="utf-8", newline="\n"), indent=2, ensure_ascii=False)

# ---------------- routes for Azure Static Web Apps (site/staticwebapp.config.json) ----------------
# Azure serves /company as company.html and /blog as blog/index.html on its own. These rules only cover URLs that
# moved: the old openexa.com site (its pages and /blog/<slug>/ with a trailing slash), held-back and removed posts,
# and /research/blog/, where the blog lived before 2026-09-30. Rules are evaluated in order; the first match wins.
# Azure ignores a trailing slash when matching ("/x" and "/x/" are the same route, and listing both is rejected), so:
#   - each legacy path gets one rule;
#   - a kept post's /blog/<slug> rule also catches the old /blog/<slug>/ form; it redirects to /blog/<slug>.html (the
#     form every link on the site uses) rather than serving in place, because the page's relative links would resolve
#     against the wrong folder under a trailing slash.
def rd(route, to): return {"route": route, "redirect": to, "statusCode": 301}
OLD_PAGES = [("/strategies", "/lifecycles"), ("/trust-risk", "/trust"), ("/status", "/evidence"),
             ("/for-managers", "/access#managers"), ("/for-investors", "/access#investors"), ("/beta", "/access")]
# award a4 (a4-dev polish 11): the page was named "Proof" until 23 Dec 2026; its file is evidence.html (its
# old route, /status, above). A visitor who types that name gets the page, not the 404
ALIASES = [("/proof", "/evidence"), ("/proof.html", "/evidence")]
# 23 Dec 2026: the four pages are named Safety, Security, Governance and Lifecycle in the bar; their files keep their names.
# A typed name leads to its page by a 302, which browsers do not keep: a name may still move to another page
NAMES = [("/safety", "/trust"), ("/security", "/platform"), ("/governance", "/lifecycles"), ("/lifecycle", "/evidence")]
routes = [rd(src, dst) for src, dst in OLD_PAGES + ALIASES] + [{**rd(src + ext, dst), "statusCode": 302} for src, dst in NAMES for ext in ("", ".html")]
# the blog's previous home (a link to it was shared on 2026-09-30); longest slugs first so no prefix shadows another
for p in sorted(kept, key=lambda q: -len(q["slug"])):
    routes.append(rd(f'/research/blog/{p["slug"]}*', p["source"] if p["stub"] else f'/blog/{p["slug"]}.html'))
routes.append(rd("/research/blog*", "/blog/"))
# old openexa.com blog URLs: held-back and removed posts go to the index; kept posts to their page
for p in posts:
    s = p["slug"]
    if s in EXCLUDE or s in REMOVED: routes.append(rd(f"/blog/{s}", "/blog/"))
    elif SLUGS[s]["stub"]: routes.append(rd(f"/blog/{s}", SLUGS[s]["source"]))
    else: routes.append(rd(f"/blog/{s}", f"/blog/{s}.html"))
routes += [rd(f'/blog/{h["slug"]}', f'/blog/{h["slug"]}.html') for h in HAND]
_norm = [r["route"].rstrip("/").rstrip("*").lower() for r in routes]
assert len(set(_norm)) == len(_norm), "Azure rejects routes that differ only by a trailing slash"
# Security headers for every response. Nothing inline executes (the JSON-LD blocks are data, which CSP does not govern)
# and every font, image and script is same-origin, so the policy is strict; the pages' style="" attributes (and the
# ones the engines set) need style-src-attr. form-action 'none': the access form only builds a mailto draft in JS, and
# without JS it must not submit itself (its fields would land in a GET URL). Add a form endpoint's origin to
# connect-src if one is ever configured (data-endpoint, see site.js). No Cross-Origin-Opener-Policy: it makes Lighthouse
# (and so PageSpeed Insights) fail with NO_NAVSTART, and a static site with no sessions gains next to nothing from it.
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; style-src-attr 'unsafe-inline'; font-src 'self'; "
       "img-src 'self' data:; media-src 'self'; connect-src 'self'; manifest-src 'self'; base-uri 'self'; form-action 'none'; "
       "frame-src https://www.youtube-nocookie.com; frame-ancestors 'none'; object-src 'none'; upgrade-insecure-requests")
HEADERS = {
    "Content-Security-Policy": CSP,
    "Permissions-Policy": "accelerometer=(), browsing-topics=(), camera=(), display-capture=(), geolocation=(), gyroscope=(), "
                          "hid=(), magnetometer=(), microphone=(), midi=(), payment=(), serial=(), usb=(), xr-spatial-tracking=()",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "same-origin",
    "X-Content-Type-Options": "nosniff",
    # award a2 (a2-dev polish 18; system's request ~23:30, with system's consent to the header change): HTTPS only, for a
    # year. No includeSubDomains and no preload: those commit every subdomain and the browsers' lists, the owner's call
    "Strict-Transport-Security": "max-age=31536000",
    # instant navigation: Chrome/Edge prefetch a page's HTML when a link is hovered (prefetch only - no script runs early)
    "Speculation-Rules": '"/speculation.specrules"',
}
# Longer caching for assets whose content rarely changes; HTML, CSS and JS keep Azure's revalidate-after-30 s default
# because their URLs carry no version. Most specific first: the first matching route wins.
CACHE = [
    ("/assets/fonts/*", "public, max-age=2592000, stale-while-revalidate=86400"),   # rename the files if the fonts change
    ("/assets/video/*", "public, max-age=2592000, stale-while-revalidate=86400"),    # a new film gets a new file name
    ("/assets/img/blog/*", "public, max-age=2592000, stale-while-revalidate=86400"),
    ("/assets/img/team/*", "public, max-age=86400, stale-while-revalidate=604800"),
    ("/assets/img/og/*", "public, max-age=604800, stale-while-revalidate=86400"),
    ("/assets/img/*", "public, max-age=604800, stale-while-revalidate=86400"),
]
CONFIG = {
    "routes": [{"route": r, "headers": {"Cache-Control": c}} for r, c in CACHE] + routes,
    "responseOverrides": {"404": {"rewrite": "/404.html", "statusCode": 404}},
    "globalHeaders": HEADERS,
    "mimeTypes": {".webmanifest": "application/manifest+json", ".specrules": "application/speculationrules+json", ".mp4": "video/mp4"},
}
ONE = lambda o: json.dumps(o, ensure_ascii=False, separators=(", ", ": "))  # one route per line: compact but diffable
io.open(ROOT / "staticwebapp.config.json", "w", encoding="utf-8", newline="\n").write("{\n  \"routes\": [\n" + ",\n".join("    " + ONE(r) for r in CONFIG["routes"]) + "\n  ],\n" + "".join(f'  "{k}": {ONE(CONFIG[k])},\n' for k in ("responseOverrides", "globalHeaders")) + "  \"mimeTypes\": " + ONE(CONFIG["mimeTypes"]) + "\n}\n")
if (ROOT / "_redirects").exists(): (ROOT / "_redirects").unlink()  # Netlify-only; Azure would serve it as a public file
# the same old-URL map, for tools/verify_redirects.py
rules = []
for src, dst in OLD_PAGES: rules.append(f"{src}/  {dst}  301")
for src, dst in ALIASES: rules.append(f"{src}  {dst}  301")
for p in posts:
    s = p["slug"]
    if s in EXCLUDE or s in REMOVED: rules.append(f"/blog/{s}/  /blog/  301")
    elif SLUGS[s]["stub"]: rules.append(f'/blog/{s}/  {SLUGS[s]["source"]}  301')
    else: rules.append(f"/blog/{s}/  /blog/{s}.html  301")
for p in kept: rules.append(f'/research/blog/{p["slug"]}.html  /blog/{p["slug"]}.html  301')
rules.append("/research/blog/  /blog/  301")
(FILES / "blog_redirects.txt").write_text("\n".join(rules) + "\n", encoding="utf-8", newline="\n")

# ---------------- image optimisation (in place; deterministic) ----------------
from PIL import Image
def optimise(path):
    if path.suffix.lower() not in (".webp", ".jpg", ".jpeg", ".png"): return
    im = Image.open(path); w, h = im.size
    if w <= 1800 and path.stat().st_size <= 160 * 1024: return
    if w > 1800: im = im.resize((1800, round(h * 1800 / w)), Image.LANCZOS)
    tmp = path.with_suffix(path.suffix + ".tmp")
    fmt_ = {".webp": "WEBP", ".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG"}[path.suffix.lower()]
    kw = {"WEBP": {"quality": 84, "method": 6}, "JPEG": {"quality": 86, "optimize": True, "progressive": True}, "PNG": {"optimize": True}}[fmt_]
    (im.convert("RGB") if fmt_ == "JPEG" else im).save(tmp, fmt_, **kw)
    if tmp.stat().st_size < path.stat().st_size: tmp.replace(path)
    else: tmp.unlink()
for f in IMG.iterdir(): optimise(f)
for p in kept:  # the card-size copies thumb() refers to
    if not p.get("hero_file"): continue
    im = Image.open(IMG / p["hero_file"]).convert("RGB"); w, h = im.size; stem = p["hero_file"].rsplit(".", 1)[0]
    for t in card_widths(p["hero_file"]):
        im.resize((t, round(h * t / w)), Image.LANCZOS).save(IMG / f"{stem}-{t}w.webp", "WEBP", quality=82, method=6)
for name in sorted(BODY_COPIES):  # the in-body figures' 800 px copies (body_srcset); a card copy of the same file is the same image
    stem = name.rsplit(".", 1)[0]; out = IMG / f"{stem}-{BODY_W}w.webp"
    if out.exists(): continue
    im = Image.open(IMG / name); w, h = im.size
    im = im.convert("RGBA" if "A" in im.mode or "transparency" in im.info else "RGB")
    im.resize((BODY_W, round(h * BODY_W / w)), Image.LANCZOS).save(out, "WEBP", quality=82, method=6)
    assert out.stat().st_size < (IMG / name).stat().st_size, (name, "the 800 px copy is not smaller")
for name in sorted(DUO_FILES):  # hc22: the pictures in the palette (duo_file), at full size and as their 800 px copies
    stem = name.rsplit(".", 1)[0]; full = IMG / f"{stem}{DUO}.webp"
    im = duo_file(Image.open(IMG / name), DUO_HUES.get(name[:8], ()))
    im.save(full, "WEBP", quality=84, method=6)
    if name in BODY_COPIES:
        w, h = im.size; out = IMG / f"{stem}{DUO}-{BODY_W}w.webp"
        im.resize((BODY_W, round(h * BODY_W / w)), Image.LANCZOS).save(out, "WEBP", quality=82, method=6)
        assert out.stat().st_size < full.stat().st_size, (name, "the recoloured 800 px copy is not smaller")
assert len(DUO_FILES) == 25, (len(DUO_FILES), "recoloured: the 31 pictures in the posts (2 of them heroes), less the drawn 4 and KEEP_COLOUR's 2")
for f in OUT.glob("*.html"):  # every picture a post shows exists; none of the drawn four is shown as a picture
    t = read(f)
    for ref in re.findall(r'(?:src="|srcset="|, )\.\./assets/img/blog/([^" ]+)', t):
        assert (IMG / ref).exists(), (f.name, ref)
    assert not re.search(r"img/blog/blog-09[5-8]", t), (f.name, "a drawn figure is shown as a picture")
assert read(OUT / "in-search-gen-ai-business-model.html").count('<figure class="bp-fig"') == 4, "the introduction draws its four figures"

# ---------------- report ----------------
imgs = list(IMG.iterdir())
print(f"kept {len(kept)} ({sum(1 for p in kept if p['stub'])} outbound stubs), held back {len(EXCLUDE)}; pages {len(list(OUT.glob('*.html')))}; images {len(imgs)} / {sum(f.stat().st_size for f in imgs) // 1024} KB")
for k, l, _ in COLLECTIONS: print(f"  {l}: {len(by_col[k])}")
print("crypto mentions in kept posts:", {p["slug"][:40]: len(re.findall(r"crypto|bitcoin|token", plain(p["body"]), re.I)) for p in kept if re.search(r"crypto|bitcoin|token", plain(p["body"]), re.I)})
print("old product names (OXA/AUT) in kept posts:", [p["slug"][:40] for p in kept if re.search(r"\b(OXA|AUT)\b", plain(p["body"]))])
