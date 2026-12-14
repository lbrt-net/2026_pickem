"""Build the redesigned cards (2026-11-14) inside a report work folder and add them to report.json as D.cards.

Run by run.py after the pipeline steps, with cwd = the work folder and the same env (MS_BASE, MS_WEEKS).
Each card is a standalone HTML page, made shadow-ready at the end; aw.js mounts it in a shadow root (no style clashes) and
scales it to the column. A card that fails to build is left out, and that award keeps the old look.
Cards: the 4 MVP groups, Most improved, Top rookie, Sixth man, All-Fantasy, and the superlatives Biggest game,
Best game on the bench, Steadiest player, Most up-and-down, Same lineup, Revolving door, One-man team, Most balanced, Healthiest roster, Most games missed, Just for fun, Best pickup, Unluckiest, Stuck with the draft. Every other superlative stays as it is.
"""
import html as html_mod, json, os, re, subprocess, sys, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.getcwd()
BASE = os.environ.get("MS_BASE", "https://lbrt.net").rstrip("/")
S = os.path.join(WORK, "_rd")
os.makedirs(S, exist_ok=True)
if not os.path.exists(os.path.join(S, "work3")):
    os.symlink(WORK, os.path.join(S, "work3"))
log = open(os.path.join(WORK, "log.txt"), "a", buffering=1)
say = lambda *x: print("[cards]", *x, file=log, flush=True)


def get(path, key=False):
    req = urllib.request.Request(f"{BASE}/fantasy/2026_27/{path}{'&' if '?' in path else '?'}scenario=live")
    if key and os.environ.get("INTERNAL_API_KEY"):
        req.add_header("X-Internal-Key", os.environ["INTERNAL_API_KEY"])
    return urllib.request.urlopen(req, timeout=120).read().decode()


r = json.load(open("report.json"))
# the player page's season rows (actual numbers only) for every card winner: percentiles come from there
ids = {x["id"] for g in r["mvp"] for x in r["mvp"][g][:3]} | {x["id"] for k in ("mip", "rookie", "sixth") for x in r.get(k, [])[:3]}
for i in ids:
    try:
        open(f"page_{i}.json", "w").write(get(f"players/{i}/page?actual=true"))
    except Exception as e:  # noqa: BLE001
        say("page", i, e)
# the projection saved before the bench-game week (commissioner page; skipped without the key)
for wk in {x["week"] for x in r.get("bench", [])[:3]}:
    try:
        open(f"projcheck_w{wk}.json", "w").write(get(f"projection-check?week={wk}", key=True))
    except Exception as e:  # noqa: BLE001
        say("projection check", e)
        open(f"projcheck_w{wk}.json", "w").write('{"rows": []}')


def run(*args):
    p = subprocess.run([sys.executable, os.path.join(HERE, args[0]), S, *args[1:]], capture_output=True, text=True, timeout=300)
    if p.returncode:
        raise RuntimeError(p.stderr[-600:])


# laid out at its designed width (the frame scales it down to the column), on the report's page color
# 2026-11-14 frame: cards sit on the page itself (transparent), award name on a white slanted plate,
# All-Fantasy team names centered between rules
FIT = ('<style>html,body{margin:0!important;background:transparent!important;color-scheme:dark}body{padding:0 12px 12px 0!important;'
       'min-width:{W}px!important;box-sizing:border-box}.lbl{display:none!important}'
       'section.aw>h2{all:unset!important;display:block!important;width:max-content!important;font:800 32px/1 var(--fd)!important;'
       'text-transform:uppercase!important;letter-spacing:.03em!important;color:#0b0c0f!important;background:#e6edf3!important;'
       'padding:.16em 1em .06em .3em!important;margin:0 0 10px!important;clip-path:polygon(0 0,100% 0,calc(100% - .5em) 100%,0 100%)}'
       'section.aw>h2:before{content:none!important}section.aw>h2+.r.win{margin-top:0!important}'
       '.af section>h2{all:unset!important;display:flex!important;align-items:center!important;gap:18px!important;margin:4px 0 14px!important;'
       'font:800 28px/1 var(--fd)!important;letter-spacing:.16em!important;text-transform:uppercase!important;color:#e6edf3!important}'
       '.af section>h2::before,.af section>h2::after{content:""!important;flex:1!important;height:2px!important;background:#e6edf3!important;'
       'width:auto!important;clip-path:none!important;transform:none!important}.af section>h2>span{all:unset!important;padding-left:.16em!important}'
       # 2026-11-15: 2nd / 3rd rows 25% taller so the pictures are bigger
       '.r:not(.win){grid-template-columns:44px 105px minmax(0,1fr) auto!important}.r:not(.win) .ph{width:105px!important;height:78px!important}'
       # 2026-11-15: 2nd / 3rd names, team and number sized up to fill the row (less empty space)
       '.r:not(.win){align-items:center!important}.r:not(.win) .nm{padding:6px 0!important}.r:not(.win) .fn{font-size:16px!important}'
       '.r:not(.win) .ln{font-size:34px!important}.r:not(.win) .chip{font-size:15px!important;margin-top:4px!important}.r:not(.win) .ti{width:20px!important;height:20px!important}'
       '.r:not(.win) .v{padding:0 8px 0 0!important}.r:not(.win) .v b{font:800 38px/1 var(--fd)!important}'
       '.pv>.grid{padding-top:0!important;padding-bottom:0!important}.pv[hidden]{display:none!important}.pv{animation:pvin .2s ease-out}@keyframes pvin{from{opacity:0;transform:translateY(-6px)}to{opacity:1;transform:none}}.r:not(.win),.ru{cursor:pointer}</style>')
# a click on 2nd / 3rd (or back on 1st) shows that place's version; the frame resizes itself
SWITCH = """<script>
// keep 1-2-3 order: in the version where place k is open, the rows ranked above k sit above it
document.querySelectorAll(".pv").forEach(v => {
  const k = +v.dataset.r, hero = v.querySelector(".r.win, .win"); if (!hero || k < 2) return;
  const rows = [...v.querySelectorAll(".r:not(.win), .ru")].filter(x => +(x.querySelector(".rk") || {}).textContent < k);
  rows.forEach(x => hero.parentNode.insertBefore(x, hero));
});
document.addEventListener("click", e => {
  const row = e.target.closest(".r:not(.win), .ru"); if (!row) return;
  const k = (row.querySelector(".rk") || {}).textContent; if (!k) return;
  document.querySelectorAll(".pv").forEach(v => v.hidden = v.dataset.r !== k.trim());
  const on = [...document.querySelectorAll(".pv")].find(v => !v.hidden);
  (on?.dataset.root || "").split(";").forEach(d => { const i = d.indexOf(":"); if (i > 0) document.documentElement.style.setProperty(d.slice(0, i).trim(), d.slice(i + 1).trim()); });
});</script>"""
ORIG = json.load(open("report.json"))
ORIG["oneman"] = ORIG.get("balance", [])[::-1]
# Same lineup / Revolving door ties (2026-11-15): line each team's starters up by weeks started (then games), most first,
# and compare weeks down the list (then games down the same list). Same lineup: more wins at the first difference
# (it leaned on the same guys); Revolving door: fewer wins (it spread its starts around).
def _lineup(c):
    us = sorted(c["used"], key=lambda u: (-u.get("w", 0), -u.get("g", 0)))
    return [u.get("w", 0) for u in us], [u.get("g", 0) for u in us]
ORIG["cont_same"] = sorted(ORIG.get("cont", []), key=lambda c: (c["n"], [-x for x in _lineup(c)[0]], [-x for x in _lineup(c)[1]]))
# Healthiest roster / Most games missed (2026-11-15): ranked by games missed, ties by MAX value lost (health_value.py)
try:
    sys.path.insert(0, HERE); import health_value
    _hv = health_value.compute(WORK, ORIG, json.loads(os.environ.get("MS_WEEKS", "[1, 2, 3, 4]")))
    ORIG["health_least"] = sorted(_hv, key=lambda a: (a["missed"], a["lost"]))
    ORIG["health_most"] = sorted(_hv, key=lambda a: (-a["missed"], -a["lost"]))
    _shown = ORIG["health_least"][:3] + ORIG["health_most"][:3]  # every version either card can show
    _inj = [sum(1 for p in a["players"] if p["missed"] > 0) for a in _shown]
    ORIG["health_band"] = [max(1, max((min(3, n) for n in _inj), default=1)), max((max(0, n - 3) for n in _inj), default=0)]
except Exception as e:  # noqa: BLE001
    say("health value", e)
# Stuck with the draft: most drafted dollars still rostered; ties to the bigger share of what it spent
ORIG["stuck"] = sorted(ORIG.get("draft", []), key=lambda x: (-x["kept"], -x["kept"] / max(1, x["spent"])))
ORIG["cont_rev"] = sorted(ORIG.get("cont", []), key=lambda c: (-c["n"], _lineup(c)[0], _lineup(c)[1]))  # One-man team = the balance list, highest top-scorer share first
LISTS = {g: ("mvp", g) for g in ("Scoring", "Playmaking", "Boards", "Stocks", "Clutch")}
LISTS.update({"Most improved": ("mip",), "Top rookie": ("rookie",), "Sixth man": ("sixth",), "Biggest game": ("pops",),
              "Best game on the bench": ("bench",), "Steadiest player": ("cons", "steady"), "Most up-and-down": ("cons", "swing"),
              "One-man team": ("oneman",), "Most balanced": ("balance",),
              "Same lineup": ("cont_same",), "Revolving door": ("cont_rev",),
              "Healthiest roster": ("health_least",), "Most games missed": ("health_most",),
              "Just for fun": ("forfun",), "Best pickup": ("pick2",),
              "Unluckiest": ("unlucky",), "Stuck with the draft": ("stuck",)})


def with_place(name, k):
    """report.json with place k first in this award's list (each entry keeps its real rank as _rk)."""
    rep = json.loads(json.dumps(ORIG)); node = rep
    for key in LISTS[name][:-1]: node = node[key]
    top = [dict(x, _rk=i + 1) for i, x in enumerate(node[LISTS[name][-1]][:3])]
    if k > len(top): return False
    node[LISTS[name][-1]] = [top[k - 1]] + [x for x in top if x is not top[k - 1]]
    json.dump(rep, open("report.json", "w"))
    return True


def split(html):
    """(head: links + styles, body) of a built card page."""
    cut = html.rindex("</style>") + len("</style>")
    return html[:cut], html[cut:]


cards = {}


def build(name, steps, fname):
    heads, bodies = [], []
    for k in (1, 2, 3):
        if not with_place(name, k): break
        for st in steps: run(*st)
        h, b = split(open(os.path.join(S, fname)).read())
        # this version's own :root variables (its place's team colors), applied by the switch when it's shown — the
        # one stylesheet keeps only the first version's :root (2026-12-13: a 3rd place showed the 1st place's colors)
        own = ";".join(d.strip() for blk in re.findall(r":root\s*\{([^{}]*)\}", h) for d in blk.split(";") if d.strip().startswith("--"))
        heads.append(h); bodies.append(f'<div class="pv" data-r="{k}" data-root="{html_mod.escape(own, quote=True)}"{"" if k == 1 else " hidden"}>{b}</div>')
    json.dump(ORIG, open("report.json", "w"))
    # one stylesheet: every version holds the same three players, so the same team rules (only their order differs);
    # rules a later version adds that the first lacks are appended
    head = heads[0]
    for h in heads[1:]:
        for rule in re.findall(r"[^{}]+\{[^{}]*\}", h):
            # a later version's :root holds its own winner's team colors; only the first version's may set them
            if rule not in head and not rule.strip().startswith(":root"): head = head.replace("</style>", rule + "</style>", 1)
    cards[name] = head + FIT.replace("{W}", "664") + "".join(bodies) + SWITCH


try:
    run("mock.py")
except Exception as e:  # noqa: BLE001
    say("mock", e)
for g in ("Scoring", "Playmaking", "Boards", "Stocks", "Clutch", "Most improved", "Top rookie", "Sixth man"):
    try:
        build(g, [("mock.py",), ("sc_g.py", g), ("flair2.py",), ("flair3g.py",), ("flair4.py",), ("flair9g.py",)], "m_card.html")
    except Exception as e:  # noqa: BLE001
        json.dump(ORIG, open("report.json", "w")); say("card", g, e)
for name, steps, fname in (("Biggest game", [("sup_big.py",)], "m_sup_biggest.html"),
                           ("Best game on the bench", [("sup.py",)], "m_sup_bench.html"),
                           ("Steadiest player", [("sup_cons.py", "steady")], "m_sup_steady.html"),
                           ("Most up-and-down", [("sup_cons.py", "swing")], "m_sup_swing.html"),
                           ("Same lineup", [("sup_cont.py", "same")], "m_sup_same.html"),
                           ("Revolving door", [("sup_cont.py", "door")], "m_sup_door.html"),
                           ("One-man team", [("sup_bal.py", "one")], "m_sup_one.html"),
                           ("Just for fun", [("sup_fun.py", "fun")], "m_sup_fun.html"),
                           ("Unluckiest", [("sup_luck.py", "luck")], "m_sup_luck.html"),
                           ("Stuck with the draft", [("sup_luck.py", "stuck")], "m_sup_stuck.html"),
                           ("Best pickup", [("sup_fun.py", "pick")], "m_sup_pick.html"),
                           ("Healthiest roster", [("sup_health.py", "healthy")], "m_sup_healthy.html"),
                           ("Most games missed", [("sup_health.py", "hurt")], "m_sup_hurt.html"),
                           ("Most balanced", [("sup_bal.py", "bal")], "m_sup_bal.html")):
    try:
        build(name, steps, fname)
    except Exception as e:  # noqa: BLE001
        json.dump(ORIG, open("report.json", "w")); say("card", name, e)
try:  # All-Fantasy: one page, nothing to expand
    run("af.py")
    h = open(os.path.join(S, "m_af.html")).read()
    cards["All-Fantasy"] = h.replace("</style>", "</style>" + FIT.replace("{W}", "1100"), 1)
except Exception as e:  # noqa: BLE001
    say("card", "All-Fantasy", e)
BIGHS, SMHS = "headshots/nba/latest/1040x760/", "headshots/nba/latest/260x190/"
def lighten(html):
    out, parts = [], re.split(r'(<div class="pv" data-r="\d"[^>]*>)', html)
    for i, part in enumerate(parts):
        if i % 2 == 1 or BIGHS not in part: out.append(part); continue
        first = part.index(BIGHS) + len(BIGHS)
        part = part[:first] + part[first:].replace(BIGHS, SMHS)
        if i > 1 and 'hidden' in parts[i - 1]: part = part.replace("<img ", '<img loading="lazy" ')
        out.append(part)
    return "".join(out)
for k in list(cards):
    if k != "All-Fantasy": cards[k] = lighten(cards[k])


# 2026-11-15 speed: cards go into the page itself (shadow roots, aw.js), not 23 separate frames. So each card loses its
# title, font links and scripts (aw.js loads one merged font sheet and runs the version switch / bubble tips); its
# html/body/:root rules move to the host and a .doc wrapper; and a picture used more than once is stored once.
FAM = {}
IMGS, IMG_ID = [], {}
def shadowize(html):
    for href in re.findall(r'<link[^>]+href="(https://fonts\.googleapis\.com/css2\?[^"]+)"', html):
        for fam in re.findall(r"family=([^&]+)", href.replace("&amp;", "&")):
            name, _, spec = fam.partition(":"); FAM.setdefault(name, set()).add(spec)
    html = re.sub(r"<title>.*?</title>|<link[^>]*>|<script>.*?</script>", "", html, flags=re.S)
    def sel(m):
        out = []
        for part in m.group(2).split(","):
            t = re.sub(r"(?<![\w.#-]):root\b|(?<![\w.#-])html\b(?![-\w])", ":host", part)
            out.append(re.sub(r"(?<![\w.#-])body\b(?![-\w])", ".doc", t))
        return m.group(1) + ",".join(out) + "{"
    html = re.sub(r"<style>(.*?)</style>", lambda m: "<style>" + re.sub(r"([{}])([^{}@]+)\{", sel, "}" + m.group(1))[1:] + "</style>", html, flags=re.S)
    cut = html.rindex("</style>") + len("</style>")
    html = html[:cut] + '<div class="doc">' + html[cut:] + "</div>"
    def img(m):
        u = m.group(0)
        if len(u) < 400: return u
        if u not in IMG_ID: IMG_ID[u] = len(IMGS); IMGS.append(u)
        return f"@@img{IMG_ID[u]}@@"
    return re.sub(r"data:image/[a-z+]+;base64,[A-Za-z0-9+/=]+", img, html)
for k in list(cards):
    cards[k] = shadowize(cards[k])
def _fam(name, specs):
    specs = {x for x in specs if x}
    if not specs: return f"family={name}"
    axes = {x.split("@")[0] for x in specs}
    if len(axes) > 1: specs = {max(specs, key=len)}  # mixed axis lists: keep the richest
    ax = next(iter(specs)).split("@")[0]
    vals = sorted({v for x in specs for v in x.split("@")[1].split(";")}, key=lambda v: [float(t) if t.replace('.', '', 1).isdigit() else 0 for t in v.replace('..', ',').split(',')])
    return f"family={name}:{ax}@{';'.join(vals)}"
r = ORIG
r["cards"] = cards
r["card_fonts"] = "https://fonts.googleapis.com/css2?" + "&".join(_fam(n, sp) for n, sp in sorted(FAM.items())) + "&display=swap"
r["card_imgs"] = IMGS
json.dump(r, open("report.json", "w"))
say("built", sorted(cards), sum(len(v) for v in cards.values()) // 1024, "KB")
print(json.dumps({"cards": sorted(cards)}))
