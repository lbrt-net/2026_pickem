# sup.py S -> m_sup_bench.html : Best game on the bench, in the superlative look
import json, sys
S = sys.argv[1]; K = __import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), 'kit'); W2 = f'{S}/work3'
r = json.load(open(f'{W2}/report.json')); T = r['teams']; BY = r['byname']

# a team with no uploaded picture: its glyph on its color, like the site's TeamIcon (2026-11-21: plain color squares
# read as nothing)
def gli(tid, cls=''):
    t = T.get(tid, {}); c = t.get('color') or '#30363d'
    g = r.get('glyphs', {}).get(t.get('glyph')) or r.get('glyphs', {}).get('basketball', '')
    h = c.lstrip('#'); L = .2126 * int(h[0:2], 16) + .7152 * int(h[2:4], 16) + .0722 * int(h[4:6], 16)
    ink = '#0d1117' if L > 150 else '#f2f4f7'; ca = f' class="{cls}"' if cls else ''
    return (f'<i{ca} style="background:{c};display:inline-flex;align-items:center;justify-content:center">'
            f'<svg viewBox="0 0 24 24" style="width:76%;height:76%"><path d="{g}" fill="none" stroke="{ink}" stroke-width="2.2" '
            f'stroke-linecap="round" stroke-linejoin="round"/></svg></i>')
kit = json.load(open(f'{K}/kit.json'))
P = {p['id']: p for p in json.load(open(f'{W2}/players_scenario_live.json'))}
def hx(c): c = c.lstrip('#'); return [int(c[i:i+2], 16) for i in (0, 2, 4)]
def mix(a, b, t): return '#' + ''.join(f'{round(x*(1-t)+y*t):02x}' for x, y in zip(hx(a), hx(b)))
def lum(c): a, b, d = hx(c); return .2126*a + .7152*b + .0722*d
for k in kit.values():
    k['panel'] = k['field'] if lum(k['field']) >= 45 else mix(k['field'], '#ffffff', .16)
    k['accent'] = next((c for c in (k['secondary'], k['tertiary'], '#ffffff') if lum(c) >= 60), '#ffffff')
AL = {'GS': 'GSW', 'NY': 'NYK', 'SA': 'SAS', 'NO': 'NOP', 'PHO': 'PHX', 'UTAH': 'UTA', 'WSH': 'WAS', 'BRK': 'BKN'}
def kof(pid):
    ab = P.get(pid, {}).get('nba_team') or P.get(pid, {}).get('team'); return kit.get(AL.get(ab, ab)) or kit['SAS']
def own(tid, cls='own'):
    t = T.get(tid)
    if not t: return f'<span class="{cls}">Free agent</span>'
    lg = r['tlogo'].get(tid); ic = f'<img src="{lg}">' if lg else gli(tid)
    return f'<span class="{cls}">{ic}{t["name"]}</span>'
hs = lambda pid: f'https://cdn.nba.com/headshots/nba/latest/1040x760/{pid}.png'
top = r['bench'][:3]; w = top[0]
bid, sid = BY[w['bench']], BY[w['start']]; kb, ks = kof(bid), kof(sid)
PC = {x['entity_id']: x for x in json.load(open(f"{W2}/projcheck_w{w['week']}.json"))['rows']}  # saved before the week's first game
pj = (PC.get(bid) or {}).get('projected')  # None when the projection check couldn't be read
def split_name(n):  # (first, last), keeping a suffix with the last name: Michael Porter Jr. -> (Michael, Porter Jr.)
    w = n.split(' ')
    k = 2 if len(w) > 2 and w[-1].rstrip('.').lower() in ('jr', 'sr', 'ii', 'iii', 'iv') else 1
    return ' '.join(w[:-k]), ' '.join(w[-k:])
fn, ln = split_name(w['bench'])
res = f"lost by {abs(w['margin']):.1f}" if w['margin'] < 0 else f"won by {w['margin']:.1f}"
band = (f'<div class="h2h">'
        f'<div class="side"><span class="bchd"><span class="sk md" style="--tc:{kb["panel"]};--ac:{kb["accent"]}"><img src="{hs(bid)}"></span><b>benched</b></span>'
        f'<div><div class="v">{w["bpts"]:.1f}</div><div class="l">{f"projected for<br>{pj:.1f}" if pj is not None else "on the bench"}</div></div></div>'
        f'<div class="mid"><span class="wk">Week {w["week"]}</span><span class="res"><i>{res.split(" by ")[0]} by</i><b>{abs(w["margin"]):.1f}</b></span></div>'
        f'<div class="side r"><div><div class="v">{w["spts"]:.1f}</div><div class="l">{w["start"]}<br>started at {w["slot"]}</div></div>'
        f'<span class="sk md" style="--tc:{ks["panel"]};--ac:{ks["accent"]}"><img src="{hs(sid)}"></span></div></div>')
runners = ''.join(
    f'<div class="ru"><span class="rk">{x.get("_rk", i)}</span><span class="sk sm" style="--tc:{kof(BY[x["bench"]])["panel"]}"><img src="{hs(BY[x["bench"]])}"></span>'
    f'<span class="rn"><b>{x["bench"]}</b>{own(x["team"], "own s")}</span><span class="rv">+{x["gain"]:.1f}</span></div>' for i, x in ((2, top[1]), (3, top[2])))
css = open(__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), 'sup_base.css')).read().replace('family=Bricolage','family=Kalam:wght@700&family=Permanent+Marker&family=Caveat+Brush&family=Bricolage',1)
css = css.replace('--tc:', '--tc:' + kb['panel'] + ';--x:', 1).replace('--ac:', '--ac:' + kb['accent'] + ';--y:', 1)
css = css.replace('</style>', '''
.h2h{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:14px;margin:24px 0 14px;padding:18px 20px;background:var(--bg);border-radius:20px}
.side{display:flex;align-items:center;gap:14px}.side.r{justify-content:flex-end;text-align:right}
.side .v{font:800 34px/1 "Bricolage Grotesque";letter-spacing:-.02em}.side .l{font:600 12px/1.35 Inter;margin-top:4px}
.sk.md{width:64px;height:64px;box-shadow:0 0 0 3px var(--bg),0 0 0 5px var(--ac)}
.sk.md img{width:76px;filter:drop-shadow(2px 0 0 #fff) drop-shadow(-2px 0 0 #fff) drop-shadow(0 -2px 0 #fff);
  -webkit-mask:radial-gradient(circle 32px at 50% calc(100% - 32px),#000 99%,transparent 100%) bottom/100% 100% no-repeat,linear-gradient(#000,#000) top/100% 50% no-repeat}
.mid{display:flex;flex-direction:column;align-items:center;gap:6px}
.wk{font:800 13px "Bricolage Grotesque";background:var(--line);padding:4px 10px;border-radius:999px}
.res{font:700 12px Inter;background:#f87171;color:#0d1117;padding:4px 10px;border-radius:999px;white-space:nowrap}

.card{background:var(--card)!important;box-shadow:7px 7px 0 0 color-mix(in srgb,var(--tc) 80%,#000)}
.card:before{right:-40px!important;top:-40px!important;width:420px!important;height:360px!important;border-radius:0!important;opacity:1!important;
  background:radial-gradient(circle,color-mix(in srgb,var(--tc) 85%,#fff) 2.2px,transparent 2.6px) 0 0/11px 11px!important;
  -webkit-mask:radial-gradient(ellipse at 100% 0,#000 0,rgba(0,0,0,.55) 35%,transparent 70%)}
.own,.own.s{position:relative;display:inline-flex;align-items:center;gap:8px!important;margin-top:12px;padding:0!important;background:none!important;color:var(--text)!important;
  border-radius:0!important;box-shadow:none!important;font:700 15px Inter!important}
.own.s{margin-top:4px;font-size:13px!important}
.own img,.own i{width:28px!important;height:28px!important;border-radius:4px!important;border:2px solid #16181d;box-shadow:3px 3px 0 0 var(--tc)!important}
.own.s img,.own.s i{width:22px!important;height:22px!important;box-shadow:2px 2px 0 0 var(--line)!important}
.big{display:flex;flex-direction:column;align-items:flex-end}
.big b{text-shadow:4px 4px 0 color-mix(in srgb,var(--tc) 85%,#000)}
.note{display:flex!important;align-items:flex-end;gap:4px;margin-top:6px!important;background:none!important;padding:0!important;color:var(--text)!important;
  font:700 12px Inter!important;letter-spacing:.08em!important;text-transform:uppercase!important}
.note svg{width:30px;height:22px;transform:translateY(-8px)}
.bn{width:64px;height:44px;flex:none}
.wk{font:800 18px "Bricolage Grotesque"!important;background:#ffcf4a!important;color:#16181d!important;-webkit-mask:none!important;border-radius:0!important;
  padding:4px 12px 5px!important;border:2.5px solid #16181d;box-shadow:4px 4px 0 0 #16181d;text-transform:uppercase;letter-spacing:.02em}
.res{position:relative;display:flex;flex-direction:column;align-items:center;background:none!important;-webkit-mask:none!important;padding:8px 0 0!important;color:var(--text)!important}
.res i{font:700 11px Inter;font-style:normal;letter-spacing:.1em;text-transform:uppercase;margin-bottom:2px}
.res b{position:relative;font:800 38px/1 "Bricolage Grotesque";color:#ff4d4d;-webkit-text-stroke:6px #16181d;paint-order:stroke fill;text-shadow:4px 4px 0 #16181d;letter-spacing:-.02em}

.mid{position:relative;z-index:0}

.ttl{position:relative;display:inline-flex;align-items:center;margin:0 0 20px}
.sbst{width:72px;height:72px;flex:none;position:absolute;left:14px;top:50%;transform:translateY(-50%);z-index:2;filter:drop-shadow(0 4px 5px rgba(0,0,0,.45))}
.blb{position:relative;display:inline-grid;place-items:center;margin-left:0;padding:18px 26px 20px 97px}
.blb svg{position:absolute;inset:0;width:100%;height:100%;overflow:visible;filter:drop-shadow(0 5px 6px rgba(0,0,0,.45))}
.blb svg.sbst{inset:auto!important;left:8px!important;top:50%!important;width:86px!important;height:86px!important;transform:translateY(-50%)}
.blb .w{position:relative;white-space:nowrap;color:#fff;line-height:1;word-spacing:-.02em}
.blb b{font:400 24px "Permanent Marker";font-weight:400}.blb i{font:400 22px "Caveat Brush";font-style:normal;margin:0}

.bchd{position:relative;display:grid;place-items:center;flex:none}
.bchd .sk{filter:grayscale(1) contrast(1.15) brightness(.95)}
.bchd .sk:after{content:"";position:absolute;inset:0;border-radius:50%;
  background:radial-gradient(circle,transparent 45%,rgba(0,0,0,.55) 100%),
  url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='80' height='80'%3E%3Cfilter id='n'%3E%3CfeTurbulence baseFrequency='1.2' numOctaves='2'/%3E%3CfeColorMatrix values='0 0 0 0 .5 0 0 0 0 .5 0 0 0 0 .5 0 0 0 .35 0'/%3E%3C/filter%3E%3Crect width='80' height='80' filter='url(%23n)'/%3E%3C/svg%3E")}
.bchd b{position:absolute;left:50%;top:54%;transform:translate(-50%,-50%);z-index:3;white-space:nowrap;
  font:800 15px "Bricolage Grotesque";letter-spacing:-.01em;color:#d8262b;-webkit-text-stroke:2px #111;paint-order:stroke fill;text-shadow:0 2px 3px rgba(0,0,0,.5)}
</style>''')
ink = '#0d1117' if lum(kb['accent']) > 150 else '#f2f4f7'
html = (f'<title>sup bench</title>{css}<div class="card"><div class="ttl"><span class="blb"><svg viewBox="0 0 300 70" preserveAspectRatio="none"><path d="M14 18 C30 0 90 6 150 4 C210 2 270 -2 290 16 C304 30 300 50 286 62 C260 74 200 66 150 68 C96 70 36 76 14 62 C-2 50 0 30 14 18Z" fill="var(--tc)" stroke="#fff" stroke-width="6"/></svg><svg class="sbst" viewBox="0 0 80 80"><path d="M40 2 L47 16 L62 9 L61 25 L77 26 L67 39 L78 51 L62 55 L64 71 L49 65 L40 78 L31 65 L16 71 L18 55 L2 51 L13 39 L3 26 L19 25 L18 9 L33 16Z" fill="#ffcf4a" stroke="#fff" stroke-width="4" stroke-linejoin="round"/><text x="40" y="47" text-anchor="middle" font-family="Kalam" font-weight="700" font-size="22" fill="#16181d">BEST</text></svg><span class="w"><b>GAME</b> <i>ON THE</i> <b>BENCH</b></span></span></div>'
        f'<div class="win"><span class="sk"><img src="{hs(bid)}"></span><div><div class="fn">{fn}</div><div class="ln">{ln}</div>{own(w["team"])}</div>'
        f'<div class="big"><b>+{w["gain"]:.1f}</b><span class="note"><svg viewBox="0 0 40 30"><path d="M36 26 C26 26 14 22 8 6" fill="none" stroke="#fff" stroke-width="2.6" stroke-linecap="round"/><path d="M3 12 L8 4 L14 11" fill="none" stroke="#fff" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/></svg>over his starter</span></div></div>{band}{runners}</div>')
open(f'{S}/m_sup_bench.html', 'w').write(html)
