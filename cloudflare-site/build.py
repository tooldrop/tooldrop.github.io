#!/usr/bin/env python3
"""Static rebuild of ToolDrop (backup for Cloudflare Pages). Usage: SITE_URL=https://trytooldrop.com python3 build.py

Tool fields (data/tools.json): name, url, description, categories[], pricing (free|freemium|paid|unknown),
pricingNote?, tags[], dateAdded, featured?, newRelease?, affiliateUrl? (optional, empty = not used),
sponsored? (optional, renders a "Sponsored" label and a labelled Sponsored card above the category list), deal? (optional; label, brand?, items[] with title, detail, code?, starts?, ends; hidden after ends at build time), planNote? (optional; Which plan? box: label, cta?, items[] with title, detail, offer? {text, ends?}), editorsNote? (optional string; a short factual Why we like it box on the tool page), commercialUse? (yes|paid|limited|no|unknown),
commercialUseNote?, commercialUseSource?, exportFormats? [list], exportFormatsSource?, rightsChecked? (YYYY-MM-DD), lastChecked (YYYY-MM-DD), platforms? [fixed vocabulary, see PLATFORMS],
platformsSource?, platformsChecked?, scripting? [fixed vocabulary, see SCRIPTING], scriptingAuth? (api-key|oauth|mixed; required with HTTP API), scriptingNote?, scriptingSource?, scriptingChecked?. See README.md. Scout and reviews must bump lastChecked whenever they touch a listing.
"""
import json, os, re, shutil, html, hashlib
from datetime import date
SITE = os.environ.get("SITE_URL", "https://trytooldrop.com").rstrip("/")
SUB = "https://tooldrophq.substack.com"
XURL = "https://x.com/trytooldrop"
OUT = "dist"
TODAY = date.today().isoformat()

def asset_version(path, length=8):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()[:length]

CSS_HREF = f"/css/style.css?v={asset_version('static/css/style.css')}"
JS_SRC = f"/js/main.js?v={asset_version('static/js/main.js')}"

tools = json.load(open(os.environ.get("TOOLS_JSON", "data/tools.json")))
CATS = [("AI Coding Agents & IDEs","💻"),("App Builders","🚀"),("Code Review & Testing","🔍"),("Game Art & Sprites","🎨"),
        ("3D & Models","📦"),("Audio, Music & SFX","🎵"),("Voice","🎙️"),("Game Design & Narrative","📖"),
        ("Video & Trailers","🎬"),("Marketing & Store Page Copy","📝"),("Agent Frameworks","🤖"),("Deploy & Hosting","☁️")]
ICON = dict(CATS)
APPCAT = {"AI Coding Agents & IDEs":"DeveloperApplication","App Builders":"DeveloperApplication","Code Review & Testing":"DeveloperApplication",
          "Agent Frameworks":"DeveloperApplication","Deploy & Hosting":"DeveloperApplication","Game Art & Sprites":"DesignApplication","3D & Models":"DesignApplication",
          "Audio, Music & SFX":"MultimediaApplication","Voice":"MultimediaApplication","Video & Trailers":"MultimediaApplication"}
PRICE_LABEL = {"free":"Free","freemium":"Freemium","paid":"Paid","unknown":"Pricing not published"}
DISCLOSURE_LINE = 'Some links on this page are affiliate links. If you sign up through them we may earn a commission at no extra cost to you. <a href="/disclosure/">Read our disclosure</a>.'
e = lambda s: html.escape(str(s), quote=True)
slug = lambda s: re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
for t in tools:
    t["slug"] = t.get("slug") or slug(t["name"])   # optional "slug" keeps old URLs stable after a rename
    t.setdefault("affiliateUrl", "")
assert len({t["slug"] for t in tools}) == len(tools)
BY_NAME = {t["name"]: t for t in tools}
def nicedate(s):
    y,m,d = map(int, s.split("-")); return date(y,m,d).strftime("%-d %b %Y")
def in_cat(c): return [t for t in tools if c in t["categories"]]
def newest(): return sorted([t for t in tools if t.get("newRelease")], key=lambda t: t["dateAdded"], reverse=True)
def tags_lc(t): return {g.lower() for g in t.get("tags", [])}
def price_text(t):
    lab = PRICE_LABEL.get(t["pricing"], t["pricing"])
    note = t.get("pricingNote", "")
    return f"{lab} ({note})" if note and note != lab else lab
def _derive_date_ranges():
    """Compute date ranges from tools.json for site-wide caveats."""
    spend_dates = [t['spend']['checked'] for t in tools if t.get('spend') and t['spend'].get('checked')]
    rights_dates = [t.get('rightsChecked') for t in tools if t.get('rightsChecked')]
    platforms_dates = [t.get('platformsChecked') for t in tools if t.get('platformsChecked')]
    return {
        'spend': (min(spend_dates), max(spend_dates)) if spend_dates else (None, None),
        'rights': (min(rights_dates), max(rights_dates)) if rights_dates else (None, None),
        'platforms': (min(platforms_dates), max(platforms_dates)) if platforms_dates else (None, None),
    }
DATE_RANGES = _derive_date_ranges()
def _range_text(lo, hi):
    """Format a date range as 'between 28 Oct and 27 Nov 2026' or just '28 Oct 2026' if the same."""
    if lo == hi:
        return nicedate(lo)
    lo_y, lo_m, lo_d = map(int, lo.split("-"))
    hi_y, hi_m, hi_d = map(int, hi.split("-"))
    lo_dt, hi_dt = date(lo_y, lo_m, lo_d), date(hi_y, hi_m, hi_d)
    if lo_dt.year == hi_dt.year:
        return f"between {lo_dt.strftime('%-d %b')} and {hi_dt.strftime('%-d %b %Y')}"
    return f"between {nicedate(lo)} and {nicedate(hi)}"
def _spend_range_text():
    lo, hi = DATE_RANGES['spend']
    if lo is None:
        return "checked at various times"
    return f"checked {_range_text(lo, hi)}"
def _rights_range_text():
    lo, hi = DATE_RANGES['rights']
    if lo is None:
        return "checked at various times"
    return f"checked {_range_text(lo, hi)}"
def _platforms_range_text():
    lo, hi = DATE_RANGES['platforms']
    if lo is None:
        return "checked at various times"
    return f"checked {_range_text(lo, hi)}"
SPEND_CAVEAT = f"Rough estimates from vendors' public pricing, {_spend_range_text()}. Not exact — always check the vendor."
def spend_caveat_for(t):
    """Return SPEND_CAVEAT with tool-specific date if available, formatted nicely."""
    sp = t.get("spend")
    if sp and sp.get("checked"):
        return f"Rough estimates from vendors' public pricing, checked {nicedate(sp['checked'])}. Not exact — always check the vendor."
    return SPEND_CAVEAT
def spend_tooltip_for(t):
    """Return the spend caveat for use in card tooltips (tool-specific date when available)."""
    sp = t.get("spend")
    if sp and sp.get("checked"):
        return f"Rough estimates from vendors' public pricing, checked {nicedate(sp['checked'])}. Not exact — always check the vendor."
    return SPEND_CAVEAT
def money(v): return "Free" if v == 0 else f"${v:g}"
def spend_text(t):
    sp = t.get("spend")
    if not sp: return "Unknown"
    vals = [v for v in (sp["light"], sp["medium"], sp["heavy"]) if v is not None]
    lo, hi = min(vals), max(vals)
    if hi == 0: return "Free · est."
    r = money(lo) if lo == hi else f"{money(lo)}–{money(hi)}"
    return f"{r}/mo" + ("+" if sp["heavy"] is None else "") + " · est."
def spend_attr(t, k):
    sp = t.get("spend")
    return "" if not sp or sp.get(k) is None else f"{sp[k]:g}"
def spend_dd(t):
    sp = t.get("spend")
    if not sp: return "Unknown. Check the vendor's site for current pricing."
    f = lambda v: "not listed" if v is None else (money(v) if v == 0 else f"{money(v)}/mo")
    return (f'Light {f(sp["light"])} · Medium {f(sp["medium"])} · Heavy {f(sp["heavy"])} (est.)<br><small>{e(sp["basis"])}. {e(spend_caveat_for(t))}</small>')
def clip(s, n=155):
    s = " ".join(s.split())
    if len(s) <= n: return s
    return s[:n-1].rsplit(" ", 1)[0].rstrip(",.;:") + "…"
def tool_path(t): return f"/tool/{t['slug']}/"

# ---- commercial use + export formats (from vendors' own pages; see data/tools.json) ----
CU_LABEL = {"yes": "Allowed", "paid": "Paid plans only", "limited": "Allowed with limits", "no": "Not allowed", "unknown": "Not verified"}
RIGHTS_CAVEAT = f"Commercial-use and export details come from each vendor's own pages, {_rights_range_text()}. Terms change, and this isn't legal advice, so check the current terms before you ship."
def rights_caveat_for(t):
    """Return RIGHTS_CAVEAT with tool-specific date if available, formatted nicely."""
    if t.get('rightsChecked'):
        return f"Commercial-use and export details come from each vendor's own pages, checked {nicedate(t['rightsChecked'])}. Terms change, and this isn't legal advice, so check the current terms before you ship."
    return RIGHTS_CAVEAT
# filter pills: (label, comma-separated lowercase formats that count as a match)
FORMAT_PILLS = [("GLB / glTF", "glb,gltf"), ("FBX", "fbx"), ("OBJ", "obj"), ("USDZ", "usdz"), ("PNG", "png"), ("Sprite sheet", "sprite sheet"),
                ("WAV", "wav"), ("MP3", "mp3"), ("MP4", "mp4")]
def cu(t): return t.get("commercialUse") if t.get("commercialUse") in CU_LABEL else "unknown"
def fmt_attr(t): return "|".join(f.lower() for f in t.get("exportFormats", []))
def src_link(url, label="Source"):
    return f'<a href="{e(url)}" target="_blank" rel="nofollow noopener">{label}<span class="sr-only"> (opens in a new tab)</span></a>'
def cu_dd(t):
    v = cu(t)
    if v == "unknown" and not t.get("commercialUseNote"):
        return "Not verified yet. Check the vendor's terms before you ship anything commercial."
    out = f'<span class="tag rights rights-{v}">{e(CU_LABEL[v])}</span>'
    if t.get("commercialUseNote"): out += f' {e(t["commercialUseNote"])}'
    if t.get("commercialUseSource"): out += f' {src_link(t["commercialUseSource"])}'
    return out
def formats_dd(t):
    fs = t.get("exportFormats")
    if not fs: return "Not verified yet."
    return " · ".join(e(f) for f in fs) + (f' {src_link(t["exportFormatsSource"])}' if t.get("exportFormatsSource") else "")
def rights_line(t):
    """Short line on cards; only shown for verified data."""
    bits = []
    if cu(t) != "unknown": bits.append(f"Commercial use: {CU_LABEL[cu(t)]}")
    if t.get("exportFormats"):
        fs = t["exportFormats"]
        bits.append("Exports: " + ", ".join(fs[:4]) + ("…" if len(fs) > 4 else ""))
    return f'\n  <p class="rights-line">{e(" · ".join(bits))}</p>' if bits else ""

# ---- platforms + last checked (staged 12 Nov 2026) ----
# Fixed vocabulary, in display order. Only values from the vendor's own site/docs; empty list = not verified yet.
PLATFORMS = ["Web", "Windows", "macOS", "Linux", "iOS", "Android", "API", "CLI", "Unity", "Unreal", "Godot", "Blender",
             "VS Code", "JetBrains", "Figma", "Chrome extension"]
PLATFORM_LABEL = {"API": "API / SDK", "Unreal": "Unreal Engine"}
for t in tools:
    bad = [p for p in t.get("platforms", []) if p not in PLATFORMS]
    assert not bad, (t["name"], bad)
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", t.get("lastChecked", "")), ("lastChecked missing", t["name"])
def plats(t): return sorted(t.get("platforms", []), key=PLATFORMS.index)
def plat_label(p): return PLATFORM_LABEL.get(p, p)
def plat_attr(t): return "|".join(p.lower() for p in plats(t)) or "unknown"
def platforms_dd(t):
    ps = plats(t)
    if not ps: return "Not verified yet. Check the vendor's site for supported platforms."
    return " · ".join(e(plat_label(p)) for p in ps) + (f' {src_link(t["platformsSource"])}' if t.get("platformsSource") else "")
def platform_line(t):
    ps = plats(t)
    return f'\n  <p class="platform-line">Platforms: {e(", ".join(plat_label(p) for p in ps))}</p>' if ps else ""

# ---- scripting / API access (staged 2 Dec 2026) ----
# Fixed vocabulary, in display order. Only values from the vendor's own docs. Missing or empty = not verified yet.
# "JSON export only" and "None" are verified negatives: they never count as scriptable and must stand alone.
SCRIPTING = ["HTTP API", "Python SDK", "JavaScript SDK", "C# SDK", "Go SDK", "Java SDK", "Rust SDK", "CLI", "MCP server",
             "Unity plugin", "Unreal plugin", "Godot plugin", "Blender addon", "Webhooks", "JSON export only", "None"]
SCRIPTING_NEGATIVE = ("JSON export only", "None")
SCRIPTING_ENGINE = ("Unity plugin", "Unreal plugin", "Godot plugin", "Blender addon")
SCRIPTING_AUTH = {"api-key": "API key", "oauth": "OAuth", "mixed": "API key or OAuth"}
# filter pills: (label, token in data-scripting)
SCRIPTING_PILLS = [("Scriptable", "scriptable"), ("Has API", "has-api"), ("SDK", "sdk"), ("CLI", "cli"), ("MCP", "mcp"),
                   ("Engine plugin", "engine"), ("Webhooks", "webhooks"), ("No API", "no-api")]
SCRIPTING_CAVEAT = "Scripting and API details come from each vendor's own docs. \u201cHas API\u201d means a documented HTTP API with authentication, not a JSON file export. Docs change, so check the current docs before you build against them."
for t in tools:
    sv = t.get("scripting", [])
    bad = [v for v in sv if v not in SCRIPTING]
    assert not bad, (t["name"], bad)
    assert len(set(sv)) == len(sv), ("duplicate scripting value", t["name"])
    if sv:
        assert t.get("scriptingSource", "").startswith("https://"), ("scriptingSource missing", t["name"])
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", t.get("scriptingChecked", "")), ("scriptingChecked missing", t["name"])
    neg = [v for v in sv if v in SCRIPTING_NEGATIVE]
    assert not neg or len(sv) == 1, ("JSON export only / None must stand alone", t["name"])
    if "HTTP API" in sv:
        assert t.get("scriptingAuth") in SCRIPTING_AUTH, ("scriptingAuth required with HTTP API", t["name"])
    else:
        assert "scriptingAuth" not in t, ("scriptingAuth only with HTTP API", t["name"])
def scripting_values(t): return sorted(t.get("scripting", []), key=SCRIPTING.index)
def scripting_real(t): return [v for v in scripting_values(t) if v not in SCRIPTING_NEGATIVE]
def scripting_tokens(t):
    """Filter tokens for a card. Unverified tools get none, so they only show under Any."""
    sv = scripting_values(t)
    if not sv: return []
    real = scripting_real(t)
    if not real: return ["no-api"]
    tok = ["scriptable"]
    if "HTTP API" in real: tok.append("has-api")
    if any(v.endswith(" SDK") for v in real): tok.append("sdk")
    if "CLI" in real: tok.append("cli")
    if "MCP server" in real: tok.append("mcp")
    if any(v in SCRIPTING_ENGINE for v in real): tok.append("engine")
    if "Webhooks" in real: tok.append("webhooks")
    return tok
def scripting_attr(t): return "|".join(scripting_tokens(t))
def scripting_item(t, v):
    return f"{v} ({SCRIPTING_AUTH[t['scriptingAuth']]})" if v == "HTTP API" else v
def scripting_dd(t):
    sv = scripting_values(t)
    if not sv: return "Not verified yet. Check the vendor's docs for API, SDK, CLI or MCP access."
    out = " · ".join(e(scripting_item(t, v)) for v in sv)
    if t.get("scriptingNote"): out += f'<br><span class="scripting-note">{e(t["scriptingNote"])}</span>'
    out += f' {src_link(t["scriptingSource"])} <small class="muted">(checked {nicedate(t["scriptingChecked"])})</small>'
    return out
def scripting_line(t):
    """Short line on cards; only shown for verified data (including a checked negative)."""
    sv = scripting_values(t)
    if not sv: return ""
    items = [scripting_item(t, v) if v == "HTTP API" else v for v in sv]
    txt = ", ".join(items[:4]) + ("…" if len(items) > 4 else "")
    return f'\n  <p class="scripting-line">Scriptable via: {e(txt)}</p>'

# ---- outbound links (affiliate-aware) ----
def visit_link(t, label, where, cls="btn btn-primary"):
    """Visit link uses affiliateUrl || url. Affiliate links get rel=sponsored nofollow noopener and a visible note.
    GoatCounter outbound click events: out-{slug} for normal visits, out-aff-{slug} for affiliate links,
    so weekly reports can separate affiliate click intent from plain visit-outs."""
    aff = (t.get("affiliateUrl") or "").strip() if t.get("affiliate", True) else ""
    href, rel = (aff, "sponsored nofollow noopener") if aff else (t["url"], "noopener")
    c = f' class="{cls}"' if cls else ""
    click = f"out-aff-{t['slug']}" if aff else f"out-{t['slug']}"
    title = f"Visit {e(t['name'])} ({where}{' · affiliate' if aff else ''})"
    a = (f'<a href="{e(href)}" target="_blank" rel="{rel}"{c} data-tool="{e(t["name"])}" data-goatcounter-click="{click}" '
         f'data-goatcounter-title="{title}" data-goatcounter-referrer="__GC_PAGE__">{label}</a>')
    if aff: a += ' <small class="affiliate-note" data-affiliate="1">Affiliate link</small>'
    return a


def parse_ymd(s):
    y, m, d = map(int, s.split("-"))
    return date(y, m, d)

def date_range_text(starts, ends):
    """'From 23 Nov to 2 Dec 2026' or 'Until 31 Dec 2026' if there is no start date."""
    e_dt = parse_ymd(ends)
    if starts:
        s_dt = parse_ymd(starts)
        if s_dt.year == e_dt.year:
            return f"From {s_dt.strftime('%-d %b')} to {e_dt.strftime('%-d %b %Y')}"
        return f"From {s_dt.strftime('%-d %b %Y')} to {e_dt.strftime('%-d %b %Y')}"
    return f"Until {e_dt.strftime('%-d %b %Y')}"

def active_deal_items(t):
    """Return deal items that have not ended as of TODAY (build-time). Upcoming start dates stay visible."""
    d = t.get("deal") or {}
    items = []
    for it in d.get("items") or []:
        ends = it.get("ends") or d.get("ends")
        if ends and TODAY > ends:
            continue
        items.append(it)
    return items

def deal_badge(t):
    return ' <span class="deal-badge">Deal</span>' if active_deal_items(t) else ""

def deal_box(t):
    items = active_deal_items(t)
    if not items:
        return ""
    d = t["deal"]
    label = e(d.get("label") or "Black Friday deal")
    lis = []
    for it in items:
        title = it.get("title") or ""
        detail = it.get("detail") or ""
        code = (it.get("code") or "").strip()
        starts = it.get("starts")
        ends = it.get("ends") or d.get("ends")
        parts = []
        if title:
            titled = title if (not detail or title[-1] in ".!?") else title + "."
            parts.append(f"<strong>{e(titled)}</strong>")
        if detail:
            parts.append(e(detail))
        bit = " ".join(parts)
        if code:
            bit += f' Use code <code>{e(code)}</code>.'
        if ends:
            bit += f' <span class="deal-dates">{e(date_range_text(starts, ends))}.</span>'
        lis.append(f"<li>{bit}</li>")
    brand = d.get("brand") or t["name"]
    cta = visit_link(t, f"See the offer on {e(brand)} →", "deal box")
    disc = ('If you sign up through this link, we may earn a commission at no extra cost to you. '
            'It never affects which tools we list or how we rank them. '
            '<a href="/disclosure/">Read our disclosure</a>.')
    return f"""<section class="section" aria-label="{label}"><div class="container"><aside class="deal-box">
<h2>{label}</h2>
<ul>
{chr(10).join(lis)}
</ul>
<p class="deal-cta">{cta}</p>
<p class="deal-disclosure">{disc}</p>
</aside></div></section>
"""


def offer_line(offer):
    """Return current offer text, or '' if missing or past offer.ends (build-time)."""
    if not offer:
        return ""
    if isinstance(offer, str):
        text, ends = offer, None
    else:
        text, ends = (offer.get("text") or "").strip(), offer.get("ends")
    if not text:
        return ""
    if ends and TODAY > ends:
        return ""
    if ends:
        return text.rstrip(".") + f" Until {nicedate(ends)}."
    return text

def plan_note_box(t):
    note = t.get("planNote") or {}
    items = note.get("items") or []
    if not items:
        return ""
    label = e(note.get("label") or "Which plan?")
    lis = []
    for it in items:
        title = it.get("title") or ""
        detail = it.get("detail") or ""
        offer = offer_line(it.get("offer"))
        parts = []
        if title:
            titled = title if (not detail or title[-1] in ".!?") else title + "."
            parts.append(f"<strong>{e(titled)}</strong>")
        if detail:
            parts.append(e(detail))
        bit = " ".join(parts)
        if offer:
            bit += f' <span class="plan-offer">{e(offer)}</span>'
        lis.append(f"<li>{bit}</li>")
    cta_label = note.get("cta") or f"See plans on {t['name']} →"
    cta = visit_link(t, e(cta_label), "plan note")
    disc = ('If you sign up through this link, we may earn a commission at no extra cost to you. '
            'It never affects which tools we list or how we rank them. '
            '<a href="/disclosure/">Read our disclosure</a>.')
    return f"""<section class="section" aria-label="{label}"><div class="container"><aside class="plan-note">
<h2>{label}</h2>
<ul>
{chr(10).join(lis)}
</ul>
<p class="deal-cta">{cta}</p>
<p class="deal-disclosure">{disc}</p>
</aside></div></section>
"""


def editors_note_box(t):
    note = (t.get("editorsNote") or "").strip()
    if not note:
        return ""
    return f"""<section class="section" aria-label="Why we like it"><div class="container"><aside class="editors-note">
<h2>Why we like it</h2>
<p>{e(note)}</p>
</aside></div></section>
"""

def review_teaser_box(t):
    r = REVIEW_BY_TOOL.get(t["slug"])
    if not r:
        return ""
    return f"""<section class="section" aria-label="Hands-on review"><div class="container"><aside class="editors-note">
<h2>Hands-on review</h2>
<p>Read our hands-on review: <a href="{r["path"]}">{e(r["headline"])}</a>.</p>
</aside></div></section>
"""

def card(t, show_date=False):
    cats = "|".join(c.lower() for c in t["categories"])
    pc = "paid" if t["pricing"]=="paid" else ("free" if t["pricing"]=="free" else "")
    badge = '\n    <span class="new-badge">New</span>' if t.get("newRelease") else ""
    if t.get("sponsored"): badge += '\n    <span class="sponsored-badge">Sponsored</span>'
    if active_deal_items(t): badge += '\n    <span class="deal-badge">Deal</span>'
    if badge:
        badge = f'\n    <span class="card-badges">{badge}\n    </span>'
    dt = f'\n  <p class="date-added">Added {nicedate(t["dateAdded"])}</p>' if show_date else ""
    tags = "".join(f'\n    <span class="tag category">{e(c)}</span>' for c in t["categories"])
    return f'''<div class="tool-card" data-tool="{t["slug"]}" data-name="{e(t["name"])}" data-description="{e(t["description"])}" data-categories="{e(cats)}" data-pricing="{e(t["pricing"])}" data-tags="{e(",".join(t.get("tags",[])))}" data-spend-light="{spend_attr(t,"light")}" data-spend-medium="{spend_attr(t,"medium")}" data-spend-heavy="{spend_attr(t,"heavy")}" data-commercial="{cu(t)}" data-formats="{e(fmt_attr(t))}" data-platforms="{e(plat_attr(t))}" data-scripting="{e(scripting_attr(t))}">
  <div class="tool-card-header">
    <h3><a href="{tool_path(t)}">{e(t["name"])}</a></h3>{badge}
  </div>
  <p class="description">{e(t["description"])}</p>{dt}
  <div class="meta">{tags}
    <span class="tag pricing {pc}">{e(t["pricing"])}</span>
  </div>
  <p class="spend-est" title="{e(spend_tooltip_for(t))}">Est. monthly spend: {e(spend_text(t))}</p>{rights_line(t)}{platform_line(t)}{scripting_line(t)}
  <p class="last-checked">Last checked {nicedate(t["lastChecked"])}</p>
  <div class="actions">
    {visit_link(t, "Visit →", "card")}
    <a href="{tool_path(t)}" class="btn btn-secondary">Details</a>
  </div>
</div>'''
def grid(ts, id_="", show_date=False):
    i = f' id="{id_}"' if id_ else ""
    return f'<div class="tools-grid"{i}>\n' + "\n".join(card(t, show_date) for t in ts) + "\n</div>"
SUBSCRIBE = f'''<section class="section"><div class="container"><div class="newsletter-section">
  <h2>📬 Stay Updated</h2><p>Get weekly updates on the latest AI tools for game devs and vibe coders</p>
  <div class="substack-embed-container"><iframe src="{SUB}/embed" width="100%" height="150" style="border:none; background:transparent;" frameborder="0" scrolling="no" title="Subscribe to the ToolDrop newsletter"></iframe></div>
  <p class="subscribe-fallback"><a href="{SUB}/subscribe" target="_blank" rel="noopener" class="btn btn-primary" data-goatcounter-click="subscribe-click" data-goatcounter-title="Subscribe on Substack" data-goatcounter-referrer="__GC_PAGE__">Subscribe on Substack →</a></p>
</div></div></section>'''
TOOL_SUBSCRIBE = f'''<section class="section" aria-label="Newsletter signup"><div class="container"><div class="newsletter-inline">
  <p>Get new AI tools for game devs and vibe coders every week.</p>
  <a href="{SUB}/subscribe" target="_blank" rel="noopener" class="btn btn-primary" data-goatcounter-click="newsletter-toolpage" data-goatcounter-title="Subscribe on Substack" data-goatcounter-referrer="__GC_PAGE__">Subscribe on Substack →</a>
</div></div></section>'''

# ---- JSON-LD helpers ----
def ld(obj):
    obj = dict({"@context": "https://schema.org"}, **obj)
    s = json.dumps(obj, ensure_ascii=False, indent=1).replace("</", "<\\/")
    return f'<script type="application/ld+json">\n{s}\n</script>'
def crumbs(trail):
    """trail: list of (name, path); first is Home. Returns (visible html, JSON-LD)."""
    vis = " › ".join((f'<a href="{p}">{e(n)}</a>' if i < len(trail)-1 else f'<span aria-current="page">{e(n)}</span>') for i,(n,p) in enumerate(trail))
    j = ld({"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i+1, "name": n, "item": SITE + p} for i,(n,p) in enumerate(trail)]})
    return f'<nav class="breadcrumbs" aria-label="Breadcrumb">{vis}</nav>', j
def itemlist(name, items):
    """items: list of (name, path)"""
    return ld({"@type": "ItemList", "name": name, "numberOfItems": len(items),
               "itemListElement": [{"@type": "ListItem", "position": i+1, "url": SITE + p, "name": n} for i,(n,p) in enumerate(items)]})
def tl(ts): return [(t["name"], tool_path(t)) for t in ts]

titles, descs, pages, lastmods = {}, {}, [], {}
def page(path, title, desc, body, jsonld="", lastmod=None, noindex=False, social=None):
    url = SITE + path
    social = social or {}
    og_type = social.get("og_type", "website")
    img_url = social.get("url") or f"{SITE}/img/share.png"
    if not img_url.startswith("http"):
        img_url = SITE + img_url
    img_alt = social.get("alt") or "ToolDrop: AI tools for vibe coders and indie game devs"
    img_w = social.get("width", 1200)
    img_h = social.get("height", 630)
    assert len(desc) <= 160, (path, len(desc))
    if not noindex:
        assert title not in titles.values(), ("duplicate title", path, title)
        assert desc not in descs.values(), ("duplicate description", path, desc)
        titles[path], descs[path] = title, desc
    footer_cats = "".join(f'<li><a href="/category/{slug(c)}/">{e(c)}</a></li>' for c,_ in sorted(CATS))
    disc = f'<div class="disclosure-bar"><div class="container">{DISCLOSURE_LINE}</div></div>\n' if 'data-affiliate="1"' in body else ""
    robots = '\n  <meta name="robots" content="noindex">' if noindex else ""
    doc = f'''<!DOCTYPE html>
<html lang="en-AU">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{e(title)}</title>
  <meta name="description" content="{e(desc)}">{robots}
  <meta property="og:title" content="{e(title)}">
  <meta property="og:description" content="{e(desc)}">
  <meta property="og:type" content="{e(og_type)}">
  <meta property="og:url" content="{url}">
  <meta property="og:site_name" content="ToolDrop">
  <meta property="og:locale" content="en_AU">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:site" content="@trytooldrop">
  <meta name="twitter:title" content="{e(title)}">
  <meta name="twitter:description" content="{e(desc)}">
  <meta name="twitter:image" content="{e(img_url)}">
  <meta property="og:image" content="{e(img_url)}">
  <meta property="og:image:width" content="{img_w}">
  <meta property="og:image:height" content="{img_h}">
  <meta property="og:image:alt" content="{e(img_alt)}">
  <link rel="canonical" href="{url}">
  <link rel="alternate" type="text/plain" title="llms.txt" href="/llms.txt">
  <link rel="icon" href="data:image/svg+xml,<svg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 100 100%22><text y=%22.9em%22 font-size=%2290%22>🛠️</text></svg>">
  <link rel="stylesheet" href="{CSS_HREF}">
  <script data-goatcounter="https://tooldrop.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>
{jsonld}
</head>
<body>
  <nav class="navbar"><div class="container">
    <a href="/" class="logo">🛠️ ToolDrop</a>
    <div class="nav-links">
      <a href="/">Home</a>
      <a href="/new-releases/">New Releases</a>
      <a href="/compare/">Compare</a>
      <a href="/reviews/">Reviews</a>
      <a href="{SUB}/subscribe" target="_blank" rel="noopener" data-goatcounter-click="newsletter-header" data-goatcounter-title="Newsletter link" data-goatcounter-referrer="__GC_PAGE__">Newsletter</a>
      <a href="/about/">About</a>
    </div>
    <button class="mobile-menu-btn" aria-label="Toggle menu">☰</button>
  </div></nav>
  {disc}<main>
{body}
  </main>
  <footer class="footer"><div class="container">
    <div class="footer-content">
      <div class="footer-brand"><span class="logo">🛠️ ToolDrop</span><p>AI tools for vibe coders and indie game devs</p></div>
      <div class="footer-links"><h4>Categories</h4><ul>{footer_cats}</ul></div>
      <div class="footer-links"><h4>Pages</h4><ul><li><a href="/">Home</a></li><li><a href="/new-releases/">New Releases</a></li><li><a href="/compare/">Comparisons</a></li><li><a href="/reviews/">Reviews</a></li><li><a href="{SUB}" target="_blank" rel="noopener" data-goatcounter-click="newsletter-click" data-goatcounter-title="Newsletter link" data-goatcounter-referrer="__GC_PAGE__">Newsletter</a></li><li><a href="/about/">About</a></li><li><a href="/disclosure/">Disclosure</a></li><li><a href="/advertise/">Advertise</a></li><li><a href="/how-we-make-money/">How we make money</a></li><li><a href="{XURL}" target="_blank" rel="noopener">X / Twitter</a></li></ul></div>
      <div class="footer-newsletter"><h4>Newsletter</h4><p>Get weekly AI tool updates</p><a href="{SUB}/subscribe" target="_blank" rel="noopener" class="btn btn-primary" data-goatcounter-click="subscribe-click" data-goatcounter-title="Subscribe on Substack" data-goatcounter-referrer="__GC_PAGE__">Subscribe on Substack →</a></div>
    </div>
    <div class="footer-bottom"><p>&copy; 2026 ToolDrop. Built for the indie dev community. <a href="/disclosure/">Affiliate disclosure</a> &middot; <a href="/how-we-make-money/">How we make money</a></p><p class="footer-disclosure">Some links are affiliate links; ToolDrop may earn a commission at no cost to you.</p></div>
  </div></footer>
  <script src="{JS_SRC}"></script>
</body>
</html>
'''
    doc = doc.replace("__GC_PAGE__", url)
    f = os.path.join(OUT, path.lstrip("/")) if path.endswith(".html") else os.path.join(OUT, path.strip("/"), "index.html")
    os.makedirs(os.path.dirname(f), exist_ok=True)
    open(f, "w").write(doc)
    if not noindex:
        pages.append(path); lastmods[path] = lastmod or TODAY

# ---- comparison pages (selection rules from the brief; facts come from tools.json) ----
def tagged(t, *names): return bool(tags_lc(t) & {n.lower() for n in names})
def has_free_way_in(t):
    return t["pricing"] == "free" or (t["pricing"] == "freemium" and re.search(r"\bfree\b|^open source", t.get("pricingNote",""), re.I))
def sel_pixel():
    ts = [t for t in tools if tagged(t, "pixel art", "sprites") or "Game Art & Sprites" in t["categories"]]
    return sorted(ts, key=lambda t: (not tagged(t, "pixel art"), not tagged(t, "sprites")))  # pixel art first; stable otherwise
def sel_audio():
    ts = [t for t in tools if "Audio, Music & SFX" in t["categories"] or tagged(t, "music", "SFX", "sound effects")]
    return sorted(ts, key=lambda t: "Audio, Music & SFX" not in t["categories"])
def sel_coding():
    return [t for t in tools if {"AI Coding Agents & IDEs", "App Builders"} & set(t["categories"])]
def sel_free():
    ts = [t for t in tools if has_free_way_in(t)]
    order = [c for c,_ in CATS]
    return sorted(ts, key=lambda t: (t["pricing"] != "free", order.index(t["categories"][0])))

def sel_3d():
    """3D category tools, with dedicated text/image-to-3D generators first.

    Sort is editorial, not paid: generators that export game-ready formats and
    work with Unity, Unreal or Godot come first; game engines, no-code makers
    and tools whose primary category is video come later. Ties keep tools.json order.
    """
    gen_tags = {"text-to-3d", "image-to-3d", "3d generation", "3d models", "text to 3d", "image to 3d"}
    engine_plats = {"Unity", "Unreal", "Godot"}
    export_fmts = {"GLB", "FBX"}
    deprioritize_tags = {"game engine", "game maker", "no-code", "browser games", "no-code games"}
    def score(t):
        tags = tags_lc(t)
        deprioritize = bool(tags & deprioritize_tags) or t["categories"][0] == "Video & Trailers"
        is_gen = bool(tags & gen_tags)
        engines = bool(engine_plats & set(t.get("platforms", [])))
        exports = bool(export_fmts & set(t.get("exportFormats", [])))
        return (deprioritize, not is_gen, not engines, not exports)
    return sorted((t for t in tools if "3D & Models" in t["categories"]), key=score)
def sel_voice():
    return [t for t in tools if "Voice" in t["categories"]]
def sel_video():
    return [t for t in tools if "Video & Trailers" in t["categories"]]
def sel_app_builders():
    return [t for t in tools if "App Builders" in t["categories"]]

def sel_game_makers():
    return [t for t in tools if tagged(t, "prompt to game", "game maker", "game studio") or
            ("Game Design & Narrative" in t["categories"] and
             any(kw in t["description"].lower() for kw in ["describe a game", "prompt into", "one-person game studio", "playable game", "playable browser game"]))]

def sel_code_review():
    return [t for t in tools if "Code Review & Testing" in t["categories"]]

def sel_godot():
    return [t for t in tools if "Godot" in t.get("platforms", []) or tagged(t, "godot")]

def sel_unity():
    return [t for t in tools if "Unity" in t.get("platforms", []) or tagged(t, "unity")]

def sel_deploy():
    return [t for t in tools if "Deploy & Hosting" in t["categories"]]

def sel_unreal():
    return [t for t in tools if "Unreal" in t.get("platforms", []) or tagged(t, "unreal")]

def sel_store_page():
    return [t for t in tools if "Marketing & Store Page Copy" in t["categories"]]

def sel_blender():
    return [t for t in tools if "Blender" in t.get("platforms", []) or tagged(t, "blender")]

def sel_roblox():
    """Roblox tools: match 'roblox' case-insensitively in name, description, tags, or Roblox platform."""
    def matches(t):
        if "Roblox" in t.get("platforms", []):
            return True
        if tagged(t, "Roblox"):
            return True
        blob = (t["name"] + " " + t.get("description", "")).lower()
        return "roblox" in blob
    return [t for t in tools if matches(t)]

def sel_mcp():
    return [t for t in tools if tagged(t, "MCP")]

def sel_prototypes():
    """Game-idea prototypes: existing game makers, plus interactive-story and world-model tools."""
    extra_tags = ("world model", "interactive worlds", "prototyping", "interactive stories", "branching narrative", "no-code games")
    names = {t["name"] for t in sel_game_makers()}
    return [t for t in tools if t["name"] in names or tagged(t, *extra_tags)]

def sel_animation():
    """Animation tools for games: sprite animation, character animation, motion capture, rigging."""
    keywords = ["animation", "animate", "rigging", "rig", "mocap", "motion capture", "motion", "skeletal"]
    game_cats = {"3D & Models", "Game Art & Sprites", "Game Design & Narrative"}
    def is_animation(t):
        text = (t["description"] + " " + " ".join(t.get("tags", []))).lower()
        if not (set(t["categories"]) & game_cats):
            return False
        return any(kw in text for kw in keywords)
    return sorted([t for t in tools if is_animation(t)], key=lambda t: (t["pricing"] != "free", t["pricing"] != "freemium"))

def sel_npc_dialogue():
    """NPC dialogue, game writing and narrative design tools (explicit allow-list)."""
    allow_list = {
        "Tryll Engine", "Inworld AI", "Sudowrite", "NovelAI", "OhMyGame",
        "Gemini 3.8 Flash TTS", "Mistral Voxtral 3", "Yoroll", "RPG Studio", "DSH Game Studio",
        "myPip", "Remix", "Nilo", "Rogue",
    }
    ts = [t for t in tools if t["name"] in allow_list]
    return sorted(ts, key=lambda t: (t["pricing"] != "free", t["pricing"] != "freemium"))



def sel_browser_games():
    """Browser and HTML5 games: makers, web export/hosting and related helpers."""
    tags = ("browser games", "web games", "HTML5 games")
    desc_kw = ("browser game", "html5 game", "html export")
    return [t for t in tools if tagged(t, *tags) or
            any(kw in t.get("description", "").lower() for kw in desc_kw)]


def sel_local_offline():
    """Local, offline, self-hosted or on-device AI tools.

    Needs a clear local runtime (tags or wording). Cloud products that only mention
    an optional desktop mode, or a 'local' wrapper around a hosted agent, stay off this list.
    """
    strong_tags = ("offline", "self-hosted", "on-device", "local model", "local AI")
    # Replit is a cloud IDE with an optional desktop app; QualityLayer wraps hosted coding agents.
    exclude = {"Replit", "QualityLayer"}
    def is_local(t):
        if t["name"] in exclude:
            return False
        if tagged(t, *strong_tags):
            return True
        blob = (t.get("description", "") + " " + " ".join(t.get("tags") or []) + " " + t.get("pricingNote", "")).lower()
        if "self-hosted" in blob and "self-hosted multiplayer" not in blob:
            return True
        local_phrases = ("runs locally", "run locally", "on-device", "on your own hardware",
                         "on your own computer", "on your own machine", "offline-first")
        if tagged(t, "local") or any(kw in blob for kw in local_phrases):
            if "plan-first workflow" in blob:
                return False
            return True
        return False
    return [t for t in tools if is_local(t)]


def sel_agent_skills():
    """Installable agent skills and skill libraries — distinct from the MCP tools page."""
    return [t for t in tools if tagged(t, "agent skill", "agent skills", "skills")]


def sel_agent_frameworks():
    return [t for t in tools if "Agent Frameworks" in t["categories"]]


def sel_open_source():
    """Open-source and open-weight tools: tagged 'open source' / 'open-source' / 'open weights'.

    Open status is checked per tool: the licence is in the tools.json listing and/or confirmed
    against the official repository or model card. Tools that only USE open models, or are a
    closed platform with one open-weights model, are excluded.
    """
    tags = ("open source", "open-source", "open weights")
    # Pika: closed creative platform; only H3 Flex is open-weights.
    exclude = {"Pika"}
    return [t for t in tools if tagged(t, *tags) and t["name"] not in exclude]

def sel_claude_code():
    """Tools tagged 'claude code' or explicitly built for/integrating with Claude Code."""
    return [t for t in tools if tagged(t, "claude code")]

def sel_concept_art_textures():
    """2D concept art, game illustration, and PBR/game texture tools."""
    keywords = ("concept art", "texture", "pbr", "material", "illustration")
    def matches(t):
        tags_text = " ".join(g.lower() for g in t.get("tags", []))
        desc = t.get("description", "").lower()
        cats = t.get("categories", [])
        if "Game Art & Sprites" not in cats and "3D & Models" not in cats:
            return False
        return any(kw in tags_text or kw in desc for kw in keywords)
    return [t for t in tools if matches(t)]

COMPARISONS = [
 dict(path="/compare/ai-pixel-art-tools/", h1="Best AI pixel art and sprite tools for indie game devs",
      title="Best AI Pixel Art & Sprite Tools for Game Devs | ToolDrop",
      desc="Compare AI pixel art, sprite and game art tools for indie devs: what each does, pricing and free tiers, side by side.",
      cats=["Game Art & Sprites"], select=sel_pixel, faq_topic="pixel art",
      intro="""Need sprites, tiles or animation frames without spending weeks in an editor? These are the AI tools in the ToolDrop directory for game art, with pixel art first. Pixel Lab is built specifically for pixel art sprites, animations and game assets, and it has a free tier. Ludo.ai is a game asset suite that covers sprites and 2D assets alongside 3D, audio and video, with free credits to start and an Indie plan from $15/mo (billed annually). For broader game art, Leonardo AI (free tier, from $12/mo) and Scenario (free tier, with custom models for style consistency) target game assets directly. Stable Diffusion is open source and runs locally, so you can use pixel art fine-tunes at no cost. Midjourney (from $10/mo) and OpenAI's GPT Image 2.5 (pay as you go via the API) are general image generators that are good for concept art. Prices are as listed by each vendor, in USD, and can change, so check before you commit."""),
 dict(path="/compare/ai-game-music-sfx-tools/", h1="AI music and sound effects tools for games",
      title="AI Music & Sound Effects Tools for Games | ToolDrop",
      desc="Compare AI music, soundtrack and sound effects (SFX) generators for indie games: what each does, pricing and free tiers.",
      cats=["Audio, Music & SFX", "Voice"], select=sel_audio, faq_topic="game music and SFX",
      intro="""A good soundtrack makes a small game feel finished. These tools from the ToolDrop directory generate music and audio you can use in your projects. Suno (free tier, Pro from $10/mo) and Udio (free tier) both create full tracks with vocals from a text prompt. Soundraw (from $16.99/mo) focuses on royalty-free background music trained only on in-house productions, which is handy if licensing worries you. For sound effects, Mirelo (free plan, Creator from €20/mo) generates footsteps, impacts, foley and ambience synced to your video, and Ludo.ai (free credits to start, Indie from $15/mo billed annually) includes audio in its game asset suite. ElevenLabs (free tier, Starter $6/mo) is best known for voice, but now does music generation too. Always check each tool's licence terms for commercial game releases."""),
 dict(path="/compare/ai-coding-agents-for-vibe-coding/", h1="AI coding agents and app builders for vibe coding",
      title="AI Coding Agents & App Builders for Vibe Coding | ToolDrop",
      desc="Compare AI coding agents, AI code editors and app builders for vibe coding: Grok Build (formerly Cursor), Copilot, OpenCode, Replit, Bolt, v0, Lovable and more.",
      cats=["AI Coding Agents & IDEs", "App Builders"], select=sel_coding, faq_topic="AI coding agent",
      intro="""Vibe coding means describing what you want and letting AI write the code. These are the coding agents, AI editors and app builders in the ToolDrop directory, side by side. If you want to stay in an editor, Grok Build, formerly Cursor (free tier, Premium $30/mo) and Zed (free, with Pro features) build AI into the IDE, and GitHub Copilot (from $10/mo) plugs into the editor you already use. OpenCode is an open-source coding agent that works in your terminal, desktop app or IDE, with free models included or your own provider's models. If you'd rather not touch a local setup, Replit and Bolt write, run and deploy code in the browser, Lovable builds full-stack web apps from plain-English descriptions, and v0 generates React components from text prompts. All four have a free tier. Claude and ChatGPT (both free tiers, $20/mo paid plans) are strong general coding assistants. Devin ($500/mo) is the autonomous end of the scale."""),
 dict(path="/compare/best-free-ai-tools-for-indie-devs/", h1="Best free AI tools for indie devs",
      title="Best Free AI Tools for Indie Devs | ToolDrop",
      desc="Free and free-tier AI tools for indie game devs and vibe coders, grouped by category: code, art, music, voice, 3D and more.",
      cats=[c for c,_ in CATS], select=sel_free, grouped=True, faq_topic="AI",
      intro="""Shipping on a shoestring? Every tool on this page is either completely free or has a free tier, according to the ToolDrop directory. Most of the fully free picks are open source: OpenCode for coding in your terminal, Stable Diffusion for images run locally, plus LangChain, Haystack, Semantic Kernel and the Vercel AI SDK for building AI features into your own game or app. Epherem is free during early access and scans AI-built apps for security problems. After those come the freemium favourites, so you can try before you pay. They include Grok Build (formerly Cursor) and Replit for code, Pixel Lab and Leonardo AI for art, Suno and Udio for music, and ElevenLabs for voice. Free tiers change often, so check the limits on each tool's site."""),
 dict(path="/compare/ai-3d-model-generators-for-games/", h1="Best AI 3D model generators for indie game devs",
      title="Best AI 3D Model Generators for Indie Game Devs | ToolDrop",
      desc="Compare AI 3D model generators for games: text-to-3D and image-to-3D tools, what each does, pricing and free tiers, side by side.",
      cats=["3D & Models"], select=sel_3d, faq_topic="3D model",
      order_note="Tools are grouped, not ranked: within each group, order isn't a judgement of quality.",
      intro="""Need props, characters or environments for your game without modelling every one by hand? These are the AI 3D tools in the ToolDrop directory, with dedicated text-to-3D and image-to-3D generators listed first. Meshy (free tier, Pro from $20/mo) and Tripo AI (free tier, Professional from $20/mo) turn text prompts or images into 3D models. Meshy outputs textured, print-ready models. Tripo AI exports GLB, FBX and OBJ for Unity, Unreal, Godot and Blender, and has an API. Kaedim (from $15/mo) converts 2D images into production-ready 3D models for games. Thrixel generates structured assets with labelled parts and works from coding agents like Claude Code, Codex and Cursor as well as the browser, though its pricing isn't published. Ludo.ai (free credits to start, Indie from $15/mo billed annually) covers 3D models alongside sprites, audio and video. Spline AI (free tier, Pro from $7/mo) is a 3D design tool aimed at interactive web experiences, and Luma AI (free tier) does photorealistic video, image and 3D generation. Prices are as listed by each vendor, in USD, and can change, so check before you commit."""),
 dict(path="/compare/ai-voice-generators-for-games/", h1="Best AI voice generators for game characters and voiceover",
      title="Best AI Voice Generators for Games & Voiceover | ToolDrop",
      desc="Compare AI voice generators for game characters, narration and trailers: text-to-speech, voice cloning, pricing and free tiers.",
      cats=["Voice"], select=sel_voice, faq_topic="voice",
      intro="""Need voices for characters, narration or a trailer? These are the AI voice tools in the ToolDrop directory. ElevenLabs (free tier, Starter $6/mo) is the best-known option for realistic speech and voice cloning, and it does music too. Fish Audio (free tier, Plus from $11/mo billed annually) focuses on expressive text-to-speech with emotion tags. Murf AI (free tier, from $19/mo) is built for studio-quality voiceovers in multiple languages and has a text-to-speech API. Inworld AI (pay-as-you-go) offers realtime text-to-speech, speech-to-text and speech-to-speech models for apps that need live voice. Resemble AI (contact for pricing) is aimed at enterprises, with voice cloning plus deepfake detection and voice watermarking. Mistral Voxtral 3 (usage-based API, $13 per 1M characters for Voxtral TTS 3) adds voice cloning with emotion and pace tags plus a real-time voice agent SDK. Phonon is Gradium's open-weight text-to-speech, small enough to run offline on phones, laptops and browsers; its 31m English model is Apache-2.0, while the larger and multilingual models are non-commercial unless licensed. Check each tool's licence and voice-cloning consent rules before you ship voices in a commercial release."""),
 dict(path="/compare/ai-video-trailer-tools-for-games/", h1="Best AI video and trailer tools for indie game devs",
      title="Best AI Video & Trailer Tools for Indie Game Devs | ToolDrop",
      desc="Compare AI video generators and editors for game trailers, devlogs and store page videos: what each does, pricing and free tiers.",
      cats=["Video & Trailers"], select=sel_video, faq_topic="video and trailer",
      intro="""A short trailer or devlog clip does a lot of work on a Steam page or social feed. These are the AI video tools in the ToolDrop directory. Runway (free tier, from $15/mo), Pika (free tier) and Kling AI (free Basic plan with watermarked exports, paid credit plans) generate video clips from text and images, and Kling 4.0 makes native 30-second clips with keyframes, sound effects and lip sync. Luma AI (free tier) does photorealistic video alongside image and 3D generation. Descript (free tier, from $15/mo) edits video by editing the transcript, which is handy for devlogs. Framefields is open source (Apache-2.0) and lets coding agents write motion graphics in TypeScript and render MP4s. HeyGen (free tier, from $29/mo) and Synthesia (from $30/mo) make AI avatar presenter videos, which suit explainers more than gameplay trailers. Prices are as listed by each vendor, in USD, and can change, so check before you commit."""),
 dict(path="/compare/ai-app-builders-for-vibe-coding/", h1="Best AI app builders for vibe coding",
      title="AI App Builders for Vibe Coding Compared | ToolDrop",
      desc="Compare AI app builders for vibe coding: Bolt, v0, Lovable, Replit, Floot, myPip and Remix, with pricing and free tiers.",
      cats=["App Builders"], select=sel_app_builders, faq_topic="app builder",
      intro="""Vibe coding lets you describe an app and watch AI build it. These are the dedicated app builders in the ToolDrop directory, all with free tiers. Bolt writes, runs and deploys full-stack web apps in the browser (free tier, Pro $25/mo). Lovable builds full-stack web apps from plain-English descriptions (free tier available). v0 by Vercel generates React components from text prompts (free tier, Plus $30/user/mo). Replit is a browser-based IDE with AI that codes, debugs and deploys (Free Starter, Core $20/mo, Pro $100/mo). Floot turns chat descriptions into full-stack apps with a database and user logins, and now publishes to iOS and Android (free tier, Pro $25/mo, Power $100/mo). myPip builds playable browser games from descriptions and publishes them with multiplayer and monetization (free, 40 free builds for new accounts). Remix lets you describe a game and an AI agent builds it, then publishes to remix.gg and mobile apps (free plan, Starter $5/mo, Pro $15/mo). Prices are as listed by each vendor and can change."""),
 dict(path="/compare/ai-game-makers/", h1="Best AI game makers for indie devs",
      title="Best AI Game Makers for Indie Devs | ToolDrop",
      desc="Compare AI game makers that turn a prompt into a playable game: OhMyGame, myPip, Remix, Higgsfield and more.",
      cats=["Game Design & Narrative", "App Builders"], select=sel_game_makers, faq_topic="AI game maker",
      intro="""Want to describe a game and have AI build it? These are the AI game makers in the ToolDrop directory that turn a prompt into a playable game or run a one-person AI game studio. OhMyGame is open source (Apache-2.0) and runs locally on macOS or Windows, drafting the design doc, generating art and audio, writing code and playtesting the build. myPip lets you vibe-code browser games by describing them, then publish with multiplayer and monetization (free, 40 free builds for new accounts). Remix builds games from descriptions and publishes them to remix.gg and mobile apps (free plan, Starter $5/mo, Pro $15/mo). Higgsfield Playable (free plan, Starter $15/mo) creates 2D or 3D browser games from a prompt or assets and connects to Claude via MCP. DSH Game Studio is an open-source DeepSeek Harness plugin that exports games as a single HTML file. Prices are as listed by each vendor and can change."""),
 dict(path="/compare/ai-code-review-testing-tools/", h1="Best AI code review and testing tools",
      title="Best AI Code Review & Testing Tools | ToolDrop",
      desc="Compare AI code review and testing tools: CodeRabbit, Qodo, Greptile, Epherem, heal.dev, Testifly and more.",
      cats=["Code Review & Testing"], select=sel_code_review, faq_topic="code review and testing",
      intro="""Shipping code that agents wrote? These are the AI code review and testing tools in the ToolDrop directory. CodeRabbit (free for open source, Essentials from $24/dev/mo annual) reviews pull requests with contextual feedback. Greptile (free Starter, Pro $30/seat/mo) understands your entire codebase to catch bugs and security issues. Qodo (free for individuals) generates tests and enforces coding standards. Epherem is free during early access and runs 55 security checks for exposed keys, open database tables and unsafe input. heal.dev learns how to run your app in a sandbox, hunts for bugs your code review missed, and files only what it can reproduce with a failing test. Testifly (30-day free trial) discovers user flows, writes end-to-end tests and self-heals when the UI changes. Reticle (open-source SDK, hosted free to start) makes your coding agent verify its own work by driving the running app. QualityLayer (paid) adds a plan-first workflow around any coding agent with a separate review agent. Entire (free for small teams) is a Git host built for agent-written code with review agents that score every push. AI CodeOps (free) is a browser platform where agents plan, build, review and test code on your repo. Prices are as listed by each vendor and can change."""),
 dict(path="/compare/ai-tools-for-godot/", h1="AI tools for Godot developers",
      title="Best AI Tools for Godot Developers | ToolDrop",
      desc="Compare AI tools that work with Godot: code assistants, 3D model generators, sprite tools and game makers, with pricing and free tiers.",
      cats=["Game Design & Narrative", "3D & Models", "Game Art & Sprites"], select=sel_godot, faq_topic="Godot",
      intro="""Building a game in Godot? These are the AI tools in the ToolDrop directory that support Godot as a platform or are tagged with Godot integration. Xogot is a Godot-based game engine on iPad and Mac with a built-in AI coding agent. Summer Engine is an AI-native 2D/3D game engine built on Godot, where a built-in agent or any MCP coding agent can build scenes, generate assets, test gameplay and export to desktop, web and mobile. Ziva is an AI assistant that connects to your Godot project, generates sprites and SFX, and can playtest the build. Aura Autopilot is an open-source MCP server that lets coding agents playtest Godot, Unreal and Unity games. OhMyGame is an open-source AI game studio that works with Godot, Unity, Unreal and Blender. For game asset generation, Meshy and Tripo AI export 3D models to formats Godot can import, and both have free tiers. 3D AI Studio also exports to Unity, Godot and Blender. In the Kimi Work desktop app, Kimi 3D Make can drive Godot, Unity, Unreal and Blender through local plugins. Prices are as listed by each vendor and can change."""),
 dict(path="/compare/ai-tools-for-unity/", h1="AI tools for Unity developers",
      title="Best AI Tools for Unity Developers | ToolDrop",
      desc="Compare AI tools that work with Unity: code assistants, 3D model generators, audio tools and testing, with pricing and free tiers.",
      cats=["3D & Models", "Game Art & Sprites", "Audio, Music & SFX"], select=sel_unity, faq_topic="Unity",
      intro="""Building a game in Unity? These are the AI tools in the ToolDrop directory that support Unity as a platform or are tagged with Unity integration. For 3D assets, Meshy and Tripo AI generate textured models and export to formats Unity imports, with free tiers for both. Thrixel generates structured 3D assets with labelled parts that work in Unity and Unreal. Ludo.ai covers 3D, sprites and audio for game devs and has a Unity integration. Kimi 3D Make can export to Unity format. For playtesting, Aura Autopilot is an open-source MCP that lets coding agents playtest Unity, Unreal and Godot games. OhMyGame works with Unity, Unreal, Godot and Blender. Ziva connects to Unity and Godot projects and can playtest the build. Tryll Engine is free until $200K revenue and runs on-device NPC AI for Unity and Unreal. Effigy exports to Unity format. SimplyStream's Strata can build and play Unreal projects. Prices are as listed by each vendor and can change."""),
 dict(path="/compare/ai-tools-for-roblox/", h1="AI tools for Roblox developers",
      title="Best AI Tools for Roblox Developers | ToolDrop",
      desc="Compare AI tools that work with Roblox: agents for Roblox Studio, game makers and sound effects, with pricing and free tiers.",
      cats=["AI Coding Agents & IDEs", "Game Design & Narrative", "Audio, Music & SFX"], select=sel_roblox,
      faq_topic="Roblox",
      intro="""Building a game on Roblox? These are the AI tools in the ToolDrop directory that mention Roblox. RoGenie is an AI agent that works inside Roblox Studio: describe a game in plain English and it plans, writes typed Luau, builds the map, UI and systems, then playtests as a player. It has a free plan (250K tokens per 5 hours) and paid plans from $5 a month. Roblox Build is Roblox's own AI game maker inside the Roblox mobile app: describe a game and a team of AI agents builds the world, assets, music, effects and logic, then you refine by chat and publish. It has free daily prompts with more credits available via Robux. Genex is a free, open-source (MIT) desktop app that makes games with AI agents in Unreal, Unity, Godot, Roblox Studio or Three.js. Awesome Game Dev Agent Skills is a free, open-source (Apache-2.0) skill pack covering 12 engines including Roblox. sfx-skill is a free, open-source (MIT) agent skill that creates sound effects with export settings for Godot, Unity, Unreal, Roblox and the web. Prices are as listed by each vendor and can change."""),
 dict(path="/compare/where-to-deploy-vibe-coded-apps/", h1="Where to deploy vibe-coded apps",
      title="Where to Deploy Vibe-Coded Apps | ToolDrop",
      desc="Compare deployment and hosting platforms for apps built with AI: Vercel, Netlify, Cloudflare Pages, Railway, Render, itch.io and more.",
      cats=["Deploy & Hosting"], select=sel_deploy, faq_topic="deploy and hosting",
      intro="""Built something with an AI coding agent? These are the deployment and hosting platforms in the ToolDrop directory for shipping your vibe-coded app. Vercel (free Hobby plan, Pro $20/mo per seat) handles Next.js and web apps with preview deploys and a global CDN. Netlify (free, Pro from $20/mo) deploys sites from Git with unlimited previews and functions. Cloudflare Pages (free for unlimited sites and bandwidth) is fast static and full-stack hosting on Cloudflare's network. Railway (free plan with $5/mo usage credit and free static websites, Hobby $5/mo) deploys backends, databases and workers billed per second, and hosts static sites free on its own CDN. Render (free Hobby workspace) hosts web services, Postgres and cron jobs with Sandboxes for AI agents. Spacefast (free Personal plan) is hosting made for what AI builds, from Automattic. For games, itch.io (free, open revenue share) hosts indie games including browser games. Floot (free tier) builds, hosts and deploys full-stack apps and can publish to iOS and Android. myPip (free) hosts browser games with multiplayer and leaderboards. Pando is open source and self-hosted. Runpod Agents lets coding agents deploy GPU workloads. Prices are as listed by each vendor and can change."""),
 dict(path="/compare/ai-tools-for-unreal/", h1="AI tools for Unreal Engine developers",
      title="Best AI Tools for Unreal Engine Developers | ToolDrop",
      desc="Compare AI tools that work with Unreal Engine: 3D assets, playtesting, publishing and game makers, with pricing and free tiers.",
      cats=["3D & Models", "Game Design & Narrative", "Deploy & Hosting"], select=sel_unreal,
      faq_topic="Unreal Engine",
      intro="""Building a game in Unreal Engine? These are the AI tools in the ToolDrop directory that list Unreal as a platform or are tagged with Unreal integration. For 3D assets, Meshy (free tier, Pro $20/mo, Premium $40/mo) and Tripo AI (free tier with 200 credits/mo, Professional $20/mo or $13/mo yearly) generate models you can use in Unreal. Thrixel outputs structured 3D assets with labelled parts and lists Unity and Unreal as platforms; its pricing is not published. Aura Autopilot is an open-source MCP server (Apache-2.0) that lets coding agents playtest Unreal, Unity and Godot games. OhMyGame is an open-source AI game studio that works with Unreal, Unity, Godot and Blender. Tryll Engine is free to develop with and ship until a game passes $200,000 gross revenue, then a 1% royalty, and runs on-device NPC AI for Unity and Unreal. SimplyStream Strata builds an Unreal Engine 5.8 or 6.0 project for the browser, puts it online and plays it to check it works (free with 2 Strata runs a day and $10 trial credits; Indie $25/mo, Studio $250/mo). Verse Engine has an Unreal plug-in that publishes a scene to a browser link (free plan with 3 GB storage and up to 3 games, then Starter $29/mo). Higgsfield's GPU Harness can rent a cloud computer with Unreal Engine preinstalled for Claude or ChatGPT to drive, but Higgsfield is not in the table below because its listing does not yet include Unreal as a platform or tag. Prices are as listed by each vendor and can change."""),
 dict(path="/compare/ai-store-page-tools-for-games/", h1="Best AI tools for game store pages, launch videos and marketing",
      title="Best AI Tools for Game Store Pages & Marketing | ToolDrop",
      desc="Compare AI tools for game store pages, launch videos and marketing copy: screenshots, motion, ads and landing pages, with pricing.",
      cats=["Marketing & Store Page Copy"], select=sel_store_page,
      faq_topic="store page and marketing",
      intro="""Need store-page art, launch videos or marketing copy for a game? These are the tools in the ToolDrop directory in the Marketing & Store Page Copy category. For screenshots and product UI, App Store Screenshots is a free, open-source (MIT) skill that scaffolds an editor for App Store and Google Play marketing screenshots, and Stageshow is a free, open-source (MIT) agent skill for polished product UI and animated cursor demos. Clayzo is free to create, embed and export launch videos and motion for your own sites and apps. Hera (free tier, paid plans from $20/mo) is a creative canvas for ads, launch videos and social posts. Ava Studio has a free plan (watermarked 720p) and a Launch plan at $59/mo billed annually ($69 monthly), and makes video ads and launch videos. Klistra is an AI motion-design studio for short launch videos and explainers, with a free start of 350 credits for the first 200 accounts, then Pro at $25/mo ($20/mo billed yearly). SurgePix includes 25 free credits a day, then Basic $9.90/mo. For more general marketing copy, Copy.ai has a free tier (Chat $29/mo), Anyword starts from $49/mo, Jasper's Pro plan is $69/seat/mo ($59 billed annually), and Writesonic starts at $99/mo. Hypotenuse AI does not publish a public price list. Prices are as listed by each vendor and can change."""),
 dict(path="/compare/ai-tools-for-blender/", h1="AI tools for Blender",
      title="Best AI Tools for Blender | ToolDrop",
      desc="Compare AI tools that work with Blender: 3D models, animation, publishing and game asset generators, with pricing and free tiers.",
      cats=["3D & Models", "Game Art & Sprites", "Game Design & Narrative"], select=sel_blender,
      faq_topic="Blender",
      intro="""Working in Blender? These are the AI tools in the ToolDrop directory that list Blender as a platform or are tagged with Blender integration. For 3D assets, Meshy (free tier, Pro $20/mo, Premium $40/mo) and Tripo AI (free tier with 200 credits/mo, Professional $20/mo or $13/mo yearly) both list a Blender integration, and 3D AI Studio (Basic $19, Studio $29, Pro $149/mo) also lists Blender as a platform. Scenario has a Blender platform listing and a free 50 credits a day, then Starter $15/mo and Pro $45/mo. Animatica is a Blender-focused animation tool: Choreographer is free (10 cloud generations/mo) and Marionette is $59 once. In the Kimi Work desktop app, Kimi 3D Make can drive Blender, Unity, Godot and Unreal through local plugins; it uses Kimi's shared membership quota (Plus $19/mo, Pro $39, Max $99, Ultra $199 internationally), and free-plan access to 3D Make is not confirmed. Verse Engine has a Blender plug-in that publishes a scene to a browser link (free plan, then Starter $29/mo). OhMyGame is an open-source AI game studio that works with Blender, Unity, Unreal and Godot. Higgsfield's GPU Harness can rent a cloud computer with Blender preinstalled for Claude or ChatGPT to drive, but Higgsfield is not in the table below because its listing does not yet include Blender as a platform or tag. Prices are as listed by each vendor and can change."""),
 dict(path="/compare/mcp-tools-for-vibe-coding/", h1="Best MCP tools for vibe coding and indie game devs",
      title="Best MCP Tools for Vibe Coding & Game Devs | ToolDrop",
      desc="Compare MCP tools for vibe coding and indie game devs: agents, game assets, audio, testing and launch setup, grouped by category.",
      cats=["Agent Frameworks", "AI Coding Agents & IDEs", "Deploy & Hosting", "Game Design & Narrative", "3D & Models", "Code Review & Testing", "Audio, Music & SFX", "Game Art & Sprites", "Video & Trailers", "App Builders"],
      select=sel_mcp, group_by="category", faq_topic="MCP",
      intro="""These are the tools in the ToolDrop directory tagged MCP, so a coding agent can drive them through the Model Context Protocol. The table below groups them by category. For launching or hosting, Shipyard sets up a domain, DNS, hosting, Postgres, email and Stripe for a vibe-coded app (one launch $50, or $299/mo after a 7-day trial, plus provider costs), and Verse Engine publishes a 3D scene or web game to a browser link (free plan, Starter $29/mo). AgentKit by Scalekit has a free $0/mo plan with 10,000 tool calls and 10,000 trigger events a month (Growth $99/mo), and Composio has a free Hobby plan with 100,000 tool calls a month (Pro $29/mo). TestSprite writes end-to-end tests (free plan with 150 credits/mo; Starter $19/mo after a free first month). Effigy is an open-source (MIT) local 3D tool with MCP access. Higgsfield, Ludo.ai, Suno, Audio Studio MCP and others in the table cover game assets, audio and video. Prices are as listed by each vendor and can change."""),
 dict(path="/compare/ai-game-idea-prototyping-tools/", h1="Best AI tools for prototyping a game idea",
      title="Best AI Tools for Prototyping a Game Idea | ToolDrop",
      desc="Compare AI tools for prototyping a game idea: playable story games, world models and prompt-to-game makers, with pricing and limits.",
      cats=["Game Design & Narrative", "App Builders", "Video & Trailers"], select=sel_prototypes,
      faq_topic="game-idea prototyping",
      intro="""Want to try a game idea quickly? These are the AI tools in the ToolDrop directory for prototyping a playable idea, including prompt-to-game makers plus two newer prototype tools. Genie 4 is Google DeepMind's interactive world model: it streams a 720p, 24fps world with synced audio from a text prompt or a 16:9 image. Sessions cap at 120 seconds, and scenes can drift after 60 to 90 seconds, so it suits a quick prototype of a mood or idea rather than a game you can ship. It is on the paid tier of the Gemini API only (no free tier): $1.50 per 1M input tokens, $9 per 1M text output tokens, and $17.50 per 1M video output tokens (about $0.10 per second, audio included). Yoroll turns a premise, script, images or clips into a playable branching story game without a game engine; plan prices are not published on yoroll.ai (in-app purchases in the mobile app, or the Yoroll team for creator billing). Higgsfield Playable (free plan with no credits and no commercial use; Starter $15/mo) builds a small 2D or 3D browser game from a prompt or your assets. Among the game makers, OhMyGame and DSH Game Studio are free and open source, myPip is a free AI game maker (new accounts get 40 free builds), Stoneleap is free during its public beta, Remix has a free plan then Starter $5/mo, Nilo has a free Starter plan then Builder $29.99/mo, and Wanaka Studio is free to start (see the site for paid plans). Rogue's pricing is not listed in our data. Prices are as listed by each vendor and can change."""),
 dict(path="/compare/ai-animation-tools-for-games/", h1="AI animation tools for games",
      title="AI Animation Tools for Games | ToolDrop",
      desc="Compare AI animation tools for games: sprite animation, character animation, motion capture, rigging and text-to-motion, with pricing.",
      cats=["3D & Models", "Game Art & Sprites", "Game Design & Narrative"], select=sel_animation,
      faq_topic="game animation",
      intro="""Need animations for your game without hand-keying every frame? These are the AI animation tools in the ToolDrop directory for sprite animation, character animation, motion capture and rigging. Animatica is a Blender add-on for character animation: Marionette ($59 one-time) lets you pose a humanoid by dragging a hand or foot while an offline pose model moves the rest, and Choreographer (free, 10 cloud generations/mo) generates motion from prompts. Viggle JST-2 (free to try, API from $0.01/credit) makes animation-ready 3D characters from a single image with no separate rigging, plus full-body motion from text or video exported as GLB or FBX. Scenario (free 50 credits/day, Starter $15/mo) includes text-to-motion with BVH export. Pixel Lab (free trial, Apprentice $12/mo) generates pixel art sprites and animations. Ludo.ai (free credits to start, Indie $15/mo) covers sprites and 3D with animation support. Tripo AI (free tier) and Meshy (free tier) generate textured 3D models, and Tripo AI's Agentic Canvas chains rigging into workflows. Effigy (free, open source MIT) runs locally and outputs rigged and animated 3D models. Spline AI (free tier) has web 3D animations. Lottie AI (free Starter, 10 generations) makes vector Lottie animations for UI motion. Prices are as listed by each vendor and can change."""),
 dict(path="/compare/ai-npc-dialogue-and-game-writing-tools/", h1="AI tools for game writing, NPC dialogue and narrative design",
      title="AI Tools for Game Writing & NPC Dialogue | ToolDrop",
      desc="Compare AI tools for game writing, NPC dialogue and narrative design: story generators, dialogue engines, voice and fiction assistants.",
      cats=["Game Design & Narrative", "Voice"], select=sel_npc_dialogue,
      faq_topic="game writing and NPC dialogue",
      intro="""Need dialogue for NPCs, branching stories or game scripts? These are the AI tools in the ToolDrop directory for game writing and narrative design. For NPC dialogue and in-game AI characters, Tryll Engine (free until $200K revenue, then 1% royalty) runs on-device NPC AI for Unity and Unreal with text-to-speech, so characters understand plain language and respond within your rules. Inworld AI (pay-as-you-go) offers realtime TTS, STT and speech-to-speech for apps that need live voice. For writing fiction and game scripts, Sudowrite (Hobby $19/mo, Professional $29/mo, Max $59/mo) is an AI writing assistant for story generation and editing. NovelAI (from $10/mo) covers storytelling, narrative content and world-building. OhMyGame (free, open source Apache-2.0) drafts design docs and interactive stories. For voice acting on those scripts, Gemini 3.8 Flash TTS (free tier) has 2,000+ voices with per-line acting direction, handy for NPC voices. Mistral Voxtral 3 ($13 per 1M characters) has voice cloning with emotion and pace tags. For interactive stories and game makers that handle narrative, Yoroll turns premises into playable branching story games, RPG Studio (Indie Dev $25/mo) makes 2D RPGs with an AI agent for maps and events, and DSH Game Studio (free, open source) exports browser games as a single HTML file. myPip (free), Remix (free plan, Starter $5/mo), Nilo (Starter free, Builder $29.99/mo) and Rogue also handle game logic and dialogue as part of building the game. Prices are as listed by each vendor and can change."""),
 dict(path="/compare/ai-agent-frameworks/", h1="Best AI agent frameworks for vibe coding and indie game devs",
      title="Best AI Agent Frameworks for Vibe Coders | ToolDrop",
      desc="Compare AI agent frameworks for vibe coding and indie game devs: open-source SDKs, MCP gateways, orchestration and hosting, with pricing.",
      cats=["Agent Frameworks"], select=sel_agent_frameworks,
      faq_topic="agent framework",
      intro="""Need a framework, gateway or place for coding agents to run? These are the tools in the ToolDrop directory in the Agent Frameworks category. For open-source SDKs and platforms, LangChain is open source (LangSmith is paid), Semantic Kernel is Microsoft's open-source SDK for integrating LLMs into applications, Haystack is an open-source orchestration framework with enterprise support available, and the Vercel AI SDK is an open-source TypeScript toolkit for building AI applications and agents. Vercel fx is an open-source (Apache 2.0) coding agent from Vercel Labs that you can script or embed. AutoGPT has a free tier and a Pro plan at $50/mo. CrewAI is open source, with an enterprise option available. For connecting agents to other apps, AgentKit by Scalekit is an MCP gateway with a free $0/mo plan (10,000 tool calls and 10,000 trigger events a month; Growth $99/mo), and Composio has a free Hobby plan with 100,000 tool calls a month (Pro $29/mo). Rerun is an open-source (AGPL) coworker platform with a 5-day free trial (a card is required), then Pro at $29/mo for 5 Coworkers and 500 credits. OpenMail gives agents their own email inboxes (free plan at €0/mo for 3 inboxes and 3,000 emails/mo; Pro €9/mo plus usage). Cloudbrowser offers managed cloud browsers for agents (free plan with 1 browser-hour a month, after a verified email; Basic $20/mo). Glasshand rents a real dedicated iPhone ($60/mo) or Mac ($90/mo) for agents, with no free tier listed. Hy Memory is Tencent Hunyuan's open-source (Apache-2.0) memory framework for agents. For games, DSH Game Studio is a free, open-source plugin that turns a prompt into a 2D or 3D browser game, and Inworld AI offers realtime TTS, STT and speech-to-speech on pay-as-you-go pricing. The table below also includes NitroStack, BAND, SuperPlane, Open Duet, Paradev, Runpod for Agents, Volcano, Happy, Hub, Pax and UI SDK by Vercel. Prices are as listed by each vendor and can change."""),

 dict(path="/compare/ai-tools-for-browser-games/", h1="Best AI tools for browser and HTML5 games",
      title="Best AI Tools for Browser and HTML5 Games | ToolDrop",
      desc="Compare AI tools for browser and HTML5 games: prompt-to-game makers, web export and hosting, with pricing and free tiers.",
      cats=["Game Design & Narrative", "Deploy & Hosting"], select=sel_browser_games, group_by="category",
      faq_topic="browser and HTML5 games",
      intro="""Need a game that plays in a browser, or an HTML5 file you can host yourself? These are the AI tools in the ToolDrop directory for making, exporting or hosting browser and HTML5 games. Rosebud AI (free plan with 10,000 credits a week in eligible regions; Indie Dev $15/mo, 10x Dev $30/mo, Pro $50/mo, Scale $100/mo) builds 2D and 3D web games from a prompt, with project-code download and a Windows export on Pro and higher. Pixelfork (free 300 credits a month; Lite $15/mo, Pro $25/mo) outputs plain HTML5 and JavaScript and can export an Android APK even on the free plan. Tesana (free plan for personal, non-commercial use; Pro $25/mo, Max $50/mo, Ultra $200/mo) builds games you play in the browser, with commercial rights and web, macOS and Windows export on paid plans. PlayDrop (Basic $0 with daily credits; Plus $19.99/mo, Pro $99.99/mo) hosts 2D and 3D browser games and can publish from ChatGPT, Claude or Codex without spending PlayDrop credits. Websim lets you describe a game or experiment and share it on a remixable feed, including a no-Websim-charge path that uses your own ChatGPT account. Astrocade turns a short idea into a game you can publish in its feed; an official blog FAQ says the app, the games and creation have no ads and are free. Gemini Canvas, inside the Gemini app, can turn a prompt into a shareable browser game or app and is available to all Gemini users. The table also includes itch.io, myPip, Rogue, Nilo, Higgsfield, DSH Game Studio, Patch, Stoneleap, Verse Engine, Yoroll, Relu Spatial, SimplyStream Strata, Kimi 3D Make, Our Silly Games, PlayCraft, Game DNA, Rocketcrab Nova and Claude Code Game Studios where they make or host a browser or HTML5 game. This page is about games that run in a browser, which is narrower than the prompt-to-game makers page. Prices are as listed by each vendor and can change."""),
 dict(path="/compare/local-offline-ai-tools-for-indie-devs/", h1="Best local, offline and self-hosted AI tools for indie game devs",
      title="Best Local and Offline AI Tools for Indie Game Devs | ToolDrop",
      desc="Compare local, offline and self-hosted AI tools for indie game devs: coding models, image and 3D pipelines, voice, Godot plugins and more, with pricing.",
      cats=["AI Coding Agents & IDEs", "Game Art & Sprites", "3D & Models"], select=sel_local_offline, group_by="category",
      faq_topic="local or offline AI",
      intro="""Want to run AI on your own machine, offline or on a server you host, instead of sending every prompt to a cloud account? These are the tools in the ToolDrop directory that are tagged offline, self-hosted, on-device or local model, or that clearly say they run locally. This is a different filter from the free-tools page, which is about price, not where the work runs. Ollama (MIT) runs open models on your own hardware with no subscription; optional cloud plans include Pro at $20/mo or $200/yr and Max at $100/mo. ComfyUI is a free, open-source (GPL-3.0) node-based visual AI app you can run on your own hardware; Comfy Cloud is optional (5 free Standard runs on signup, then Standard $20/mo or $16/mo billed yearly). Aider is a free, open-source (Apache-2.0) terminal coding assistant that can use local or cloud models; you pay your model provider. Godot AI Assistant Hub is a free, open-source (MIT) Godot plugin that talks to a provider you choose, including local Ollama, and does not run models itself. Effigy is a free, open-source local pipeline for textured, rigged 3D and sprite sheets. Recursive Flint is a free open-weight coding model for laptops, Hex does on-device voice dictation, and Tryll Engine runs on-device NPC AI for Unity and Unreal. The table also includes other local or self-hosted listings such as Stable Diffusion, Phonon, FireVoice, Audio Studio MCP, Lumina SFX, Animatica, Pando, SuperPlane, Open Duet, Hub, CXAgent, Hy Memory and Editroom. Prices are as listed by each vendor and can change."""),
 dict(path="/compare/agent-skills-for-game-dev/", h1="Best agent skills for vibe coding and indie game devs",
      title="Best Agent Skills for Game Dev and Vibe Coding | ToolDrop",
      desc="Compare agent skills and skill libraries for vibe coding and indie game devs: engine, sprite, audio and launch packs, with pricing.",
      cats=["Game Design & Narrative", "AI Coding Agents & IDEs"], select=sel_agent_skills, group_by="category",
      faq_topic="agent skills",
      intro="""Agent skills are short playbooks your coding agent loads for one job. That is a different idea from MCP servers, which connect an agent to a tool or an API — some products offer both, and those can appear on both pages. These are the skill packs and skill libraries in the ToolDrop directory. Awesome Game Dev Agent Skills is a free, open-source (Apache-2.0) set of 79 game-dev skills plus a router for Godot, Unity, Unreal and nine other engines. Claude Code Game Studios is a free, open-source (MIT) project template that turns Claude Code into a studio workflow, with dozens of agents and slash-command skills, and starts by building a playable browser game. godogen (free, MIT) adds engine-guide and asset-gen skills for Claude Code, Codex and Antigravity. Agent Sprite Forge (free, MIT) turns one approved still into a game-ready 2D sprite set for Godot, Aseprite or the web. The table also includes individual skills such as Lumina SFX, riffsheet, Stageshow, App Store Screenshots, Clayzo and SurgePix, and libraries or platform tooling such as Skillbox, Beacon, Unity CLI, ngrok, UI SDK by Vercel and Appxiom. Prices are as listed by each vendor and can change."""),
 dict(path="/compare/open-source-ai-tools-for-indie-devs/", h1="Best open-source AI tools for indie game devs",
      title="Best Open-Source AI Tools for Indie Game Devs | ToolDrop",
      desc="Compare open-source and open-weight AI tools for indie game devs and vibe coders: coding agents, local art and 3D, voice, frameworks and skills, with licences.",
      cats=["AI Coding Agents & IDEs", "Agent Frameworks", "Game Design & Narrative", "Game Art & Sprites", "Video & Trailers", "Code Review & Testing"], select=sel_open_source, group_by="category",
      faq_topic="open-source AI",
      intro="""Want AI tools whose code or weights you can read, run and change? These are the tools in the ToolDrop directory tagged open source or open weights, where each listing names the licence or points to the source. This is a different filter from the free-tools page: a free tier is about price, while open source is about the licence. An open-source app can still need a paid model, and a free hosted tool can be closed source. Open source also does not automatically mean the model weights, or the assets you generate, are free to ship in a commercial game, so check the licence of each model you use. For coding, OpenCode is an open-source terminal, desktop and IDE agent with free models included or your own provider, Aider is a free open-source (Apache-2.0) terminal coding assistant, Qwen Code is Alibaba's open-source terminal coding agent, and Pax is Pydantic's open-source terminal coding agent (beta). Ollama (MIT) runs open models on your own hardware, and ComfyUI is a free, open-source (GPL-3.0) node-based visual AI app you can run locally. For game art and 3D, Effigy (MIT) is a local pipeline for textured, rigged 3D and sprite sheets, and Stable Diffusion's open-weight image models are self-hostable under Stability AI's own licence terms, so read them before you ship commercially. For game-dev workflows, Awesome Game Dev Agent Skills (Apache-2.0), Claude Code Game Studios (MIT), godogen (MIT) and Godot AI Assistant Hub (MIT) add engine knowledge to the coding agent you already use. For building your own AI features, LangChain and Haystack are open-source frameworks. The table is grouped by category and also includes voice, video, testing, hosting and agent tools. Prices are as listed by each vendor and can change."""),
 dict(path="/compare/ai-tools-for-claude-code/", h1="Best AI Tools & Extensions for Claude Code",
      title="Best AI Tools & Extensions for Claude Code | ToolDrop",
      desc="Compare AI tools and extensions that work with Claude Code: MCP servers, game dev skills, audio, video and playtesting.",
      cats=["AI Coding Agents & IDEs", "Agent Frameworks", "Game Design & Narrative"], select=sel_claude_code, group_by="category",
      faq_topic="Claude Code",
      intro="""These are the AI tools in the ToolDrop directory tagged Claude Code, so they work with Claude's coding agent via MCP or as skills you can install. The table is grouped by category. For game dev, Our Silly Games generates games with Claude and exports to mobile, and Awesome Game Dev Agent Skills is a free, open-source (Apache-2.0) skill pack covering 12 engines. Claude Code Game Studios (MIT) turns Claude Code into a studio workflow. For audio, Audio Studio MCP and sfx-skill let Claude generate sound effects, and riffsheet generates music assets. For video, v2.video is an AI motion studio with an MCP server. For testing and playtesting, AgentMon Live monitors agent sessions and Hexby runs Claude's tests in a browser sandbox. QualityLayer adds a plan-first review workflow. Many of these tools are free or open source. Prices are as listed by each vendor and can change."""),
 dict(path="/compare/ai-concept-art-and-texture-tools/", h1="Best AI Concept Art & Game Texture Tools",
      title="Best AI Concept Art & Game Texture Tools | ToolDrop",
      desc="Compare AI tools for concept art, game illustration and PBR textures: 2D art generators and texture pipelines for indie devs.",
      cats=["Game Art & Sprites", "3D & Models"], select=sel_concept_art_textures,
      faq_topic="concept art and textures",
      intro="""Need concept art, game illustrations or PBR textures without commissioning every piece? These are the AI tools in the ToolDrop directory for 2D concept art and game texture generation. For concept art, Leonardo AI (free tier, from $12/mo) and Scenario (free tier, with custom models for style consistency) target game assets directly. FLUX 3.1 Image is a free, open-weight image model you can run locally or via API. ComfyUI (GPL-3.0) is a node-based image pipeline that runs locally. For textures and materials, 3D AI Studio (Basic $19, Studio $29, Pro $149/mo) generates PBR textures alongside 3D models. Meshy (free tier, Pro $20/mo) and Tripo AI (free tier, Professional $20/mo) can generate textured 3D models for games. FoliMesh specialises in foliage textures. For game-ready sprite sets, Agent Sprite Forge (MIT) and Effigy (MIT) are free and open source. This page fills the gap between pixel art and 3D models, so it covers illustration-style 2D and PBR textures. Prices are as listed by each vendor and can change."""),

]

def names_list(ts):
    links = [f'<a href="{tool_path(t)}">{e(t["name"])}</a>' for t in ts]
    return links[0] if len(links) == 1 else ", ".join(links[:-1]) + " and " + links[-1]

def at_a_glance(ts):
    """Generate a data-derived 'At a glance' paragraph for compare pages."""
    total = len(ts)
    free_count = sum(1 for t in ts if t["pricing"] == "free")
    freemium_count = sum(1 for t in ts if t["pricing"] == "freemium")
    paid_count = sum(1 for t in ts if t["pricing"] == "paid")
    commercial_yes = sum(1 for t in ts if cu(t) == "yes")
    commercial_checked = sum(1 for t in ts if cu(t) != "unknown")
    plat_counts = {}
    for t in ts:
        for p in plats(t):
            plat_counts[p] = plat_counts.get(p, 0) + 1
    top_plats = sorted(plat_counts.items(), key=lambda x: -x[1])[:3]
    lines = [f"This comparison lists {total} tools."]
    pricing_parts = []
    if free_count:
        pricing_parts.append(f"{free_count} free")
    if freemium_count:
        pricing_parts.append(f"{freemium_count} freemium")
    if paid_count:
        pricing_parts.append(f"{paid_count} paid")
    if pricing_parts:
        lines.append(f"Pricing: {', '.join(pricing_parts)}.")
    if commercial_checked:
        if commercial_yes:
            lines.append(f"Commercial use: {commercial_yes} of {commercial_checked} verified tools allow commercial use.")
        else:
            lines.append(f"Commercial use: {commercial_checked} tools have verified commercial-use status.")
    if top_plats:
        plat_strs = [f"{plat_label(p)} ({c})" for p, c in top_plats]
        lines.append(f"Most common platforms: {', '.join(plat_strs)}.")
    return " ".join(lines)

def join_names(items):
    """Join a list of names with commas and 'and': ['A', 'B', 'C'] -> 'A, B and C'."""
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + " and " + items[-1]

PRESERVE_CASE = {"MIT", "Apache 2.0", "Apache-2.0", "GPL", "AGPL", "BSD", "BYO", "API", "CLI", "SDK", "MCP", "AI", "3D", "2D", "TTS", "SFX", "OSS"}
def smart_lower_note(note):
    """Lowercase the leading word only when appropriate, preserving licence/tech acronyms."""
    if not note:
        return ""
    words = note.split()
    result = []
    for i, w in enumerate(words):
        w_upper = w.upper().rstrip(",.:;!?()[]")
        if w_upper in PRESERVE_CASE or w.rstrip(",.:;!?()[]") in PRESERVE_CASE:
            result.append(w)
        elif i == 0:
            result.append(w[0].lower() + w[1:] if len(w) > 1 else w.lower())
        else:
            result.append(w)
    return " ".join(result)

def generate_faqs(ts, cp):
    """Generate 2-3 FAQ Q&A pairs from tools data for a compare page."""
    faqs = []
    category_name = cp.get("faq_topic") or (cp["cats"][0].lower() if cp["cats"] else "tools")
    
    open_source_page = "/open-source-ai-tools-for-indie-devs/" in cp["path"]
    # Q1: What is the best free X tool?
    free_tools = [t for t in ts if t["pricing"] == "free"]
    freemium_tools = [t for t in ts if t["pricing"] == "freemium" and has_free_way_in(t)]
    if open_source_page:
        pass  # custom FAQs below: generic "best free" / "cheapest" wording is misleading here
    elif free_tools or freemium_tools:
        if free_tools:
            picked = [t["name"] for t in free_tools[:3]]
            names = join_names(picked)
            answer = f"The completely free options in this comparison are {names}."
            if free_tools[0].get("pricingNote"):
                note = smart_lower_note(free_tools[0]['pricingNote'].split(';')[0])
                answer += f" {free_tools[0]['name']} is {note}."
        else:
            names = join_names([t["name"] for t in freemium_tools[:3]])
            answer = f"Tools with a free tier include {names}. Each has limits on the free plan, so check the vendor's site for details."
        faqs.append((f"What is the best free {category_name} tool?", answer))
    
    # Q2: Which tool is cheapest?
    priced_tools = [(t, t.get("spend", {}).get("medium") or 999) for t in ts if t.get("spend") and t["spend"].get("medium") is not None]
    if priced_tools and not open_source_page:
        priced_tools.sort(key=lambda x: x[1])
        cheapest = [p for p in priced_tools if p[1] == priced_tools[0][1]]
        if priced_tools[0][1] == 0:
            names = join_names([t[0]["name"] for t in cheapest[:3]])
            answer = f"For typical use, {names} can be free or very low cost. Check each tool's free tier limits."
        else:
            t = cheapest[0][0]
            answer = f"For typical use, {t['name']} has an estimated monthly cost around ${int(cheapest[0][1])}/mo. {t.get('pricingNote', '').split(';')[0]}."
        faqs.append((f"Which {category_name} tool is cheapest?", answer))
    
    # Q3: path-specific first, then category fallbacks
    if "/ai-tools-for-unreal/" in cp["path"]:
        faqs.append(("Which AI tools work directly with Unreal Engine?", "Aura Autopilot lets coding agents playtest Unreal, Unity and Godot games. OhMyGame works with Unreal, Unity, Godot and Blender. Tryll Engine runs on-device NPC AI for Unity and Unreal. SimplyStream Strata builds an Unreal Engine 5.8 or 6.0 project for the browser. Verse Engine has an Unreal plug-in for publishing a scene to a browser link. Meshy, Tripo AI and Thrixel list Unreal as a platform for 3D assets."))
    elif "/ai-store-page-tools-for-games/" in cp["path"]:
        faqs.append(("Which tools are for launch videos and store screenshots?", "App Store Screenshots is a free, open-source skill for App Store and Google Play marketing screenshots. Stageshow is a free, open-source skill for product UI and animated cursor demos. Clayzo, Hera, Ava Studio and Klistra are listed for launch videos, ads or motion design. Check each tool's licence before you use the output commercially."))
    elif "/ai-tools-for-blender/" in cp["path"]:
        faqs.append(("Which AI tools work directly with Blender?", "Animatica and Scenario list Blender as a platform. Verse Engine has a Blender plug-in for publishing a scene to a browser link. OhMyGame works with Blender, Unity, Unreal and Godot. Meshy, Tripo AI and 3D AI Studio also list Blender. In the Kimi Work desktop app, Kimi 3D Make can drive Blender through local plugins."))
    elif "/mcp-tools-for-vibe-coding/" in cp["path"]:
        faqs.append(("What does the MCP tag mean on these tools?", "Every tool on this page is tagged MCP in the ToolDrop directory, which means it can be driven through the Model Context Protocol by a coding agent such as Claude, Cursor or Codex. The table is grouped by category, and each listing has its own notes on pricing and what the tool does."))
    elif "/ai-agent-frameworks/" in cp["path"]:
        faqs.append(("How does this compare to the MCP tools page?", "Some tools appear on both pages if they are in the Agent Frameworks category and tagged MCP, including AgentKit by Scalekit, Composio, OpenMail, NitroStack and Runpod for Agents. This page is the full Agent Frameworks category. The MCP tools page lists every tool tagged MCP, grouped by category."))
    elif "/agent-skills-for-game-dev/" in cp["path"]:
        faqs.append(("How does this compare to the MCP tools page?", "This page lists installable agent skills and skill libraries (playbooks your coding agent loads for one job). The MCP tools page lists every tool tagged MCP, which are servers or connectors, grouped by category. A tool can appear on both pages if it offers skills and an MCP server."))
    elif "/open-source-ai-tools-for-indie-devs/" in cp["path"]:
        shown = [n for n in ("OpenCode", "Aider", "Qwen Code", "Effigy", "Godot AI Assistant Hub") if any(t["name"] == n and t["pricing"] == "free" for t in ts)]
        faqs.append(("Which open-source AI tools are completely free?", f"{len(free_tools)} of the {len(ts)} tools on this page are listed as free, including {', '.join(shown[:-1])} and {shown[-1]}. Free here means the software costs nothing: many still need your own model subscription or API key, and freemium listings such as ComfyUI and Ollama charge only for optional cloud plans."))
        faqs.append(("How is this different from the free AI tools page?", "The free-tools page is about price (free or a free tier). This page is about the licence: tools tagged open source or open weights, with the licence named in each listing or checked against the official repository. An open-source tool can still need a paid model, and a free hosted tool can be closed source."))
        faqs.append(("Can I use these tools and their output in a commercial game?", "Not automatically. A software licence such as MIT, Apache-2.0, GPL-3.0 or AGPL-3.0 covers the code, not necessarily the model weights or the assets you generate. For example, Phonon's 31m English model is Apache-2.0, but its 40m and multilingual models are CC BY-NC, and Stable Diffusion's models come under Stability AI's own licence terms. Check the licence of each model and asset before you ship."))
    elif "/local-offline-ai-tools-for-indie-devs/" in cp["path"]:
        faqs.append(("How is this different from the free AI tools page?", "The free-tools page is about price (free or a free tier). This page is about where the work runs: on your machine, offline, or on a server you host. An open-source or local tool can still need a paid model, and a free hosted tool can be closed source."))
    elif "/ai-tools-for-browser-games/" in cp["path"]:
        faqs.append(("How is this different from the AI game makers page?", "The game-makers page is about tools that turn a prompt into a playable game, including ones that do not export to the web. This page is only tools for games that run in a browser or export to HTML5, including hosting and export helpers such as itch.io."))

    elif "/ai-game-idea-prototyping-tools/" in cp["path"]:
        faqs.append(("Can I ship a finished game with these tools?", "Some of these tools are game makers that can publish a playable game, including myPip, Remix, OhMyGame, Nilo, Stoneleap, Wanaka Studio, Rogue and DSH Game Studio. Genie 4 is not a way to ship a game: sessions cap at 120 seconds, and scenes can drift after 60 to 90 seconds, so it is for a quick prototype of a mood or idea. Yoroll makes a playable branching story game you can share; it is not a traditional game engine."))
    elif "/ai-game-makers/" in cp["path"]:
        faqs.append(("Which AI game maker is best for beginners?", "myPip and Remix let you describe a game in plain English and publish it with free tiers. OhMyGame is more powerful but requires running locally with your own API keys."))
    elif "/ai-tools-for-godot/" in cp["path"]:
        faqs.append(("Which AI tools integrate directly with Godot?", "Xogot is a Godot-based game engine with a built-in AI agent. Summer Engine is an AI-native game engine built on Godot. Ziva connects to your Godot project. Aura Autopilot lets coding agents playtest Godot games."))
    elif "/ai-tools-for-unity/" in cp["path"]:
        faqs.append(("Which AI tools integrate directly with Unity?", "Ludo.ai has a Unity integration. Tryll Engine runs on-device NPC AI for Unity. Effigy and Thrixel export to Unity format. Aura Autopilot and Ziva can playtest Unity games."))
    elif "/ai-tools-for-roblox/" in cp["path"]:
        faqs.append(("What are the best AI tools for Roblox?", "RoGenie is an AI agent that works inside Roblox Studio, writing Luau and playtesting your game. Roblox Build is Roblox's own AI game maker in the mobile app. Genex is an open-source desktop app that makes games for Roblox Studio and other engines."))
    elif "/ai-game-music-sfx-tools/" in cp["path"]:
        faqs.append(("Which tool is best for game soundtracks?", "Suno and Udio generate full tracks with vocals. Soundraw focuses on royalty-free background music with copyright-safe licensing."))
    elif "/ai-npc-dialogue-and-game-writing-tools/" in cp["path"]:
        faqs.append(("Which tool is best for branching dialogue?", "Tryll Engine runs on-device NPC AI for Unity and Unreal. OhMyGame drafts design docs and interactive stories. Yoroll turns premises into playable branching story games."))
    elif "/ai-concept-art-and-texture-tools/" in cp["path"]:
        faqs.append(("Which tool is best for PBR textures?", "3D AI Studio generates PBR textures alongside 3D models. Meshy and Tripo AI can generate textured 3D models. FoliMesh specialises in foliage textures."))
    elif "App Builders" in cp["cats"]:
        faqs.append(("Which app builder is best for beginners?", "For beginners, Bolt and Lovable let you describe what you want in plain English and handle the code, deployment and hosting. Both have free tiers to try before you pay."))
    elif "Game Art & Sprites" in cp["cats"]:
        pixel_tools = [t for t in ts if tagged(t, "pixel art")]
        if pixel_tools:
            names = join_names([t["name"] for t in pixel_tools[:2]])
            verb = "is" if len(pixel_tools[:2]) == 1 else "are"
            faqs.append(("Which tool is best for pixel art?", f"For pixel art specifically, {names} {verb} designed for pixel-style sprites and game assets."))
    elif "3D & Models" in cp["cats"]:
        faqs.append(("Which 3D tool is best for game assets?", "Meshy and Tripo AI both generate game-ready 3D models from text or images and have free tiers. Kaedim focuses on production-ready models from 2D images."))
    elif "Voice" in cp["cats"]:
        faqs.append(("Which voice tool supports voice cloning?", "ElevenLabs, Fish Audio and Resemble AI all support voice cloning. Check each tool's consent and licensing requirements before using cloned voices commercially."))
    elif "Video & Trailers" in cp["cats"]:
        faqs.append(("Which video tool is best for game trailers?", "Runway, Pika and Kling AI generate video from text and images, good for trailer clips. Descript is better for editing devlogs with its transcript-based editing."))
    elif "Audio, Music & SFX" in cp["cats"]:
        faqs.append(("Which tool is best for game soundtracks?", "Suno and Udio generate full tracks with vocals. Soundraw focuses on royalty-free background music with copyright-safe licensing."))
    elif "Deploy & Hosting" in cp["cats"]:
        faqs.append(("Which hosting platform is best for AI-built apps?", "Vercel, Netlify and Cloudflare Pages all have free tiers and work with apps built by AI coding agents. Spacefast is specifically designed for AI-built projects. Railway and Render handle backends and databases."))
    elif "Code Review & Testing" in cp["cats"]:
        faqs.append(("Which code review tool works with AI-generated code?", "CodeRabbit and Greptile review pull requests, including AI-generated ones. Epherem specifically scans AI-built apps for security issues like exposed keys and open database tables."))

    return faqs[:3]  # Return at most 3 FAQs

def faq_html(faqs):
    """Generate visible FAQ HTML section."""
    items = "\n".join(f'<dt>{e(q)}</dt>\n<dd>{e(a)}</dd>' for q, a in faqs)
    return f'<section class="section"><div class="container prose prose-wide"><h2 class="section-title">FAQ</h2>\n<dl class="faq-list">\n{items}\n</dl></div></section>'

def faqpage_ld(faqs):
    """Generate FAQPage JSON-LD."""
    return ld({"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faqs]})
def how_to_choose(ts):
    rules = [
        ("Completely free", lambda t: t["pricing"] == "free", "Listed as free in our data (pricing note: open source, self-hosted or early access)."),
        ("Free tier or free credits, paid upgrades", lambda t: t["pricing"] == "freemium" and has_free_way_in(t), "Try before you pay; check each tool's limits."),
        ("Paid only", lambda t: t["pricing"] == "paid", "No free tier listed in our data."),
        ("Pricing not published", lambda t: t["pricing"] == "unknown" or "not published" in t.get("pricingNote","").lower(), "Check the vendor's site for current pricing."),
        ("Open source", lambda t: tagged(t, "open source") or t.get("pricingNote","").lower().startswith("open source"), "Tagged or listed as open source."),
        ("Runs locally", lambda t: tagged(t, "local", "self-hosted") or "self-hosted" in t.get("pricingNote","").lower(), "Tagged as local or self-hosted."),
        ("In the browser", lambda t: any("browser" in g for g in tags_lc(t)), "Tagged as browser-based."),
        ("In the terminal", lambda t: tagged(t, "terminal"), "Tagged as a terminal tool."),
        ("API or MCP access", lambda t: tagged(t, "API", "MCP"), "Tagged with API or MCP, handy if you want to drive it from code or a coding agent."),
    ]
    items = []
    for label, fn, note in rules:
        m = [t for t in ts if fn(t)]
        if m and len(m) < len(ts) or (m and label.startswith("Completely")):
            items.append(f"<li><strong>{label}:</strong> {names_list(m)}. <span class=\"muted\">{note}</span></li>")
    return "<ul class=\"choose-list\">" + "\n".join(items) + "</ul>"
def compare_table(ts):
    rows = "".join(f'''<tr><td data-label="Tool"><a href="{tool_path(t)}">{e(t["name"])}</a></td><td data-label="What it does">{e(t["description"])}</td><td data-label="Pricing">{e(price_text(t))}</td><td data-label="Categories">{" · ".join(f'<a href="/category/{slug(c)}/">{e(c)}</a>' for c in t["categories"])}</td><td data-label="Link">{visit_link(t, "Visit →", "compare table", cls="")}</td></tr>\n''' for t in ts)
    return f'''<div class="table-wrap"><table class="compare-table"><thead><tr><th scope="col">Tool</th><th scope="col">What it does</th><th scope="col">Pricing</th><th scope="col">Categories</th><th scope="col">Link</th></tr></thead>
<tbody>
{rows}</tbody></table></div>'''
def comparisons_for_cat(c): return [cp for cp in COMPARISONS if c in cp["cats"] and not cp.get("grouped")]
def compare_links(cps):
    if not cps: return ""
    return '<p class="compare-links">Compare: ' + " · ".join(f'<a href="{cp["path"]}">{e(cp["h1"])}</a>' for cp in cps) + "</p>"

def pill_group(label, gid, pills):
    """Accessible filter group: visible label names the group; pills are toggle buttons."""
    btns = "".join(f'<button type="button" class="filter-pill{" active" if i == 0 else ""}" aria-pressed="{"true" if i == 0 else "false"}" data-filter-type="{gid}" data-filter-value="{e(v)}">{e(l)}</button>' for i,(l,v) in enumerate(pills))
    return f'  <div class="filter-group" role="group" aria-labelledby="fl-{gid}"><span class="filter-label" id="fl-{gid}">{label}</span><div class="filter-pills">{btns}</div></div>\n'
RIGHTS_FILTER = (pill_group("Commercial use:", "commercial", [("Any", "all"), ("Allowed", "yes"), ("Paid plans only", "paid"), ("Allowed with limits", "limited"), ("Not allowed", "no"), ("Not verified", "unknown")]) +
                 pill_group("Export format:", "format", [("Any", "all")] + FORMAT_PILLS) +
                 pill_group("Platform:", "platform", [("Any", "all")] + [(plat_label(p), p.lower()) for p in PLATFORMS if any(p in t.get("platforms", []) for t in tools)]) +
                 pill_group("Scripting / API:", "scripting", [("Any", "all")] + [(l, v) for l, v in SCRIPTING_PILLS if any(v in scripting_tokens(t) for t in tools)]) +
                 f'  <p class="spend-caveat">{e(RIGHTS_CAVEAT)} Tools we haven\'t checked yet show as "Not verified" and are hidden when you pick a format, platform or scripting filter. Platforms come from each vendor\'s site, {_platforms_range_text()}. {e(SCRIPTING_CAVEAT)}</p>\n')

# ================= build =================
shutil.rmtree(OUT, ignore_errors=True); shutil.copytree("static", OUT)
# Home
pills = "".join(f'<button class="filter-pill" data-filter-type="category" data-filter-value="{e(c.lower())}">{i} {e(c)}</button>' for c,i in CATS)
catcards = "".join(f'<div class="category-card"><div class="icon">{i}</div><h3><a href="/category/{slug(c)}/">{e(c)}</a></h3><p class="count">{len(in_cat(c))} tools</p></div>' for c,i in CATS)
cmpcards = "".join(f'<div class="category-card"><div class="icon">⚖️</div><h3><a href="{cp["path"]}">{e(cp["h1"])}</a></h3><p class="count">{len(cp["select"]())} tools compared</p></div>' for cp in COMPARISONS)
home = f'''<section class="hero"><div class="container">
  <h1>AI Tools for Creators</h1>
  <p class="subtitle">Discover the best AI tools for vibe coders and indie game devs. From coding agents to art generators, find everything you need to build.</p>
  <form class="search-container" role="search" action="/" method="get" onsubmit="return false"><span class="search-icon">🔍</span><input type="search" name="q" id="tool-search" class="search-box" placeholder="Search tools, tags, or engines..." aria-label="Search tools"></form>
</div></section>
<section class="section"><div class="container"><div class="filter-section">
  <div class="filter-group"><span class="filter-label">Filter by category:</span><div class="filter-pills"><button class="filter-pill active" data-filter-type="category" data-filter-value="all">All</button>{pills}</div></div>
  <div class="filter-group"><span class="filter-label">Filter by pricing:</span><div class="filter-pills"><button class="filter-pill active" data-filter-type="pricing" data-filter-value="all">All</button><button class="filter-pill" data-filter-type="pricing" data-filter-value="free">Free</button><button class="filter-pill" data-filter-type="pricing" data-filter-value="freemium">Freemium</button><button class="filter-pill" data-filter-type="pricing" data-filter-value="paid">Paid</button></div></div>
  <div class="filter-group"><span class="filter-label">Est. monthly spend — my usage:</span><div class="filter-pills"><button class="filter-pill" data-filter-type="usage" data-filter-value="light">Light</button><button class="filter-pill active" data-filter-type="usage" data-filter-value="medium">Medium</button><button class="filter-pill" data-filter-type="usage" data-filter-value="heavy">Heavy</button></div></div>
  <div class="filter-group"><span class="filter-label">Budget:</span><div class="filter-pills"><button class="filter-pill active" data-filter-type="budget" data-filter-value="any">Any</button><button class="filter-pill" data-filter-type="budget" data-filter-value="0">Free</button><button class="filter-pill" data-filter-type="budget" data-filter-value="10">Under $10</button><button class="filter-pill" data-filter-type="budget" data-filter-value="25">Under $25</button><button class="filter-pill" data-filter-type="budget" data-filter-value="50">Under $50</button></div></div>
  <p class="spend-caveat">Light = hobby or occasional use, Medium = a regular solo dev, Heavy = daily heavy use. {e(SPEND_CAVEAT)} Tools with unknown pricing are hidden when a budget is picked.</p>
{RIGHTS_FILTER}</div></div></section>
<section class="section browse"><div class="container"><div class="section-header"><h2 class="section-title">🔥 Latest Releases</h2><a href="/new-releases/" class="section-link">View all →</a></div>
{grid(newest()[:6])}
</div></section>
<section class="section browse"><div class="container"><div class="section-header"><h2 class="section-title">📂 Browse by Category</h2></div><div class="categories-grid">{catcards}</div></div></section>
<section class="section browse"><div class="container"><div class="section-header"><h2 class="section-title">⚖️ Compare Tools</h2><a href="/compare/" class="section-link">All comparisons →</a></div><div class="categories-grid">{cmpcards}</div></div></section>
<section class="section browse"><div class="container"><div class="section-header"><h2 class="section-title">⭐ Featured Tools</h2></div>
{grid([t for t in tools if t.get("featured")])}
</div></section>
<section class="section"><div class="container"><div class="section-header"><h2 class="section-title">🛠️ All Tools <span class="count-pill">{len(tools)}</span></h2></div>
<p id="results-count" class="results-count" role="status" aria-live="polite" data-total="{len(tools)}">Showing all {len(tools)} tools</p>
{grid(tools, "filtered-tools")}
<div id="no-results" class="no-results" style="display: none;"><h3>No tools match</h3><p>Nothing fits that search and these filters. Try fewer filters or a different word.</p><p><button type="button" class="btn btn-secondary" id="clear-filters">Clear search and filters</button></p></div>
</div></section>
{SUBSCRIBE}'''
home_ld = ld({"@type": "WebSite", "name": "ToolDrop", "url": SITE + "/", "inLanguage": "en-AU",
              "description": "A directory of AI tools for vibe coders and indie game devs, organised by use case, with a weekly newsletter.",
              "potentialAction": {"@type": "SearchAction", "target": {"@type": "EntryPoint", "urlTemplate": SITE + "/?q={search_term_string}"},
                                  "query-input": "required name=search_term_string"}}) + "\n" + \
          ld({"@type": "Organization", "name": "ToolDrop", "url": SITE + "/", "sameAs": [XURL, SUB]})
page("/", "AI Tools for Vibe Coders & Indie Game Devs | ToolDrop", "Discover the best AI tools for indie game development and vibe coding. Find AI coding agents, art generators, music tools, voice synthesis, and more.", home, home_ld)

# Categories
SPEND_FILTER = home[home.index('  <div class="filter-group"><span class="filter-label">Est. monthly'):home.index('</p>\n</div>', home.index('spend-caveat'))+4]
SPEND_FILTER = f'<div class="filter-section">{SPEND_FILTER}</div>'   # slice above now also carries RIGHTS_FILTER (licence + format pills)
assert RIGHTS_FILTER.strip() in SPEND_FILTER
for c,i in CATS:
    ts = in_cat(c)
    path = f"/category/{slug(c)}/"
    bc, bcld = crumbs([("Home", "/"), (c, path)])
    sponsored_ts = [t for t in ts if t.get("sponsored")]
    sponsored_block = (
        '<div class="sponsored-spot" aria-label="Sponsored"><div class="section-header"><h2 class="section-title">Sponsored</h2></div>\n'
        + grid(sponsored_ts) + "\n</div>"
    ) if sponsored_ts else ""
    body = f'''<section class="hero hero-small"><div class="container">{bc}<h1>{i} {e(c)}</h1><p class="subtitle">{len(ts)} AI tools for {e(c.lower())}, picked for vibe coders and indie game devs.</p>{compare_links(comparisons_for_cat(c))}</div></section>
<section class="section"><div class="container">{SPEND_FILTER}{sponsored_block}<p id="results-count" class="results-count" role="status" aria-live="polite" data-total="{len(ts)}">Showing all {len(ts)} tools</p>{grid(ts, "filtered-tools")}<div id="no-results" class="no-results" style="display: none;"><h3>No tools match</h3><p>Try a bigger budget, a lighter usage level, or a different licence, format, platform or scripting filter.</p><p><button type="button" class="btn btn-secondary" id="clear-filters">Clear filters</button></p></div></div></section>{SUBSCRIBE}'''
    title = f"Best AI Tools for {c} | ToolDrop"
    if len(title) > 60: title = f"AI Tools for {c} | ToolDrop"
    names = ", ".join(t["name"] for t in ts[:4])
    page(path, title, clip(f"{len(ts)} AI tools for {c.lower()} for indie game devs and vibe coders, incl. {names}. Compare pricing and free tiers."),
         body, bcld + "\n" + itemlist(f"AI tools for {c}", tl(ts)), max(t["dateAdded"] for t in ts))

# New releases
nr = newest()
bc, bcld = crumbs([("Home", "/"), ("New Releases", "/new-releases/")])

def _build_new_releases_page():
    """Build the /new-releases/ page with monthly groupings and summary."""
    from collections import OrderedDict
    # Group tools by month (YYYY-MM)
    by_month = OrderedDict()
    for t in nr:
        ym = t["dateAdded"][:7]  # YYYY-MM
        by_month.setdefault(ym, []).append(t)
    
    # Find the newest dateAdded for reproducible date calculations
    newest_date = max(t["dateAdded"] for t in nr)
    newest_dt = parse_ymd(newest_date)
    
    # Count tools added in last 30 days (relative to newest dateAdded for reproducibility)
    from datetime import timedelta
    cutoff = newest_dt - timedelta(days=30)
    last_30 = sum(1 for t in nr if parse_ymd(t["dateAdded"]) > cutoff)
    
    # Get the three newest tool names
    newest_names = [t["name"] for t in nr[:3]]
    if len(newest_names) == 3:
        newest_str = f"{newest_names[0]}, {newest_names[1]} and {newest_names[2]}"
    elif len(newest_names) == 2:
        newest_str = f"{newest_names[0]} and {newest_names[1]}"
    else:
        newest_str = newest_names[0] if newest_names else ""
    
    # Build the summary paragraph
    summary = (f'<p>Updated <time datetime="{newest_date}">{nicedate(newest_date)}</time>. '
               f'ToolDrop added {last_30} tools in the last 30 days. {len(nr)} new releases listed. '
               f'Newest: {newest_str}.</p>')
    
    # Build month jump list
    jump_links = []
    for ym in by_month.keys():
        y, m = map(int, ym.split("-"))
        month_name = date(y, m, 1).strftime("%b %Y")
        jump_links.append(f'<a href="#{ym}">{month_name}</a>')
    jump_list = '<nav class="month-jump" aria-label="Jump to month">' + " · ".join(jump_links) + '</nav>'
    
    # Build monthly sections
    sections = []
    for ym, month_tools in by_month.items():
        y, m = map(int, ym.split("-"))
        month_name = date(y, m, 1).strftime("%B %Y")
        count = len(month_tools)
        sections.append(f'<section class="section" id="{ym}"><div class="container">'
                        f'<h2 class="section-title">{month_name} ({count} {"tool" if count == 1 else "tools"})</h2>'
                        f'{grid(month_tools, show_date=True)}</div></section>')
    
    body = f'''<section class="hero hero-small"><div class="container">{bc}<h1>🔥 New Releases</h1>
<p class="subtitle">The newest AI tools for vibe coders and indie game devs, most recent first.</p>
{summary}
{jump_list}
</div></section>
{"".join(sections)}{SUBSCRIBE}'''
    
    # Generate title (max 60 chars)
    newest_month = date(int(newest_date[:4]), int(newest_date[5:7]), 1).strftime("%b %Y")
    title = f"New AI Tools for Game Devs & Vibe Coders ({newest_month}) | ToolDrop"
    if len(title) > 60:
        title = f"New AI Tools for Game Devs ({newest_month}) | ToolDrop"
    
    # Generate description (max 160 chars)
    desc = f"{last_30} new AI tools added in the last 30 days. Latest: {newest_month}. For indie game devs and vibe coders."
    if len(desc) > 160:
        desc = f"{last_30} AI tools added this month for indie game devs and vibe coders, newest first."
    
    # CollectionPage JSON-LD
    collection_ld = ld({
        "@type": "CollectionPage",
        "name": "New AI Tool Releases",
        "url": SITE + "/new-releases/",
        "description": "The newest AI tools added to ToolDrop for vibe coders and indie game devs.",
        "dateModified": newest_date,
        "isPartOf": {"@type": "WebSite", "name": "ToolDrop", "url": SITE + "/"}
    })
    
    return title, desc, body, bcld + "\n" + itemlist("New AI tool releases", tl(nr)) + "\n" + collection_ld, newest_date

_nr_title, _nr_desc, _nr_body, _nr_ld, _nr_lastmod = _build_new_releases_page()
page("/new-releases/", _nr_title, _nr_desc, _nr_body, _nr_ld, _nr_lastmod)

# ---- hands-on reviews ----
REVIEWS = [
    {
        "slug": "tripo",
        "path": "/reviews/tripo/",
        "tool_slug": "tripo-ai",
        "headline": "Tripo hands-on: from prompt to game-ready mesh",
        "title": "Tripo hands-on: from prompt to game-ready mesh | ToolDrop",
        "desc": "Hands-on Tripo review: a Christmas cat model, 4.8 million triangles down to 48,000 with Decimate, or 9,870 faces with Tripo retopology.",
        "datePublished": "2026-11-27",
        "index_blurb": "From a Christmas cat prompt to Blender, then Decimate and retopology to get the mesh game-ready.",
    },
    {
        "slug": "meshy",
        "path": "/reviews/meshy/",
        "tool_slug": "meshy",
        "headline": "Meshy hands-on: from concept art to a rigged, animated character",
        "title": "Meshy Review: Concept Art to Rigged Character | ToolDrop",
        "desc": "Hands-on Meshy review: a treasure chest prop and a rigged, animated adventurer, checked in Blender. Each asset cost 81 credits, with caveats.",
        "datePublished": "2026-12-21",
        "index_blurb": "A treasure chest and a full adventurer character, from concept image to rigged, animated GLB and FBX, checked in Blender.",
    },
]
REVIEW_BY_TOOL = {r["tool_slug"]: r for r in REVIEWS}

def review_manifest(slug):
    path = f"data/{slug}-review-images.json"
    if not os.path.exists(path):
        return {}
    return json.load(open(path))

def review_fig(man, key, alt, caption=None, eager=False, compact=False):
    info = man.get(key)
    if not info:
        return ""
    loading = "eager" if eager else "lazy"
    fp = ' fetchpriority="high"' if eager else ""
    cls = "review-figure review-figure-compact" if compact else "review-figure"
    cap = f"\n<figcaption>{e(caption)}</figcaption>" if caption else ""
    return (f'<figure class="{cls}">\n'
            f'<img src="{e(info["src"])}" alt="{e(alt)}" width="{info["width"]}" height="{info["height"]}" '
            f'loading="{loading}"{fp} decoding="async">{cap}\n</figure>\n')

# Tool pages
def similar(t):

    scored = []
    for x in tools:
        if x is t: continue
        sc, st = len(set(x["categories"]) & set(t["categories"])), len(tags_lc(x) & tags_lc(t))
        if sc or st: scored.append((-sc, -st, x["name"].lower(), x))
    return [s[-1] for s in sorted(scored, key=lambda s: s[:3])][:4]   # never ranked by affiliate status
for t in tools:
    path = tool_path(t)
    c0 = t["categories"][0]
    cats = " · ".join(f'<a href="/category/{slug(c)}/">{e(c)}</a>' for c in t["categories"])
    sim = similar(t)
    assert 1 <= len(sim) <= 4, t["name"]
    tags = "".join(f'<span class="tag">{e(g)}</span>' for g in t.get("tags", []))
    bc, bcld = crumbs([("Home", "/"), (c0, f"/category/{slug(c0)}/"), (t["name"], path)])
    in_cmp = [cp for cp in COMPARISONS if t in cp["select"]()]
    sw = {"@type": "SoftwareApplication", "name": t["name"], "url": t["url"], "description": t["description"],
          "applicationCategory": APPCAT.get(c0, "BusinessApplication"), "dateModified": t["lastChecked"]}
    os_list = [p for p in plats(t) if p in ("Web", "Windows", "macOS", "Linux", "iOS", "Android")]
    if os_list: sw["operatingSystem"] = ", ".join(os_list)
    elif any("browser" in g for g in tags_lc(t)): sw["operatingSystem"] = "Web"
    if t["pricing"] in ("free", "freemium"):
        sw["offers"] = {"@type": "Offer", "price": "0", "priceCurrency": "USD"}
    elif t.get("offerPrice"):
        sw["offers"] = {"@type": "Offer", "price": t["offerPrice"]["price"], "priceCurrency": t["offerPrice"]["currency"]}
    if t.get("spend"):
        sw["additionalProperty"] = {"@type": "PropertyValue", "name": "Estimated monthly spend (USD, rough estimate)", "value": spend_text(t),
                                    "description": f'Light {t["spend"]["light"]}, medium {t["spend"]["medium"]}, heavy {t["spend"]["heavy"] if t["spend"]["heavy"] is not None else "not listed"} USD/mo. {t["spend"]["basis"]}. {spend_caveat_for(t)}'}
    if t.get("tags"): sw["keywords"] = ", ".join(t["tags"])
    sponsored = ' <span class="sponsored-badge">Sponsored</span>' if t.get("sponsored") else ""
    deal_b = deal_badge(t)
    body = f'''<section class="hero hero-small"><div class="container">{bc}
<h1>{e(t["name"])}{' <span class="new-badge">New</span>' if t.get("newRelease") else ""}{sponsored}{deal_b}</h1><p class="subtitle">{e(t["description"])}</p>
<p>{visit_link(t, f"Visit {e(t['name'])} →", "tool page button")}</p></div></section>
{deal_box(t)}{plan_note_box(t)}{editors_note_box(t)}{review_teaser_box(t)}<section class="section"><div class="container"><article class="tool-details">
<dl><dt>Categories</dt><dd>{cats}</dd><dt>Pricing</dt><dd><span class="tag pricing">{e(PRICE_LABEL.get(t["pricing"], t["pricing"]))}</span> {e(t.get("pricingNote",""))}</dd><dt>Est. monthly spend</dt><dd>{spend_dd(t)}</dd><dt>Commercial use</dt><dd>{cu_dd(t)}</dd><dt>Export formats</dt><dd>{formats_dd(t)}</dd><dt>Platforms</dt><dd>{platforms_dd(t)}</dd><dt>Scriptable via</dt><dd>{scripting_dd(t)}</dd><dt>Website</dt><dd>{visit_link(t, e(t["url"]), "tool page link", cls="")}</dd><dt>Added</dt><dd>{nicedate(t["dateAdded"])}</dd><dt>Last checked</dt><dd>{nicedate(t["lastChecked"])} <small class="muted">(the last time we reviewed or updated this listing)</small></dd></dl>
<p class="spend-caveat">{e(rights_caveat_for(t))}{" " + e(SCRIPTING_CAVEAT) if scripting_values(t) else ""}</p>
<div class="tags">{tags}</div>{compare_links(in_cmp)}</article></div></section>
<section class="section"><div class="container"><div class="section-header"><h2 class="section-title">Similar tools</h2></div>{grid(sim)}</div></section>{TOOL_SUBSCRIBE}'''
    title = f"{t['name']}: pricing, features & alternatives | ToolDrop"
    if len(title) > 65: title = f"{t['name']}: pricing & alternatives | ToolDrop"
    if len(title) > 65: title = f"{t['name']} | ToolDrop"
    page(path, title, clip(f"{t['name']}: {t['description']}"), body, ld(sw) + "\n" + bcld, max(t["dateAdded"], t["lastChecked"]))

# Comparison pages
for cp in COMPARISONS:
    ts = cp["select"]()
    assert ts, cp["path"]
    bc, bcld = crumbs([("Home", "/"), ("Compare", "/compare/"), (cp["h1"], cp["path"])])
    if cp.get("grouped"):
        sections = []
        for kind, lab in (("free", "Completely free"), ("freemium", "Free tier or free credits")):
            sub = [t for t in ts if t["pricing"] == kind]
            for c,i in CATS:
                g = [t for t in sub if t["categories"][0] == c]
                if g: sections.append(f'<h3>{lab}: {i} {e(c)}</h3>\n{compare_table(g)}')
        tables = "\n".join(sections)
    elif cp.get("group_by") == "category":
        sections = []
        used = set()
        for c,i in CATS:
            g = [t for t in ts if t["categories"][0] == c]
            if g:
                used.update(id(t) for t in g)
                sections.append(f'<h3>{i} {e(c)}</h3>\n{compare_table(g)}')
        leftover = [t for t in ts if id(t) not in used]
        if leftover:
            sections.append(f'<h3>Other</h3>\n{compare_table(leftover)}')
        tables = "\n".join(sections)
        assert tables, cp["path"]
    else:
        tables = compare_table(ts)

    rel_cats = " · ".join(f'<a href="/category/{slug(c)}/">{e(c)}</a>' for c in cp["cats"])
    faqs = generate_faqs(ts, cp)
    faq_section = faq_html(faqs) if faqs else ""
    faq_ld = faqpage_ld(faqs) if faqs else ""
    glance = at_a_glance(ts)
    order_note = f'<p class="muted">{e(cp["order_note"])}</p>\n' if cp.get("order_note") else ""
    body = f'''<section class="hero hero-small"><div class="container">{bc}<h1>{e(cp["h1"])}</h1></div></section>
<section class="section"><div class="container prose prose-wide"><p>{e(cp["intro"])}</p>
<p><strong>At a glance:</strong> {e(glance)}</p>
<p class="muted">Prices and details come from the ToolDrop directory and are as listed by each vendor. They can change, so check each tool's site.</p></div></section>
<section class="section"><div class="container"><h2 class="section-title">Side by side <span class="count-pill">{len(ts)} tools</span></h2>
{order_note}{tables}</div></section>
<section class="section"><div class="container prose prose-wide"><h2 class="section-title">How to choose</h2>
{how_to_choose(ts)}
<p>Related categories: {rel_cats}</p></div></section>
{faq_section}{SUBSCRIBE}'''
    page(cp["path"], cp["title"], cp["desc"], body, itemlist(cp["h1"], tl(ts)) + "\n" + bcld + ("\n" + faq_ld if faq_ld else ""), max(t["dateAdded"] for t in ts))

# Compare hub
bc, bcld = crumbs([("Home", "/"), ("Compare", "/compare/")])
page("/compare/", "Compare AI Tools for Game Devs & Vibe Coders | ToolDrop", "Side-by-side comparisons of AI tools for indie game devs and vibe coders: pixel art, music and SFX, coding agents and free tools.",
     f'''<section class="hero hero-small"><div class="container">{bc}<h1>⚖️ Compare AI tools</h1><p class="subtitle">Side-by-side tables built from the ToolDrop directory, with pricing and what each tool does.</p></div></section>
<section class="section"><div class="container"><div class="categories-grid">{cmpcards}</div></div></section>{SUBSCRIBE}''',
     bcld + "\n" + itemlist("ToolDrop comparisons", [(cp["h1"], cp["path"]) for cp in COMPARISONS]))

# Hands-on reviews
def build_tripo_review():
    r = next(x for x in REVIEWS if x["slug"] == "tripo")
    tool = next(t for t in tools if t["slug"] == r["tool_slug"])
    man = review_manifest("tripo")
    hero = review_fig(
        man, "hero",
        "A fully textured 3D model of a grey and white cat in a Santa hat and red scarf, sitting in front of a decorated Christmas tree with gift boxes, generated in Tripo.",
        "The model Tripo generated from the prompt: a cat wearing a Santa hat, sitting in front of a Christmas tree.",
        eager=True,
    )
    blender_import = review_fig(
        man, "blender-import",
        "The Santa cat and Christmas tree model selected in Blender's Material Preview after import through Tripo's DCC Bridge.",
        "The model imported into Blender through Tripo's DCC Bridge.",
    )
    stats_orig = review_fig(
        man, "blender-stats-original",
        "Blender's statistics overlay after import, showing 4,809,762 triangles.",
        "Blender's statistics after import: 4,809,762 triangles.",
        compact=True,
    )
    decimate_stats = review_fig(
        man, "blender-decimate-stats",
        "Blender's statistics overlay after a Decimate modifier at a 0.01 ratio, showing 48,096 triangles.",
        "After Decimate at a 0.01 ratio: 48,096 triangles.",
        compact=True,
    )
    decimate_preview = review_fig(
        man, "blender-decimate-preview",
        "The decimated Santa cat model in Blender's Material Preview, with textures still looking close to the original.",
        "The decimated model in Blender's Material Preview.",
    )
    decimate_wire = review_fig(
        man, "blender-decimate-wireframe",
        "Wireframe view in Blender of the decimated mesh, showing a dense, uneven triangle mesh that still reads as the cat, tree and baubles.",
        "Wireframe view of the Decimate mesh in Blender.",
    )
    retopo_shaded = review_fig(
        man, "tripo-retopo-shaded",
        "The retopologised Santa cat and Christmas tree model in Tripo, still fully textured.",
        "The retopology result in Tripo's shaded view, still fully textured.",
    )
    retopo_wire = review_fig(
        man, "tripo-retopo-wireframe",
        "Tripo's retopology result with a wireframe overlay, showing a clean, even triangle mesh.",
        "Tripo retopology (Triangle mode at 10,000) in wireframe view: 9,870 faces.",
    )
    bc, bcld = crumbs([("Home", "/"), ("Reviews", "/reviews/"), (r["headline"], r["path"])])
    cta = f'<p class="review-cta">{visit_link(tool, f"Visit {e(tool["name"])} →", "review page button")}</p>'
    body = f'''<section class="hero hero-small review-hero"><div class="container">{bc}
<h1>{e(r["headline"])}</h1>
<p class="subtitle review-byline">{nicedate(r["datePublished"])}</p>
{cta}</div></section>
<section class="section review-body"><div class="container prose prose-wide">
<p>Tripo is an AI tool that turns a text prompt or image into a 3D model. That makes it handy for quickly getting characters and props into a game. I tested it from prompt to Blender to see how usable the output is for an actual game project.</p>
<h2>The prompt</h2>
<p>"A cat wearing a Santa hat sitting in front of a Christmas tree." It took a couple of minutes to generate. The result came out fully textured, with plenty of detail in the face, bows and baubles. I like the details of the model and the lighting looks great on it as well. It looks just how I imagined it to be.</p>
{hero}
<h2>Getting it into Blender</h2>
<p>Tripo's DCC Bridge sends models straight into Blender. To set it up, download the Tripo add-on zip, then in Blender go to Preferences, Add-ons, Install from Disk and enable it. The Tripo panel then appears in the N sidebar. Tip for Chrome users: if the bridge sits on "Connecting", open the site settings for Tripo and set Local network access to Allow. Once it connects, it's one click to send the model over. Switch Blender to Material Preview to see the textures.</p>
{blender_import}
<h2>The catch: polycount</h2>
<p>Straight out of Tripo, the model had about 4.8 million triangles. That's fine for a render, but far too heavy for a game. I tried two ways to slim it down.</p>
{stats_orig}
<h3>Option 1: Decimate in Blender</h3>
<p>I used a Decimate modifier at a 0.01 ratio, which brought the model down to about 48,000 triangles. At normal viewing distance it looks almost identical. The trade-off is that Decimate gives a messy, uneven triangle mesh, which is OK for static props but not ideal for animation.</p>
{decimate_stats}{decimate_preview}{decimate_wire}
<h3>Option 2: Retopology in Tripo</h3>
<p>Tripo has a built-in Retopology tool. Quad mode goes up to 10,000 faces for 40 credits, and Triangle mode goes up to 20,000 for 35 credits. I ran Triangle at 10,000 and got 9,870 faces with a clean, even wireframe. That's around 5x lighter than my Decimate version, and it's much more game-ready. Then I sent it to Blender the same way.</p>
{retopo_shaded}{retopo_wire}
<h2>Good to know</h2>
<p>You can also set the polycount before you generate using Smart Topology, which defaults to 5,000 and goes up to 50K triangles or 25K quads. That saves you a step. If you want to keep quads for rigging, export as FBX.</p>
<h2>Verdict</h2>
<p>Tripo is great for quickly creating characters, models and props for games. The built-in retopology step is what makes it genuinely game-ready, cutting a heavy mesh down to a sensible polycount in a couple of clicks. I'd recommend it to game developers who want 3D assets fast without modelling everything from scratch.</p>
{cta}
<p class="review-related">Related: <a href="{tool_path(tool)}">{e(tool["name"])} in the ToolDrop directory</a> · <a href="/compare/ai-3d-model-generators-for-games/">AI 3D model generators for games</a></p>
</div></section>{SUBSCRIBE}'''
    og = man.get("og") or man.get("hero")
    social = None
    if og:
        social = {
            "url": og["src"],
            "width": og["width"],
            "height": og["height"],
            "alt": "A 3D Santa cat in front of a Christmas tree, generated in Tripo.",
            "og_type": "article",
        }
    article = {
        "@type": "Article",
        "headline": r["headline"],
        "description": r["desc"],
        "datePublished": r["datePublished"],
        "dateModified": r["datePublished"],
        "inLanguage": "en-AU",
        "mainEntityOfPage": {"@type": "WebPage", "@id": SITE + r["path"]},
        "author": {"@type": "Organization", "name": "ToolDrop", "url": SITE + "/"},
        "publisher": {
            "@type": "Organization",
            "name": "ToolDrop",
            "url": SITE + "/",
            "logo": {"@type": "ImageObject", "url": SITE + "/img/share.png"},
        },
        "about": {"@type": "SoftwareApplication", "name": tool["name"], "url": tool["url"]},
        "isPartOf": {"@type": "WebSite", "name": "ToolDrop", "url": SITE + "/"},
    }
    images = []
    if man.get("hero"):
        images.append(SITE + man["hero"]["src"])
    if og and (not images or og["src"] != man.get("hero", {}).get("src")):
        images.append(SITE + og["src"])
    if images:
        article["image"] = images
    page(r["path"], r["title"], r["desc"], body, ld(article) + "\n" + bcld, r["datePublished"], social=social)

def build_meshy_review():
    r = next(x for x in REVIEWS if x["slug"] == "meshy")
    tool = next(t for t in tools if t["slug"] == r["tool_slug"])
    man = review_manifest("meshy")
    hero = review_fig(
        man, 'hero',
        "The textured adventurer character generated in Meshy, standing front-on in an A-pose, with Meshy's stats panel showing Quad topology, 9,626 faces and 9,625 vertices.",
        'The adventurer after the quad remesh: 9,626 faces.', eager=True,
    )
    chest_concepts = review_fig(
        man, 'chest-concepts',
        "Meshy's image viewer showing the third of four treasure chest concept images, with the four thumbnails below and the third thumbnail outlined in green.",
        'The four chest concepts. We picked image 3, outlined in the thumbnail strip.',
    )
    chest_remesh_grey = review_fig(
        man, 'chest-remesh-grey',
        'The grey, untextured treasure chest in Meshy after the remesh, front view, with the stats panel showing Triangle topology, 10,000 faces and 7,975 vertices.',
        'The chest after the free remesh to a fixed 10K: 10,000 triangles, and the texture gone.',
    )
    chest_blender = review_fig(
        man, 'chest-blender',
        "Left: the textured treasure chest in Blender, three-quarter view, with the origin gizmo at the front edge of its base. Right: Blender's statistics overlay showing 7,975 vertices, 17,802 edges, 10,000 faces and 10,000 triangles.",
        'The chest in Blender with its statistics: 10,000 faces, all triangles.',
    )
    chest_decimate = review_fig(
        man, 'chest-decimate',
        'Two Blender statistics overlays side by side. Decimate 0.5 shows 4,735 vertices and 4,999 faces. Decimate 0.25 shows 2,710 vertices and 2,499 faces.',
        "Blender's Decimate: 4,999 faces at 0.5 and 2,499 faces at 0.25.", compact=True,
    )
    character_concept_vs_3d = review_fig(
        man, 'character-concept-vs-3d',
        'Top: the four adventurer concept images in a row, the first blue-skinned, the second and third in brown, and the fourth with green panels. Bottom: the textured raw 3D character Meshy generated, front-on in an A-pose, in a brown tunic, with the stats panel showing Triangle topology and 490,672 faces.',
        'The four character concepts, with the generated 3D character below. It follows image 3, the brown A-pose.',
    )
    character_remesh_quad_wireframe = review_fig(
        man, 'character-remesh-quad-wireframe',
        'Wireframe view of the grey adventurer in Meshy after the quad remesh, showing a uniform grid of quads across the body, with the stats panel showing Quad topology, 9,626 faces and 9,625 vertices.',
        'The quad remesh: a uniform grid of 9,626 quads.',
    )
    rig_skeleton = review_fig(
        man, 'rig-skeleton',
        "Meshy's Rig Model screen: the adventurer with coloured markers on the chin, shoulders, elbows, wrists, groin, knees and ankles, and the marker legend on the right with Symmetry switched on.",
        "Meshy's rig markers on the adventurer.",
    )
    export_settings = review_fig(
        man, 'export-settings',
        "Top: Meshy's Download Settings for GLB, with the Mixamo skeleton template, Rigged Character switched on, Animation set to All Added and Single file on. Bottom: the Rigged Character tooltip, which says enabling it downloads a character model in the initial pose that is already rigged without animations.",
        'GLB download settings with Rigged Character on, and its tooltip.', compact=True,
    )
    fbx_zip_contents = review_fig(
        man, 'fbx-zip-contents',
        'A macOS Finder window showing the unzipped FBX download: one All_animation.fbx file and four PNG texture maps, metallic, normal, roughness and the base colour.',
        'The FBX zip held one FBX with all animations plus four separate texture maps.',
    )
    blender_import = review_fig(
        man, 'blender-import',
        'The textured adventurer in Blender in a running pose, bones hidden, with the origin gizmo on the floor between its feet.',
        'The animated character imported into Blender, in a running pose.',
    )
    blender_dimensions = review_fig(
        man, 'blender-dimensions',
        "Blender's Dimensions panel for the character: X 0.889 m, Y 1.04 m, Z 1.82 m.",
        "The character's dimensions in Blender: 0.889 x 1.04 x 1.82 m.", compact=True,
    )
    action_editor = review_fig(
        man, 'action-editor',
        "Blender's Action Editor action list, listing two actions, Running and Walking, above the character's boots on the grid.",
        "Blender's Action Editor lists both Running and Walking from the one GLB.", compact=True,
    )
    material_preview_face_chest = review_fig(
        man, 'material-preview-face-chest',
        "Close-up of the adventurer's face, neck and chest in Blender's Material Preview, bones hidden, showing the facet shading painted onto the skin and tunic.",
        'Close-up in Material Preview: the low-poly facets are painted into the texture.',
    )
    bc, bcld = crumbs([("Home", "/"), ("Reviews", "/reviews/"), (r["headline"], r["path"])])
    cta = f'<p class="review-cta">{visit_link(tool, f"Visit {e(tool["name"])} →", "review page button")}</p>'
    body = f'''<section class="hero hero-small review-hero"><div class="container">{bc}
<h1>{e(r["headline"])}</h1>
<p class="subtitle review-byline">{nicedate(r["datePublished"])}</p>
<p class="review-tool-logo"><img src="/img/reviews/meshy/meshy-logo.png" alt="Meshy logo" width="436" height="128" decoding="async"></p>
</div></section>
<section class="section review-body"><div class="container prose prose-wide">
<aside class="editors-note review-disclosure"><p><strong>Affiliate disclosure:</strong> the Meshy links on this page are affiliate links. If you sign up through them we earn a commission at no extra cost to you. It doesn't change our verdict, and we don't trade reviews, rankings or Featured status for commission.</p></aside>

<aside class="editors-note review-disclosure"><p><strong>Review support:</strong> Meshy gave Tessa a complimentary one-month Pro membership for this review. Meshy checked the draft for factual accuracy only; the verdict is ours. <a href="/how-we-make-money/">How we make money</a> · <a href="/disclosure/">Affiliate disclosure</a></p></aside>

{cta}
{hero}

<p>Meshy is an AI tool that turns text or images into textured 3D models, then helps you remesh, texture, rig and animate them. We tested it over two sessions, a treasure chest prop and a humanoid adventurer character, and checked both in Blender. <strong>We only tested in Blender:</strong> we didn't import anything into Unity or Unreal this round.</p>
<h2>Quick facts</h2>
<div class="table-wrap"><table class="review-table">

<tbody>
<tr>
<td><strong>What we tested</strong></td>
<td>A treasure chest prop (7 Dec 2026) and a humanoid adventurer (9 Dec 2026)</td>
</tr>
<tr>
<td><strong>Where we checked it</strong></td>
<td>Blender only. Unity and Unreal import: not tested this round</td>
</tr>
<tr>
<td><strong>Models used</strong></td>
<td>Image to 3D on Meshy 7.5 Flagship, texturing on Meshy 7</td>
</tr>
<tr>
<td><strong>Credit cost</strong></td>
<td>81 credits for the chest, 81 credits for the character</td>
</tr>
<tr>
<td><strong>Exports we made</strong></td>
<td>GLB (rigged base and animated) and FBX (animated, with separate texture maps)</td>
</tr>
<tr>
<td><strong>Free plan</strong></td>
<td>100 credits a month, CC BY 4.0 (commercial use with attribution)</td>
</tr>
<tr>
<td><strong>Pro plan</strong></td>
<td>1,000 credits a month (resets monthly, no rollover), private customer-owned licence</td>
</tr>
</tbody>
</table></div>
<h2>Session 1: the treasure chest</h2>
<p>Our prompt was: "A stylised low-poly game prop: a wooden treasure chest with dark iron bands, a large brass lock, and a single teal gem set in the clasp. Slightly worn paint, clean silhouette, even lighting, plain background, three-quarter view."</p>
<p>Generate Image made four Nano Banana Pro concept images for 36 credits (about 15 seconds, 1:1, Pose None). We picked image 3.</p>
<p>Image to 3D used High Detail and Meshy 7.5 Flagship at Ultra 2K, with Texture on (Meshy 7, 2K) and a Private licence. It cost 25 credits. The app offered 7.5, newer than the docs, which still mentioned 7.1.</p>
{chest_concepts}

<p><strong>The raw mesh was huge:</strong> 1,008,162 faces and 504,075 vertices. We remeshed it to a fixed 10K with Triangle topology, which was free and took about a minute. We got exactly 10,000 faces and 7,975 vertices. The lock, studs and bands held up, and the UV seams were mostly even, with slight stretching around the gem. But <strong>the remesh dropped the texture and left the mesh grey</strong>, so we re-textured it, which cost another 10 credits.</p>
{chest_remesh_grey}

<h3>The chest in Blender</h3>
<ul>
<li><strong>Scale:</strong> it imported at 1.9 x 1.59 x 1.62 m, much larger than a real chest (about 0.8 to 1 m), so we scaled it by 0.5.</li>
<li><strong>Origin:</strong> at the centre of the mesh, half below the floor. Engines want it at the base, so we moved it.</li>
<li><strong>Mesh:</strong> all triangles, and no flipped faces.</li>
<li><strong>UVs:</strong> fragmented and tightly packed. The underside takes roughly a seventh of the texture.</li>
<li><strong>Materials:</strong> standard glTF, no fixes needed. Metallic and roughness are packed into one image, which is normal for glTF.</li>
</ul>
<p>Blender's Decimate at 0.5 dropped it to 4,999 faces with no visible change. At 0.25 (2,499 faces) the lock and handle faceted, rivets softened and a small crack appeared. So 10K is generous for a prop: about 5K is fine, and about 2.5K suits background or mobile props.</p>
{chest_blender}
{chest_decimate}

<h2>Session 2: the adventurer</h2>
<p>Four concept images cost 36 credits (about 15 seconds), and we picked image 3 for its clean A-pose. Image to 3D on Meshy 7.5 Flagship at Ultra 2K cost 35 credits. The result was faithful to the concept, A-pose kept.</p>
<p>The raw mesh was 490,672 faces, over Meshy's 300K-face rigging limit, so again the remesh was required. A free quad remesh to 10K gave 9,626 faces and kept the silhouette, belt and boots. But <strong>the quad remesh is a uniform grid</strong>, with no hand-style edge loops at elbows and knees, and it smoothed away the faceted look, softened the face and simplified the hands.</p>
{character_concept_vs_3d}
{character_remesh_quad_wireframe}

<p>Texturing with Meshy 7 at 2K, PBR, cost 10 credits and matched the concept well, right down to the buckle and boot cuffs.</p>
<p><strong>Rigging was free.</strong> The Humanoid rig's markers were clear and easy to place. But <strong>there are no finger bones</strong>: the hand is a single bone, which limits gripping and gestures. The free walk preset had planted feet, no sliding and no clipping through the tunic.</p>
{rig_skeleton}

<h3>Exporting</h3>
<p>We downloaded three files:</p>
<div class="table-wrap"><table class="review-table">
<thead>
<tr>
<th>File</th>
<th>Settings</th>
<th>Size</th>
</tr>
</thead>
<tbody>
<tr>
<td>GLB rigged base</td>
<td>Rigged Character on</td>
<td>7 MB</td>
</tr>
<tr>
<td>GLB animated</td>
<td>Rigged Character off, All Added</td>
<td>7 MB</td>
</tr>
<tr>
<td>FBX (arrived as a zip)</td>
<td>All Added, Single file on, With Skin, 30 fps, Mixamo</td>
<td>11.3 MB</td>
</tr>
</tbody>
</table></div>
{export_settings}

<p>The default file names are cut-off chunks of your prompt, and the rigged base is still labelled "_animate". Despite the tooltip promising a model "without animations", the rigged base still had the walk and run when we opened it in Blender, so in practice both GLBs are the same file. Even with Single file on, the FBX came as a zip holding one FBX with all animations plus four separate PBR maps (base colour, metallic, normal, roughness). Keep the folder together.</p>
{fbx_zip_contents}

<h3>The character in Blender</h3>
<ul>
<li><strong>Scale:</strong> 0.889 x 1.04 x 1.82 m, the correct height, because the rig step asks for one (we set 1.8 m). The chest had no such step and came in oversized.</li>
<li><strong>Animations:</strong> run and walk were both in the one GLB, each a single short loopable cycle.</li>
<li><strong>Deformation:</strong> clean at the shoulder and elbow, with no collapsing or stretching.</li>
<li><strong>Baked shading:</strong> facet planes are painted onto the chest, tunic and face, and the underside of the jaw and neck is painted darker. They won't react to in-game lighting: a plus for stylised, flat-lit games, a problem for realistic dynamic lighting.</li>
</ul>
{blender_import}
{blender_dimensions}
{action_editor}
{material_preview_face_chest}

<h2>What it costs</h2>
<div class="table-wrap"><table class="review-table">
<thead>
<tr>
<th>Step</th>
<th>Chest</th>
<th>Character</th>
</tr>
</thead>
<tbody>
<tr>
<td>Concept images (4)</td>
<td>36</td>
<td>36</td>
</tr>
<tr>
<td>Image to 3D</td>
<td>25</td>
<td>35</td>
</tr>
<tr>
<td>Texture</td>
<td>10</td>
<td>10</td>
</tr>
<tr>
<td>Re-texture after remesh</td>
<td>10</td>
<td>n/a</td>
</tr>
<tr>
<td>Remesh, rig, walk preset, exports</td>
<td>0</td>
<td>0</td>
</tr>
<tr>
<td><strong>Total</strong></td>
<td><strong>81</strong></td>
<td><strong>81</strong></td>
</tr>
</tbody>
</table></div>
<p>Our test account started with 1,400 credits (1,100 general plus 300 Agent-only). A "Plan change" line in the usage history added 1,300 credits on top of the 100 left from the free plan, so the 1,100 looks like 1,000 Pro credits plus those 100. Meshy confirmed Pro includes 1,000 credits a month, which reset each billing month and don't roll over; extras like onboarding rewards are bonus credits. New accounts also got three 50-credit onboarding rewards on the first day. The free plan gives 100 credits a month; Remesh isn't available on it, only on Pro and above.</p>
<h2>Pros and cons</h2>
<p><strong>Pros</strong></p>
<ul>
<li>Faithful from concept to 3D, on both assets.</li>
<li>Remesh, rigging, the walk and run presets and exports all cost nothing.</li>
<li>Correct real-world scale for the rigged character.</li>
<li>All animations come in one file.</li>
<li>The FBX ships separate PBR maps.</li>
</ul>
<p><strong>Cons</strong></p>
<ul>
<li>The raw mesh is huge (about 1M faces for the chest, about 491K for the character), so you have to remesh.</li>
<li>The remesh dropped the chest's texture, so it needed a 10-credit re-texture.</li>
<li>The quad remesh is a uniform grid that smooths away the facets.</li>
<li>No finger bones.</li>
<li>Shading is baked into the albedo.</li>
<li>The prop came in oversized, with its origin at the centre.</li>
<li>The export naming is messy, and the FBX arrives as a zip.</li>
</ul>
<h2>Who it's for, and who should skip it</h2>
<p><strong>Good fit:</strong> solo and small-team devs who want a concept turned into a rigged, animated character without rigging by hand, especially for stylised or low-poly games, and who don't mind a few checks in Blender.</p>
<p><strong>Maybe skip it:</strong> if you need finger-level animation, clean hand-made topology with edge loops, realistic dynamic lighting with no baked shading, or proof that it works in Unity or Unreal.</p>
<h2>Verdict</h2>
<p>Meshy took us from concept art to a game-ready chest, and to a rigged, correctly scaled character with run and walk in one file, for 81 credits each, with the remesh, rig, presets and exports free. The caveats are the heavy raw meshes, the texture lost in the remesh, the uniform quad grid, no finger bones and baked-in shading. We'd recommend it to indie devs making stylised games, with a remesh and a Blender check built into your workflow. Unity and Unreal import is still on our list.</p>
{cta}
<p class="review-related">Related: <a href="/tool/meshy/">Meshy in the ToolDrop directory</a> · <a href="/compare/ai-3d-model-generators-for-games/">AI 3D model generators for games</a></p>
</div></section>{SUBSCRIBE}'''
    og = man.get("og") or man.get("hero")
    social = None
    if og:
        social = {
            "url": og["src"],
            "width": og["width"],
            "height": og["height"],
            "alt": "The textured adventurer character generated in Meshy, standing front-on in an A-pose.",
            "og_type": "article",
        }
    article = {
        "@type": "Article",
        "headline": r["headline"],
        "description": r["desc"],
        "datePublished": r["datePublished"],
        "dateModified": r["datePublished"],
        "inLanguage": "en-AU",
        "mainEntityOfPage": {"@type": "WebPage", "@id": SITE + r["path"]},
        "author": {"@type": "Organization", "name": "ToolDrop", "url": SITE + "/"},
        "publisher": {
            "@type": "Organization",
            "name": "ToolDrop",
            "url": SITE + "/",
            "logo": {"@type": "ImageObject", "url": SITE + "/img/share.png"},
        },
        "about": {"@type": "SoftwareApplication", "name": tool["name"], "url": tool["url"]},
        "isPartOf": {"@type": "WebSite", "name": "ToolDrop", "url": SITE + "/"},
    }
    images = []
    if man.get("hero"):
        images.append(SITE + man["hero"]["src"])
    if og and (not images or og["src"] != man.get("hero", {}).get("src")):
        images.append(SITE + og["src"])
    if images:
        article["image"] = images
    page(r["path"], r["title"], r["desc"], body, ld(article) + "\n" + bcld, r["datePublished"], social=social)

build_tripo_review()
build_meshy_review()

bc, bcld = crumbs([("Home", "/"), ("Reviews", "/reviews/")])
review_cards = []
for r in REVIEWS:
    man = review_manifest(r["slug"])
    thumb = man.get("hero") or man.get("og")
    img = ""
    if thumb:
        img = (f'<img src="{e(thumb["src"])}" alt="" width="{thumb["width"]}" height="{thumb["height"]}" '
               f'loading="lazy" decoding="async">')
    review_cards.append(
        f'<a class="review-index-card" href="{r["path"]}">{img}<div>'
        f'<p class="review-byline">{nicedate(r["datePublished"])}</p>'
        f'<h2>{e(r["headline"])}</h2>'
        f'<p>{e(r["index_blurb"])}</p>'
        f'</div></a>'
    )
page("/reviews/", "Hands-on AI tool reviews | ToolDrop",
     "Hands-on reviews of AI tools for indie game devs and vibe coders: Tripo from prompt to game-ready mesh, and Meshy from concept art to a rigged character.",
     f'''<section class="hero hero-small"><div class="container">{bc}<h1>Hands-on reviews</h1>
<p class="subtitle">First-hand tests of AI tools, written for indie game devs and vibe coders.</p></div></section>
<section class="section"><div class="container"><div class="review-index">
{"".join(review_cards)}
</div></div></section>{SUBSCRIBE}''',
     bcld + "\n" + itemlist("ToolDrop hands-on reviews", [(r["headline"], r["path"]) for r in REVIEWS]),
     max(r["datePublished"] for r in REVIEWS))

# Disclosure
bc, bcld = crumbs([("Home", "/"), ("Disclosure", "/disclosure/")])

page("/disclosure/", "Affiliate Disclosure | ToolDrop", "How ToolDrop handles affiliate links, paid placements and sponsored newsletter issues.",
     f'''<section class="hero hero-small"><div class="container">{bc}<h1>Affiliate disclosure</h1></div></section>
<section class="section"><div class="container prose">
<p><strong>Affiliate disclosure</strong><br>Some links on ToolDrop are affiliate links. If you sign up through them we may earn a commission at no extra cost to you. It never affects which tools we list or how we rank them.</p>
<p><strong>Paid placements:</strong> paid spots (a category page, the homepage, or a newsletter issue) are always labelled "Sponsored". They sit apart from the directory list, which keeps its normal order. Payment never changes a tool's listing, its position, or whether it is Featured.</p>
<p><strong>Featured:</strong> Featured Tools on the homepage are editorial picks. Featured is never paid.</p>
<p><strong>Newsletter:</strong> sponsored issues say "This issue is sponsored by …" at the top of the slot.</p>
<p>For a fuller picture of how ToolDrop stays free, including what payment never changes, see <a href="/how-we-make-money/">How ToolDrop makes money</a>.</p>
<p>Questions? Reach us on X at <a href="{XURL}" target="_blank" rel="noopener">@trytooldrop</a>.</p>
</div></section>''', bcld)

# How we make money
bc, bcld = crumbs([("Home", "/"), ("How we make money", "/how-we-make-money/")])
page("/how-we-make-money/", "How ToolDrop makes money | ToolDrop",
     "How ToolDrop stays free to use: labelled paid placements, disclosed affiliate links, and what money never changes.",
     f'''<section class="hero hero-small"><div class="container">{bc}<h1>How ToolDrop makes money</h1></div></section>
<section class="section"><div class="container prose">
<p>ToolDrop is free to use, and listing a tool in the directory is always free.</p>
<h2>How we cover costs</h2>
<p>We earn money in two ways.</p>
<p><strong>Labelled paid placements.</strong> Tool makers can book a sponsored category spot, a homepage spot, a newsletter sponsorship, or a sponsor bundle. Current options and prices are on our <a href="/advertise/">Advertise</a> page. These spots are always marked Sponsored, and they sit apart from the directory listings themselves.</p>
<p><strong>Affiliate links.</strong> Some Visit buttons are affiliate links. If you sign up through one, we may earn a commission at no extra cost to you. Those links are disclosed on the tool page: you'll see an "Affiliate link" note next to them. See our <a href="/disclosure/">affiliate disclosure</a>.</p>
<h2>What money never changes</h2>
<p>Paying us, or an affiliate commission, never changes:</p>
<ul>
<li>a tool's listing: the description, pricing, spend estimates or other facts</li>
<li>its order or position in the directory</li>
<li>whether it is Featured (an editor's pick)</li>
<li>a review</li>
</ul>
<p>Featured Tools on the homepage are editorial. We don't trade a listing, a ranking or Featured (editor's pick) status for affiliate commission.</p>
<h2>If something looks off</h2>
<p>If a listing, label or placement looks wrong, please tell us. Email <!--email_off--><a href="mailto:hello@trytooldrop.com">hello@trytooldrop.com</a><!--/email_off--> or reach us on X at <a href="{XURL}" target="_blank" rel="noopener">@trytooldrop</a>.</p>
</div></section>''', bcld)

# About
# ---- advertise page (LIVE Stripe links, acct Tool Drop) ----
ADV_LINKS = {
    "category": "https://buy.stripe.com/3cI6oHbXu9Y468l5AP6Na00",
    "homepage": "https://buy.stripe.com/14A8wP1iQ2vCbsFfbp6Na01",
    "homepage_monthly": "https://buy.stripe.com/eVq5kD7He1ry0O11kz6Na02",
    "newsletter": "https://buy.stripe.com/14A00j4v2gms9kx8N16Na03",
    "bundle": "https://buy.stripe.com/8x29ATd1y6LS8gtfbp6Na04",
}
def adv_card(key, name, price, per, blurb):
    return f'''<div class="adv-card"><h3>{name}</h3><div class="adv-price">from NZ${price}<span>{per}</span></div><p>{blurb}</p><a class="btn btn-primary" href="{ADV_LINKS[key]}" target="_blank" rel="noopener" data-goatcounter-click="advertise-{key}" data-goatcounter-title="Advertise: {name}">Book now →</a></div>'''
bc, bcld = crumbs([("Home", "/"), ("Advertise", "/advertise/")])
page("/advertise/", "Advertise on ToolDrop | Sponsored spots and sponsorships", "Sponsored category and homepage spots, plus newsletter sponsorships, for AI tool makers on ToolDrop. Listing is always free.",
     f'''<style>.adv-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:16px;margin:1.5rem 0}}.adv-card{{border:1px solid rgba(127,127,127,.3);border-radius:10px;padding:1.2rem;display:flex;flex-direction:column}}.adv-card p{{flex:1}}.adv-price{{font-size:1.5rem;font-weight:700;margin:.3rem 0}}.adv-price span{{font-size:.9rem;font-weight:400;opacity:.75}}.adv-note{{border-left:4px solid #888;padding:.8rem 1rem;margin:1.5rem 0;background:rgba(127,127,127,.08)}}</style>
<section class="hero hero-small"><div class="container">{bc}<h1>Advertise on ToolDrop</h1><p>ToolDrop is a free directory of AI tools for vibe coders and indie game devs. Listing is always free. These options just give your tool extra visibility.</p></div></section>
<section class="section"><div class="container">
<div class="adv-grid">
{adv_card("category","Sponsored category spot",29,"/month","A clearly labelled Sponsored spot on your tool&#39;s category page, separate from the directory list, which keeps its normal order. It doesn&#39;t change the listing or Featured (editor&#39;s pick) status. Cancel anytime.")}
<div class="adv-card"><h3>Homepage spot</h3><div class="adv-price">from NZ$49<span>/week</span></div><p>Your tool in the sponsored spot on the ToolDrop homepage. Or NZ$79/month to save. Cancel anytime.</p><a class="btn btn-primary" href="{ADV_LINKS['homepage']}" target="_blank" rel="noopener" data-goatcounter-click="advertise-homepage" data-goatcounter-title="Advertise: Homepage weekly">NZ$49/week →</a><a class="btn btn-primary" style="margin-top:8px" href="{ADV_LINKS['homepage_monthly']}" target="_blank" rel="noopener" data-goatcounter-click="advertise-homepage-monthly" data-goatcounter-title="Advertise: Homepage monthly">NZ$79/month →</a></div>
{adv_card("newsletter","Newsletter sponsorship",39," one-off","A labelled sponsor blurb in one issue of our weekly newsletter.")}
{adv_card("bundle","Sponsor bundle",119,"/month","A sponsored category spot, a month on the homepage and a newsletter slot. About 20% off.")}
</div>
<div class="adv-note"><strong>Our promise:</strong> paid placements are always labelled Sponsored. Payment never changes our descriptions, spend estimates, whether a tool is listed, its place in the directory, or Featured (editor&#39;s pick) status. Read <a href="/how-we-make-money/">How ToolDrop makes money</a>.</div>
<h2>How it works</h2>
<p>Book through the secure Stripe checkout and tell us your tool&#39;s name and website. We&#39;ll email you within a couple of days to grab a logo and a short blurb (about 40 words), then put it live.</p>
<p>Got something custom in mind? Email <!--email_off--><a href="mailto:hello@trytooldrop.com">hello@trytooldrop.com</a><!--/email_off-->.</p>
</div></section>''', bcld)

bc, bcld = crumbs([("Home", "/"), ("About", "/about/")])
page("/about/", "About ToolDrop – AI tools directory for vibe coders & game devs", "ToolDrop is a directory and weekly newsletter of AI tools for vibe coders and indie game devs.",
     f'''<section class="hero hero-small"><div class="container">{bc}<h1>About ToolDrop</h1><p class="subtitle">A directory of AI tools for vibe coders and indie game devs, sorted by the job you need done.</p></div></section>
<section class="section"><div class="container prose"><p>A new AI tool seems to launch every hour. ToolDrop cuts through the noise with a curated list of {len(tools)} tools across coding agents, app builders, code review, game art, 3D, audio, voice, narrative, trailers, store-page copy and agent frameworks.</p>
<p>Every week the <a href="{SUB}" target="_blank" rel="noopener" data-goatcounter-click="newsletter-click" data-goatcounter-title="Newsletter link" data-goatcounter-referrer="__GC_PAGE__">ToolDrop newsletter</a> brings you the short version: the best new releases and practical tips. You can also follow <a href="{XURL}" target="_blank" rel="noopener">@trytooldrop on X</a>.</p>
<p>Some links may be affiliate links; see our <a href="/disclosure/">disclosure</a>. You can also read <a href="/how-we-make-money/">how ToolDrop makes money</a>.</p></div></section>{SUBSCRIBE}''', bcld)

# 404
page("/404.html", "Page not found | ToolDrop", "Page not found.", '<section class="hero"><div class="container"><h1>Page not found</h1><p class="subtitle">That page doesn\'t exist. <a href="/">Browse all tools →</a> or <a href="/compare/">see our comparisons</a>.</p></div></section>', noindex=True)

# llms.txt / llms-full.txt
def trim_desc(desc, max_len=250):
    """Trim description to ~220-260 chars, ending at a sentence or word boundary."""
    desc = " ".join(desc.split())
    if len(desc) <= max_len:
        return desc
    cut = desc[:max_len]
    if '.' in cut[150:]:
        cut = cut[:cut.rfind('.', 150) + 1]
    elif ' ' in cut:
        cut = cut[:cut.rfind(' ')].rstrip(',;:')
        if not cut.endswith('.'):
            cut += '...'
    return cut

L = ["# ToolDrop", "", "> ToolDrop is an AI tools directory for vibe coders and indie game devs, organised by use case (coding agents, app builders, game art, 3D, audio, voice, video and more), with a weekly newsletter.", "",
     f"The directory lists {len(tools)} tools. Pricing is as published by each vendor and can change. Tool pages link to each tool's official site.", "", f"Est. monthly spend figures are {SPEND_CAVEAT[0].lower()+SPEND_CAVEAT[1:]}", ""]
L += ["## Comparisons", "", f"- [Compare AI tools]({SITE}/compare/): all comparison pages"] + [f"- [{cp['h1']}]({SITE}{cp['path']}): {cp['desc']}" for cp in COMPARISONS] + [""]
L += ["## Hands-on reviews", "", f"- [Hands-on reviews]({SITE}/reviews/): first-hand tests of AI tools for indie game devs and vibe coders."] + [f"- [{r['headline']}]({SITE}{r['path']}): {r['desc']}" for r in REVIEWS] + [""]
L += ["## About", "", f"- [About ToolDrop]({SITE}/about/): who runs the site and what it covers.",
      f"- [Affiliate disclosure]({SITE}/disclosure/): how ToolDrop handles affiliate links and sponsored placements.",
      f"- [How ToolDrop makes money]({SITE}/how-we-make-money/): how the site stays free.",
      f"- [Advertise]({SITE}/advertise/): paid options for visibility on ToolDrop.", ""]
L += ["## More", "", f"- [New releases]({SITE}/new-releases/): the newest tools added to the directory.",
      f"- [Newsletter]({SUB}): weekly ToolDrop newsletter on Substack.",
      f"- [Full tool data]({SITE}/llms-full.txt): every tool with all fields.", ""]
for c,_ in CATS:
    L += [f"## {c}", ""] + [f"- [{t['name']}]({SITE}{tool_path(t)}): {trim_desc(t['description'])} Pricing: {price_text(t)}." for t in in_cat(c)] + [""]
L += ["## Categories", ""] + [f"- [{c}]({SITE}/category/{slug(c)}/): {len(in_cat(c))} tools" for c,_ in CATS] + [""]
open(f"{OUT}/llms.txt", "w").write("\n".join(L))
F = ["# ToolDrop: full tool list", "", f"> Every tool in the ToolDrop directory ({len(tools)} tools), with all fields, grouped by category. Generated {TODAY} from tools.json. Tools in more than one category appear under each.", "",
     f"Site: {SITE}/  ", f"Newsletter: {SUB}  ", f"Disclosure: {SITE}/disclosure/", f"How we make money: {SITE}/how-we-make-money/", ""]
for c,_ in CATS:
    F += [f"## {c}", ""]
    for t in in_cat(c):
        F += [f"### {t['name']}", "", f"- Official URL: {t['url']}", f"- ToolDrop page: {SITE}{tool_path(t)}", f"- Description: {t['description']}",
              f"- Categories: {', '.join(t['categories'])}", f"- Pricing: {PRICE_LABEL.get(t['pricing'], t['pricing'])}" + (f" ({t['pricingNote']})" if t.get('pricingNote') else ""),
              f"- Est. monthly spend (USD, rough estimate): " + (f"light {t['spend']['light']}, medium {t['spend']['medium']}, heavy {t['spend']['heavy'] if t['spend']['heavy'] is not None else 'not listed'} ({t['spend']['basis']}; checked {t['spend']['checked']})" if t.get('spend') else "unknown"),
              f"- Commercial use: {CU_LABEL[cu(t)]}" + (f" ({t['commercialUseNote']})" if t.get('commercialUseNote') else "") + (f" Source: {t['commercialUseSource']}" if t.get('commercialUseSource') else ""),
              f"- Export formats: " + (", ".join(t['exportFormats']) + (f" (source: {t['exportFormatsSource']})" if t.get('exportFormatsSource') else "") if t.get('exportFormats') else "not verified"),
              f"- Platforms: " + (", ".join(plat_label(p) for p in plats(t)) + (f" (source: {t['platformsSource']})" if t.get('platformsSource') else "") if plats(t) else "not verified"),
              f"- Scriptable via: " + (", ".join(scripting_item(t, v) for v in scripting_values(t)) + (f" ({t['scriptingNote']})" if t.get('scriptingNote') else "") + f" (source: {t['scriptingSource']}; checked {t['scriptingChecked']})" if scripting_values(t) else "not verified"),
              f"- Tags: {', '.join(t.get('tags', []))}", f"- Date added: {t['dateAdded']}", f"- Last checked: {t['lastChecked']}"]
        if t.get("newRelease"): F.append("- New release: yes")
        if t.get("editorsNote"): F.append(f"- Why we like it: {t['editorsNote']}")
        F.append("")
F += ["## Categories", ""] + [f"- [{c}]({SITE}/category/{slug(c)}/): {len(in_cat(c))} tools" for c,_ in CATS] + [""]
F += ["## Comparisons", "", f"- [Compare AI tools]({SITE}/compare/): all comparison pages"] + [f"- [{cp['h1']}]({SITE}{cp['path']}): {cp['desc']} At a glance: {at_a_glance(cp['select']())}" for cp in COMPARISONS] + [""]
F += ["## Reviews", "", f"- [Hands-on reviews]({SITE}/reviews/): first-hand tests of AI tools for indie game devs and vibe coders."] + [f"- [{r['headline']}]({SITE}{r['path']}): {r['desc']}" for r in REVIEWS] + [""]
F += ["## About", "", f"- [About ToolDrop]({SITE}/about/): who runs the site and what it covers.",
      f"- [Affiliate disclosure]({SITE}/disclosure/): how ToolDrop handles affiliate links, paid placements and sponsored newsletter issues. Some links on the site are affiliate links; ToolDrop may earn a commission at no cost to you, but it never affects which tools are listed or how they are ranked.",
      f"- [How ToolDrop makes money]({SITE}/how-we-make-money/): how the site stays free, including labelled paid placements, affiliate links, and what money never changes.", ""]
open(f"{OUT}/llms-full.txt", "w").write("\n".join(F))

# sitemap, robots, headers
open(f"{OUT}/sitemap.xml","w").write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
     "".join(f"  <url><loc>{SITE}{p}</loc><lastmod>{lastmods[p]}</lastmod></url>\n" for p in pages) + "</urlset>\n")
bots = ["GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-SearchBot", "Claude-User", "PerplexityBot", "Perplexity-User", "Google-Extended", "Applebot-Extended", "CCBot"]
open(f"{OUT}/robots.txt","w").write("# AI crawlers are welcome\n" + "".join(f"User-agent: {b}\nAllow: /\n\n" for b in bots) + f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n")
open(f"{OUT}/_headers","w").write("/llms.txt\n  Content-Type: text/plain; charset=utf-8\n/llms-full.txt\n  Content-Type: text/plain; charset=utf-8\n")
print(f"Built {len(pages)} pages, {len(tools)} tools -> {OUT}/ (SITE_URL={SITE})")
