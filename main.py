# -*- coding: utf-8 -*-
"""مرجع جامع مهندسی تعمیرات سخت‌افزار تلفن همراه - برنامه مستقل (یک فایل)

فقط Run بزنید؛ مرورگر گوشی خودکار باز می‌شود و کتاب را مثل یک برنامه می‌بینید.
همه ۷ جلد داخل همین فایل است. به اینترنت و نصب هیچ بسته‌ای نیاز نیست.
"""
import os, sys, io, re, json, base64, zipfile, tempfile, atexit, shutil, threading, html, random, time
import webbrowser, subprocess, contextlib, secrets
from types import SimpleNamespace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, unquote, quote

DATA = (
)

IS_ANDROID = "ANDROID_ARGUMENT" in os.environ     # داخل APK
HERE = os.path.dirname(os.path.abspath(__file__))
if IS_ANDROID:
    TMP = os.path.join(os.environ.get("ANDROID_PRIVATE", HERE), "mrbook_data")
    shutil.rmtree(TMP, ignore_errors=True)
    os.makedirs(TMP, exist_ok=True)
else:
    TMP = tempfile.mkdtemp(prefix="mrbook_")
    atexit.register(lambda: shutil.rmtree(TMP, ignore_errors=True))
if DATA:
    raw = base64.b64decode("".join(DATA))
else:
    with open(os.path.join(HERE, "data.zip"), "rb") as _f:
        raw = _f.read()
with zipfile.ZipFile(io.BytesIO(raw)) as z:
    z.extractall(TMP)
sys.path.insert(0, TMP)
os.chdir(TMP)
import main as M
from mbook.parser import parse_files, chapters
from mbook import tools, docxview

CFG = M.cfg()
BOOK = {}          # id -> (volume, [(title, blocks)])
for v in CFG["volumes"]:
    if v["files"]:
        BOOK[v["id"]] = (v, chapters(parse_files(M.BASE, v["files"])))

STATIC = os.path.join(TMP, "static")
PDFD = os.path.join(TMP, "pdf")
LOCK = threading.Lock()
WORD = {}   # key -> (html, media)
UP = {}     # key -> (kind, name, bytes)

e = lambda s: html.escape(str(s), quote=True)
inline = lambda s: re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", e(s))

BG_SVG = ("data:image/svg+xml;utf8," + quote("""<svg xmlns='http://www.w3.org/2000/svg' width='220' height='220' viewBox='0 0 220 220' fill='none' stroke='#1fe0b0' stroke-opacity='.10' stroke-width='1.2'>
<path d='M0 40h60l20 20h50M60 40v60l20 20h40M140 0v50l20 20h60M20 220v-60l30-30h70l20-20v-40M200 120h-40l-20 20v80'/>
<circle cx='60' cy='40' r='3'/><circle cx='130' cy='60' r='3'/><circle cx='140' cy='50' r='3'/><circle cx='220' cy='70' r='3'/><circle cx='120' cy='130' r='3'/><circle cx='140' cy='140' r='3'/><circle cx='20' cy='160' r='3'/></svg>"""))

CSS = """
:root{--bg:#04100d;--bg2:#071a15;--fg:#e8f6f1;--mut:#8fb3a8;--glass:rgba(255,255,255,.055);--gb:rgba(120,255,214,.16);
--ac:#22e6b0;--ac2:#22d3ee;--hot:#ffb020;--red:#ff5d73;--sh:0 10px 40px rgba(0,0,0,.45);--fs:18px}
body.light{--bg:#eef6f3;--bg2:#ffffff;--fg:#10241e;--mut:#4d6b61;--glass:rgba(255,255,255,.75);--gb:rgba(10,120,90,.22);
--ac:#0a9a76;--ac2:#0b7fa8;--hot:#c77700;--red:#c62840;--sh:0 8px 28px rgba(20,60,50,.15)}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
html{scroll-behavior:smooth}
body{margin:0;color:var(--fg);font-family:Tahoma,"Vazirmatn","Segoe UI",system-ui,sans-serif;font-size:var(--fs);line-height:2;direction:rtl;
background:radial-gradient(900px 500px at 85% -10%,rgba(34,230,176,.18),transparent 60%),radial-gradient(700px 500px at -10% 30%,rgba(34,211,238,.13),transparent 60%),
url('@@BG@@'),linear-gradient(180deg,var(--bg),var(--bg2));background-attachment:fixed;padding-bottom:96px;animation:fade .5s ease both}
@keyframes fade{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
#bar{position:fixed;top:0;right:0;height:3px;width:0;background:linear-gradient(90deg,var(--ac),var(--ac2),var(--hot));z-index:30;box-shadow:0 0 12px var(--ac)}
header{position:sticky;top:0;z-index:20;display:flex;align-items:center;gap:10px;padding:10px 14px;background:rgba(4,16,13,.55);backdrop-filter:blur(16px);-webkit-backdrop-filter:blur(16px);border-bottom:1px solid var(--gb)}
body.light header{background:rgba(255,255,255,.7)}
.logo{width:36px;height:36px;border-radius:11px;display:grid;place-items:center;font-size:19px;background:linear-gradient(135deg,var(--ac),var(--ac2));box-shadow:0 0 18px rgba(34,230,176,.55);color:#02140f;text-decoration:none}
header .t{flex:1;font-weight:bold;font-size:16px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:var(--fg)}
.ib{width:38px;height:38px;border-radius:12px;border:1px solid var(--gb);background:var(--glass);color:var(--fg);font-size:16px;font-family:inherit;cursor:pointer}
main{max-width:800px;margin:auto;padding:16px 16px 40px}
.hero{position:relative;overflow:hidden;border-radius:26px;padding:26px 22px 22px;margin:6px 0 18px;border:1px solid var(--gb);background:linear-gradient(145deg,rgba(34,230,176,.16),rgba(34,211,238,.07) 55%,rgba(255,176,32,.08));box-shadow:var(--sh)}
.hero h1{margin:0;border:0;font-size:30px;line-height:1.55;background:linear-gradient(90deg,var(--ac),var(--ac2) 55%,var(--hot));-webkit-background-clip:text;background-clip:text;color:transparent}
.hero p{margin:6px 0 14px;color:var(--mut);font-size:16px;line-height:1.8}
.hero svg{position:absolute;left:-10px;top:-8px;width:75%;opacity:.28;pointer-events:none;z-index:0}.hero>*:not(svg){position:relative;z-index:1}
.tr{stroke:var(--ac);stroke-width:1.6;fill:none;stroke-dasharray:6 10;animation:flow 3.2s linear infinite;filter:drop-shadow(0 0 4px var(--ac))}
.tr.b{stroke:var(--ac2);animation-duration:4.4s;animation-direction:reverse}
.tr.c{stroke:var(--hot);animation-duration:5.5s}
@keyframes flow{to{stroke-dashoffset:-160}}
.chips{display:flex;gap:8px;flex-wrap:wrap;position:relative}
.chip{border:1px solid var(--gb);background:var(--glass);border-radius:999px;padding:2px 12px;font-size:14px;line-height:1.9;color:var(--fg)}
.chip b{color:var(--ac)}
.cont{display:flex;gap:12px;align-items:center;text-decoration:none;color:var(--fg);border-radius:18px;padding:12px 16px;margin:0 0 16px;border:1px solid var(--hot);background:rgba(255,176,32,.09);box-shadow:0 0 22px rgba(255,176,32,.15)}
.cont small{color:var(--mut);display:block;line-height:1.5}
.sec{margin:26px 4px 8px;color:var(--mut);font-size:14px;letter-spacing:.5px}
.grid{display:grid;gap:12px}
.card{position:relative;display:flex;align-items:center;gap:14px;overflow:hidden;color:var(--fg);text-decoration:none;border-radius:20px;padding:14px 16px;border:1px solid var(--gb);background:var(--glass);backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px);box-shadow:var(--sh);transition:transform .15s,border-color .2s}
.card:active{transform:scale(.975);border-color:var(--ac)}
.card .ic{flex:none;width:52px;height:52px;border-radius:16px;display:grid;place-items:center;font-size:26px;background:linear-gradient(135deg,rgba(34,230,176,.28),rgba(34,211,238,.18));border:1px solid var(--gb)}
.card .tx{flex:1;min-width:0;line-height:1.7}
.card small{display:block;color:var(--mut);font-size:14px;line-height:1.7}
.card .no{font-size:46px;font-weight:bold;line-height:1;color:transparent;-webkit-text-stroke:1px var(--ac);opacity:.55;font-family:system-ui}
.card.ch .no{font-size:26px}
.badge{display:inline-block;border:1px solid var(--gb);background:var(--glass);color:var(--ac);border-radius:999px;padding:0 12px;font-size:13px;line-height:1.9}
h1{font-size:27px;line-height:1.7;margin:10px 0 8px;color:var(--fg)}
h1.gt{background:linear-gradient(90deg,var(--ac),var(--ac2));-webkit-background-clip:text;background-clip:text;color:transparent}
h2{font-size:21px;margin:34px 0 8px;padding-right:16px;position:relative;color:var(--ac)}
h2:before{content:"";position:absolute;right:0;top:.55em;width:8px;height:8px;border-radius:50%;background:var(--ac);box-shadow:0 0 14px 3px var(--ac)}
h3{font-size:19px;color:var(--ac2)}
p,li{color:var(--fg)}
ul{padding-right:22px}li::marker{color:var(--ac)}
.box{position:relative;border-radius:16px;padding:10px 16px 10px 14px;margin:14px 0;font-size:17px;line-height:1.95;border:1px solid var(--gb);border-right:5px solid var(--ac2);background:rgba(34,211,238,.08)}
.box.warn{border-right-color:var(--hot);background:rgba(255,176,32,.10);box-shadow:0 0 24px rgba(255,176,32,.10)}
.box.ex{border-right-color:var(--ac);background:rgba(34,230,176,.09)}
.box b.l{display:inline-block;margin-left:6px}
.eq{direction:ltr;text-align:center;font-family:"Cambria Math",serif;font-size:21px;margin:14px 0;padding:10px;border-radius:14px;background:var(--glass);border:1px dashed var(--gb)}
.ltr{direction:ltr;unicode-bidi:embed}
.tw{overflow-x:auto;margin:12px 0;border-radius:14px;border:1px solid var(--gb);background:var(--glass)}
table{border-collapse:collapse;width:100%;font-size:15px;line-height:1.7}
td,th{padding:8px 10px;vertical-align:top;border-bottom:1px solid var(--gb)}
th{background:linear-gradient(90deg,rgba(34,230,176,.35),rgba(34,211,238,.25));color:var(--fg)}
tr:last-child td{border-bottom:0}
figure{position:relative;margin:16px 0;padding:12px;border-radius:18px;border:1px solid var(--gb);background:var(--glass);text-align:center}
figure:before{content:"FIG";position:absolute;top:8px;left:12px;font-size:11px;letter-spacing:2px;color:var(--ac);opacity:.8}
figure img{max-width:100%;border-radius:10px;background:#fff}
figcaption{color:var(--mut);font-size:15px;margin-top:6px}
.mcq{border-radius:16px;padding:8px 16px;margin:12px 0;background:var(--glass);border:1px solid var(--gb)}
.mcq div{padding-right:12px;color:var(--mut)}
.nav{display:flex;gap:10px;margin:28px 0}
.nav a,.btn{flex:1;text-align:center;color:#02140f;text-decoration:none;border:0;border-radius:16px;padding:13px;font-size:17px;font-weight:bold;font-family:inherit;background:linear-gradient(135deg,var(--ac),var(--ac2));box-shadow:0 8px 24px rgba(34,230,176,.28)}
.nav a.g{background:var(--glass);color:var(--fg);border:1px solid var(--gb);box-shadow:none}
.opt{display:block;width:100%;text-align:right;margin:10px 0;background:var(--glass);color:var(--fg);border:1.5px solid var(--gb);border-radius:16px;padding:12px 16px;font-size:17px;font-family:inherit;line-height:1.8}
.opt.ok{border-color:var(--ac);background:rgba(34,230,176,.2);box-shadow:0 0 20px rgba(34,230,176,.3)}
.opt.bad{border-color:var(--red);background:rgba(255,93,115,.16)}
.pg{height:8px;border-radius:9px;background:var(--glass);overflow:hidden;margin:6px 0 14px}.pg i{display:block;height:100%;background:linear-gradient(90deg,var(--ac),var(--ac2));transition:width .3s}
.ring{width:150px;height:150px;border-radius:50%;margin:16px auto;display:grid;place-items:center;font-size:30px;font-weight:bold}
.mut{color:var(--mut)}
input.s,select.s{width:100%;border-radius:16px;border:1.5px solid var(--gb);background:var(--glass);color:var(--fg);padding:12px 16px;font-size:17px;font-family:inherit;margin:6px 0}
#nav{position:fixed;bottom:12px;right:12px;left:12px;max-width:560px;margin:auto;z-index:25;display:flex;border-radius:24px;padding:6px;border:1px solid var(--gb);background:rgba(8,28,23,.72);backdrop-filter:blur(20px);-webkit-backdrop-filter:blur(20px);box-shadow:0 14px 40px rgba(0,0,0,.55)}
body.light #nav{background:rgba(255,255,255,.8)}
#nav a{flex:1;text-align:center;text-decoration:none;color:var(--mut);font-size:12px;line-height:1.35;padding:7px 2px;border-radius:18px}
#nav a i{display:block;font-style:normal;font-size:21px}
#nav a.on{color:var(--ac);background:rgba(34,230,176,.14);box-shadow:inset 0 0 0 1px var(--gb)}
#top{position:fixed;left:14px;bottom:100px;width:44px;height:44px;border-radius:50%;z-index:24;display:none}
.acts{display:flex;gap:8px;margin-top:10px}
.acts a,.acts label{flex:1;text-align:center;text-decoration:none;color:var(--fg);border:1px solid var(--gb);background:var(--glass);border-radius:14px;padding:8px 4px;font-size:14.5px;line-height:1.6;cursor:pointer;transition:transform .15s}
.acts a:active,.acts label:active{transform:scale(.95);border-color:var(--ac)}
.acts a.pdf{border-color:rgba(255,93,115,.55);background:rgba(255,93,115,.10)}
.acts a.wd{border-color:rgba(34,211,238,.55);background:rgba(34,211,238,.10)}
.acts a.dl{border-color:rgba(34,230,176,.55);background:rgba(34,230,176,.10)}
.vcard{border-radius:20px;padding:14px 16px;border:1px solid var(--gb);background:var(--glass);backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px);box-shadow:var(--sh)}
.vcard .hd{display:flex;gap:12px;align-items:center}.vcard .hd .ic{width:44px;height:44px;border-radius:14px;display:grid;place-items:center;font-size:22px;background:linear-gradient(135deg,rgba(34,230,176,.28),rgba(34,211,238,.18));border:1px solid var(--gb)}
.vcard small{display:block;color:var(--mut);font-size:13.5px;line-height:1.6}
.pvbar{position:sticky;top:58px;z-index:15;display:flex;gap:6px;align-items:center;padding:6px 8px;margin:0 0 10px;border-radius:18px;border:1px solid var(--gb);background:rgba(8,28,23,.82);backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px)}
body.light .pvbar{background:rgba(255,255,255,.88)}
.pvbar .ib{width:40px;height:40px;flex:none;display:grid;place-items:center;text-decoration:none;font-size:15px}
.pvbar input{width:52px;height:40px;text-align:center;border-radius:12px;border:1px solid var(--gb);background:var(--glass);color:var(--fg);font-size:16px;font-family:inherit}
.pvbar .of{color:var(--mut);font-size:14px;flex:1;white-space:nowrap}
#pages{overflow-x:auto;overflow-y:hidden;border-radius:8px;-webkit-overflow-scrolling:touch}
#inner{margin:0 auto}
.pgw{position:relative;margin:0 auto 12px;background:#fff;border-radius:6px;box-shadow:0 8px 30px rgba(0,0,0,.45);overflow:hidden}
.pgw canvas{display:block;width:100%;height:100%}.pgw .n{position:absolute;top:6px;left:8px;font-size:11px;color:#888;font-family:system-ui}
body.inv .pgw canvas{filter:invert(.92) hue-rotate(180deg)}
"""

JS = """
(function(){
var d=document,b=d.body,ls=window.localStorage;
function g(k,v){try{return ls.getItem(k)||v}catch(e){return v}}function s(k,v){try{ls.setItem(k,v)}catch(e){}}
if(g('th','dark')=='light')b.classList.add('light');
var fs=parseInt(g('fs','18'));d.documentElement.style.setProperty('--fs',fs+'px');
window.tg=function(){b.classList.toggle('light');s('th',b.classList.contains('light')?'light':'dark')};
window.fz=function(x){fs=Math.max(14,Math.min(26,fs+x));d.documentElement.style.setProperty('--fs',fs+'px');s('fs',fs)};
var bar=d.getElementById('bar'),tp=d.getElementById('top');
addEventListener('scroll',function(){var h=d.documentElement.scrollHeight-innerHeight;var p=h>0?scrollY/h:0;bar.style.width=(p*100)+'%';tp.style.display=scrollY>600?'block':'none';
if(window.CH){s('last',JSON.stringify({u:location.pathname,t:window.CH}))}},{passive:true});
var l=d.getElementById('cont');if(l){try{var o=JSON.parse(g('last','null'));if(o&&o.u){l.href=o.u;l.querySelector('b').textContent=o.t;l.style.display='flex'}}catch(e){}}
})();
"""


def page(title, body, active="", ch=False, wide=False):
    nav = "".join(f'<a href="{h}" class="{"on" if k == active else ""}"><i>{ic}</i>{lb}</a>'
                  for k, h, ic, lb in (("home", "/", "🏠", "خانه"), ("search", "/search", "🔎", "جست‌وجو"),
                                       ("quiz", "/quiz", "🧠", "آزمون"), ("files", "/files", "📚", "فایل‌ها")))
    chjs = f"<script>window.CH={json.dumps(title, ensure_ascii=False)}</script>" if ch else ""
    return ("<!doctype html><html lang='fa' dir='rtl'><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1,viewport-fit=cover'><meta name='theme-color' content='#04100d'>"
            f"<title>{e(title)}</title><style>{CSS.replace('@@BG@@', BG_SVG)}{docxview.PAPER_CSS}{'main{max-width:1000px;padding:8px 8px 40px}' if wide else ''}</style></head><body><div id='bar'></div>"
            "<header><a class='logo' href='/'>⚡</a><span class='t'>" + e(title) + "</span>"
            "<button class='ib' onclick='fz(-1)'>A−</button><button class='ib' onclick='fz(1)'>A+</button>"
            "<button class='ib' onclick='tg()'>◐</button></header>"
            f"<main>{body}</main><button id='top' class='ib' onclick='scrollTo(0,0)'>↑</button><nav id='nav'>{nav}</nav>{chjs}<script>{JS}</script></body></html>").encode("utf8")


def render(blocks):
    out, ul = [], False
    for b in blocks:
        if b[0] != "bul" and ul:
            out.append("</ul>"); ul = False
        k = b[0]
        if k == "h1": continue
        if k == "h2": out.append(f"<h2>{inline(b[1])}</h2>")
        elif k == "h3": out.append(f"<h3>{inline(b[1])}</h3>")
        elif k == "p": out.append(f"<p>{inline(b[1])}</p>")
        elif k == "num": out.append(f"<p>{inline(b[1])}</p>")
        elif k == "bul":
            if not ul: out.append("<ul>"); ul = True
            out.append(f"<li>{inline(b[1])}</li>")
        elif k == "box":
            cls = {"warn": "warn", "ex": "ex"}.get(b[1], "")
            lab = {"note": "💡 نکته", "warn": "⚠️ هشدار ایمنی", "ex": "🧪 مثال"}.get(b[1], "")
            out.append(f'<div class="box {cls}"><b class="l">{lab}:</b>{inline(b[2])}</div>')
        elif k == "eq": out.append(f'<div class="eq">{e(b[1])}</div>')
        elif k == "fig": out.append(f'<figure><img src="/fig/{e(b[1])}.png" alt=""><figcaption>{inline(b[2])}</figcaption></figure>')
        elif k == "table":
            rows = b[2]
            t = (f"<p class='mut'><b>{inline(b[1])}</b></p>" if b[1] else "") + '<div class="tw"><table>'
            for i, r in enumerate(rows):
                t += "<tr>" + "".join(f"<{'th' if i == 0 else 'td'}>{inline(c)}</{'th' if i == 0 else 'td'}>" for c in r) + "</tr>"
            out.append(t + "</table></div>")
        elif k == "mcq":
            out.append('<div class="mcq"><b>' + inline(b[1][0]) + "</b>" + "".join(f"<div>{inline(o)}</div>" for o in b[1][1:]) + "</div>")
    if ul: out.append("</ul>")
    return "\n".join(out)


DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
ICONS = {1: "⚡", 2: "📱", 3: "🔧", 4: "🗺️", 5: "🛠️", 6: "🔬", 7: "🧠"}
FA = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def stats():
    nch = sum(len(c) for _, c in BOOK.values())
    nq = sum(len(tools.mcq_with_answers(bl)) for _, c in BOOK.values() for _, bl in c)
    return len(BOOK), nch, nq


HERO_SVG = ("<svg viewBox='0 0 320 160' fill='none'>"
            "<path class='tr' d='M0 130h90l25-30h70l20-25h115'/><path class='tr b' d='M0 90h60l30-40h80l20 20h130'/>"
            "<path class='tr c' d='M40 160v-30l25-25h60l20-30h60l25-25h90'/>"
            "<circle cx='115' cy='100' r='4' fill='#22e6b0'/><circle cx='185' cy='75' r='4' fill='#22d3ee'/><circle cx='125' cy='105' r='4' fill='#ffb020'/></svg>")


def home():
    nv, nch, nq = stats()
    body = ("<div class='hero'>" + HERO_SVG + "<span class='badge'>REPAIR ENGINEERING · MOBILE</span>"
            "<h1>مرجع جامع مهندسی تعمیرات سخت‌افزار موبایل</h1><p>از صفر مطلق تا سطح فوق‌تخصصی</p>"
            f"<div class='chips'><span class='chip'><b>{nv}</b> جلد</span><span class='chip'><b>{nch}</b> فصل</span>"
            f"<span class='chip'><b>{nq}</b> پرسش تستی</span></div></div>"
            "<a id='cont' class='cont' href='#' style='display:none'><span style='font-size:26px'>📖</span>"
            "<span><small>ادامه مطالعه</small><b></b></span></a><div class='sec'>جلدها</div><div class='grid'>")
    for i, (v, chs) in BOOK.items():
        body += (f'<a class="card" href="/v/{i}"><span class="ic">{ICONS.get(i, "📘")}</span><span class="tx"><b>{e(v["title"])}</b>'
                 f'<small>{e(v["sub"])} · {len(chs)} فصل</small></span><span class="no">{i}</span></a>')
    body += "</div>"
    return page("مرجع تعمیرات موبایل", body, "home")


def acts(i):
    return (f"<div class='acts'><a class='pdf' href='/pdf/{i}'>📕 PDF</a><a class='wd' href='/word/{i}'>📝 Word</a>"
            f"<a class='dl' href='/get/{i}.docx'>⬇️ DOCX</a></div>")


def volume(i):
    v, chs = BOOK[i]
    body = (f"<span class='badge'>جلد {i}</span><h1 class='gt'>{e(v['title'])}</h1><p class='mut'>{e(v['sub'])}</p>"
            + acts(i) + "<div class='sec'>فصل‌ها</div><div class='grid'>")
    for k, (t, _) in enumerate(chs, 1):
        name = re.sub(r"^(فصل|عیب)\s*\d+\s*[:：]\s*", "", t)
        body += (f'<a class="card ch" href="/v/{i}/{k}"><span class="no">{str(k).translate(FA)}</span>'
                 f'<span class="tx">{e(name)}<small>{e(t.split(":")[0])}</small></span></a>')
    return page(v["title"], body + "</div>", "home")


def chapter(i, k):
    v, chs = BOOK[i]
    t, bl = chs[k - 1]
    pct = int(k / len(chs) * 100)
    nav = '<div class="nav">'
    nav += f'<a href="/v/{i}/{k+1}">فصل بعد ◀</a>' if k < len(chs) else ""
    nav += f'<a class="g" href="/v/{i}">☰ فهرست</a>'
    nav += f'<a href="/v/{i}/{k-1}">▶ فصل قبل</a>' if k > 1 else ""
    nav += "</div>"
    head = (f"<span class='badge'>جلد {i} · فصل {k} از {len(chs)}</span><div class='pg'><i style='width:{pct}%'></i></div>"
            f"<h1 class='gt'>{inline(t)}</h1>")
    return page(t, head + render(bl) + nav, "home", ch=True)


def search(q):
    form = ('<form action="/search"><input class="s" name="q" value="' + e(q) + '" placeholder="🔎 جست‌وجو در همه جلدها…" autofocus>'
            '<button class="btn" style="width:100%;margin-top:6px">جست‌وجو</button></form>')
    hits = []
    if q:
        for i, (v, chs) in BOOK.items():
            for k, (t, bl) in enumerate(chs, 1):
                for b in bl:
                    if b[0] == "mcq": txt = " ".join(b[1])
                    else: txt = " ".join(x for x in (b[1] if isinstance(b[1], str) else "", b[2] if len(b) > 2 and isinstance(b[2], str) else "") if x)
                    if q in txt:
                        hits.append((i, k, t, txt))
    body = "<h1 class='gt'>جست‌وجو</h1>" + form
    if q:
        body += f"<p class='mut'>{len(hits)} نتیجه برای «{e(q)}»</p><div class='grid'>"
        for i, k, t, txt in hits[:80]:
            j = txt.find(q)
            snip = e(txt[max(0, j - 50): j + 90]).replace(e(q), f"<mark style='background:var(--hot);color:#000;border-radius:4px'>{e(q)}</mark>")
            body += f'<a class="card" href="/v/{i}/{k}"><span class="tx"><b>{e(t)}</b><small>{snip}</small></span></a>'
        body += "</div>"
    return page("جست‌وجو", body, "search")


def quiz_page(qs):
    vs = "".join(f'<option value="{i}">{e(v["title"])}</option>' for i, (v, _) in BOOK.items())
    if qs is None:
        body = ('<h1 class="gt">آزمون تستی</h1><p class="mut">سؤال‌های چندگزینه‌ای از متن کتاب با تصحیح فوری</p>'
                f'<form action="/quiz"><select class="s" name="v"><option value="0">همه جلدها</option>{vs}</select>'
                '<input class="s" name="n" value="10" inputmode="numeric" placeholder="تعداد سؤال">'
                '<button class="btn" style="width:100%;margin-top:8px">🚀 شروع آزمون</button></form>')
        return page("آزمون", body, "quiz")
    data = json.dumps(qs, ensure_ascii=False).replace("</", "<\\/")
    js = """
<div id=q></div><script>
const Q=%s;let i=0,s=0;const L=['الف','ب','ج','د'];
function show(){const c=document.getElementById('q');
if(i>=Q.length){const p=Math.round(100*s/Q.length);c.innerHTML='<h1 class=gt>پایان آزمون</h1><div class=ring style="background:conic-gradient(var(--ac) '+p+'%%,rgba(255,255,255,.08) 0)"><span style="background:var(--bg2);border-radius:50%%;width:118px;height:118px;display:grid;place-items:center">'+p+'%%</span></div><p style="text-align:center">امتیاز شما: <b>'+s+' از '+Q.length+'</b></p><div class=nav><a href=/quiz>🔁 آزمون جدید</a></div>';return}
const x=Q[i];let h='<div class=pg><i style="width:'+(100*i/Q.length)+'%%"></i></div><p class=mut>'+(i+1)+' / '+Q.length+' · '+x.ch+'</p><p><b>'+x.q+'</b></p>';
x.o.forEach((o,j)=>{h+='<button class=opt onclick="pick('+j+')">'+L[j]+') '+o+'</button>'});
h+='<div id=fb></div>';c.innerHTML=h}
function pick(j){const x=Q[i];const b=document.querySelectorAll('.opt');if(b[0].disabled)return;
b.forEach(t=>t.disabled=true);b[x.a].classList.add('ok');if(j==x.a){s++}else{b[j].classList.add('bad')}
document.getElementById('fb').innerHTML='<div class=nav><a href="javascript:i++;show()" onclick="i++;show();return false">بعدی ◀</a></div>'}
show();</script>""" % data
    return page("آزمون", "<h1 class='gt'>آزمون تستی</h1>" + js, "quiz")


def make_quiz(v, n):
    pool = []
    for i, (vol, chs) in BOOK.items():
        if v and i != v: continue
        for t, bl in chs:
            for x in tools.mcq_with_answers(bl):
                if x["ans"] is not None:
                    pool.append({"ch": html.escape(t), "q": html.escape(x["q"]), "o": [html.escape(o) for o in x["opts"]], "a": x["ans"]})
    random.shuffle(pool)
    return pool[:n]


def out_dir():
    for root in ("/storage/emulated/0/Download", "/sdcard/Download"):
        if os.path.isdir(root):
            return os.path.join(root, "mobilebook")
    return None


def build_page(v):
    if v is None:
        body = "<h1 class='gt'>ساخت فایل Word</h1><p class='mut'>فایل DOCX قابل‌ویرایش (A4، راست‌چین، با فهرست خودکار)</p><div class='grid'>"
        for i, (vol, _) in BOOK.items():
            body += f'<a class="card" href="/build?v={i}"><span class="ic">{ICONS.get(i, "📘")}</span><span class="tx">{e(vol["title"])}</span></a>'
        body += '<a class="card" href="/build?v=all"><span class="ic">📚</span><span class="tx"><b>همه جلدها + نسخه یکپارچه</b><small>چند ثانیه طول می‌کشد</small></span></a></div>'
        return page("ساخت Word", body, "build")
    a = SimpleNamespace(all=(v == "all"), vol=None if v == "all" else int(v), chapter=None, count=10)
    import contextlib
    with contextlib.redirect_stdout(io.StringIO()):
        M.cmd_build(CFG, a)
    files = sorted(f for f in os.listdir(M.OUT) if f.endswith(".docx"))
    saved = ""
    if IS_ANDROID:
        ok = 0
        for f in files:
            with open(os.path.join(M.OUT, f), "rb") as fh:
                ok += bool(save_file(f, fh.read(), DOCX_MIME))
        saved = (f"<p class='mut'>{ok} فایل در پوشهٔ <span class=ltr>Download/mobilebook</span> ذخیره شد.</p>" if ok
                 else "<p class='mut'>ذخیره در پوشهٔ Download ممکن نشد؛ از لینک‌های زیر دانلود کنید.</p>")
    else:
        d = out_dir()
        if d:
            try:
                os.makedirs(d, exist_ok=True)
                for f in files: shutil.copy2(os.path.join(M.OUT, f), os.path.join(d, f))
                saved = f"<p class='mut'>نسخه کپی در حافظه گوشی: <span class=ltr>{e(d)}</span></p>"
            except Exception:
                pass
    body = "<h1 class='gt'>✅ فایل‌ها آماده شد</h1>" + saved + "<div class='grid'>"
    for f in files:
        body += f'<a class="card" href="/dl/{quote(f)}"><span class="ic">⬇️</span><span class="tx ltr">{e(f)}</span></a>'
    return page("دریافت", body + "</div>", "build")


def ensure_docx(i):
    v = BOOK[i][0]
    f = os.path.join(M.OUT, v["out"])
    with LOCK:
        if not os.path.exists(f):
            a = SimpleNamespace(all=False, vol=i, chapter=None, count=10)
            with contextlib.redirect_stdout(io.StringIO()):
                M.cmd_build(CFG, a)
    return f


def save_file(name, data, mime="application/octet-stream"):
    """ذخیره در پوشهٔ Download/mobilebook؛ مسیر را برمی‌گرداند یا None"""
    if IS_ANDROID:
        try:
            from jnius import autoclass
            ctx = autoclass("org.kivy.android.PythonActivity").mActivity
            CV = autoclass("android.content.ContentValues")
            MS = autoclass("android.provider.MediaStore$Downloads")
            cv = CV()
            cv.put("_display_name", name)
            cv.put("mime_type", mime)
            cv.put("relative_path", "Download/mobilebook")
            res = ctx.getContentResolver()
            uri = res.insert(MS.EXTERNAL_CONTENT_URI, cv)
            out = res.openOutputStream(uri)
            for k in range(0, len(data), 1 << 20):
                out.write(bytearray(data[k:k + (1 << 20)]))
            out.close()
            return "Download/mobilebook/" + name
        except Exception:
            return None
    d = out_dir()
    if d:
        try:
            os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, name), "wb") as fh:
                fh.write(data)
            return os.path.join(d, name)
        except Exception:
            pass
    return None


def copy_to_download_bytes(name, data):
    save_file(name, data)


def copy_to_download(f):
    with open(f, "rb") as fh:
        save_file(os.path.basename(f), fh.read())


def word_register(key, data):
    html_, media = docxview.convert(data, f"/wimg/{key}/")
    WORD[key] = (html_, media)


def word_page(key, title, dl):
    if key not in WORD:
        if key.startswith("v"):
            f = ensure_docx(int(key[1:]))
            with open(f, "rb") as fh:
                word_register(key, fh.read())
    body = (f"<span class='badge'>Word · نمایش داخل برنامه</span><h1 class='gt'>{e(title)}</h1>"
            f"<div class='nav' style='margin:12px 0'><a href='{dl}'>⬇️ دانلود DOCX</a><a class='g' href='/files'>☰ فایل‌ها</a></div>"
            f"<div class='paper'>{WORD[key][0]}</div>")
    return page(title, body, "files")


PDF_JS = r"""
<script type="module">
const SRC=%(src)s, KEY=%(key)s, TTL=%(ttl)s;
const $=id=>document.getElementById(id);
let pdf,zoom=1,wraps=[],obs,N=0,cur=1;
function ls(k,v){try{if(v===undefined)return localStorage.getItem(k);localStorage.setItem(k,v)}catch(e){return null}}
async function main(){
 try{
  const lib=await import('/static/pdf.min.mjs');
  lib.GlobalWorkerOptions.workerSrc='/static/pdf.worker.min.mjs';
  pdf=await lib.getDocument({url:SRC}).promise;
  window._lib=lib;
 }catch(err){$('st').innerHTML='⚠️ بارگذاری نمایشگر ناموفق بود: '+err+'<br>می‌توانید فایل را با دکمهٔ ⬇️ دانلود کنید.';return}
 N=pdf.numPages;$('tot').textContent='از '+N;$('pn').max=N;
 const inner=$('inner');
 for(let i=1;i<=N;i++){
  const pg=await pdf.getPage(i);const v=pg.getViewport({scale:1});
  const w=document.createElement('div');w.className='pgw';w.style.aspectRatio=v.width+'/'+v.height;w.dataset.i=i;
  w.innerHTML='<span class=n>'+i+'</span>';inner.appendChild(w);wraps.push(w);
 }
 $('st').style.display='none';
 obs=new IntersectionObserver(es=>{es.forEach(en=>{const i=+en.target.dataset.i;if(en.isIntersecting)render(i);else evict(i)})},{rootMargin:'1600px 0px'});
 wraps.forEach(w=>obs.observe(w));
 const sp=parseInt(ls('pdf_'+KEY)||'1');if(sp>1&&sp<=N)setTimeout(()=>go(sp),150);
 addEventListener('scroll',()=>{if(!tick){tick=true;requestAnimationFrame(upd)}},{passive:true});
}
let tick=false;
function upd(){tick=false;const y=scrollY+innerHeight*0.35;let lo=0,hi=wraps.length-1;
 while(lo<hi){const m=(lo+hi+1)>>1;if(wraps[m].getBoundingClientRect().top+scrollY<=y)lo=m;else hi=m-1}
 cur=lo+1;$('pn').value=cur;ls('pdf_'+KEY,cur);
 try{ls('last',JSON.stringify({u:location.pathname,t:TTL+' · ص '+cur}))}catch(e){}}
async function render(i){
 const w=wraps[i-1];if(w.dataset.r)return;w.dataset.r='1';
 const pg=await pdf.getPage(i);const cw=w.clientWidth||300;
 const dpr=Math.min(window.devicePixelRatio||1,2.5);const v0=pg.getViewport({scale:1});
 let sc=cw*dpr/v0.width;sc=Math.min(sc,4096/Math.max(v0.width,v0.height));
 const vp=pg.getViewport({scale:sc});const c=document.createElement('canvas');c.width=Math.floor(vp.width);c.height=Math.floor(vp.height);
 try{await pg.render({canvas:c,viewport:vp}).promise}catch(e){if(w.dataset.r==='1'){w.dataset.r='';return}}
 if(w.dataset.r!=='1')return;
 w.replaceChildren(c);
}
function evict(i){const w=wraps[i-1];if(w.dataset.r){w.dataset.r='';w.innerHTML='<span class=n>'+i+'</span>'}}
function go(n){n=Math.max(1,Math.min(N,n));wraps[n-1].scrollIntoView({block:'start'});}
window.pjump=()=>go(parseInt($('pn').value||1));
window.pz=d=>{zoom=Math.max(.6,Math.min(3.5,zoom+d));$('inner').style.width=(zoom*100)+'%%';
 obs.disconnect();wraps.forEach(w=>{evict(+w.dataset.i);obs.observe(w)});$('zv').textContent=Math.round(zoom*100)+'%%';setTimeout(()=>go(cur),60)};
window.pinv=()=>{document.body.classList.toggle('inv');ls('pdfinv',document.body.classList.contains('inv')?'1':'0')};
if(ls('pdfinv')==='1')document.body.classList.add('inv');
main();
</script>
"""


def pdf_page(key, title, dl):
    bar = ("<div class='pvbar'><button class='ib' onclick='pz(-.25)'>−</button><button class='ib' onclick='pz(.25)'>+</button>"
           "<span class='mut' id='zv' style='min-width:42px;text-align:center;font-size:13px'>100%</span>"
           "<input id='pn' type='number' inputmode='numeric' min='1' value='1' onchange='pjump()'><span class='of' id='tot'></span>"
           "<button class='ib' onclick='pinv()' title='حالت شب'>🌓</button>"
           f"<a class='ib' href='{dl}' title='دانلود'>⬇️</a></div>")
    body = (bar + "<div id='st' class='mut' style='text-align:center;padding:30px 10px'>⏳ در حال بارگذاری PDF…</div>"
            "<div id='pages'><div id='inner' style='width:100%'></div></div>"
            + PDF_JS % {"src": json.dumps(f"/pdfdata/{key}.pdf"), "key": json.dumps(key),
                        "ttl": json.dumps(title, ensure_ascii=False)})
    return page(title, body, "files", wide=True)


OPEN_JS = """
<script>
function pick(inp){var f=inp.files[0];if(!f)return;var n=f.name,ok=/\\.(pdf|docx)$/i.test(n);
var st=document.getElementById('ost');if(!ok){st.textContent='فقط فایل PDF یا DOCX پشتیبانی می‌شود';return}
st.textContent='⏳ در حال باز کردن '+n+' …';
fetch('/upload?name='+encodeURIComponent(n),{method:'POST',body:f}).then(r=>r.json()).then(j=>{if(j.u)location.href=j.u;else st.textContent='خطا: '+(j.err||'')})
.catch(e=>{st.textContent='خطا: '+e})}
</script>"""


def files_page():
    body = ("<h1 class='gt'>فایل‌ها</h1><p class='mut'>هر جلد را به‌صورت PDF یا Word همین‌جا ورق بزنید؛ دانلود هم دارد.</p><div class='grid'>")
    for i, (v, chs) in BOOK.items():
        body += (f"<div class='vcard'><div class='hd'><span class='ic'>{ICONS.get(i, '📘')}</span>"
                 f"<span><b>{e(v['title'])}</b><small>{e(v['sub'])}</small></span></div>{acts(i)}</div>")
    body += ("<div class='vcard'><div class='hd'><span class='ic'>📚</span><span><b>همه جلدها + نسخهٔ یکپارچه (Word)</b>"
             "<small>ساخت روی گوشی؛ چند ثانیه طول می‌کشد</small></span></div>"
             "<div class='acts'><a class='dl' href='/build?v=all'>⬇️ ساخت و دریافت همه DOCXها</a></div></div>"
             + ("" if IS_ANDROID else "<div class='vcard'><div class='hd'><span class='ic'>📂</span><span><b>باز کردن فایل از گوشی</b>"
             "<small>هر فایل PDF یا Word (DOCX) را انتخاب کنید تا داخل برنامه نمایش داده شود</small></span></div>"
             "<div class='acts'><label for='fpick'>📂 انتخاب فایل…</label></div>"
             "<input id='fpick' type='file' accept='.pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document' "
             "style='display:none' onchange='pick(this)'><p class='mut' id='ost' style='margin:8px 0 0;font-size:14px'></p></div>") + "</div>"
             + ("" if IS_ANDROID else OPEN_JS))
    return page("فایل‌ها", body, "files")


class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def send(self, code, body, ctype="text/html; charset=utf-8", extra=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        for k, v in (extra or {}).items(): self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def deliver(self, name, data, mime):
        if IS_ANDROID:
            loc = save_file(name, data, mime)
            if loc:
                body = (f"<h1 class='gt'>✅ ذخیره شد</h1><p>فایل در حافظهٔ گوشی، پوشهٔ <b class=ltr>Download/mobilebook</b> ذخیره شد:</p>"
                        f"<p class=ltr>{e(name)}</p><div class='nav'><a href='javascript:history.back()'>◀ بازگشت</a></div>")
            else:
                body = ("<h1>⚠️ ذخیره نشد</h1><p>اجازهٔ نوشتن در حافظه داده نشد یا فضا کافی نیست.</p>"
                        "<div class='nav'><a href='javascript:history.back()'>◀ بازگشت</a></div>")
            return self.send(200, page("ذخیره فایل", body, "files"))
        return self.send(200, data, mime, {"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"})

    def do_POST(self):
        u = urlparse(self.path); qs = parse_qs(u.query)
        try:
            if u.path == "/upload":
                n = int(self.headers.get("Content-Length") or 0)
                if n <= 0 or n > 150 * 1024 * 1024:
                    return self.send(200, b'{"err":"size"}', "application/json")
                data = self.rfile.read(n)
                name = os.path.basename(qs.get("name", ["file"])[0]) or "file"
                key = "u" + secrets.token_hex(4)
                if name.lower().endswith(".pdf") and data[:4] == b"%PDF":
                    UP[key] = ("pdf", name, data)
                    return self.send(200, json.dumps({"u": f"/pdf/{key}"}).encode(), "application/json")
                if name.lower().endswith(".docx") and data[:2] == b"PK":
                    UP[key] = ("docx", name, data)
                    word_register(key, data)
                    return self.send(200, json.dumps({"u": f"/word/{key}"}).encode(), "application/json")
                return self.send(200, json.dumps({"err": "نوع یا ساختار فایل معتبر نیست"}, ensure_ascii=False).encode(), "application/json")
        except Exception as ex:
            return self.send(200, json.dumps({"err": str(ex)}, ensure_ascii=False).encode(), "application/json")
        return self.send(404, b"{}", "application/json")

    def do_GET(self):
        u = urlparse(self.path); p = unquote(u.path); qs = parse_qs(u.query)
        try:
            if p == "/": return self.send(200, home())
            m = re.fullmatch(r"/v/(\d+)", p)
            if m and int(m[1]) in BOOK: return self.send(200, volume(int(m[1])))
            m = re.fullmatch(r"/v/(\d+)/(\d+)", p)
            if m and int(m[1]) in BOOK and 1 <= int(m[2]) <= len(BOOK[int(m[1])][1]):
                return self.send(200, chapter(int(m[1]), int(m[2])))
            if p == "/search": return self.send(200, search(qs.get("q", [""])[0].strip()))
            if p == "/quiz":
                if "v" not in qs: return self.send(200, quiz_page(None))
                n = qs.get("n", ["10"])[0]
                return self.send(200, quiz_page(make_quiz(int(qs["v"][0] or 0), int(n) if n.isdigit() else 10)))
            if p == "/build": return self.send(200, build_page(qs.get("v", [None])[0]))
            if p == "/files": return self.send(200, files_page())
            if p == "/favicon.ico": return self.send(204, b"", "image/x-icon")
            m = re.fullmatch(r"/static/([\w.\-]+\.mjs)", p)
            if m and os.path.exists(os.path.join(STATIC, m[1])):
                return self.send(200, open(os.path.join(STATIC, m[1]), "rb").read(), "text/javascript; charset=utf-8",
                                 {"Cache-Control": "max-age=86400"})
            m = re.fullmatch(r"/word/(\d)", p)
            if m and int(m[1]) in BOOK:
                i = int(m[1])
                return self.send(200, word_page(f"v{i}", BOOK[i][0]["title"], f"/get/{i}.docx"))
            m = re.fullmatch(r"/word/(u[0-9a-f]+)", p)
            if m and m[1] in WORD:
                return self.send(200, word_page(m[1], UP[m[1]][1], f"/updl/{m[1]}"))
            m = re.fullmatch(r"/wimg/([\w]+)/([\w.\-]+)", p)
            if m and m[1] in WORD and m[2] in WORD[m[1]][1]:
                d, mt = WORD[m[1]][1][m[2]]
                return self.send(200, d, mt)
            m = re.fullmatch(r"/get/(\d)\.docx", p)
            if m and int(m[1]) in BOOK:
                f = ensure_docx(int(m[1]))
                if not IS_ANDROID:
                    copy_to_download(f)
                with open(f, "rb") as fh:
                    return self.deliver(os.path.basename(f), fh.read(), DOCX_MIME)
            m = re.fullmatch(r"/pdf/(\d)", p)
            if m and int(m[1]) in BOOK:
                i = int(m[1])
                return self.send(200, pdf_page(str(i), BOOK[i][0]["title"], f"/pdfdata/{i}.pdf?dl=1"))
            m = re.fullmatch(r"/pdf/(u[0-9a-f]+)", p)
            if m and m[1] in UP:
                return self.send(200, pdf_page(m[1], UP[m[1]][1], f"/pdfdata/{m[1]}.pdf?dl=1"))
            m = re.fullmatch(r"/pdfdata/(\d|u[0-9a-f]+)\.pdf", p)
            if m:
                k = m[1]
                if k.isdigit() and int(k) in BOOK and os.path.exists(os.path.join(PDFD, f"vol{k}.pdf")):
                    data = open(os.path.join(PDFD, f"vol{k}.pdf"), "rb").read()
                    nm = BOOK[int(k)][0]["out"].replace(".docx", ".pdf")
                elif k in UP and UP[k][0] == "pdf":
                    data, nm = UP[k][2], UP[k][1]
                else:
                    data = None
                if data is not None:
                    if "dl" in qs:
                        if not IS_ANDROID:
                            copy_to_download_bytes(nm, data)
                        return self.deliver(nm, data, "application/pdf")
                    return self.send(200, data, "application/pdf")
            m = re.fullmatch(r"/updl/(u[0-9a-f]+)", p)
            if m and m[1] in UP:
                kind, nm, data = UP[m[1]]
                return self.deliver(nm, data, "application/octet-stream")
            m = re.fullmatch(r"/fig/([\w\-]+)\.png", p)
            if m:
                f = os.path.join(TMP, "figs", m[1] + ".png")
                if os.path.exists(f): return self.send(200, open(f, "rb").read(), "image/png")
            m = re.fullmatch(r"/dl/([\w\-.]+\.docx)", p)
            if m:
                f = os.path.join(M.OUT, m[1])
                if os.path.exists(f):
                    with open(f, "rb") as fh:
                        return self.deliver(m[1], fh.read(), DOCX_MIME)
            return self.send(404, page("پیدا نشد", "<h1>صفحه پیدا نشد</h1>"))
        except Exception as ex:
            return self.send(500, page("خطا", f"<h1>خطا</h1><pre class=ltr>{e(ex)}</pre>"))


def open_browser(url):
    for fn in (lambda: webbrowser.open(url),
               lambda: subprocess.call(["am", "start", "-a", "android.intent.action.VIEW", "-d", url],
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)):
        try:
            fn()
            return
        except Exception:
            pass


if __name__ == "__main__" and IS_ANDROID:
    ThreadingHTTPServer(("127.0.0.1", 5000), H).serve_forever()
elif __name__ == "__main__":
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    print("برنامه اجرا شد. اگر مرورگر خودکار باز نشد، این آدرس را در مرورگر گوشی باز کنید:")
    print(url)
    print("برای بستن برنامه دکمه Stop را در Pydroid بزنید.")
    threading.Timer(0.8, open_browser, args=(url,)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
