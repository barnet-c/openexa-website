"""The site's content rules (from the user and the CEO; README.md lists them), shared by check_static.py and verify_v9.py."""
import html, pathlib, re

# no exchange, broker or clearing-house names; no office address, phone or personal email; no pitch-deck ARR figures
FORBIDDEN = re.compile(r"NASDAQ|NYSE|TradeStation|Interactive Brokers|DTCC|704 458|Campus Pkwy|ajit@|\$100M\+ ARR|\$1B\+ ARR", re.I)
# the team is public on company.html; blog bylines (blog/) are the only other place names may appear.
PEOPLE = re.compile(r"Ajit|Dubey|Leung|Lockhart|Gamolsky|Choudhri|Schuster|Parekh|Sinha|Ekeroma|Nanawati|Mehta|Kannan|Philip Bond", re.I)
TEAM_NAMES = ["Ajit K Dubey", "Dr. Tim Leung", "Mike Lockhart", "Victor Gamolsky", "Shalabh Choudhri", "John Schuster", "Subuddh Parekh",
              "Abhishek Sinha", "Dr. Julius E. Ekeroma", "Dipit Nanawati", "Kumar Mehta", "Sreeram Kannan", "Dr. Philip Bond"]
# 18 Dec 2026: a page that features a blog post may repeat that post's byline, word for word and once: the Research page
# opens "03 The blog" with the paper's post (blog/agents-decide-code-executes.html), under the post's own byline. It is
# still a blog byline; any other name on such a page, or a second copy of the byline, fails as before.
FEATURED = {"research.html": ("blog/agents-decide-code-executes.html",)}
_BYLINE = re.compile(r'<p class="post-byline"[^>]*>\s*(?:<a\b[^>]*>)?(.*?)(?:</a>|<span>|</p>)', re.S)
def _plain(t): return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t))).strip()
def featured_bylines(rel, site):
    """The bylines (visible text, single spaces) that page `rel` of the site in folder `site` may repeat."""
    out = []
    for post in FEATURED.get(rel, ()):
        m = _BYLINE.search((pathlib.Path(str(site)) / post).read_text(encoding="utf-8"))
        assert m, f"{post}: no byline to read (p.post-byline)"
        out.append(_plain(m.group(1)))
    return out
def names_outside(text, bylines=()):
    """The people named in `text` (a page's visible text), once each allowed byline is set aside, one copy of each."""
    text = re.sub(r"\s+", " ", text)
    for b in bylines: text = text.replace(b, " ", 1)
    return sorted(set(m.lower() for m in PEOPLE.findall(text)))
# Barnet Sherman left the team (now a customer) and must not appear anywhere.
GONE = re.compile(r"Barnet|Sherman|Braintree|TIAA", re.I)
