"""Fast checks over site/ - no browser, no network. Run before every commit; CI runs it on every pull request.

- the content rules (rules.py) on the visible text of every page: no exchange/broker names, contact details or ARR
  figures; people's names only on company.html (the whole team) and in the blog; the removed person nowhere;
- every page has one <h1>; every indexable page a canonical URL, parseable JSON-LD and an og:image that exists;
- the sitemap lists exactly the indexable pages; both Atom feeds parse and link only to pages that exist;
- staticwebapp.config.json parses and every redirect target that is a site path exists;
- markup integrity on every page: no duplicate id, and every label for= / aria-labelledby / aria-describedby /
  aria-controls points at an id that exists (a broken one silently mutes a control for screen readers);
- the Lifecycle 01 sessions: one #oxa-sessions record, identical on the home and Proof pages, and every static count,
  list and table (what readers without JavaScript get) says what that record says;
- numbers are never shown untrue: no [data-count] on a record-derived [data-proof] figure, and any [data-count] left
  holds its final value in the markup; every premium/discount split stated anywhere (research 09 included) is the
  record's; research 09's figure reads its regimes from the record; the Proof hero plate draws one record per session;
- craft guards: no :has() in site.css that restyles a subtree or keys on nothing (outside @media (scripting: none)),
  and none in the ledger and nav regions; 'Fig.' / 'Table' / 'Plate' labels unique on every hand-written page; the
  misspelled blog placeholder referenced nowhere; every body cell of the Platform and Proof tables names its column
  (td[data-th]) for the phone restack;
- v2x (30 Oct): every page carries index.html's chrome (chrome_sync), names itself in <body data-page> and loads its
  page group's stylesheet after site.css; weight budgets per group stylesheet, per page-only script and per page;
- v2x tests pass (30 Oct), contracts that had no check: the security headers with the exact CSP, the cache routes, MIME
  types, 404 rewrite and speculation rules (headers); nothing on a page or in a script needs what the CSP forbids
  (csp_markup); the footer's columns, Sentiment desk link and verbatim disclosures in #disclosures on every page
  (footer); the skip link first and one main#main on every page, data-page as SYSTEM.md names it (landmarks); the
  shared head lines, theme-color by opening, canonical = og:url = the page's own address, robots and manifest (heads);
  the CEO's fixed lines, no "$22 trillion", Proof ends at its cost section (§03 at most) and Trust at §04 (decisions);
- Home's security drawing (15 Dec 2026; it replaced the overture, whose story.js, overture.css and loader.js are gone):
  its five steps are whole in the markup, the still drawing exists, the caption says "Schematic", the pause control
  ships hidden, and the names boundary.js writes on the canvas are the ones the page's text gives (security_drawing).
    python tools/check_static.py [--only=count_not_on_proof,regime_split,...]   (--only limits the round-1 guards)
"""
import sys as _sys, os as _os
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from paths import REPO, SITE, DATA, SHOTS, DIST, ARCHIVE
from rules import FORBIDDEN, PEOPLE, TEAM_NAMES, GONE, featured_bylines, names_outside
import html as H, json, re, sys, xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(str(SITE)); HOME = "https://www.openexa.com/"
NOT_INDEXED = {"404.html", "insights.html"}  # the 404 page and the old Insights redirect stub
fails = []
def fail(*a): fails.append(" ".join(str(x) for x in a))
def visible(s):
    s = re.sub(r"<(script|style|noscript)\b.*?</\1>|<!--.*?-->", " ", s, flags=re.S | re.I)
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", s)))
def exists(url):  # a site URL (absolute on www, or root-relative) -> its file is in site/
    path = url.split("#")[0].split("?")[0].replace(HOME, "/")
    f = ROOT / path.lstrip("/")
    return f.is_file() or (f / "index.html").is_file() or f.with_suffix(".html").is_file()

pages = sorted(p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*.html"))
for rel in pages:
    s = (ROOT / rel).read_text(encoding="utf-8"); text = visible(s)
    if FORBIDDEN.search(text): fail(rel, "forbidden strings:", sorted(set(FORBIDDEN.findall(text))))
    if GONE.search(text): fail(rel, "the removed person:", sorted(set(GONE.findall(text))))
    people = names_outside(text, featured_bylines(rel, ROOT))  # a page that features a post may repeat its byline (rules.FEATURED)
    if rel == "company.html":
        missing = [n for n in TEAM_NAMES if n not in text]
        if missing: fail(rel, "team names missing:", missing)
    elif not rel.startswith("blog/") and people: fail(rel, "names outside Company and the blog:", people)
    markup = re.sub(r"<(script|style)\b.*?</\1>", "", s, flags=re.S | re.I)
    ids = re.findall(r'\sid="([^"]+)"', markup)
    dupes = sorted({i for i in ids if ids.count(i) > 1})
    if dupes: fail(rel, "duplicate ids:", dupes)
    for attr, refs in re.findall(r'\s(for|aria-labelledby|aria-describedby|aria-controls)="([^"]+)"', markup):
        missing = [r for r in refs.split() if r not in ids]
        if missing: fail(rel, f"{attr} points at missing ids:", missing)
    if rel == "insights.html": continue
    if len(re.findall(r"<h1[\s>]", s)) != 1: fail(rel, "needs exactly one <h1>")
    if rel in NOT_INDEXED: continue
    canon = re.search(r'<link rel="canonical" href="([^"]+)">', s)
    if not canon: fail(rel, "no canonical")
    blocks = re.findall(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', s, re.S)
    if not blocks: fail(rel, "no JSON-LD")
    for b in blocks:
        try: json.loads(b)
        except ValueError as e: fail(rel, "JSON-LD does not parse:", e)
    for img in re.findall(r'<meta (?:property="og:image"|name="twitter:image") content="([^"]+)">', s):
        if not exists(img): fail(rel, "missing share image", img)

sitemap = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
listed = set(re.findall(r"<loc>" + re.escape(HOME) + r"([^<]*)</loc>", sitemap))
want = {"" if p == "index.html" else p[:-10] if p.endswith("index.html") else p for p in pages if p not in NOT_INDEXED}
if listed != want: fail("sitemap.xml: missing", sorted(want - listed), "extra", sorted(listed - want))

atom = {"a": "http://www.w3.org/2005/Atom"}
for feed in ("blog/feed.xml", "research/feed.xml"):
    try:
        root = ET.parse(ROOT / feed).getroot()
        links = [e.find("a:link", atom).get("href") for e in root.findall("a:entry", atom)]
        if not links: fail(feed, "has no entries")
        for u in links:
            if not exists(u): fail(feed, "links to a missing page", u)
    except (ET.ParseError, OSError) as e: fail(feed, "does not parse:", e)

try:
    config = json.loads((ROOT / "staticwebapp.config.json").read_text(encoding="utf-8"))
    for r in config["routes"]:
        target = r.get("redirect", "")
        if target.startswith("/") and not exists(target): fail("staticwebapp.config.json: redirect to a missing page", r["route"], "->", target)
except ValueError as e: fail("staticwebapp.config.json does not parse:", e)

# ---- the Lifecycle 01 sessions: ONE record (<script type="application/json" id="oxa-sessions"> on the home and Proof
# pages) draws the chart and derives every session count (assets/js/proof.js). The static text that readers
# without JavaScript get must say exactly what the record says, and the retired 6/4 split must not come back anywhere.
NUMW = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()
words = lambda n: NUMW[n] if 0 <= n < len(NUMW) else str(n)
capw = lambda t: t[:1].upper() + t[1:]
records = {}
for rel in ("index.html", "evidence.html"):
    s = (ROOT / rel).read_text(encoding="utf-8")
    found = re.findall(r'<script type="application/json" id="oxa-sessions">(.*?)</script>', s, re.S)
    if len(found) != 1: fail(rel, "needs exactly one #oxa-sessions record, found", len(found)); continue
    try: records[rel] = (json.loads(found[0]), s)
    except ValueError as e: fail(rel, "#oxa-sessions does not parse:", e)
if len(records) == 2 and records["index.html"][0] != records["evidence.html"][0]:
    fail("#oxa-sessions: the home and Proof pages carry different records")
for rel, (rec, s) in records.items():
    S, floor, unit = rec.get("sessions"), rec.get("floor"), rec.get("unit") or "bps"
    if not isinstance(S, list) or not S or not isinstance(floor, (int, float)) or floor <= 0:
        fail(rel, "#oxa-sessions needs a list of sessions and a positive floor"); continue
    def above(v):  # the rule proof.js applies: ">N" with N >= floor is above it; a bare N must exceed it
        m = re.fullmatch(r"(>=|≥|>)?\s*(\d+(?:\.\d+)?)", str(v or "").strip())
        return bool(m) and (float(m[2]) >= floor if m[1] == ">" else float(m[2]) > floor)
    field = lambda x, k: str(x.get(k) or "").strip()
    C = {"total": len(S), "above": sum(above(x.get("value")) for x in S),
         "premium": sum(field(x, "regime").lower().startswith("prem") for x in S),
         "discount": sum(field(x, "regime").lower().startswith("disc") for x in S),
         "confirmed": sum(bool(re.search(r"confirm", field(x, "confirmation"), re.I)) and not re.search(r"pending|awaiting|unconfirm|^not\b", field(x, "confirmation"), re.I) for x in S),
         "settled": sum(bool(re.fullmatch(r"settled", field(x, "status"), re.I)) for x in S), "floor": floor}
    if C["premium"] + C["discount"] != C["total"]: fail(rel, "#oxa-sessions: every session needs a Premium or Discount regime")
    if C["above"] != C["total"]: fail(rel, "#oxa-sessions: a session is not above the floor; the copy says every session is")
    fmtn = lambda n: str(int(n)) if float(n).is_integer() else str(n)
    def derived(key, as_):
        if key == "regimes": return capw(words(C["premium"])) + " premium, " + words(C["discount"]) + " discount."
        if key not in C: return None
        n = C[key]
        return words(int(n)) if as_ == "words" else capw(words(int(n))) if as_ == "Words" else fmtn(n)
    for tag, text in re.findall(r'(<[a-z]+\b[^>]*\sdata-proof="[^"]*"[^>]*>)([^<]*)<', s):
        key = re.search(r'\sdata-proof="([^"]*)"', tag)[1]
        as_ = (re.search(r'\sdata-proof-as="([^"]*)"', tag) or [None, None])[1]
        want = derived(key, as_)
        if want is None: fail(rel, f'unknown data-proof="{key}"')
        elif H.unescape(text).strip() != want: fail(rel, f'static data-proof="{key}" reads {text.strip()!r}; the record says {want!r}')
        # (data-count on a data-proof figure is no longer compared with the record: it may not be there at all, see
        # check_count_not_on_proof below; NV1/PF1 make [data-count] inert, so no count-up can show an untrue number)
    if rel == "index.html":  # the list readers without JavaScript get (a <noscript> list in #lifecycles since 15 Dec 2026)
        rows = [tuple(H.unescape(c).strip() for c in r) for r in re.findall(r'<li><b>([^<]*)</b><span>([^<]*)</span><span>([^<]*)</span></li>', s.split('class="proof-list"', 1)[-1].split("</ol>", 1)[0])]
        want_rows = [(field(x, "day"), field(x, "value") + " " + unit, field(x, "regime")) for x in S]
        if rows != want_rows: fail(rel, "the no-JS session list (.proof-list) differs from #oxa-sessions:", rows[:3], "...")
    if rel == "evidence.html":
        body = s.split("data-proof-table", 1)[-1].split("</tbody>", 1)[0]
        rows = [tuple(H.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)) for r in re.findall(r"<tr>(.*?)</tr>", body.split("<tbody>", 1)[-1], re.S)]
        want_rows = [(field(x, "day"), field(x, "regime"), field(x, "value") + " " + unit, field(x, "confirmation"), field(x, "status")) for x in S]
        if rows != want_rows: fail(rel, "the static session table differs from #oxa-sessions:", rows[:2], "...")
    if C["premium"] or C["discount"]:
        sentence = derived("regimes", None)
        if sentence not in visible(s): fail(rel, "the visible text does not state the regime split", repr(sentence))


# ---- round-1 guards (v2). One function per check; each names the page and the offending values when it fails. ----
def counts_of(rec):
    """the record's counts, by the rule proof.js and the block above apply"""
    S, floor = rec.get("sessions") or [], rec.get("floor") or 0
    field = lambda x, k: str(x.get(k) or "").strip()
    conf = lambda x: bool(re.search(r"confirm", field(x, "confirmation"), re.I)) and not re.search(r"pending|awaiting|unconfirm|^not\b", field(x, "confirmation"), re.I)
    return {"total": len(S), "premium": sum(field(x, "regime").lower().startswith("prem") for x in S),
            "discount": sum(field(x, "regime").lower().startswith("disc") for x in S),
            "confirmed": sum(conf(x) for x in S), "floor": floor,
            "regimes": "".join("p" if field(x, "regime").lower().startswith("prem") else "d" if field(x, "regime").lower().startswith("disc") else "?" for x in S)}
RECORD = (records.get("index.html") or records.get("evidence.html") or (None,))[0]
HAND = ["index.html", "platform.html", "lifecycles.html", "evidence.html", "trust.html", "company.html", "access.html"]
TEXT_SUFFIXES = {".html", ".xml", ".json", ".js", ".css", ".txt", ".svg", ".webmanifest"}


def check_count_not_on_proof():
    """No element that carries data-proof (a figure derived from #oxa-sessions) may also carry data-count: a count-up
    would show it untrue on the way to its value (NV1, PF1; replaces the old data-count == record comparison)."""
    for rel in pages:
        s = (ROOT / rel).read_text(encoding="utf-8")
        for tag in re.findall(r"<[a-z]+\b[^>]*>", s):
            if re.search(r"\sdata-proof=", tag) and re.search(r"\sdata-count=", tag):
                fail(rel, "count_not_on_proof: a data-proof figure carries data-count (counts up through untrue values):", tag[:120])


def check_count_static_final():
    """Every [data-count] element still in the markup holds its final formatted value (prefix + value + suffix, as
    site.js formats it), so the static text is never a number the page would not end on."""
    for rel in pages:
        s = (ROOT / rel).read_text(encoding="utf-8")
        for tag, text in re.findall(r'(<[a-z]+\b[^>]*\sdata-count="[^"]*"[^>]*>)([^<]*)<', s):
            a = lambda k: H.unescape((re.search(r'\s' + k + r'="([^"]*)"', tag) or [None, ""])[1])
            try: val = float(a("data-count"))
            except ValueError: fail(rel, "count_static_final: data-count is not a number:", tag[:120]); continue
            dec = int(a("data-decimals") or 0)
            want = a("data-prefix") + f"{val:,.{dec}f}" + a("data-suffix")
            if H.unescape(text).strip() != want: fail(rel, f"count_static_final: [data-count] reads {text.strip()!r}; its final value is {want!r}:", tag[:100])


def check_regime_split():
    """Every premium/discount split the site states, research 09 included, equals the record's counts (in words or
    digits). Pending the CEO's confirmation, the per-session record is the one source: the CEO's research note says six
    premium / four discount, the record and the whole site say five / five (D15). Any mismatch fails, so the check is
    never weaker than the retired 'six premium | four discount' ban it replaces."""
    if not RECORD: fail("regime_split: no #oxa-sessions record to check the premium/discount splits against"); return
    c = counts_of(RECORD)
    num = r"(\d+|" + "|".join(NUMW) + r")"
    value = lambda t: int(t) if t.isdigit() else NUMW.index(t.lower())
    both = [r"(?i:\b%s) premium, (?i:%s) discount\b" % (num, num),  # 'Five premium, five discount.'
            r"(?i)\b%s sessions? (?:were|was) in (?:a )?premium regimes?, %s (?:sessions? )?(?:were |was )?in (?:a )?discount\b" % (num, num)]
    one = [(r"(?<![Dd]ay )(?i:\b%s) premium\b" % num, "premium"), (r"(?<![Dd]ay )(?i:\b%s) discount\b" % num, "discount"),
           (r"(?i)\b%s (?:sessions? )?(?:were |was )?in (?:a )?premium\b" % num, "premium"),
           (r"(?i)\b%s (?:sessions? )?(?:were |was )?in (?:a )?discount\b" % num, "discount")]
    seen = 0
    for rel in pages:  # every page and note, research/09-* included
        t = visible((ROOT / rel).read_text(encoding="utf-8"))
        for pat in both:
            for m in re.finditer(pat, t):
                seen += 1
                if (value(m[1]), value(m[2])) != (c["premium"], c["discount"]):
                    fail(rel, f"regime_split: {m[0]!r} says {value(m[1])} premium / {value(m[2])} discount; the record says {c['premium']} / {c['discount']}")
        for pat, key in one:  # a split stated in other words ('five premium sessions and five discount sessions')
            for m in re.finditer(pat, t):
                if value(m[1]) != c[key]: fail(rel, f"regime_split: {t[max(0, m.start() - 30):m.end() + 20]!r} says {value(m[1])} {key}; the record says {c[key]}")
    if not seen: fail("regime_split: no page states the premium/discount split at all (expected at least the proof stats)")


def check_research09_regimes():
    """Research 09's figure never keeps a second copy of the record's regimes (PF5; D15). hc7 (research, director item 8):
    the figure draws the ten sessions as Home and Proof do (every column green to the floor, the regime Proof's step line,
    not the drawing's colour), so its stage carries no data-regimes and figure.js no regime literal: the principle holds
    by construction, and this guard keeps it so. A data-regimes on the stage must equal #oxa-sessions (a regime colour
    back in the drawing comes with its check); a p/d literal of the record's length in figure.js fails outright (a copy of
    the record the page cannot correct). Was (a2-hc6): data-regimes required and equal to the record, figure.js's
    fallback literal equal to it."""
    if not RECORD: fail("research09_regimes: no #oxa-sessions record"); return
    want = counts_of(RECORD)["regimes"]
    notes = sorted(p for p in pages if re.match(r"research/09-", p))
    if not notes: fail("research09_regimes: research/09-* not found"); return
    for rel in notes:
        s = (ROOT / rel).read_text(encoding="utf-8")
        stage = re.search(r'<[a-z]+\b[^>]*\sdata-figure="sessions"[^>]*>', s)
        if not stage: fail(rel, "research09_regimes: no data-figure=\"sessions\" stage"); continue
        attr = re.search(r'\sdata-regimes="([^"]*)"', stage[0])
        if not attr: continue  # hc7: the drawing reads no regime
        v = attr[1].strip()
        got = v.lower() if re.fullmatch(r"[pdPD]+", v) else "".join("p" if w.startswith("prem") else "d" if w.startswith("disc") else "?" for w in re.findall(r"[a-z]+", v.lower()))
        if got != want: fail(rel, f"research09_regimes: data-regimes={v!r} reads {got!r}; the record says {want!r}")
    js = (ROOT / "assets/js/figure.js").read_text(encoding="utf-8")
    for lit in re.findall(r"['\"]([pdPD]{%d})['\"]" % len(want), js):
        fail("assets/js/figure.js", f"research09_regimes: a regime literal {lit!r} is a second copy of the record (the figure reads the stage's data-regimes or draws no regime)")


def css_style_rules(css, first_line=1):
    """(selector list, enclosing at-rule preludes, line) for every style rule; comments and strings are skipped"""
    css = re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m[0]), css, flags=re.S)  # same length: offsets keep their lines
    out, stack, i, n, start = [], [], 0, len(css), 0
    def skip_string(j):
        q = css[j]; j += 1
        while j < n and css[j] != q: j += 2 if css[j] == "\\" else 1
        return j + 1
    while i < n:
        ch = css[i]
        if ch in "\"'": i = skip_string(i); continue
        if ch == "{":
            prelude = css[start:i].strip()
            if prelude.startswith("@"): stack.append(prelude); i += 1; start = i; continue
            depth, j = 1, i + 1
            while j < n and depth:
                if css[j] in "\"'": j = skip_string(j); continue
                depth += {"{": 1, "}": -1}.get(css[j], 0); j += 1
            lead = len(css[start:i]) - len(css[start:i].lstrip())
            out.append((prelude, list(stack), first_line + css.count("\n", 0, start + lead))); i = start = j; continue
        if ch == "}":
            if stack: stack.pop()
            i += 1; start = i; continue
        if ch == ";": start = i + 1
        i += 1
    return out


def split_top(s, seps):
    """split s at characters in seps that are outside (), [] and strings; returns (parts, separators)"""
    parts, found, depth, cur, i = [], [], 0, "", 0
    while i < len(s):
        ch = s[i]
        if ch in "([": depth += 1
        elif ch in ")]": depth -= 1
        if depth == 0 and ch in seps: parts.append(cur); found.append(ch); cur = ""
        else: cur += ch
        i += 1
    parts.append(cur)
    return parts, found


def compounds(sel):
    """the compound selectors of one complex selector, in order (combinators: whitespace, >, +, ~)"""
    s = re.sub(r"\s*([>+~])\s*", r"\1", sel.strip())
    parts, _ = split_top(s, " >+~")
    return [p for p in parts if p]


def has_args(compound):
    """the argument of every :has( in a compound, nested ones included (e.g. :not(:has(...)))"""
    out = []
    for m in re.finditer(r":has\(", compound):
        depth, j = 1, m.end()
        while j < len(compound) and depth:
            depth += {"(": 1, ")": -1}.get(compound[j], 0); j += 1
        out.append(compound[m.end():j - 1])
    return out


def check_has_guard():
    """No :has() in site.css or a page group's stylesheet (assets/css/<group>.css) that restyles a subtree on every change (a :has() followed by another compound) or keys on
    nothing (its argument names no class, id, attribute or element type), except inside @media (scripting: none).
    Rules that end in the :has() itself stay allowed ('.seg label:has(input:checked)'). (LG1, NV2: one footer-clock tick
    restyled 1,108 of 2,440 elements on the home page.)"""
    for rel in REGION_CSS + GROUP_CSS:
      css = (ROOT / rel).read_text(encoding="utf-8")
      for prelude, ats, _line in css_style_rules(css):
        if ":has(" not in prelude: continue
        if any(re.search(r"\(\s*scripting\s*:\s*none\s*\)", a) for a in ats): continue
        sels, _ = split_top(prelude, ",")
        for sel in sels:
            if ":has(" not in sel: continue
            cs = compounds(sel)
            where = [k for k, c in enumerate(cs) if ":has(" in c]
            if where and where[0] < len(cs) - 1:
                fail(rel, f"has_guard: :has() followed by another compound (restyles a subtree): {sel.strip()!r}" + (f" inside {ats}" if ats else ""))
                continue
            for c in (cs[k] for k in where):
                for arg in has_args(c):
                    plain = re.sub(r"::?[\w-]+(\([^)]*\))?", " ", arg)  # pseudo-classes/elements name no element
                    if not re.search(r"[.#\[]", arg) and not re.search(r"(^|[\s>+~(])[a-zA-Z][\w-]*", plain):
                        fail(rel, f"has_guard: :has({arg}) names no class, id, attribute or element: {sel.strip()!r}")


def check_has_regions():
    """The two owners' greps (LG1, NV2): no ':has(' anywhere in v2:ledger, none in v2:nav outside @media (scripting:
    none). With either set left the storm remains, so both are required."""
    css = region_text()
    for region in ("ledger", "nav"):
        m = re.search(r"/\* v2:%s:start \*/(.*?)/\* v2:%s:end \*/" % (region, region), css, re.S)
        if not m: fail("assets/css/site.css", f"has_regions: the v2:{region} region markers are missing"); continue
        for prelude, ats, _line in css_style_rules(m[1]):
            if ":has(" not in prelude: continue
            if region == "nav" and any(re.search(r"\(\s*scripting\s*:\s*none\s*\)", a) for a in ats): continue
            fail("assets/css/site.css", f"has_regions: ':has(' in v2:{region}" + (" outside @media (scripting: none)" if region == "nav" else "") + f": {prelude[:110]!r}")


def check_figure_labels():
    """Every 'Fig. N', 'Table N' and 'Plate N' label is unique on each hand-written page: its visible text and the
    captions its scripts draw from data-*-label attributes. Research and blog pages keep their own numbering and are
    not checked. (Until 15 Dec 2026 the home page's overture drew captions of its own from story.js, which counted
    here; boundary.js, the drawing that replaced it, writes no numbered label: check_security_drawing reads its words.)"""
    LABEL = re.compile(r"\b(Fig\.|Table|Plate)\s+(\d+(?:\.\d+)?)")
    key = lambda kind, n: kind + " " + ".".join(str(int(x)) for x in n.split("."))
    for rel in HAND:
        s = (ROOT / rel).read_text(encoding="utf-8")
        body = re.sub(r"<head\b.*?</head>|<(title|desc)\b.*?</\1>", " ", s, flags=re.S | re.I)
        sources = [("text", visible(body))] + [("attr " + a, H.unescape(v)) for a, v in re.findall(r"\s(data-[\w-]*label)=\"([^\"]*)\"", s)]
        seen = {}
        for where, text in sources:
            for m in LABEL.finditer(text):
                seen.setdefault(key(m[1], m[2]), []).append(f"{where}: {text[m.start():m.end() + 28].strip()!r}")
        for k, hits in seen.items():
            if len(hits) > 1: fail(rel, f"figure_labels: '{k}' labels {len(hits)} figures:", "; ".join(hits))


def check_blog_placeholder():
    """The misspelled legacy placeholder ('RESERCH IN FINANCE') is referenced by no file under site/ (PG1, D8)."""
    name = "blog-028-649e320f57bee709f474e657-research-0fc3c7b1.webp"
    hits = {}
    for f in ROOT.rglob("*"):
        if f.is_file() and f.suffix.lower() in TEXT_SUFFIXES:
            n = f.read_text(encoding="utf-8", errors="replace").count(name)
            if n: hits[f.relative_to(ROOT).as_posix()] = n
    if hits: fail(f"blog_placeholder: {name} is referenced {sum(hits.values())} times:", sorted(hits.items())[:6], "..." if len(hits) > 6 else "")


def check_proof_plate():
    """The Proof page's hero plate draws the record: one [data-plate-rec] per session and one [data-plate-tick] per
    broker-confirmed session in #oxa-sessions (PG3). hc4: the hero's record is the no-JS table under the chart (its Session
    cells carry data-plate-rec, its Verification cells data-plate-tick); the chart is drawn from the same record."""
    if "evidence.html" not in records: fail("evidence.html", "proof_plate: no #oxa-sessions record"); return
    c = counts_of(records["evidence.html"][0])
    s = records["evidence.html"][1]
    # the hero is the first <section> whose class names page-hero (any attribute order); the plate lives inside it
    hero = re.search(r'<section\b(?=[^>]*\sclass="[^"]*\bpage-hero\b)[^>]*>.*?</section>', s, re.S)
    if not hero: fail("evidence.html", "proof_plate: no hero section (section.page-hero)"); return
    mark = lambda a: len(re.findall(r"\s%s(?=[\s=>/])" % a, hero[0]))
    rec, tick = mark("data-plate-rec"), mark("data-plate-tick")
    if rec != c["total"]: fail("evidence.html", f"proof_plate: the hero plate has {rec} [data-plate-rec]; the record has {c['total']} sessions")
    if tick != c["confirmed"]: fail("evidence.html", f"proof_plate: the hero plate has {tick} [data-plate-tick]; the record has {c['confirmed']} broker-confirmed sessions")


def check_table_th():
    """Every body cell of every table in a .table-scroll on Platform and Proof names its column (td[data-th]), so the
    phone restack (pages' <= 600 px rule keyed on td[data-th]) labels each value (PG5, PF4)."""
    for rel in ("platform.html", "evidence.html"):
        s = (ROOT / rel).read_text(encoding="utf-8")
        boxes = re.findall(r'<div\b(?=[^>]*\sclass="[^"]*\btable-scroll\b)[^>]*>(.*?)</table>', s, re.S)
        if not boxes: fail(rel, "table_th: no .table-scroll table"); continue
        for k, box in enumerate(boxes, 1):
            body = box.split("<tbody", 1)[-1]
            cells = re.findall(r"<td\b[^>]*>", body)
            bare = [c for c in cells if not re.search(r'\sdata-th="[^"]+"', c)]
            if not cells: fail(rel, f"table_th: table {k} has no body cells")
            elif bare: fail(rel, f"table_th: table {k}: {len(bare)} of {len(cells)} body cells carry no data-th:", bare[0][:80])


# ---- round-2 guards (director's test list, 28 Oct) ----
def check_hover_guard():
    """Every ':hover' selector inside a v2 region of site.css (/* v2:<owner>:start */ ... end) sits inside
    @media (hover: hover), so a tap never leaves a stuck hover state on touch screens ('Follow a proposal' kept its green
    fill after Stop). ':not(:hover)' dimming counts too. Base rules outside the regions stay as pages gated them in round 1.
    (cross: hover gating, every owner; SW-R2-7, LG-R2-5, LC-R2-7, AR-R2-5, OV-R2-11.)"""
    css = region_text()
    regions = list(re.finditer(r"/\* v2:([\w-]+):start \*/(.*?)/\* v2:\1:end \*/", css, re.S))
    if not regions: fail("assets/css/site.css", "hover_guard: no v2 region markers"); return
    for m in regions:
        first = css.count("\n", 0, m.start(2)) + 1
        for prelude, ats, line in css_style_rules(m[2], first):
            if ":hover" not in prelude or any(re.search(r"\(\s*hover\s*:\s*hover\s*\)", a) for a in ats): continue
            sels, _ = split_top(prelude, ",")
            for sel in (x.strip() for x in sels if ":hover" in x):
                fail("assets/css/site.css", f"hover_guard: v2:{m[1]} line {line}: {sel[:110]!r} is outside @media (hover: hover)" + (f" (inside {ats})" if ats else ""))
    for rel in GROUP_CSS:  # a page group's stylesheet is one region, whole
        for prelude, ats, line in css_style_rules((ROOT / rel).read_text(encoding="utf-8")):
            if ":hover" not in prelude or any(re.search(r"\(\s*hover\s*:\s*hover\s*\)", a) for a in ats): continue
            sels, _ = split_top(prelude, ",")
            for sel in (x.strip() for x in sels if ":hover" in x):
                fail(rel, f"hover_guard: line {line}: {sel[:110]!r} is outside @media (hover: hover)" + (f" (inside {ats})" if ats else ""))


SITE_CSS_BUDGET = 40000   # gzip -9: site.css after the r2 split (~36.5 KB) plus ~10% (66,000 while it held the instruments)
# 15 Dec 2026: the overture left Home (overture.css 8,018 B, story.js 45,157 B, loader.js) and boundary.js came (9,211 B),
# so the two page budgets follow the page down instead of leaving the old room open: the heaviest page's size + ~10%
PAGE_CSS_BUDGET = 74000   # gzip -9: every stylesheet one page links (Home, four instrument sheets + home.css: 67,501 B; was 85,000 with overture.css)
WEIGHT = {"assets/css/site.css": SITE_CSS_BUDGET, "index.html scripts": 80000}  # gzip -9 bytes (Home's six scripts: 73,005 B; was 151,000 with story.js)
# v2x (30 Oct): each page group styles its own pages in assets/css/<group>.css (loaded after site.css on those pages
# only) and keeps page-only behaviour in its own assets/js/<name>.js; each file has its own budget, and so does every page.
GROUPS = ("home", "proof", "platform", "research", "company", "blog")
GROUP_CSS = [f"assets/css/{g}.css" for g in GROUPS]
# 17 Dec 2026 (rooms run, company): Company, Request access and the 404 each open in a live room of the hall
# (room-load.js starts them). The words beside those rooms are laid out by one more sheet, loaded last on those pages only; it is
# held to every rule a group's sheet is held to (tokens, hover guard, the off-screen pause, the same weight budget), and
# chrome_sync wants it after the group's sheet on the two pages of the company group (the 404 has no group).
# (its two pages are named in ROOM_CSS, below, with the other rooms)
GROUP_CSS += ["assets/css/room-company.css"]
GROUP_CSS_BUDGET = 12000   # gzip -9 bytes per group stylesheet
# v2x r2 (system, perf): the five instrument regions left site.css for their own sheets, linked after site.css and before
# the group's sheet only on the pages that draw them, so the other pages no longer wait for ~29 KB they never use.
INSTRUMENT_CSS = {"swarm": "swarm.css", "ledger": "ledger.css", "arch": "arch.css", "proof": "proofchart.css"}
# hc5 (integrate): Home §02 draws Platform's plate (still), not the explorer, and no longer starts arch.js; it still links
# arch.css (scoped to the explorer: styles nothing on Home), because dropping that sheet cost Lighthouse's simulated mobile
# FCP one round trip (96 -> 95 on 3 of 3 runs, the observed paint earlier): keep it until a change holds the score.
# hc11 (integrate): §02 left Home, so the sheet styles nothing there at all; dropped with this entry and measured again
# (Home mobile, interleaved, 3 runs each on the same tree): FCP 1,814 -> 1,958 ms and 96 -> 95 on 3 of 3, so it stays
# 15 Dec 2026: the overture's sheet left with the overture (the security section is styled in home.css)
INSTRUMENT_PAGES = {"index.html": ["swarm", "ledger", "arch", "proof"], "platform.html": ["swarm", "arch"],
                    "evidence.html": ["proof"], "trust.html": ["ledger"]}
# a page's room (17 Dec 2026): one more sheet of its own, linked last, after the group's (its rules are scoped to that page)
ROOM_CSS = {}
ROOM_CSS["platform.html"] = ["room-arch.css"]
ROOM_CSS["lifecycles.html"] = ["room-lifecycles.css"]
ROOM_CSS["trust.html"] = ["room-trust.css"]   # at the Council's doors, and the ledger's tablets (assets/js/room-trust.js, trust.js)
ROOM_CSS["evidence.html"] = ["room-proof.css"]   # the evidence room (assets/js/room-proof.js)
ROOM_CSS["company.html"] = ["room-company.css"]   # the building from outside (assets/js/room-company.js)
ROOM_CSS["access.html"] = ["room-company.css"]    # the door beside the form (the 404 has no group: its sheet is checked on its own)
INSTRUMENT_BUDGET = 8500   # gzip -9 bytes per instrument sheet (the largest, arch.css, is 7,558 at the split)
REGION_CSS = ["assets/css/site.css"] + [f"assets/css/{f}" for f in INSTRUMENT_CSS.values()]
def region_text():
    return "\n".join((ROOT / rel).read_text(encoding="utf-8") for rel in REGION_CSS if (ROOT / rel).is_file())
PAGE_JS_BUDGET = 8000      # gzip -9 bytes per page-only script (access.js, company.js, any new one)
# a page-only script that is its page's one drawing and needs more than the common budget, by name, with its own limit
# (its size when it was let in + ~10%). boundary.js is Home's security drawing: one canvas, five steps, the simulation
# and its words; 9,211 B on 15 Dec 2026 as the page was finished (8,578 B at its first measure that day). It is not a
# shared instrument (no other page loads it), so it is not in SHARED_JS.
# world.js is Home's night room (16 Dec 2026): the whole three.js scene, its camera path and the words it places, asked
# for by home.js only after the page's load; 26,259 B as the page went out. No other page loads it.
# 21 Dec 2026: 34,044 B. The agents became figures, the Council's doors open and shut, the record's tablets are written
# from the page's own chain, and the story closes on the whole building; its light maps lost 127 KB on a desktop in the same change
# (the bakes are clean now), so the room as a whole is lighter to load than before.
PAGE_JS_OWN = {"boundary.js": 10100, "world.js": 35500}
# The rooms of 17 Dec 2026, one line each (the integrator's form: a new room adds its own line and nothing else).
# room-arch.js is Security Architecture's room: the building in section, a three.js scene with its camera line and its
# link to the explorer, asked for by room-arch-load.js only after the page's load; 21,1xx B at its first measure.
# Round 2 (17 Dec, afternoon) added the named index, Replay and the per-station light: 24,081 B; the room's whole
# payload fell by 124 KB in the same round (the finer light map is 416 KB, was 540 KB).
# 22 Dec: the first screen's names, its two drawn proposals and the fit to the page's box, less the record's shaft, Replay
# and the big numbers: 26,270 B, and 51 KB less light map (365 KB, was 416).
PAGE_JS_OWN["room-arch.js"] = 27900
# room-lifecycles.js is the Lifecycles room (17 Dec 2026): the whole three.js scene of the works, its camera path and the
# words it places, asked for by room-lifecycles-load.js only after the page's load; 23,100 B at round 1's hand-in. No other page loads it.
# Round 2 (17 Dec, afternoon): 25,200 B. What was added is the one-story logic (the words, the lit gate, the rail and the
# label follow one number), six actions on the line in place of three, and the hand-over to the desk; still under the Home's.
# 22 Dec 2026: 26,600 B. One order (its sheet, drawn and ticked gate by gate, its label, its entry in the ledger), the press
# of the works, and the rest at the nearer station; the queue of actions and the stopped one left with it.
PAGE_JS_OWN["room-lifecycles.js"] = 27500
# room-trust.js is Trust's first screen, at the Council's doors (22 Dec 2026, in place of the chamber and its ring): the
# scene, the two paths, the record's tablets, the develop pass; asked for by trust.js only after the page's load. 17,780 B
# (the chamber: 21,145); its size + ~10%. The hall it stands in is the Home's own files.
PAGE_JS_OWN["room-trust.js"] = 19600
# room-proof.js is Proof's evidence room (17 Dec 2026): its whole three.js scene (the hall's own look, kept in step with
# world.js), the camera's line and the page parts it shows by station; it asks for the library only after the page's
# load. 22,773 B as round 1 handed it in; 25,365 B in round 2 (17 Dec, afternoon: the camera square to each exhibit, the
# cost station's rows); 22,599 B since 22 Dec (the wall is the chart), and the room's own files are 45 KB, were 237 KB; the
# budget is its size + ~10%, the rule world.js's entry follows. No other page loads it.
PAGE_JS_OWN["room-proof.js"] = 24900
# room-kit.js is what the rooms of Company, Request access and the 404 share (22 Dec 2026: one script drew all three
# before, 23,900 B, and each page loaded the other two's scenes): the renderer, the wet floor, lights, baked pieces, labels,
# the film's development and the loop. Asked for after each page's load; each page's own scene (room-company.js,
# room-access.js, room-notfound.js) keeps the common budget. Its size as the pages were handed in + ~10%.
PAGE_JS_OWN["room-kit.js"] = 12000
# room-company.js is the building itself: ninety-six rooms and agents, the action's way through six of them, the story told
# in its windows, and the framing that hangs it from the words on every screen; 8,480 B as it was handed in.
PAGE_JS_OWN["room-company.js"] = 9200
# access.js is the request form and the letter it writes: 8,460 B on 22 Dec 2026 (7,862 before), when the letter stopped being
# cut to fit a mail link (a long one is copied whole) and the path, the letter and the prepared email were tied together;
# 10,480 B the same day, when a visit's request outlives a reload and a way back, and a copy the browser refuses is selected instead.
PAGE_JS_OWN["access.js"] = 11000
# room-research.js is the Research index's reading room (17 Dec 2026): the whole three.js scene, its camera and the plates'
# prints, asked for by room-research-load.js only after the page's load; no other page loads it (its size + ~10%).
PAGE_JS_OWN["room-research.js"] = 20400
SHARED_JS = {"site.js", "swarm.js", "ledger.js", "chain.js", "arch.js", "lane.js", "proof.js", "gap.js", "figure.js", "blog.js",
             "afterpaint.js"}  # v2x r3 (system): the after-paint starter, a shared module (Lifecycles now; any page may use it)
PAGE_SCRIPTS_BUDGET = 80000   # gzip -9 bytes: the scripts any one page loads (index.html's budget, for every page; Platform loads 71,451)
FIRST_WINDOW = 10 * 1460      # bytes: Lighthouse's simulated initial congestion window (hc5: Home's document must fit it)
FIRST_WINDOW_STD = 220        # bytes: serve.py's status line and standard headers (Server, Date, Content-*, Vary, Last-Modified: 209 at hc5)


def script_srcs(html):
    """the scripts a page loads: every <script src>, then the space-separated list a tag names in data-after-paint
    (home.js appends those once the first paint is on screen, in order)"""
    srcs = re.findall(r'<script\b[^>]*\ssrc="([^"]+)"', html)
    for tag in re.findall(r'<script\b[^>]*>', html):
        m = re.search(r'\sdata-after-paint="([^"]*)"', tag)
        if m: srcs += m.group(1).split()
    return srcs


def check_weight():
    """Transfer weight cannot grow unnoticed: gzip -9 of site.css within its budget and the sum of gzip -9 over the
    scripts index.html loads (<script src>) <= 80,000 bytes (73,005 on 15 Dec 2026, plus ~10%; it was 151,000 while the
    overture's story.js was one of them: 137,253 at 1a6b9fb plus 10%, the director's test list). A page's scripts are its <script src>
    tags plus the ones a tag names in data-after-paint (home.js starts those after the first paint; v2x, 30 Oct). hc5:
    Home's first response (gzip-6 body + headers) fits Lighthouse's first TCP window, 14,600 B."""
    import gzip
    gz = lambda rel: len(gzip.compress((ROOT / rel).read_bytes(), 9))
    css = gz("assets/css/site.css")
    if css > WEIGHT["assets/css/site.css"]: fail("assets/css/site.css", f"weight: gzip {css:,} bytes; budget {WEIGHT['assets/css/site.css']:,} (the r2 split's size + ~10%)")
    for f in INSTRUMENT_CSS.values():
        if not (ROOT / "assets/css" / f).is_file(): fail(f"assets/css/{f}", "weight: the instrument sheet is missing"); continue
        n = gz(f"assets/css/{f}")
        if n > INSTRUMENT_BUDGET: fail(f"assets/css/{f}", f"weight: gzip {n:,} bytes; budget {INSTRUMENT_BUDGET:,} per instrument sheet")
    for rel in pages:  # render-blocking CSS per page: every stylesheet it links
        h = (ROOT / rel).read_text(encoding="utf-8"); base = Path(rel).parent
        files = [((ROOT / u.lstrip("/")) if u.startswith("/") else (ROOT / base / u)).resolve() for u in re.findall(r'<link rel="stylesheet" href="([^"]+)">', h)]
        n = sum(len(gzip.compress(f.read_bytes(), 9)) for f in files if f.is_file())
        if n > PAGE_CSS_BUDGET: fail(rel, f"weight: its {len(files)} stylesheets are {n:,} bytes gzipped; budget {PAGE_CSS_BUDGET:,} per page")
    s = (ROOT / "index.html").read_text(encoding="utf-8")
    srcs = [u.split("?")[0].lstrip("/") for u in script_srcs(s)]
    missing = [u for u in srcs if not (ROOT / u).is_file()]
    if missing: fail("index.html", "weight: scripts not found:", missing)
    js = {u: gz(u) for u in srcs if (ROOT / u).is_file()}
    total = sum(js.values())
    if total > WEIGHT["index.html scripts"]:
        fail("index.html", f"weight: its {len(js)} scripts are {total:,} bytes gzipped; budget {WEIGHT['index.html scripts']:,} (73,005 on 15 Dec 2026 + ~10%):",
             ", ".join(f"{Path(u).name} {n:,}" for u, n in sorted(js.items(), key=lambda kv: -kv[1])))
    for rel in GROUP_CSS:
        if not (ROOT / rel).is_file(): fail(rel, "weight: the page group's stylesheet is missing")
    for f in sorted((ROOT / "assets/css").glob("*.css")):  # every stylesheet but site.css, a group's or a new one (tests pass, 30 Oct)
        if f.name == "site.css": continue
        n = gz(f"assets/css/{f.name}")
        if n > GROUP_CSS_BUDGET: fail(f"assets/css/{f.name}", f"weight: gzip {n:,} bytes; budget {GROUP_CSS_BUDGET:,} per page group stylesheet")
    for f in sorted((ROOT / "assets/js").glob("*.js")):
        if f.name in SHARED_JS: continue
        n = gz(f"assets/js/{f.name}"); lim = PAGE_JS_OWN.get(f.name, PAGE_JS_BUDGET)
        if n > lim: fail(f"assets/js/{f.name}", f"weight: gzip {n:,} bytes; budget {lim:,} " + ("(its own entry in PAGE_JS_OWN)" if f.name in PAGE_JS_OWN else "per page-only script"))
    for name in PAGE_JS_OWN:  # an entry outlives its script: the room it kept open must not pass to another file unseen
        if not (ROOT / "assets/js" / name).is_file() or name in SHARED_JS: fail(f"assets/js/{name}", "weight: PAGE_JS_OWN names a script that is gone (or is now shared): drop its entry")
    for rel in pages:
        h = (ROOT / rel).read_text(encoding="utf-8")
        base = Path(rel).parent
        srcs = [u.split("?")[0] for u in script_srcs(h)]
        files = [((ROOT / u.lstrip("/")) if u.startswith("/") else (ROOT / base / u)).resolve() for u in srcs]
        gone = [str(f) for f in files if not f.is_file()]
        if gone: fail(rel, "weight: scripts not found:", gone); continue
        total = sum(len(gzip.compress(f.read_bytes(), 9)) for f in files)
        if total > PAGE_SCRIPTS_BUDGET: fail(rel, f"weight: its {len(files)} scripts are {total:,} bytes gzipped; budget {PAGE_SCRIPTS_BUDGET:,} per page")
    # hc5 (integrate, on home's proposal): Home's document fits the first TCP window Lighthouse's simulated mobile run
    # models (10 segments of 1,460 B); past it the first paint pays one more round trip (home hc5: FCP 1.81 -> 1.96 s,
    # performance 96 -> 95 on every run). The response as serve.py sends it: the body gzipped at level 6, the global
    # headers of staticwebapp.config.json, and the status line and eight standard headers (209 B measured at hc5). Azure
    # sends Brotli (smaller), so the rule is conservative.
    try:
        hdr = sum(len(k) + len(v) + 4 for k, v in json.loads((ROOT / "staticwebapp.config.json").read_text(encoding="utf-8")).get("globalHeaders", {}).items())
    except (OSError, ValueError):
        hdr = 0  # the config's own check reports it
    body = len(gzip.compress((ROOT / "index.html").read_bytes(), 6))
    if body + hdr + FIRST_WINDOW_STD > FIRST_WINDOW:
        fail("index.html", f"weight: the first response is {body + hdr + FIRST_WINDOW_STD:,} B (gzip-6 body {body:,} + headers {hdr + FIRST_WINDOW_STD:,}); "
             f"Lighthouse's first TCP window is {FIRST_WINDOW:,} B: past it Home's first paint pays a round trip (move weight out of the document)")


def check_security_drawing():
    """Home's night room (section#world[data-world], 16 Dec 2026) is whole without its script and says what it is.
    world.js draws the room on one canvas and moves the camera through five stations; without JavaScript or WebGL the
    reader gets the markup as it stands, so the markup must be complete: five steps (ol.nw-beats > li), numbered 01 to
    05 in order, each with a title (h3) and a sentence (p.nw-p), none carrying `hidden`; every still picture in the
    section (img.nw-still) is a file that exists and has its size in the markup (no layout shift); under the steps the
    layers in words (p.nw-layers: the scene's text alternative, all eight layers and the boundary). The claims rule:
    the room is a schematic (its counts and timings are its own, not measurements), so the section's foot keeps the
    word "Schematic" (span.nw-sch, in text every reader gets). No dead control: the pause button ships `hidden`
    (world.js shows it when it runs). And home.js asks for assets/js/world.js, a file that exists."""
    rel = "index.html"
    s = (ROOT / rel).read_text(encoding="utf-8")
    m = re.search(r'<section\b[^>]*\sid="world"[^>]*>', s)
    if not m or "data-world" not in m[0]: fail(rel, "security_drawing: no section#world[data-world] (what home.js looks for)"); return
    sec = s[m.start():]
    ol = re.search(r'<ol class="nw-beats"[^>]*>(.*?)\n\s*</ol>', sec, re.S)
    if not ol: fail(rel, "security_drawing: no ol.nw-beats (the five steps)"); return
    steps = re.findall(r'<li([^>]*)><p class="nw-n"[^>]*><b>(\d\d)</b>.*?</p><h3>(.*?)</h3><p class="nw-p">(.*?)</p>', ol[1], re.S)
    if len(steps) != 5: fail(rel, f"security_drawing: {len(steps)} steps in ol.nw-beats; the section tells five")
    for k, (attrs, num, title, body) in enumerate(steps, 1):
        if num != f"{k:02d}": fail(rel, f"security_drawing: step {k} is numbered {num}")
        if len(plain(title)) < 8 or len(plain(body)) < 30: fail(rel, f"security_drawing: step {k} has no title or no sentence:", plain(title), "/", plain(body)[:60])
        if re.search(r"\shidden(?=[\s=>]|$)", attrs): fail(rel, f"security_drawing: step {k} is hidden in the markup (the page without the script must show all five)")
    stills = re.findall(r'<img class="nw-still"[^>]*>', ol[1])
    if len(stills) < 4: fail(rel, f"security_drawing: {len(stills)} still pictures in the steps (img.nw-still); the page without the script shows the room in stills")
    for tag in stills:
        src = re.search(r'\ssrc="([^"]+)"', tag)
        if not src or not (ROOT / src[1]).is_file(): fail(rel, f"security_drawing: a still picture is missing ({src[1] if src else 'no src'})")
        elif not re.search(r'\swidth="\d+"', tag) or not re.search(r'\sheight="\d+"', tag): fail(rel, f"security_drawing: {src[1]} has no width/height (the step would shift when it loads)")
    lay = re.search(r'<p class="nw-layers"[^>]*>(.*?)</p>', sec, re.S)
    words = plain(lay[1]).lower() if lay else ""
    gone = [n for n in ("signal intelligence", "model layer", "domain-specific agents", "execution council", "boundary", "routing layer", "execution layer", "mcp server", "authentication layer") if n not in words]
    if gone: fail(rel, f"security_drawing: the scene's text alternative (p.nw-layers) does not name {gone}")
    foot = re.search(r'<div class="nw-foot">(.*?)</div>', sec, re.S)
    if not foot or not re.search(r'<span class="nw-sch">[^<]*Schematic', foot[1]): fail(rel, "security_drawing: the section's foot does not say 'Schematic' (span.nw-sch: the room's counts and timings are its own, not measurements)")
    btn = re.search(r'<button class="nw-motion"[^>]*>', foot[1] if foot else "")
    if not btn: fail(rel, "security_drawing: no pause control (button.nw-motion) in the section's foot (a moving picture needs one: WCAG 2.2.2)")
    elif not re.search(r"\shidden(?=[\s>])", btn[0]): fail(rel, "security_drawing: the pause control does not ship `hidden` (a dead button without JavaScript)")
    if not re.search(r'<canvas class="nw-cv"', sec): fail(rel, "security_drawing: no canvas.nw-cv (what world.js draws on)")
    if not (ROOT / "assets/js/world.js").is_file(): fail("assets/js/world.js", "security_drawing: missing")
    if "'assets/js/world.js'" not in (ROOT / "assets/js/home.js").read_text(encoding="utf-8"): fail("assets/js/home.js", "security_drawing: home.js does not ask for assets/js/world.js")


COST_DEFS = ["working capital", "credit exposure", "routing, reconciliation", "oversight, operations"]
# each named cost: what it is, its weight the traditional way, what the agentic stack keeps (22 Dec 2026)
COST_ROWS = [("Cost of carry", "Interest on working capital", 45, 0), ("Counterparty risk", "Settlement & credit exposure", 37, 0),
             ("Technology", "Infrastructure, routing, reconciliation", 10, 3.3), ("Management", "Research, oversight, operations", 8, 4)]
COST_SUM = "In this illustrative model 100 falls to 7.3; our 90% is that fall, rounded down."

def check_cost_definitions():
    """Production's definitions of the four cost components are back on both pages that draw the cost figure (D1, PF-R2-1):
    the visible text (no JavaScript needed) of index.html and evidence.html each contains 'working capital', 'credit
    exposure', 'routing, reconciliation' and 'oversight, operations' (case-insensitive).
    22 Dec 2026: and each named row carries its own definition and its own two weights (COST_ROWS), the ones the two bars are
    drawn from, matched by the row's swatch: two rows' pairs cannot trade places. Beside the totals one sentence adds them
    up (COST_SUM), and it is what the weights add up to; Home's headline figure is that fall rounded down to a ten."""
    plain = lambda t: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", "", t))).strip()
    base, kept = sum(r[2] for r in COST_ROWS), round(sum(r[3] for r in COST_ROWS), 1)
    if f"{base} falls to {kept:g};" not in COST_SUM or f"our {int((base - kept) // 10) * 10}% " not in COST_SUM: fail("tools/check_static.py", f"cost_definitions: the sentence does not say what the weights add up to ({base} to {kept:g})")
    for rel in ("index.html", "evidence.html"):
        src = (ROOT / rel).read_text(encoding="utf-8"); fig = src[src.find("<figure class=\"cost\""):]; fig = fig[:fig.find("</figure>")]
        rows = re.findall(r"<div data-scene><dt><i style=\"--c:(var\([\w-]+\))\"></i>(.*?)</dt><dd>(.*?)<b>(.*?)</b></dd></div>", fig)
        bars = [re.findall(r"<i (?:class=\"(cost-gone)\" )?style=\"--w:([\d.]+)%(?:;--s:([\d.]+)%)?(?:;--c:(var\([\w-]+\)))?\"", b) for b in re.findall(r"<div class=\"cost-bar\">(.*?)</div>", fig, re.S)]
        said = [(plain(n), plain(d), plain(p)) for _, n, d, p in rows]
        want = [(n, d, f"{a:g} \u2192 {k:g}") for n, d, a, k in COST_ROWS]
        if said != want: fail(rel, f"cost_definitions: the four costs read {ascii(said)}; each named cost has its own two weights: {ascii(want)}"); continue
        if len(bars) != 2: fail(rel, f"cost_definitions: {len(bars)} cost bars (two)"); continue
        was, now = {c: float(w) for _, w, _, c in bars[0]}, {c: (float(w), float(s or 0)) for g, w, s, c in bars[1] if not g}
        gone = sum(float(w) for g, w, _, _ in bars[1] if g)
        for (c, *_), (n, _, a, k) in zip(rows, COST_ROWS):
            if was.get(c) != a or now.get(c, (0, a)) != (k, a): fail(rel, f"cost_definitions: {n} reads {a:g} to {k:g}; the bars it is drawn from hold {was.get(c)} and {now.get(c, (0, a))} (what is kept, of what)")
        if gone != sum(a for _, _, a, k in COST_ROWS if not k): fail(rel, f"cost_definitions: the bar eliminates {gone:g} of 100")
        sums = [plain(t) for t in re.findall(r"<p class=\"cost-sum\">(.*?)</p>", src)]
        if sums != [COST_SUM]: fail(rel, f"cost_definitions: beside the two totals the page adds the rows up as {sums}; once: {COST_SUM!r}")
    for rel in ("index.html", "evidence.html"):
        t = re.sub(r"\s+", " ", visible((ROOT / rel).read_text(encoding="utf-8"))).lower()
        missing = [d for d in COST_DEFS if d not in t]
        if missing: fail(rel, f"cost_definitions: production's cost definitions missing from the visible text: {missing}")


def srgb_lum(rgb):
    c = [v / 255 for v in rgb]
    c = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def css_colour(v):
    """'#rgb' / '#rrggbb' / 'rgb(a)(r, g, b[, a])' -> (r, g, b, a); None for anything else"""
    m = re.fullmatch(r"#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})", v.strip())
    if m:
        h = m[1] if len(m[1]) == 6 else "".join(ch * 2 for ch in m[1])
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), 1.0)
    m = re.fullmatch(r"rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*(?:,\s*([\d.]+%?)\s*)?\)", v.strip())
    if m:
        a = 1.0 if m[4] is None else (float(m[4][:-1]) / 100 if m[4].endswith("%") else float(m[4]))
        return (float(m[1]), float(m[2]), float(m[3]), a)
    return None


def check_cost_gone_contrast():
    """hc18 (integrate; the director's HC18 4.1, done by system): the cost index's eliminated blocks carry the section's
    message ("two costs go to zero"; Proof §02's 82 dashed blocks, `.cost-blk .is-gone`, and the eliminated share of the
    flat bar on Home §03 and Proof §02, `.cost-bar > .cost-gone`). Outside forced colours (there CanvasText draws them),
    every rule in proofchart.css whose last compound names .is-gone or .cost-gone and sets a border colour must reach
    3:1 against the figures' ground (--paper), composited (WCAG 1.4.11, meaningful graphics; hc17's .34 ink was 2.17:1);
    each class must have such a rule (a stroke that goes away fails too). A var() colour resolves through site.css."""
    site = (ROOT / "assets/css/site.css").read_text(encoding="utf-8")
    tok = dict(re.findall(r"(--[\w-]+)\s*:\s*([^;]+);", re.sub(r"/\*.*?\*/", "", site, flags=re.S)))
    def resolve(v, depth=0):
        m = re.fullmatch(r"var\((--[\w-]+)(?:,\s*(.+))?\)", v.strip())
        if not m or depth > 4: return v.strip()
        return resolve(tok.get(m[1], m[2] or ""), depth + 1)
    paper = css_colour(resolve("var(--paper)"))
    if not paper: fail("assets/css/site.css", "cost_gone_contrast: --paper is not a plain colour"); return
    rel = "assets/css/proofchart.css"
    css = (ROOT / rel).read_text(encoding="utf-8")
    plain = re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m[0]), css, flags=re.S)
    seen = {".is-gone": 0, ".cost-gone": 0}
    for sel, ats, line in css_style_rules(css):
        if any("forced-colors" in a or a.startswith("@media print") for a in ats): continue
        lasts = [compounds(s)[-1] for s in split_top(sel, ",")[0] if compounds(s)]
        names = [k for k in seen if any(re.search(re.escape(k) + r"(?![\w-])", c) for c in lasts)]
        if not names: continue
        start = sum(len(l) + 1 for l in plain.split("\n")[:line - 1])
        body = plain[plain.index("{", plain.index(sel, start)) + 1:]
        body = body[:body.index("}")]
        for prop, val in re.findall(r"(?:^|;)\s*(border(?:-color)?)\s*:\s*([^;]+)", body):
            cols = [c for c in (css_colour(resolve(x)) for x in re.findall(r"rgba?\([^)]*\)|#[0-9a-fA-F]{3,6}\b|var\([^)]*\)", val)) if c]
            if not cols: continue
            r, g, bl, a = cols[0]
            mix = [a * x + (1 - a) * y for x, y in zip((r, g, bl), paper[:3])]
            lo, hi = sorted((srgb_lum(mix), srgb_lum(paper[:3])))
            ratio = (hi + 0.05) / (lo + 0.05)
            for k in names: seen[k] += 1
            if ratio < 3: fail(rel, f"cost_gone_contrast: l.{line} `{sel.strip()}` {prop} draws the eliminated blocks at {ratio:.2f}:1 on --paper (3:1 needed)")
    for k, n in seen.items():
        if not n: fail(rel, f"cost_gone_contrast: no rule outside forced colours gives `{k}` a border colour (the eliminated blocks' stroke)")


def chapter_by_id(s, cid):
    """the markup of the chapter <section id=cid>, up to the next numbered chapter or the closing band (or '')."""
    m = re.search(r'<section\b[^>]*\sid="%s"[^>]*>' % re.escape(cid), s)
    if not m: return ""
    nxt = re.search(r'<section\b[^>]*(?:\sdata-n="\d\d"|class="cta-band)', s[m.end():])
    return s[m.start():m.end() + (nxt.start() if nxt else len(s) - m.end())]


def check_platform04():
    """Platform's execution-pipeline chapter agrees with its h2 'Every action passes three gates.' (D3): no tag or drawing
    label in the chapter reads 'Gate 05' (or 'Gate 06'); the tags say 'In 05 · Execute' / 'In 06 · Settle' (LC-R2-1).
    The chapter was §04 until the owner's-eye fix of 1 Nov took §02 'One boundary' off the page and the chapters were
    renumbered (it is §03 now): it is found by its id, #pipeline, so a renumbering cannot point the check elsewhere."""
    s = (ROOT / "platform.html").read_text(encoding="utf-8")
    sec = chapter_by_id(s, "pipeline")
    if not sec: fail("platform.html", "platform04: no execution-pipeline chapter (section#pipeline)"); return
    if "three" not in H.unescape(re.sub(r"<[^>]+>", " ", sec)).lower(): fail("platform.html", "platform04: #pipeline no longer says three gates (its h2); re-read D3 before changing this check")
    hits = sorted(set(m[0] for m in re.finditer(r"(?i)\bgate\s+0[56]\b[^<]{0,14}", H.unescape(sec))))
    if hits: fail("platform.html", f"platform04: #pipeline still labels gates by number: {hits}")


NAV_RE = re.compile(r'  <header class="nav[^"]*">.*?</header>\n  <div class="nav-menu">.*?\n  </div>\n', re.S)
FOOT_RE = re.compile(r'  <footer class="footer">.*?</footer>\n', re.S)
def chrome_norm(s, rel):
    """the chrome as index.html would write it for this page: no current-page marks, no 'nav--solid' start state,
    links as written from the site root"""
    s = re.sub(r' aria-current="page"', "", s).replace('<header class="nav nav--solid">', '<header class="nav">')
    # award budgets (blog): the blog's chrome states its section mark, Research's aria-current="true" (site.js set it at
    # start); only that mark on that link is not drift (integrate: a stray "true" elsewhere still is)
    if rel.startswith("blog/"): s = re.sub(r'(<a href="(?:\.\./)*research\.html") aria-current="true"', r"\1", s)
    depth = rel.count("/")
    if rel == "404.html": s = s.replace('href="/', 'href="')
    elif depth: s = s.replace('href="' + "../" * depth, 'href="')
    return s


# 17 Dec 2026: a page whose first chapters are a live room (as Home's night room) keeps that room's rules in a sheet of its
# own, named room-<page>.css and scoped to body[data-page]; it is linked after the page group's sheet (ROOM_CSS, above).


def check_chrome_sync():
    """Every page carries index.html's chrome (v2x, 30 Oct): the bar, the menu sheet and the footer, identical apart
    from the current-page marks, the paper pages' 'nav--solid' start and the link prefix. The six other hand-written
    pages keep hand copies and the generators copy index.html: a page whose chrome drifts fails here. Each page also
    names itself in <body data-page> and loads its page group's stylesheet right after site.css.
    15 Dec 2026: Home opens on paper now, so index.html itself starts `nav nav--solid` (the generators write `nav` for
    their dark-start pages). The start state is checked on every page: a page that opens dark (<body
    data-nav="dark-start">) starts `<header class="nav">` (paper text over its dark first band), every other page
    `<header class="nav nav--solid">` (ink on a paper ground). The wrong one is a bar that cannot be read until site.js
    runs, and never without JavaScript (.nav alone is paper text with no ground)."""
    idx = (ROOT / "index.html").read_text(encoding="utf-8")
    n0, f0 = NAV_RE.search(idx), FOOT_RE.search(idx)
    if not n0 or not f0: fail("index.html", "chrome_sync: no nav/menu or footer block in index.html"); return
    want = {"index.html": "home", "platform.html": "platform", "lifecycles.html": "platform", "evidence.html": "proof",
            "trust.html": "proof", "company.html": "company", "access.html": "company", "research.html": "research"}
    for rel in pages:
        if rel == "insights.html": continue
        s = (ROOT / rel).read_text(encoding="utf-8")
        n, f = NAV_RE.search(s), FOOT_RE.search(s)
        if not n or chrome_norm(n.group(0), rel) != chrome_norm(n0.group(0), "index.html"): fail(rel, "chrome_sync: the nav or menu sheet differs from index.html's")
        if not f or chrome_norm(f.group(0), rel) != chrome_norm(f0.group(0), "index.html"): fail(rel, "chrome_sync: the footer differs from index.html's")
        if not re.search(r'<body\b[^>]*\sdata-page="[\w-]+"', s): fail(rel, "chrome_sync: <body> has no data-page")
        start = (re.search(r'<header class="(nav[^"]*)">', s) or [None, None])[1]
        opens_dark = bool(re.search(r'<body\b[^>]*\sdata-nav="dark-start"', s))
        if start != ("nav" if opens_dark else "nav nav--solid"):
            fail(rel, f"chrome_sync: the bar starts as class={start!r} on a page that opens {'dark' if opens_dark else 'on paper'}; want {'nav' if opens_dark else 'nav nav--solid'!r} (readable at the first paint and without JavaScript)")
        g = want.get(rel) or ("research" if rel.startswith("research/") else "blog" if rel.startswith("blog/") else None)
        if g:
            names = [Path(x).name for x in re.findall(r'<link rel="stylesheet" href="([^"]+)">', s)]
            inst = [INSTRUMENT_CSS[k] for k in INSTRUMENT_PAGES.get(rel, [])]
            room = ROOM_CSS.get(rel, [])   # a page that is a room of its own links that room's sheet last, after its group's
            # rooms (17 Dec 2026): the Research and Blog pages link the reading room's sheet last (room-research.css: the
            # index's live room, the still at the head of a note, a post and the blog index); the rule is the same, one sheet longer
            if not room and g in ("research", "blog") and (rel == "research.html" or rel.startswith(("research/", "blog/"))): room = ["room-research.css"]
            if names != ["site.css", *inst, f"{g}.css", *room]: fail(rel, f"chrome_sync: stylesheets {names}; want site.css, " + "".join(x + ", " for x in inst) + f"then {g}.css" + "".join(", then " + x for x in room))


# ---- v2x tests pass (30 Oct): contracts that had no check at all (STUDY 7.3.23, contracts §1.32), bought back where cheap
# The security headers, verbatim (contracts §1.12): build_blog.py writes them into staticwebapp.config.json; Azure and
# tools/serve.py send them. A change to the policy is a decision, so it changes here too.
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; style-src-attr 'unsafe-inline'; font-src 'self'; img-src 'self' data:; media-src 'self'; "
       "connect-src 'self'; manifest-src 'self'; base-uri 'self'; form-action 'none'; frame-src https://www.youtube-nocookie.com; frame-ancestors 'none'; object-src 'none'; "
       "upgrade-insecure-requests")
HEADERS = {
    "Content-Security-Policy": CSP,
    "Permissions-Policy": "accelerometer=(), browsing-topics=(), camera=(), display-capture=(), geolocation=(), gyroscope=(), hid=(), "
                          "magnetometer=(), microphone=(), midi=(), payment=(), serial=(), usb=(), xr-spatial-tracking=()",
    "X-Frame-Options": "DENY", "Referrer-Policy": "same-origin", "X-Content-Type-Options": "nosniff",
    "Strict-Transport-Security": "max-age=31536000",  # a2 (system's decision): no includeSubDomains, no preload
    "Speculation-Rules": '"/speculation.specrules"',
}
CACHE_ROUTES = [  # (route, Cache-Control), in order: the first match wins on Azure (contracts §1.13)
    ("/assets/fonts/*", "public, max-age=2592000, stale-while-revalidate=86400"),
    ("/assets/video/*", "public, max-age=2592000, stale-while-revalidate=86400"),
    ("/assets/img/blog/*", "public, max-age=2592000, stale-while-revalidate=86400"),
    ("/assets/img/team/*", "public, max-age=86400, stale-while-revalidate=604800"),
    ("/assets/img/og/*", "public, max-age=604800, stale-while-revalidate=86400"),
    ("/assets/img/*", "public, max-age=604800, stale-while-revalidate=86400"),
]
MIME = {".webmanifest": "application/manifest+json", ".specrules": "application/speculationrules+json", ".mp4": "video/mp4"}


def check_headers():
    """staticwebapp.config.json carries the site's security headers exactly (the CSP verbatim, Permissions-Policy all off,
    X-Frame-Options, Referrer-Policy, nosniff, Speculation-Rules), the cache routes in order, the two MIME types and the
    404 rewrite; speculation.specrules prefetches same-origin pages only, at 'moderate', never prerenders, and skips
    feeds, images, the manifest and in-page/new-tab/nofollow links (contracts §1.12-1.13: no check asserted them)."""
    try: cfg = json.loads((ROOT / "staticwebapp.config.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e: fail("staticwebapp.config.json", "headers: does not parse:", e); return
    got = cfg.get("globalHeaders") or {}
    for k, v in HEADERS.items():
        if got.get(k) != v: fail("staticwebapp.config.json", f"headers: {k} is {got.get(k)!r}; want {v!r}")
    extra = sorted(set(got) - set(HEADERS))
    if extra: fail("staticwebapp.config.json", "headers: global headers this check does not know (add them here if intended):", extra)
    if "'unsafe-inline'" in CSP.replace("style-src-attr 'unsafe-inline'", "") or "unsafe-eval" in got.get("Content-Security-Policy", ""):
        fail("headers: the policy allows inline scripts or eval")
    cache = [(r["route"], (r.get("headers") or {}).get("Cache-Control")) for r in cfg.get("routes", []) if "redirect" not in r]
    if cache != CACHE_ROUTES: fail("staticwebapp.config.json", "headers: cache routes", cache, "; want", CACHE_ROUTES)
    if cfg.get("mimeTypes") != MIME: fail("staticwebapp.config.json", "headers: mimeTypes", cfg.get("mimeTypes"))
    if cfg.get("responseOverrides") != {"404": {"rewrite": "/404.html", "statusCode": 404}}:
        fail("staticwebapp.config.json", "headers: responseOverrides must rewrite 404 to /404.html with status 404:", cfg.get("responseOverrides"))
    try: spec = json.loads((ROOT / "speculation.specrules").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e: fail("speculation.specrules", "headers: does not parse:", e); return
    if set(spec) != {"prefetch"}: fail("speculation.specrules", "headers: prefetch only (no prerender):", sorted(spec))
    rules = spec.get("prefetch") or [{}]
    flat = json.dumps(rules)
    if len(rules) != 1 or rules[0].get("eagerness") != "moderate" or '"href_matches": "/*"' not in flat:
        fail("speculation.specrules", "headers: one same-origin '/*' rule at eagerness 'moderate' expected:", flat[:160])
    for skip in ("/*.xml", "/*.jpg", "/*.png", "/*.webp", "/*.ico", "/*.webmanifest", "/*.specrules", "[href^='#']", "[target=_blank]", "[rel~=nofollow]"):
        if skip not in flat: fail("speculation.specrules", f"headers: the prefetch rule no longer excludes {skip}")


def check_csp_markup():
    """Nothing on a page needs what the CSP forbids (contracts §1.12; violations only showed up as console errors on the
    pages a browser check happened to open): no executable inline <script> (inline application/json and ld+json data are
    fine), no <style> element, no on*= handler, no javascript: URL, no iframe/object/embed/audio/video, no script,
    stylesheet, font, image or preload from another origin; no eval or new Function in the site's scripts."""
    for rel in pages:
        s = (ROOT / rel).read_text(encoding="utf-8")
        for tag in re.findall(r"<script\b[^>]*>", s):
            typ = (re.search(r'\stype="([^"]*)"', tag) or [None, ""])[1]
            if "src=" not in tag and typ not in ("application/json", "application/ld+json"): fail(rel, "csp_markup: inline executable <script>:", tag[:100])
        if re.search(r"<style[\s>]", s, re.I): fail(rel, "csp_markup: a <style> element (style-src 'self' blocks it)")
        markup = re.sub(r"<script\b[^>]*>.*?</script>", "", s, flags=re.S | re.I)
        on = sorted(set(re.findall(r"<[a-z][\w-]*\b[^>]*?\s(on[a-z]+)\s*=", markup, re.I)))
        if on: fail(rel, "csp_markup: inline event handlers:", on)
        if re.search(r'(?:href|src|action)\s*=\s*"\s*javascript:', markup, re.I): fail(rel, "csp_markup: a javascript: URL")
        embeds = sorted(set(re.findall(r"<(iframe|object|embed|audio|video|frame)\b", markup, re.I)))
        if embeds: fail(rel, "csp_markup: embeds the CSP blocks:", embeds)
        for tag in re.findall(r"<(?:script|img|source|link)\b[^>]*>", s):
            if tag.startswith("<link") and not re.search(r'\srel="(?:stylesheet|preload|modulepreload|icon|apple-touch-icon|manifest)"', tag): continue
            for u in re.findall(r'\s(?:src|href|srcset)="([^"]*)"', tag):
                if re.match(r"\s*(?:https?:)?//", u): fail(rel, "csp_markup: a resource from another origin:", tag[:120])
    for f in sorted((ROOT / "assets/js").glob("*.js")):
        js = re.sub(r"(?m)^\s*//.*$", " ", re.sub(r"/\*.*?\*/", " ", f.read_text(encoding="utf-8"), flags=re.S))
        if re.search(r"(?<![\w.])eval\s*\(|\bnew\s+Function\s*\(", js): fail(f"assets/js/{f.name}", "csp_markup: eval or new Function (script-src has no 'unsafe-eval')")
    for f in sorted((ROOT / "assets/css").glob("*.css")):
        if re.search(r"""url\(\s*['"]?\s*(?:https?:)?//|@import""", f.read_text(encoding="utf-8")): fail(f"assets/css/{f.name}", "csp_markup: a url() from another origin or an @import")


# The footer (contracts §1.15-1.16; CLAUDE.md: "Legal/Reg D-style disclosures stay in every footer"). chrome_sync keeps every
# page equal to index.html; this pins what index.html (and so every page) must say.
FOOTER_COLUMNS = [
    ("Product", [("trust.html", "Safety"), ("platform.html", "Security"), ("lifecycles.html", "Governance"), ("evidence.html", "Lifecycle")]),
    ("Company", [("company.html", "About OpenEXA"), ("research.html", "Research"), ("blog/index.html", "Blog"), ("https://sentiment.openexa.com/", "Sentiment desk ↗")]),
    ("Access", [("access.html", "Request access"), ("access.html#managers", "For managers"), ("access.html#lifecycles", "Bring a lifecycle")]),
]
# the bar and the phone's menu, in the owner's order and words (23 Dec 2026), and what each page calls itself
BAR = FOOTER_COLUMNS[0][1] + [("research.html", "Research"), ("company.html", "Company")]
DISCLOSURE = (
    "Important disclosures. OpenEXA Inc. builds AI agent infrastructure. Its first lifecycle operates in regulated financial markets. "
    "Nothing on this website constitutes an offer to sell, or a solicitation of an offer to buy, any security or investment product. "
    "Any offering will be made only to accredited investors under Rule 506(c) of Regulation D and only by means of definitive offering "
    "documents, which will contain a full description of risks. "
    "Yield and performance figures describe targets and proof-of-concept results over a limited period; they are not forecasts or "
    "guarantees. Performance is market-dependent and capital is at risk. OpenEXA does not take custody of client assets; assets remain "
    "with the client's broker. Lifecycle classes beyond Lifecycle 01 describe roadmap intent. Third-party names are trademarks of their "
    "respective owners and do not endorse OpenEXA.")
plain = lambda frag: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", frag))).replace("‐", "-").replace("’", "'").strip()


def check_footer():
    """Every page but the Insights stub ends with the footer: the three columns and their links in order (Product, Company
    with the Sentiment desk link to https://sentiment.openexa.com/ rel=noopener, Access with the two Access paths), the
    legal text verbatim in the one #disclosures element (the anchor 'See the disclosures.' lands on), and the company
    line '© YEAR OpenEXA Inc. · Seattle, WA' (contracts §1.15-1.16; no check covered any of it)."""
    for rel in pages:
        if rel == "insights.html": continue
        s = (ROOT / rel).read_text(encoding="utf-8")
        m = FOOT_RE.search(s)
        if not m: fail(rel, "footer: no <footer class=\"footer\">"); continue
        f = chrome_norm(m.group(0), rel)
        cols = re.findall(r"<div><h2>([^<]*)</h2><ul>(.*?)</ul></div>", f, re.S)
        got = [(plain(h), [(H.unescape(a), plain(t)) for a, t in re.findall(r'<a href="([^"]*)"[^>]*>(.*?)</a>', ul, re.S)]) for h, ul in cols]
        if got != FOOTER_COLUMNS: fail(rel, "footer: the link columns differ from the contract:", got)
        head = chrome_norm(s[:m.start()], rel)
        for name, pat in (("bar", r'<nav class="nav-links"[^>]*>(.*?)</nav>'), ("menu", r'<ol class="nav-sheet-links">(.*?)</ol>')):
            g = re.search(pat, head, re.S); links = [(H.unescape(a), plain(t)) for a, t in re.findall(r'<a href="([^"]*)"[^>]*>(.*?)</a>', g.group(1), re.S)] if g else None
            if links != BAR: fail(rel, f"bar: the {name}'s pages differ from the contract:", links)
        if rel in dict(FOOTER_COLUMNS[0][1]):
            own = dict(FOOTER_COLUMNS[0][1])[rel]; crumb = re.search(r'"position":2,"name":"([^"]*)"', s)
            if not re.search(rf"<title>{own} — OpenEXA", s) or not crumb or crumb.group(1) != own: fail(rel, f"bar: the page is named {own} in the bar, but not in its title or its breadcrumb ({crumb and crumb.group(1)})")
        if not re.search(r'<a href="https://sentiment\.openexa\.com/" rel="noopener">', f): fail(rel, "footer: the Sentiment desk link lost rel=noopener")
        n_disc = s.count('id="disclosures"')
        if n_disc != 1: fail(rel, f'footer: {n_disc} elements carry id="disclosures"; want 1')
        d = re.search(r'<div class="disc" id="disclosures">(.*?)</div>', f, re.S)
        if not d or plain(d.group(1)) != DISCLOSURE: fail(rel, "footer: the legal text in #disclosures is not the disclosure, verbatim:", plain(d.group(1))[:120] if d else "(missing)")
        if not re.search(r"© \d{4} OpenEXA Inc\. · Seattle, WA<", f): fail(rel, "footer: no '© YEAR OpenEXA Inc. · Seattle, WA' line")


DATA_PAGE = {"index.html": "home", "platform.html": "platform", "lifecycles.html": "lifecycles", "evidence.html": "proof", "trust.html": "trust",
             "company.html": "company", "access.html": "access", "research.html": "research", "blog/index.html": "blog", "404.html": "404"}


def check_landmarks():
    """Every page but the Insights stub starts its <body> with the skip link '<a class="skip" href="#main">Skip to
    content</a>' and has exactly one <main>, which is main#main (contracts §1.22: on 49 pages, checked nowhere); <body
    data-page> names the page with SYSTEM.md's value (research notes 'note', blog posts 'post')."""
    for rel in pages:
        if rel == "insights.html": continue
        s = (ROOT / rel).read_text(encoding="utf-8")
        after = s.split("<body", 1)[-1]
        first = re.search(r"<(a|button|input|select|textarea)\b[^>]*>(?:[^<]*</a>)?", after)  # the first thing Tab reaches
        if not first or first.group(0) != '<a class="skip" href="#main">Skip to content</a>' or after.find(first.group(0)) > after.find('<header class="nav'):
            fail(rel, "landmarks: the first focusable element in <body> is not the skip link to #main (before the bar):", first.group(0)[:80] if first else None)
        mains = re.findall(r"<main\b[^>]*>", s)
        if mains != ['<main id="main">'] and not (len(mains) == 1 and re.search(r'\sid="main"', mains[0])): fail(rel, "landmarks: want exactly one <main id=\"main\">, found", mains)
        want = DATA_PAGE.get(rel) or ("note" if rel.startswith("research/") else "post" if rel.startswith("blog/") else None)
        got = (re.search(r'<body\b[^>]*\sdata-page="([^"]*)"', s) or [None, None])[1]
        if want and got != want: fail(rel, f"landmarks: <body data-page={got!r}>; SYSTEM.md names it {want!r}")


HEAD_COMMON = ['<meta charset="utf-8">', '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">',
               '<link rel="icon" type="image/svg+xml" href="assets/img/favicon.svg">']
HEAD_INDEXED = ['<link rel="alternate" type="application/atom+xml" title="OpenEXA Blog" href="/blog/feed.xml">',
                '<link rel="alternate" type="application/atom+xml" title="OpenEXA Research" href="/research/feed.xml">',
                '<link rel="apple-touch-icon" href="assets/img/apple-touch-icon.png">', '<link rel="manifest" href="site.webmanifest">']


# owner, 16 Nov: the serif italic left the site (no display italics), so no page preloads a face of its own
ITALIC_PRELOAD = []
# 17 Dec 2026: Trust's first screen is its room's still, an image the size of the window, and the room has a sheet of its
# own: seven requests ahead of the page's small start-up script (four sheets, three fonts) where the browser opens six at
# once, so the first paint could win against the script (verify_v9 disclosures: the footer's fold must exist at the
# first paint; measured 2 of 8 loads late). The page preloads the start-up script first in its head, ahead of the fonts,
# so it goes out with the first six; build_deploy gives the preload its versioned address.
ROOM_PRELOAD = {}
ROOM_PRELOAD["trust.html"] = ['<link rel="preload" href="assets/js/afterpaint.js" as="script">']

def own_preloads(rel, s):
    """the faces a page preloads beside the shared two: Home and Company the italic serif (a3: their first screen sets it),
    and since hc24 Proof, whose H1's second beat is in em ("The broker confirmed it.", the LCP text on phones; Proof
    measured CLS 0 with it, a swap without), and Platform whenever its H1 sets em/i (hc24's "Eight layers, one boundary."
    in italic cost Platform's mobile Lighthouse a point under the award pass, 94 for 95, with or without the preload: the
    integrator set it roman again, so platform.html preloads nothing of its own today);
    award budgets (blog): a post whose article sets text in em/i (blog.css a3: Instrument Serif italic), found in the CSS
    during layout and so at the end of the render chain, +300 ms on mobile FCP and LCP. Both ways: no post preloads it
    without using it."""
    return []  # 16 Nov; the rules below record what used to preload the italic
    if rel in ("index.html", "company.html"): return ITALIC_PRELOAD
    if rel in ("evidence.html", "platform.html"):  # both ways: only while the H1 sets text in em/i
        h = re.search(r"<h1\b[^>]*>(.*?)</h1>", s, re.S)
        return ITALIC_PRELOAD if h and re.search(r"<(em|i)\b[^>]*>(?:\s|<[^>]*>)*[^\s<]", h.group(1)) else []
    if rel.startswith("blog/") and rel != "blog/index.html":
        a = re.search(r'<article class="[^"]*\bblog-article\b[^"]*">(.*?)</article>', s, re.S)
        if a and re.search(r"<(em|i)\b[^>]*>(?:\s|<[^>]*>)*[^\s<]", a.group(1)): return ITALIC_PRELOAD
    return []
def check_heads():
    """The shared head (contracts §1.8, §1.32.5): every page's head has the charset, viewport and icon as index.html
    writes them, preloads exactly index.html's fonts (each a woff2 file in assets/fonts), and one theme-color, ink
    #0E1512 on pages that open dark (data-nav="dark-start") and paper #F5F2EC on the others; every indexable page also
    the two feed links, the touch icon and the manifest, a canonical URL that is its own address and an og:url equal to
    it. robots.txt points at the sitemap; the manifest parses, its colours are ink and its icons exist; favicon.ico exists."""
    head_lines = lambda s: [l.strip() for l in s.split("</head>", 1)[0].split("\n")]
    # award a3 (system): the italic serif is preloaded only where it sets the first screen (Home's eyebrow, Company's H1;
    # Lighthouse found it late on the critical path there, median of 3: Home 95 -> 96, Company 95 -> 97; hc24: Proof's H1
    # too, its second beat in em, and Platform's while its H1 sets one); award budgets:
    # and on a post whose article sets it (own_preloads); every other page preloads the two shared faces only
    want_pre = [l for l in head_lines((ROOT / "index.html").read_text(encoding="utf-8")) if l.startswith('<link rel="preload"') and l not in ITALIC_PRELOAD]
    for l in want_pre:
        href = (re.search(r'\shref="([^"]*)"', l) or [None, ""])[1]
        if not re.fullmatch(r"assets/fonts/[\w.-]+\.woff2", href) or not (ROOT / href).is_file() or 'as="font"' not in l:
            fail("index.html", "heads: a preload that is not a site font file:", l)
    for rel in pages:
        if rel == "insights.html": continue
        s = (ROOT / rel).read_text(encoding="utf-8")
        head = s.split("</head>", 1)[0]
        depth = rel.count("/")
        lines = [l.strip() for l in head.split("\n")]
        lines = [l.replace('href="/', 'href="') if rel == "404.html" and "feed.xml" not in l else l.replace('href="' + "../" * depth, 'href="') if depth else l for l in lines]
        need = HEAD_COMMON + ([] if rel in NOT_INDEXED else HEAD_INDEXED)
        missing = [l for l in need if l not in lines]
        if missing: fail(rel, "heads: missing or changed:", missing)
        preloads = [l for l in lines if l.startswith('<link rel="preload"')]
        if not want_pre or preloads != ROOM_PRELOAD.get(rel, []) + want_pre + own_preloads(rel, s): fail(rel, "heads: preloads differ from the shared fonts (and the page's own):", preloads)
        tc = re.findall(r'<meta name="theme-color" content="([^"]*)">', head)
        dark = bool(re.search(r'<body\b[^>]*\sdata-nav="dark-start"', s))
        if tc != ["#0E1512" if dark else "#F5F2EC"]: fail(rel, f"heads: theme-color {tc}; want {'#0E1512 (opens dark)' if dark else '#F5F2EC (opens on paper)'}")
        if rel in NOT_INDEXED: continue
        canon = (re.search(r'<link rel="canonical" href="([^"]+)">', head) or [None, None])[1]
        own = HOME + ("" if rel == "index.html" else rel[:-10] if rel.endswith("index.html") else rel)
        if canon != own: fail(rel, f"heads: canonical {canon!r}; the page's own address is {own!r}")
        ogu = (re.search(r'<meta property="og:url" content="([^"]+)">', head) or [None, None])[1]
        if ogu != canon: fail(rel, f"heads: og:url {ogu!r} differs from the canonical URL")
    robots = (ROOT / "robots.txt").read_text(encoding="utf-8") if (ROOT / "robots.txt").is_file() else ""
    if "Sitemap: https://www.openexa.com/sitemap.xml" not in robots or re.search(r"(?m)^Disallow:\s*/\s*$", robots): fail("robots.txt", "heads: must allow the site and name the sitemap")
    try:
        man = json.loads((ROOT / "site.webmanifest").read_text(encoding="utf-8"))
        if man.get("theme_color") != "#0E1512" or man.get("background_color") != "#0E1512" or man.get("name") != "OpenEXA": fail("site.webmanifest", "heads: name OpenEXA and ink colours expected:", {k: man.get(k) for k in ("name", "theme_color", "background_color")})
        gone = [i.get("src") for i in man.get("icons", []) if not (ROOT / str(i.get("src", ""))).is_file()]
        if not man.get("icons") or gone: fail("site.webmanifest", "heads: icons missing:", gone or "none listed")
    except (OSError, ValueError) as e: fail("site.webmanifest", "heads: does not parse:", e)
    if not (ROOT / "favicon.ico").is_file(): fail("favicon.ico", "heads: missing")



OFFSCREEN_CHROME = (".nav", "view-transition", ".is-landing", "html[data-jump", ".skip", ".film[open]")  # not inside a band (the loader left the site on 15 Dec 2026; the film's player is a dialog over the page)
# a featureless last compound ('> :not(.x)') names no element the pause can list: the children it reaches, by class
OFFSCREEN_CHILDREN = {"lt-rec": {"lt-meta", "lt-ev", "lt-sub", "lt-t"}}  # ledger.js record(): meta, ev, sub, t (and the line)


def check_offscreen_pause():
    """Every CSS animation inside a page band pauses while its band is wholly off screen (site.js toggles .is-offscreen on
    main's bands and the footer). Since award a1 the pause names the animated elements instead of `*` (the toggle then
    restyles a handful of elements, not ~1,200), so each animated selector's last compound must share a class with the
    pause list (for ::before / ::after, with that pseudo-element's list; a bare element type, with a 'class type' entry
    whose class the selector names). The chrome (nav, view transitions, landings) is outside every band."""
    sheets = REGION_CSS + GROUP_CSS + ["assets/css/notfound.css"]
    strip = lambda css: re.sub(r"/\*.*?\*/", " ", css, flags=re.S)
    site = strip((ROOT / "assets/css/site.css").read_text(encoding="utf-8"))
    pause = {"": set(), "::before": set(), "::after": set()}
    pairs = set()
    for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", site):
        if ".is-offscreen" not in m[1] or not re.search(r"animation-play-state\s*:\s*paused\s*!important", m[2]): continue
        for sel in split_top(m[1], ",")[0]:
            sel = " ".join(sel.split())
            a = re.match(r"\.is-offscreen\s*:is\((.*)\)(::before|::after)?$", sel)  # hc30r: '.is-offscreen:is(.x)::after' names a band's own pseudo-element (the close's bead)
            if not a: continue
            for arg in split_top(a[1], ",")[0]:
                cs = compounds(arg)
                if not cs: continue
                pause[a[2] or ""].update(re.findall(r"\.([\w-]+)", cs[-1]))
                if len(cs) > 1 and not re.search(r"[.#]", cs[-1]):  # 'class type' or 'class [attr]'
                    pairs.update((c, cs[-1]) for c in re.findall(r"\.([\w-]+)", " ".join(cs[:-1])))
    if not pause[""]: fail("assets/css/site.css", "offscreen_pause: no '.is-offscreen :is(...) { animation-play-state: paused !important }' rule"); return
    def lasts(sel):  # the last compound of a complex selector; an :is()/:where() last compound is opened up
        cs = compounds(sel)
        if not cs: return []
        w = re.match(r"^:(?:is|where)\(([^()]*(?:\([^()]*\)[^()]*)*)\)(::(?:before|after))?$", cs[-1])
        if w:
            pre = sel.strip()[: len(sel.strip()) - len(cs[-1])] if len(cs) > 1 else ""
            return [x for arg in split_top(w[1], ",")[0] for x in lasts(pre + arg.strip() + (w[2] or ""))]
        return [(cs, cs[-1])]
    for rel in sheets:
        if not (ROOT / rel).is_file(): continue
        css = strip((ROOT / rel).read_text(encoding="utf-8"))
        for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", css):
            pre = " ".join(m[1].split())
            if pre.startswith("@") or re.match(r"^(from|to|[\d.]+%)\b", pre): continue
            am = re.search(r"(?<![-\w])animation(?:-name)?\s*:\s*([^;]+)", m[2])
            if not am or am[1].strip().startswith("none"): continue
            # hc26r (system; platform's hc25 ask): an animation the same block puts on a scroll or view timeline (every
            # entry: none is 'auto') only moves with the scroll, so pausing it off screen saves nothing (the scene primitive)
            tl = re.search(r"animation-timeline\s*:\s*([^;]+)", m[2])
            if tl and all(v.strip() and v.strip() != "auto" for v in split_top(tl[1], ",")[0]): continue
            for sel in split_top(pre, ",")[0]:
                if any(k in sel for k in OFFSCREEN_CHROME): continue
                for cs, last in lasts(sel):
                    pe = (re.search(r"::(before|after)$", last) or [None, None])[1]
                    slot = f"::{pe}" if pe else ""
                    cls = set(re.findall(r"\.([\w-]+)", re.sub(r":not\([^)]*\)", "", last)))
                    if cls & pause[slot]: continue
                    key = re.sub(r"::?[\w-]+(\([^)]*\))?", "", last)  # 'span', '[pathLength]' ('' when featureless)
                    named = set(re.findall(r"\.([\w-]+)", " ".join(cs[:-1])))
                    if not cls and not pe and key and any(t == key and c in named for c, t in pairs): continue
                    if not cls and not pe and not key and any(c in named and kids <= pause[""] for c, kids in OFFSCREEN_CHILDREN.items()): continue
                    fail(rel, f"offscreen_pause: {sel.strip()!r} animates but site.css's .is-offscreen pause does not name it")


SUBLINE = "OpenEXA builds the infrastructure on which swarms of domain-specific AI agents run a lifecycle, from first signal to auditable record."  # owner, 12 Nov: reworded


def check_decisions():
    """The CEO's fixed lines and page-length decisions (CLAUDE.md content decisions; EVOLVE: 'The CEO's lines stay word for
    word'), which no check pinned: Home's h1 'Security by design. Agents decide. Code executes.' (owner, 3 Dec 2026; was 'Infrastructure
    for agentic lifecycles.', now the sub-line's lead 'End-to-end infrastructure for agentic lifecycles.'), its sub-line, 'An AI agentic
    company', 'Not tasks. Lifecycles.' and 'Trillions' (Lifecycles says 'Trillions' too); Company's h1 'Intelligence, put to
    work.' with 'put to work.' as its italic; never '$22 trillion' or '$22T' anywhere; Proof ends at its cost section (§03 at most)
    and Trust at its §04; no Investors page."""
    vis = {rel: plain(visible((ROOT / rel).read_text(encoding="utf-8"))).replace("’", "'") for rel in ("index.html", "company.html", "lifecycles.html")}
    for line in ("End-to-end infrastructure for agentic lifecycles.", "Whole lifecycles, not single tasks.", "Trillions"):  # owner, 2 Dec 2026: SUBLINE left Home's hero
        if line not in vis["index.html"]: fail("index.html", f"decisions: the CEO's line {line!r} is not on the page word for word")
    if "Trillions" not in vis["lifecycles.html"]: fail("lifecycles.html", "decisions: 'Trillions' is not on the page")
    for rel in ("index.html", "company.html"):  # owner, 12 Nov: the descriptor left the site ("remove this")
        if "An AI agentic company" in vis[rel]: fail(rel, "decisions: 'An AI agentic company' is back on the page (removed on 12 Nov)")
    h1 = lambda rel: (re.search(r"<h1\b[^>]*>(.*?)</h1>", (ROOT / rel).read_text(encoding="utf-8"), re.S) or [None, ""])[1]
    if plain(h1("index.html")) != "Security by design. Agents decide. Code executes.": fail(  # owner, 3 Dec 2026: three lines
        "index.html", "decisions: the h1 is not the CEO's headline:", plain(h1("index.html")))
    ch = h1("company.html")
    if plain(ch) != "Making agentic lifecycles secure from start to settlement." or not re.search(r"<em>\s*from start to settlement\.\s*</em>", ch): fail("company.html", "decisions: the h1 is not 'Making agentic lifecycles secure <em>from start to settlement.</em>' (owner, 15 Dec 2026):", ch[:100])
    for rel in pages:
        t = visible((ROOT / rel).read_text(encoding="utf-8"))
        if re.search(r"\$\s?22\s?(?:T\b|tn\b|trillion)", t, re.I): fail(rel, "decisions: '$22 trillion' / '$22T' (the CEO's word is 'Trillions')")
    # hc4 (proof, HC4 director item 1): Proof's §01 moved into its hero, so its sections are 01 Verification and 02 Cost; the
    # CEO's decision ("Proof ends at 03: no economics slider / TAM") is that nothing follows the cost index, so Proof's
    # last numbered section is #economics (and no §03 or later comes after it); Trust still ends at its §04 (no Risk factors)
    ev = (ROOT / "evidence.html").read_text(encoding="utf-8")
    secs = re.findall(r'<section\b[^>]*>.*?</section>', ev.split('<main', 1)[-1].split('</main>', 1)[0], re.S)
    numbered = [x for x in secs if re.search(r'<span class="idx">\d+</span>', x)]
    if not numbered or not re.match(r'<section\b[^>]*\sid="economics"', numbered[-1]):
        fail("evidence.html", "decisions: the page ends at its cost section (#economics; CEO: no economics slider / TAM after it); its last numbered section is", re.search(r'\sid="([^"]*)"', numbered[-1])[1] if numbered else None)
    idx = [int(x) for x in re.findall(r'<span class="idx">(\d+)</span>', ev)]
    if not idx or idx != list(range(1, len(idx) + 1)) or max(idx) > 3: fail("evidence.html", f"decisions: the sections run 01.. without a gap and never past §03 (CEO); they read {idx}")
    for rel, last in (("trust.html", 4),):
        idx = [int(x) for x in re.findall(r'<span class="idx">(\d+)</span>', (ROOT / rel).read_text(encoding="utf-8"))]
        if not idx or max(idx) != last: fail(rel, f"decisions: the page ends at its §{last:02d} (CEO); its sections run to {max(idx) if idx else 'none'}")
    if any(p for p in pages if re.search(r"(^|/)investors?\.html$", p)): fail("decisions: an Investors page exists (no Investors page, CEO)")


def check_close_globe():
    """HC24 4.2 (the director): the cropped fine-bead globe ended Home's close only; integrate hc24 pinned that markup.
    hc29 (integrate, standing in for tests; system's request, the HC29 director's item 5: "give all seven closes one
    composition"): the globe is behind every close now, drawn by the band itself, so the principle reads: site.css draws
    it with `.cta-band::before` (the fine globe, `globe-fine.svg`, set once the close reveals: a `.cta-band:has(...)`
    rule, and at once without JavaScript: a `@media (scripting: none)` rule), behind the copy (`z-index: -1` in an
    `isolation: isolate` band that clips it, `overflow: hidden`); no page carries a globe element (`class="mark globe"`,
    or any `.globe` in a close) any more, which would draw a second one; every close keeps exactly one head (an h2); and
    the eight pages with a close (Home, Platform, Lifecycles, Proof, Trust, Research, Company, the blog index) each have
    exactly one."""
    css = re.sub(r"/\*.*?\*/", " ", (ROOT / "assets/css/site.css").read_text(encoding="utf-8"), flags=re.S)
    rules = [(m[1].strip(), m[2]) for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", css)]
    band = [b for sel, b in rules if re.fullmatch(r"\.cta-band", sel)]
    before = [b for sel, b in rules if re.fullmatch(r"\.cta-band::before", sel)]
    shown = [b for sel, b in rules if re.fullmatch(r"\.cta-band:has\(\[data-reveal\]\.is-in\)::before", sel)]
    nojs = re.search(r"@media\s*\(scripting:\s*none\)\s*\{\s*\.cta-band::before\s*\{([^{}]*)\}", css)
    if not band or not re.search(r"overflow:\s*hidden", band[0]) or not re.search(r"isolation:\s*isolate", band[0]):
        fail("assets/css/site.css", "close_globe: `.cta-band` must clip its globe and isolate it (overflow: hidden; isolation: isolate)")
    if not before or not re.search(r'content:\s*""', before[0]) or not re.search(r"z-index:\s*-1\b", before[0]) or re.search(r"url\(", before[0]):
        fail("assets/css/site.css", "close_globe: `.cta-band::before` draws the globe behind the copy (content, z-index: -1) and asks for no image before the close reveals")
    for what, body in (("once the close reveals (`.cta-band:has([data-reveal].is-in)::before`)", shown[0] if shown else ""),
                       ("without JavaScript (`@media (scripting: none) { .cta-band::before }`)", nojs[1] if nojs else "")):
        if not re.search(r'background-image:\s*url\("?\.\./img/globe-fine\.svg"?\)', body): fail("assets/css/site.css", f"close_globe: the close draws the fine globe {what}")
    closes = []
    for rel in pages:
        s = (ROOT / rel).read_text(encoding="utf-8")
        marks = len(re.findall(r'<i\b[^>]*\bclass="mark globe"', s))
        if marks: fail(rel, f"close_globe: {marks} globe element(s); the band's ::before draws the globe (hc29)")
        bands = re.findall(r'<section class="cta-band\b[^"]*">(.*?)</section>', s, re.S)
        if bands: closes.append(rel)
        if len(bands) > 1: fail(rel, f"close_globe: {len(bands)} closes on one page")
        for b in bands:
            if len(re.findall(r"<h2\b", b)) != 1: fail(rel, "close_globe: a close without exactly one head (h2)")
            if re.search(r'\bclass="[^"]*\bglobe\b', b): fail(rel, "close_globe: a .globe element in the close (the band draws it)")
    want = {"index.html", "platform.html", "lifecycles.html", "evidence.html", "trust.html", "research.html", "company.html", "blog/index.html"}
    missing = sorted(want - set(closes))
    if missing: fail("close_globe: no close on " + ", ".join(missing))


def check_scenes():
    """hc26r (system; SYS-1, SYS-2, SYSTEM.md 13): the markup the scene primitive and the travelling drawing rely on.
    A pinned scene (`data-scene="pin"`) opens on its `.scene-stage` (its first element child: the sticky stage); a tone
    sentinel says dark or paper; a page has at most one `data-vt-dest` (site.css names it `fig`: two would make every
    page turn to that page fail, duplicate view-transition names abort a transition), and it and every `.vt-src` sit
    inside <main>."""
    for rel in pages:
        s = (ROOT / rel).read_text(encoding="utf-8")
        for m in re.finditer(r'<(\w+)\b[^>]*\sdata-scene="pin"[^>]*>\s*(?:<!--.*?-->\s*)*<(\w+)\b([^>]*)>', s, re.S):
            if not re.search(r'\sclass="[^"]*\bscene-stage\b', m[3]): fail(rel, f"scenes: a pinned scene's first child is <{m[2]}> without class scene-stage")
        for v in re.findall(r'\sdata-scene-tone="([^"]*)"', s):
            if v not in ("dark", "paper"): fail(rel, f"scenes: data-scene-tone={v!r} (dark or paper)")
        dests = re.findall(r"<[a-z][\w-]*\b[^>]*\sdata-vt-dest\b", s)
        if len(dests) > 1: fail(rel, f"scenes: {len(dests)} data-vt-dest elements; one per page (a duplicate 'fig' aborts the page turn)")
        main = re.search(r"<main\b.*?</main>", s, re.S)
        outside = s.replace(main[0], "") if main else s
        if re.search(r"\sdata-vt-dest\b|\sclass=\"[^\"]*\bvt-src\b", outside): fail(rel, "scenes: a data-vt-dest or .vt-src outside <main>")


def check_turn():
    """hc30r (system; RETHINK-hc30 SYS-2, SYS-4): the page turn is the boundary, and the close closes its loop; the parts a
    browser check cannot see from one page. site.css: the page you leave takes its own name (`html.vt-leave`), the views
    of the turn carry no fade (no opacity or scale in any rule or keyframes of the root / leave pseudo-elements; the old
    recede, rise and jump-sheet keyframes are gone), the page you reach is shown on a stage under the bar
    (`::view-transition-group(root)`: clipped, its top on `--nav-h`, so the rule stops at the bar's foot) through a window
    that clips and only translates (`::view-transition-image-pair(root)`, the rule on its edge), the bar is held with the
    page you leave and switched when the turn ends, never cross-faded (`step-end` on its two views), and reduced motion
    turns the turn off (`@view-transition { navigation: none }`). The script that starts the turn is the
    same code wherever it is carried (site.js, afterpaint.js, and home.js once it carries it: whichever runs first
    serves), as the two hc26r blocks are. The close: its ring is drawn and its bead runs only with motion and scripting
    (the rules sit inside one `prefers-reduced-motion: no-preference` and `scripting: enabled` block), and the bead's lap
    is a transform (it stays off the main thread)."""
    css = re.sub(r"/\*.*?\*/", " ", (ROOT / "assets/css/site.css").read_text(encoding="utf-8"), flags=re.S)
    rules = [(" ".join(m[1].split()), m[2]) for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", css)]
    if not any(sel == "html.vt-leave" and re.search(r"view-transition-name:\s*leave\b", body) for sel, body in rules):
        fail("assets/css/site.css", "turn: no `html.vt-leave { view-transition-name: leave }` (the page you leave keeps its own name, so it stays whole above the rule)")
    for sel, body in rules:
        if re.search(r"::view-transition-(?:old|new|group|image-pair)\((?:root|leave)\)", sel) and re.search(r"(?<![-\w])(?:opacity|scale)\s*:", body):
            fail("assets/css/site.css", f"turn: {sel!r} sets opacity or scale (never a fade: both pages stay whole)")
    for gone in ("vt-recede", "vt-rise", "jump-sheet", "jump-under"):
        if re.search(rf"(?<![-\w]){gone}", css): fail("assets/css/site.css", f"turn: the old turn's {gone!r} is still in the sheet")
    kf = dict(re.findall(r"@keyframes\s+(vt-edge|vt-hold|vt-back)\s*\{((?:[^{}]|\{[^{}]*\})*)\}", css))
    for name in ("vt-edge", "vt-hold", "vt-back"):
        if name not in kf: fail("assets/css/site.css", f"turn: no @keyframes {name}")
        elif re.search(r"(?<![-\w])(?:opacity|scale|clip-path)\s*:", kf[name]) or not re.search(r"transform:\s*translateY\(", kf[name]):
            fail("assets/css/site.css", f"turn: @keyframes {name} must only translate (the compositor runs it while the new page starts up)")
    grp = [b for s_, b in rules if s_ == "::view-transition-group(root)"]
    if not grp or not re.search(r"overflow:\s*clip", grp[0]) or not re.search(r"(?<![-\w])top:\s*var\(--nav-h\)", grp[0]):
        fail("assets/css/site.css", "turn: `::view-transition-group(root)` is the stage under the bar (overflow: clip; top: var(--nav-h)): the rule stops at the bar's foot")
    win = [b for s_, b in rules if s_ == "::view-transition-image-pair(root)"]
    if not win or not re.search(r"overflow:\s*clip", win[0]) or not re.search(r"box-shadow:[^;]*var\(--signal-bright\)[^;]*var\(--signal\)", win[0]):
        fail("assets/css/site.css", "turn: `::view-transition-image-pair(root)` is the clipping window with the rule on its edge (overflow: clip; a box-shadow of the two signal greens)")
    bar = [b for s_, b in rules if "::view-transition-old(site-nav)" in s_ and "::view-transition-new(site-nav)" in s_ and ":only-child" not in s_]
    if not bar or not re.search(r"animation-timing-function:\s*step-end", bar[0]):
        fail("assets/css/site.css", "turn: the bar's two views (`::view-transition-old(site-nav), ::view-transition-new(site-nav)`) must switch at the turn's end (`animation-timing-function: step-end`): held with the page you leave, never cross-faded")
    if not re.search(r"@media\s*\(prefers-reduced-motion:\s*reduce\)\s*\{\s*@view-transition\s*\{\s*navigation:\s*none", css):
        fail("assets/css/site.css", "turn: reduced motion must turn the page turn off (`@view-transition { navigation: none }`)")
    def block(rel):
        s = (ROOT / rel).read_text(encoding="utf-8")
        a = s.find("if (!OXA.turn) {")
        if a < 0: return None
        b = s.find("\n  }\n", a)
        return re.sub(r"\s+", " ", s[a:b]) if b > 0 else None
    blocks = {rel: block(rel) for rel in ("assets/js/site.js", "assets/js/afterpaint.js", "assets/js/home.js")}
    for rel in ("assets/js/site.js", "assets/js/afterpaint.js"):
        if not blocks[rel]: fail(rel, "turn: no `if (!OXA.turn) { ... }` block (it names the page you leave at pageswap and makes the first screen whole at pagereveal)")
    for rel in ("assets/js/afterpaint.js", "assets/js/home.js"):
        if blocks[rel] and blocks["assets/js/site.js"] and blocks[rel] != blocks["assets/js/site.js"]:
            fail(rel, "turn: its `OXA.turn` block differs from site.js's (the same code wherever it is carried: whichever runs first serves)")
    m = re.search(r"@media\s*\(prefers-reduced-motion:\s*no-preference\)\s*and\s*\(scripting:\s*enabled\)\s*\{\s*@supports[^{]*\{((?:[^{}]|\{[^{}]*\})*)\}\s*\}", css)
    inner = m[1] if m else ""
    for need in (".cta-band:not(.is-whole)", ".cta-band::after", ".cta-band.is-whole::after"):
        if need not in inner: fail("assets/css/site.css", f"turn: the close's {need!r} rule must sit inside the motion-and-scripting block (reduced motion, no support, no JavaScript: the whole ring, no bead)")
    outside = css.replace(m[0], "") if m else css
    stray = [x.strip() for m2 in re.finditer(r"([^{}]+)\{[^{}]*\}", outside) for x in split_top(m2[1], ",")[0] if ".cta-band" in x and "::after" in x and ".is-offscreen" not in x]
    if stray: fail("assets/css/site.css", f"turn: {stray[0]!r} sits outside the motion-and-scripting block (the bead exists only with motion)")
    lap = re.search(r"@keyframes\s+close-lap\s*\{((?:[^{}]|\{[^{}]*\})*)\}", css)
    if not lap or re.search(r"(?<![-\w])(?:offset-distance|left|top|translate|--[\w-]+)\s*:", lap[1]) or lap[1].count("transform:") != 2:
        fail("assets/css/site.css", "turn: @keyframes close-lap must animate `transform` alone, from and to (the bead's lap runs on the compositor)")


# hc30r (system; RETHINK-hc30 SYS-3, the director's HC30 item 3): one place and one register for every hedge. Each
# instrument: (page, what it is, the element that opens it, its header's hedge classes, today's words).
HEDGED = (
    ("index.html", "the swarm lab", r'<div class="swarm-live\b', ("sw-kicker",), "Schematic · Illustrative"),
    ("index.html", "the chain", r'<div class="chain\b', ("instr-hedge",), "Schematic · Illustrative · Real SHA-256, computed in your browser"),
    ("platform.html", "the swarm lab", r'<div class="swarm-live\b', ("sw-kicker",), "Schematic · Illustrative · Scaled down for your browser; a production swarm runs 5,000–50,000 agents."),
    ("lifecycles.html", "the desk", r'<div class="desk\b', ("desk-kicker",), "Schematic · Illustrative · not market data"),
    ("trust.html", "the ledger", r'<div class="lt\b', ("instr-hedge",), "Schematic · Illustrative · Real SHA-256, computed in your browser"),
    ("company.html", "the constants plate", r'<figure class="kplate\b', ("instr-hedge",), "Schematic · Illustrative"),
)
STAMP = "Schematic · Illustrative"   # 18 Dec 2026: the one stamp, whole, on every illustration; an instrument's own caveat follows it
# the pages whose hedge still leads its instrument's header: the move is each page group's (hc30r HOME-2, PLAT-1, PLAT-3,
# PROOF-3, COMP-2). A page listed here may still be in the old form (reported, not failed); a page in the new form must be
# right either way. The integrator empties this once the groups' moves have landed: then the header form fails.
HEDGES_PENDING = set()   # hc30r (integrate): the five pages have moved their hedge to the foot; the guard is strict


def check_hedges():
    """hc30r (system; RETHINK-hc30 SYS-3): every instrument carries exactly one hedge, in its foot caption (`.fc-h`: inside
    the instrument's own foot, or in the `.figure-cap` that closes it), with today's words; none in its header strip
    (`.sw-kicker`, `.instr-hedge`, `.desk-kicker`; the explorer's is written by arch.js as `.arch-kicker`). The hedge
    itself never goes (the claims rule): an instrument with no hedge at all fails whatever the page's state. A page in
    HEDGES_PENDING may still carry it in the header (one hedge, today's word first); that is reported."""
    pending = []
    norm = lambda t: " ".join(H.unescape(re.sub(r"<[^>]+>", "", t)).replace("\u00a0", " ").split())
    def to_next(s, at):   # from `at` to the next chapter (or the end of <main>): the instrument and what closes it
        nxt = re.search(r'<section class="(?:section|cta-band)\b|</main>', s[at + 1:])
        return s[at: at + 1 + nxt.start()] if nxt else s[at:]
    for rel, what, opener, heads, words in HEDGED:
        s = (ROOT / rel).read_text(encoding="utf-8")
        m = re.search(opener, s)
        if not m: fail(rel, f"hedges: no {what} on the page"); continue
        span = to_next(s, m.start())
        head = [h for h in heads if re.search(rf'class="[^"]*\b{h}\b', span)]
        foot = [norm(x) for x in re.findall(r'<span class="fc-h">(.*?)</span>\s*(?=</(?:div|p|figcaption)>|<span class="(?:chain-fallback|lt-key)|<noscript)', span, re.S)]
        foot = [t for t in foot if t.startswith(STAMP)]
        if head and not foot:
            if rel in HEDGES_PENDING: pending.append(f"{rel} ({what})")
            else: fail(rel, f"hedges: {what}: the hedge leads the header ({', '.join(head)}); it belongs in the foot caption (.fc-h)")
            continue
        if head and foot: fail(rel, f"hedges: {what}: hedged twice, in the header ({', '.join(head)}) and in the foot ({foot[0]!r})"); continue
        if not foot: fail(rel, f"hedges: {what} has no hedge at all (one .fc-h opening on '{STAMP}' in its foot caption)"); continue
        if len(foot) > 1: fail(rel, f"hedges: {what}: {len(foot)} hedges in its foot ({foot})")
        if foot[0] != norm(words): fail(rel, f"hedges: {what}: the hedge reads {foot[0]!r}; today's words are {norm(words)!r}")
    arch = (ROOT / "assets/js/arch.js").read_text(encoding="utf-8")
    if "arch-kicker" in arch:
        if "platform.html" in HEDGES_PENDING: pending.append("assets/js/arch.js (the explorer's header)")
        else: fail("assets/js/arch.js", "hedges: the explorer still writes its hedge into its header (.arch-kicker); it belongs in a foot caption (.fc-h) under the instrument")
    else:
        ps = (ROOT / "platform.html").read_text(encoding="utf-8"); at = ps.find('id="architecture"')
        if not re.search(rf"fc-h[^;\n]*{STAMP}|{STAMP}[^;\n]*fc-h", arch) and not (at >= 0 and re.search(rf'<span class="fc-h">{STAMP}', to_next(ps, at))):
            fail("platform.html", f"hedges: the explorer has no hedge (one .fc-h '{STAMP}' under the instrument, in the page or from arch.js)")
    if pending: print(f"check_static: hedges: {len(pending)} still lead their header (pending the page groups' moves, hc30r): {', '.join(pending)}")


def check_stamp():
    """18 Dec 2026. One stamp for every illustration, whole: "Schematic · Illustrative". The review
    found it in parts ("Schematic" under two of Platform's figures and on Proof's share card, "Illustrative" under the
    instruments and the notes' figures), missing under fifteen posts' plates and four hand-drawn figures, and missing
    beside the fallback stills (Proof's two had none; Lifecycles' seven shared one line after the last; Proof's are gone
    since 22 Dec: its ordinary page draws the documents and the index itself, and one stamp is on each of its two figures).
    On every page: a caption in one of the hedge registers (.fc-h, .figcap-h, .pp-h, a room's *-sch, a still's *-sc) that
    says either word opens on the whole stamp; every fallback still of a room (img.lr-still) is followed
    at once by its own; every post's plate and every note's figure has one. A figure that plots published data and
    names its source carries none (the Gen-AI post's two bar charts)."""
    norm = lambda t: " ".join(H.unescape(re.sub(r"<[^>]+>", "", t)).replace("\u00a0", " ").split())
    CAP = re.compile(r'<(span|p|figcaption) class="(?:[^"]* )?(fc-h|figcap-h|pp-h|[a-z]+-sch|[a-z]+-sc)(?: [^"]*)?"[^>]*>(.*?)</\1>', re.S)
    for f in sorted(ROOT.rglob("*.html")):
        rel = f.relative_to(ROOT).as_posix(); s = f.read_text(encoding="utf-8")
        n = 0
        for m in CAP.finditer(s):
            t = norm(m[3])
            if not re.search(r"Illustrative|Schematic", t): continue
            n += 1
            if not t.startswith(STAMP): fail(rel, f"stamp: a .{m[2]} caption reads {t[:60]!r}; an illustration's stamp is whole and comes first ('{STAMP}')")
        for cls, sc in (("lr-still", "lr-sc"),):
            for m in re.finditer(rf'<img class="{cls}"[^>]*>(.{{0,80}})', s, re.S):
                if not re.match(rf'\s*<(?:span|p) class="{sc}">{STAMP}</(?:span|p)>', m[1]): fail(rel, f"stamp: a fallback still (img.{cls}) has no label of its own after it (.{sc}: '{STAMP}')")
        if rel.startswith("blog/") and rel != "blog/index.html" and 'class="post-plate"' in s and not re.search(rf'<figcaption class="pp-h">{STAMP}</figcaption>', s):
            fail(rel, f"stamp: the post's plate has no stamp (figcaption.pp-h: '{STAMP}')")
        if rel.startswith("research/") and not re.search(rf'class="figcap-h">{STAMP}', s): fail(rel, f"stamp: the note's figure has no stamp (.figcap-h opening on '{STAMP}')")
        if rel in HAND and rel not in ("access.html", "404.html") and not n: fail(rel, "stamp: no stamped illustration found on the page (the check reads nothing here)")
    for rel, need in (("lifecycles.html", 12), ("evidence.html", 2), ("platform.html", 5), ("trust.html", 4), ("index.html", 4)):
        s = (ROOT / rel).read_text(encoding="utf-8"); k = len(re.findall(STAMP.replace(" ", r"(?: |&nbsp;)"), s))
        if k < need: fail(rel, f"stamp: {k} stamps on the page, at least {need} illustrations carry one")


GUARDS = [check_stamp, check_count_not_on_proof, check_count_static_final, check_regime_split, check_research09_regimes, check_has_guard,
          check_has_regions, check_figure_labels, check_blog_placeholder, check_proof_plate, check_table_th,
          check_hover_guard, check_weight, check_security_drawing, check_cost_definitions, check_platform04, check_chrome_sync,
          check_headers, check_csp_markup, check_footer, check_landmarks, check_heads, check_decisions, check_offscreen_pause,
          check_cost_gone_contrast, check_close_globe, check_scenes, check_turn, check_hedges]
only = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--only=")), None)
if "--only" in sys.argv[1:-1]: only = sys.argv[sys.argv.index("--only") + 1]
for g in GUARDS:
    if only is None or g.__name__[len("check_"):] in only.split(","): g()

for f in fails: print("FAIL", f)
print(f"check_static: {len(pages)} pages, {len(listed)} sitemap URLs - {'OK' if not fails else f'{len(fails)} problem(s)'}")
sys.exit(1 if fails else 0)
