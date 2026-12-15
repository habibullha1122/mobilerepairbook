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
.hl{border-radius:5px;padding:0 1px;color:inherit;cursor:pointer;-webkit-box-decoration-break:clone;box-decoration-break:clone}
.hl-y{background:rgba(255,176,32,.38)}.hl-g{background:rgba(34,230,176,.32)}.hl-b{background:rgba(34,211,238,.34)}.hl-r{background:rgba(255,93,115,.34)}
.hl.hn{border-bottom:2px dotted var(--hot)}
.hlm{position:fixed;left:10px;right:10px;bottom:92px;max-width:560px;margin:auto;z-index:40;display:none;gap:8px;align-items:center;justify-content:center;flex-wrap:wrap;padding:10px;border-radius:20px;border:1px solid var(--gb);background:rgba(8,28,23,.94);backdrop-filter:blur(16px);-webkit-backdrop-filter:blur(16px);box-shadow:0 14px 40px rgba(0,0,0,.6)}
body.light .hlm{background:rgba(255,255,255,.96)}
.hlm button{height:42px;min-width:42px;border-radius:14px;border:1px solid var(--gb);background:var(--glass);color:var(--fg);font-size:17px;font-family:inherit;padding:0 10px}
.hlm .c{width:42px;border:2px solid rgba(255,255,255,.55)}
.hlm .c.y{background:#ffb020}.hlm .c.g{background:#22e6b0}.hlm .c.b{background:#22d3ee}.hlm .c.r{background:#ff5d73}
.hlm .hnote{flex-basis:100%;font-size:14px;color:var(--mut);line-height:1.7;text-align:right}
.mdl{position:fixed;inset:0;z-index:50;background:rgba(0,0,0,.6);display:none;align-items:flex-end;justify-content:center}
.mdl>div{width:100%;max-width:600px;background:var(--bg2);border:1px solid var(--gb);border-radius:22px 22px 0 0;padding:16px}
.notebox{margin:26px 0 8px;padding:14px;border-radius:20px;border:1px solid var(--gb);background:var(--glass)}
.notebox h3{margin:0 0 8px}.notebox small{color:var(--mut)}
textarea.s{width:100%;border-radius:16px;border:1.5px solid var(--gb);background:var(--glass);color:var(--fg);padding:12px 16px;font-size:16px;font-family:inherit;margin:6px 0;line-height:1.9}
.crow{display:flex;align-items:center;justify-content:space-between;gap:10px}
.bmbtn{border:1px solid var(--gb);background:var(--glass);color:var(--fg);border-radius:14px;padding:6px 14px;font-size:15px;font-family:inherit}
.bmbtn.on{color:var(--hot);border-color:var(--hot)}
.pvbar .ib.on{color:var(--hot);border-color:var(--hot)}
.tabs{display:flex;gap:6px;margin:6px 0 14px}.tabs a{flex:1;text-align:center;text-decoration:none;color:var(--mut);border:1px solid var(--gb);border-radius:14px;padding:8px 2px;font-size:14px;background:var(--glass)}.tabs a.on{color:var(--ac);border-color:var(--ac)}
.row{display:flex;gap:8px;align-items:stretch;margin-bottom:10px}.row .card{flex:1;margin:0}.row .x{height:auto;width:46px}
.hlc .tx mark{display:inline;line-height:2}.hn2{margin-top:6px;font-size:14px;color:var(--hot)}
.cc{border:1px solid var(--gb);border-radius:18px;background:var(--glass);margin:10px 0;padding:0 14px}.cc summary{padding:13px 0;font-weight:bold;cursor:pointer}
.cc .ci{padding-bottom:14px}.cc input.s{margin:4px 0}.res{margin-top:10px;line-height:2.1}
.bar2{margin:8px 0}.bar2 div{height:9px;border-radius:9px;background:rgba(255,255,255,.1);overflow:hidden}.bar2 i{display:block;height:100%;background:linear-gradient(90deg,var(--ac),var(--ac2))}.bar2 small{color:var(--mut)}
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
                                       ("quiz", "/quiz", "🧠", "آزمون"), ("files", "/files", "📚", "فایل‌ها"), ("me", "/me", "👤", "من")))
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
    body += ('<div class="sec">کتاب ساده</div><div class="grid"><a class="card" href="/pdf/s"><span class="ic">📗</span><span class="tx"><b>تعمیرات موبایل به زبان ساده</b>'
             '<small>مدارها و همه‌ی خرابی‌ها؛ برای مبتدی‌ها · PDF</small></span><span class="no">ساده</span></a></div>')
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
    on = any(b["t"] == "ch" and b["v"] == i and b["k"] == k for b in USER["bm"])
    hls = [h for h in USER["hl"] if h["v"] == i and h["k"] == k]
    note = USER["notes"].get(f"{i}:{k}", "")
    head = (f"<div class='crow'><span class='badge'>جلد {i} · فصل {k} از {len(chs)}</span>"
            f"<button id='bmb' class='bmbtn{' on' if on else ''}'>{'★ نشانک شد' if on else '☆ نشانک'}</button></div>"
            f"<div class='pg'><i style='width:{pct}%'></i></div><h1 class='gt'>{inline(t)}</h1>")
    notebox = ("<div class='notebox' id='notebox'><h3>📝 یادداشت من</h3>"
               f"<textarea class='s' id='nt' rows='4' placeholder='یادداشت شخصی برای این فصل…'>{e(note)}</textarea><small id='ns'></small>"
               "<p class='mut' style='font-size:13px;margin:6px 0 0'>برای هایلایت: یک عبارت از متن را انتخاب کنید. برای حذف یا یادداشت: روی بخش رنگی بزنید.</p></div>")
    js = (CH_JS.replace("@@V@@", str(i)).replace("@@K@@", str(k))
          .replace("@@HL@@", json.dumps(hls, ensure_ascii=False).replace("</", "<\\/")))
    return page(t, head + "<article id='art'>" + render(bl) + "</article>" + notebox + nav + js, "home", ch=True)


CH_JS = r'''
<div class="mdl" id="mdl"><div><b>📝 یادداشت</b><textarea class="s" id="mta" rows="4"></textarea>
<div class="nav" style="margin:8px 0 0"><a href="#" id="msv">ذخیره</a><a class="g" href="#" id="mcn">انصراف</a></div></div></div>
<div class="hlm" id="hlm"></div>
<script>
(function(){
var ART=document.getElementById('art'),V=@@V@@,K=@@K@@,HL=@@HL@@,M=document.getElementById('hlm');
function post(u,o){return fetch(u,{method:'POST',body:JSON.stringify(o)}).then(function(r){return r.json()}).catch(function(){return {}})}
function tn(){var w=document.createTreeWalker(ART,NodeFilter.SHOW_TEXT),a=[],n;while(n=w.nextNode())a.push(n);return a}
function wrap(h){var ns=tn(),pos=0,sg=[];ns.forEach(function(n){var L=n.nodeValue.length,a=Math.max(h.s,pos),b=Math.min(h.e,pos+L);if(a<b)sg.push([n,a-pos,b-pos]);pos+=L});
sg.reverse().forEach(function(x){var r=document.createRange();r.setStart(x[0],x[1]);r.setEnd(x[0],x[2]);var m=document.createElement('mark');m.className='hl hl-'+h.c+(h.note?' hn':'');m.dataset.id=h.id;try{r.surroundContents(m)}catch(e){}})}
function unwrap(id){ART.querySelectorAll('mark[data-id="'+id+'"]').forEach(function(m){var p=m.parentNode;while(m.firstChild)p.insertBefore(m.firstChild,m);p.removeChild(m);p.normalize()})}
function recolor(h){ART.querySelectorAll('mark[data-id="'+h.id+'"]').forEach(function(m){m.className='hl hl-'+h.c+(h.note?' hn':'')})}
HL.forEach(wrap);
var pend=null,cur=null;
function off(node,o){var r=document.createRange();r.selectNodeContents(ART);r.setEnd(node,o);return r.toString().length}
function hide(){M.style.display='none';pend=null;cur=null}
function cols(fn){return ['y','g','b','r'].map(function(c){return '<button class="c '+c+'" data-c="'+c+'"></button>'}).join('')}
function showSel(){M.innerHTML=cols()+'<button data-a="n">📝 با یادداشت</button>';M.style.display='flex'}
function showEdit(h){cur=h;M.innerHTML=cols()+'<button data-a="n">📝</button><button data-a="d">🗑</button>'+(h.note?'<div class="hnote">📝 '+h.note.replace(/</g,'&lt;')+'</div>':'');M.style.display='flex'}
function newid(){return Math.random().toString(16).slice(2,10)}
function add(c,wn){if(!pend)return;var h={id:newid(),v:V,k:K,c:c,s:pend.s,e:pend.e,t:ART.textContent.slice(pend.s,pend.e).slice(0,300),note:''};HL.push(h);wrap(h);try{getSelection().removeAllRanges()}catch(e){}post('/api/hl',{op:'add',h:h});hide();if(wn)editNote(h)}
function editNote(h){var d=document.getElementById('mdl'),t=document.getElementById('mta');t.value=h.note||'';d.style.display='flex';document.getElementById('msv').onclick=function(ev){ev.preventDefault();h.note=t.value;post('/api/hl',{op:'upd',id:h.id,note:h.note});recolor(h);d.style.display='none';hide()};document.getElementById('mcn').onclick=function(ev){ev.preventDefault();d.style.display='none'}}
M.addEventListener('click',function(ev){var b=ev.target.closest('button');if(!b)return;ev.preventDefault();
if(cur){if(b.dataset.c){cur.c=b.dataset.c;recolor(cur);post('/api/hl',{op:'upd',id:cur.id,c:cur.c});hide()}else if(b.dataset.a=='d'){unwrap(cur.id);HL=HL.filter(function(x){return x.id!=cur.id});post('/api/hl',{op:'del',id:cur.id});hide()}else if(b.dataset.a=='n'){var h=cur;hide();editNote(h)}}
else if(pend){if(b.dataset.c)add(b.dataset.c,false);else if(b.dataset.a=='n')add('y',true)}});
var tm;document.addEventListener('selectionchange',function(){clearTimeout(tm);tm=setTimeout(function(){var sel=getSelection();if(!sel||sel.isCollapsed||!sel.rangeCount){if(pend)hide();return}
var r=sel.getRangeAt(0);if(!ART.contains(r.commonAncestorContainer)){if(pend)hide();return}
var s=off(r.startContainer,r.startOffset),e=off(r.endContainer,r.endOffset);if(e<=s)return;pend={s:s,e:e};cur=null;showSel()},300)});
ART.addEventListener('click',function(ev){var m=ev.target.closest('mark.hl');var sel=getSelection();if(m&&(!sel||sel.isCollapsed)){var h=HL.filter(function(x){return x.id==m.dataset.id})[0];if(h){pend=null;showEdit(h)}}else if(!m&&cur){hide()}});
var bb=document.getElementById('bmb');if(bb)bb.onclick=function(){post('/api/bm',{op:'toggle',t:'ch',v:V,k:K}).then(function(j){bb.classList.toggle('on',!!j.on);bb.textContent=j.on?'★ نشانک شد':'☆ نشانک'})};
var nt=document.getElementById('nt'),ns=document.getElementById('ns'),tt;if(nt)nt.addEventListener('input',function(){ns.textContent='…';clearTimeout(tt);tt=setTimeout(function(){post('/api/note',{v:V,k:K,text:nt.value}).then(function(){ns.textContent='✓ ذخیره شد'})},700)});
})();
</script>'''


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
        ph = psearch(q)
        if ph:
            body += f"<div class='sec'>📕 نتایج داخل PDF ({len(ph)})</div><div class='grid'>"
            qn = norm(q)
            for i, n, snip, j in ph:
                sn = e(snip).replace(e(qn), f"<mark style='background:var(--hot);color:#000;border-radius:4px'>{e(qn)}</mark>")
                body += (f'<a class="card" href="/pdf/{i}?p={n}"><span class="ic">📕</span><span class="tx"><b>جلد {i} · صفحه {n}</b><small>{sn}</small></span></a>')
            body += "</div>"
    return page("جست‌وجو", body, "search")


def quiz_page(qs):
    vs = "".join(f'<option value="{i}">{e(v["title"])}</option>' for i, (v, _) in BOOK.items())
    if qs is None:
        body = ('<h1 class="gt">آزمون تستی</h1><p class="mut">سؤال‌های چندگزینه‌ای از متن کتاب با تصحیح فوری</p>'
                f'<form action="/quiz"><select class="s" name="v"><option value="0">همه جلدها</option>{vs}</select>'
                '<input class="s" name="n" value="10" inputmode="numeric" placeholder="تعداد سؤال">'
                '<button class="btn" style="width:100%;margin-top:8px">🚀 شروع آزمون</button>'
                '<button class="btn" name="smart" value="1" style="width:100%;margin-top:8px;background:var(--glass);color:var(--fg);border:1px solid var(--gb);box-shadow:none">🎯 آزمون هوشمند (فصل‌های ضعیف)</button></form>')
        return page("آزمون", body, "quiz")
    data = json.dumps(qs, ensure_ascii=False).replace("</", "<\\/")
    js = """
<div id=q></div><script>
const Q=%s;let i=0,s=0,R=[],sent=false;const L=['الف','ب','ج','د'];
function show(){const c=document.getElementById('q');
if(i>=Q.length){if(!sent){sent=true;fetch('/api/quizlog',{method:'POST',body:JSON.stringify({r:R})}).catch(function(){})}const p=Math.round(100*s/Q.length);c.innerHTML='<h1 class=gt>پایان آزمون</h1><div class=ring style="background:conic-gradient(var(--ac) '+p+'%%,rgba(255,255,255,.08) 0)"><span style="background:var(--bg2);border-radius:50%%;width:118px;height:118px;display:grid;place-items:center">'+p+'%%</span></div><p style="text-align:center">امتیاز شما: <b>'+s+' از '+Q.length+'</b></p><div class=nav><a href=/quiz>🔁 آزمون جدید</a><a class=g href=/stats>📊 آمار</a></div>';return}
const x=Q[i];let h='<div class=pg><i style="width:'+(100*i/Q.length)+'%%"></i></div><p class=mut>'+(i+1)+' / '+Q.length+' · '+x.ch+'</p><p><b>'+x.q+'</b></p>';
x.o.forEach((o,j)=>{h+='<button class=opt onclick="pick('+j+')">'+L[j]+') '+o+'</button>'});
h+='<div id=fb></div>';c.innerHTML=h}
function pick(j){const x=Q[i];const b=document.querySelectorAll('.opt');if(b[0].disabled)return;
b.forEach(t=>t.disabled=true);b[x.a].classList.add('ok');if(j==x.a){s++}else{b[j].classList.add('bad')}R.push([x.v,x.k,j==x.a?1:0]);
document.getElementById('fb').innerHTML='<div class=nav><a href="javascript:i++;show()" onclick="i++;show();return false">بعدی ◀</a></div>'}
show();</script>""" % data
    return page("آزمون", "<h1 class='gt'>آزمون تستی</h1>" + js, "quiz")


def make_quiz(v, n, smart=False):
    pool = []
    for i, (vol, chs) in BOOK.items():
        if v and i != v: continue
        for k, (t, bl) in enumerate(chs, 1):
            for x in tools.mcq_with_answers(bl):
                if x["ans"] is not None:
                    pool.append({"v": i, "k": k, "ch": html.escape(t), "q": html.escape(x["q"]), "o": [html.escape(o) for o in x["opts"]], "a": x["ans"]})
    random.shuffle(pool)
    if smart:
        weak, fresh = smart_pool(v)
        wk = {w: r for r, w in enumerate(weak)}
        fk = set(fresh)
        a = [x for x in pool if (x["v"], x["k"]) in wk]
        b = [x for x in pool if (x["v"], x["k"]) in fk]
        c = [x for x in pool if (x["v"], x["k"]) not in wk and (x["v"], x["k"]) not in fk]
        a.sort(key=lambda x: wk[(x["v"], x["k"])])
        pool = a + b + c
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
const SRC=%(src)s, KEY=%(key)s, TTL=%(ttl)s, START=%(start)s, BMP=new Set(%(bmp)s);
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
 const sp=START||parseInt(ls('pdf_'+KEY)||'1');if(sp>1&&sp<=N)setTimeout(()=>go(sp),150);
 addEventListener('scroll',()=>{if(!tick){tick=true;requestAnimationFrame(upd)}},{passive:true});
}
let tick=false;
function upd(){tick=false;const y=scrollY+innerHeight*0.35;let lo=0,hi=wraps.length-1;
 while(lo<hi){const m=(lo+hi+1)>>1;if(wraps[m].getBoundingClientRect().top+scrollY<=y)lo=m;else hi=m-1}
 cur=lo+1;$('pn').value=cur;ls('pdf_'+KEY,cur);const pb=$('pbm');if(pb)pb.classList.toggle('on',BMP.has(cur));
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
window.pbm=async()=>{try{const r=await fetch('/api/bm',{method:'POST',body:JSON.stringify({op:'toggle',t:'pdf',v:+KEY,p:cur})});const j=await r.json();if(j.on)BMP.add(cur);else BMP.delete(cur);$('pbm').classList.toggle('on',BMP.has(cur))}catch(e){}};
window.pinv=()=>{document.body.classList.toggle('inv');ls('pdfinv',document.body.classList.contains('inv')?'1':'0')};
if(ls('pdfinv')==='1')document.body.classList.add('inv');
main();
</script>
"""


def pdf_page(key, title, dl, start=0):
    bar = ("<div class='pvbar'><button class='ib' onclick='pz(-.25)'>−</button><button class='ib' onclick='pz(.25)'>+</button>"
           "<span class='mut' id='zv' style='min-width:42px;text-align:center;font-size:13px'>100%</span>"
           "<input id='pn' type='number' inputmode='numeric' min='1' value='1' onchange='pjump()'><span class='of' id='tot'></span>"
           "<button class='ib' onclick='pinv()' title='حالت شب'>🌓</button>"
           + ("<button class='ib' id='pbm' onclick='pbm()' title='نشانک'>🔖</button>" if key.isdigit() else "") +
           f"<a class='ib' href='{dl}' title='دانلود'>⬇️</a></div>")
    body = (bar + "<div id='st' class='mut' style='text-align:center;padding:30px 10px'>⏳ در حال بارگذاری PDF…</div>"
            "<div id='pages'><div id='inner' style='width:100%'></div></div>"
            + PDF_JS % {"src": json.dumps(f"/pdfdata/{key}.pdf"), "key": json.dumps(key),
                        "ttl": json.dumps(title, ensure_ascii=False), "start": int(start),
                        "bmp": json.dumps([b["p"] for b in USER["bm"] if b["t"] == "pdf" and str(b["v"]) == key])})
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


# ───────────── داده‌های کاربر (نشانک، هایلایت، یادداشت، آزمون، دفتر تعمیرات) ─────────────
UDIR = (os.path.join(os.environ.get("ANDROID_PRIVATE", HERE), "userdata") if IS_ANDROID
        else os.path.join(os.path.expanduser("~"), ".mobilebook"))
UFILE = os.path.join(UDIR, "user.json")
ULOCK = threading.Lock()


def uload():
    try:
        with open(UFILE, encoding="utf8") as f:
            d = json.load(f)
        if not isinstance(d, dict):
            d = {}
    except Exception:
        d = {}
    for k, dv in (("bm", []), ("hl", []), ("notes", {}), ("quiz", {}), ("hist", []), ("log", [])):
        if not isinstance(d.get(k), type(dv)):
            d[k] = dv
    return d


USER = uload()


def usave():
    with ULOCK:
        try:
            os.makedirs(UDIR, exist_ok=True)
            tmp = UFILE + ".tmp"
            with open(tmp, "w", encoding="utf8") as f:
                json.dump(USER, f, ensure_ascii=False)
            os.replace(tmp, UFILE)
        except Exception:
            pass


def nid():
    return secrets.token_hex(4)


def now_s():
    return time.strftime("%Y-%m-%d %H:%M")


# ───────────── ایندکس متن PDF برای جست‌وجو ─────────────
_NR = {ord("ي"): "ی", ord("ك"): "ک", ord("ۀ"): "ه", ord("ة"): "ه", 0x200c: " ", 0x200f: None, 0x200e: None, 0x0640: None}
for _a, _b in zip("۰۱۲۳۴۵۶۷۸۹", "0123456789"):
    _NR[ord(_a)] = _b
for _a, _b in zip("٠١٢٣٤٥٦٧٨٩", "0123456789"):
    _NR[ord(_a)] = _b


def norm(s):
    s = s.translate(_NR)
    s = re.sub(r"[ً-ٟ‪-‮⁦-⁩]", "", s)
    return re.sub(r"\s+", " ", s).strip().lower()


PIDX = {}
try:
    with open(os.path.join(TMP, "pdf", "index.json"), encoding="utf8") as _f:
        PIDX = {int(k): [norm(p) for p in v] for k, v in json.load(_f).items()}
except Exception:
    PIDX = {}


def psearch(q, limit=40):
    qn = norm(q)
    out = []
    if len(qn) < 2:
        return out
    for i, pages in PIDX.items():
        for n, t in enumerate(pages, 1):
            j = t.find(qn)
            if j >= 0:
                out.append((i, n, t[max(0, j - 45): j + 95], j))
                if len(out) >= limit * 3:
                    break
    return out[:limit]


# ───────────── API ─────────────
def api(path, d):
    if path == "/api/bm":
        t = d.get("t")
        if d.get("op") == "del":
            USER["bm"] = [b for b in USER["bm"] if b["id"] != d.get("id")]
            usave()
            return {"ok": 1}
        v = int(d.get("v", 0))
        if v not in BOOK:
            return {"err": "v"}
        if t == "ch":
            k = int(d.get("k", 0))
            same = lambda b: b["t"] == "ch" and b["v"] == v and b["k"] == k
            title = f"{BOOK[v][0]['title']} · {BOOK[v][1][k - 1][0]}"
            item = {"id": nid(), "t": "ch", "v": v, "k": k, "title": title, "ts": now_s()}
        else:
            p = int(d.get("p", 1))
            same = lambda b: b["t"] == "pdf" and b["v"] == v and b["p"] == p
            item = {"id": nid(), "t": "pdf", "v": v, "p": p, "title": f"{BOOK[v][0]['title']} · PDF صفحه {p}", "ts": now_s()}
        if any(same(b) for b in USER["bm"]):
            USER["bm"] = [b for b in USER["bm"] if not same(b)]
            on = False
        else:
            USER["bm"].append(item)
            on = True
        usave()
        return {"on": on}
    if path == "/api/hl":
        op = d.get("op")
        if op == "add":
            h = d["h"]
            rec = {"id": str(h["id"])[:16], "v": int(h["v"]), "k": int(h["k"]), "c": h.get("c", "y") if h.get("c") in ("y", "g", "b", "r") else "y",
                   "s": int(h["s"]), "e": int(h["e"]), "t": str(h.get("t", ""))[:300], "note": "", "ts": now_s()}
            USER["hl"].append(rec)
        elif op == "del":
            USER["hl"] = [h for h in USER["hl"] if h["id"] != d.get("id")]
        elif op == "upd":
            for h in USER["hl"]:
                if h["id"] == d.get("id"):
                    if d.get("c") in ("y", "g", "b", "r"):
                        h["c"] = d["c"]
                    if "note" in d:
                        h["note"] = str(d["note"])[:2000]
        usave()
        return {"ok": 1}
    if path == "/api/note":
        key = f"{int(d['v'])}:{int(d['k'])}"
        txt = str(d.get("text", ""))[:20000]
        if txt.strip():
            USER["notes"][key] = txt
        else:
            USER["notes"].pop(key, None)
        usave()
        return {"ok": 1}
    if path == "/api/quizlog":
        res = d.get("r", [])
        ok = 0
        for v, k, c in res:
            key = f"{int(v)}:{int(k)}"
            a = USER["quiz"].setdefault(key, [0, 0])
            a[0] += 1
            a[1] += 1 if c else 0
            ok += 1 if c else 0
        if res:
            USER["hist"].append({"ts": now_s(), "n": len(res), "ok": ok})
            USER["hist"] = USER["hist"][-60:]
        usave()
        return {"ok": 1}
    return {"err": "path"}


# ───────────── صفحه‌ها ─────────────
def me_page():
    cards = [("🔖", "نشانک‌ها", f"{len(USER['bm'])} مورد", "/mine?t=bm"),
             ("🖍️", "هایلایت‌ها", f"{len(USER['hl'])} مورد", "/mine?t=hl"),
             ("📝", "یادداشت‌ها", f"{len(USER['notes']) + sum(1 for h in USER['hl'] if h.get('note'))} مورد", "/mine?t=notes"),
             ("📊", "آمار آزمون", f"{sum(a[0] for a in USER['quiz'].values())} پاسخ", "/stats"),
             ("🧮", "ماشین‌حساب‌های تعمیرکار", "اهم، تقسیم‌کننده، رنگ مقاومت، LED، RC…", "/calc"),
             ("🔧", "دفتر تعمیرات", f"{len(USER['log'])} پرونده", "/log")]
    body = "<h1 class='gt'>بخش من</h1><p class='mut'>همه‌چیز فقط روی گوشی خودتان ذخیره می‌شود.</p><div class='grid'>"
    for ic, t, s, h in cards:
        body += f'<a class="card" href="{h}"><span class="ic">{ic}</span><span class="tx"><b>{t}</b><small>{s}</small></span></a>'
    body += ("</div><div class='sec'>پشتیبان‌گیری</div><div class='vcard'><small>یک فایل پشتیبان از نشانک‌ها، هایلایت‌ها، یادداشت‌ها، آمار آزمون و دفتر تعمیرات "
             "در پوشهٔ Download/mobilebook ذخیره می‌شود.</small><div class='acts'><a class='dl' href='/backup'>⬇️ ذخیرهٔ پشتیبان</a></div>"
             "<details class='cc'><summary>♻️ بازیابی از پشتیبان</summary><form method='post' action='/backup/restore'>"
             "<p class='mut' style='font-size:14px'>محتوای فایل پشتیبان را کپی و اینجا Paste کنید.</p>"
             "<textarea class='s' name='data' rows='5' dir='ltr' placeholder='{...}'></textarea>"
             "<button class='btn' style='width:100%'>بازیابی</button></form></details></div>")
    return page("بخش من", body, "me")


def mine_page(t):
    tabs = "".join(f"<a class='{'on' if t == k else ''}' href='/mine?t={k}'>{lb}</a>"
                   for k, lb in (("bm", "🔖 نشانک‌ها"), ("hl", "🖍️ هایلایت‌ها"), ("notes", "📝 یادداشت‌ها")))
    body = f"<div class='tabs'>{tabs}</div>"
    if t == "bm":
        items = sorted(USER["bm"], key=lambda b: b["ts"], reverse=True)
        if not items:
            body += "<p class='mut'>هنوز نشانکی ندارید. در هر فصل دکمهٔ ☆ و در PDF دکمهٔ 🔖 را بزنید.</p>"
        for b in items:
            href = f"/v/{b['v']}/{b['k']}" if b["t"] == "ch" else f"/pdf/{b['v']}?p={b['p']}"
            body += (f"<div class='row' id='r{b['id']}'><a class='card' href='{href}'><span class='ic'>{'📖' if b['t'] == 'ch' else '📕'}</span>"
                     f"<span class='tx'>{e(b['title'])}<small>{e(b['ts'])}</small></span></a>"
                     f"<button class='ib x' onclick=\"delRow('/api/bm','{b['id']}')\">🗑</button></div>")
    elif t == "hl":
        items = sorted(USER["hl"], key=lambda h: (h["v"], h["k"], h["s"]))
        if not items:
            body += "<p class='mut'>هنوز هایلایتی ندارید. داخل متن فصل، یک عبارت را انتخاب کنید و رنگ بزنید.</p>"
        for h in items:
            if h["v"] not in BOOK: continue
            ct = BOOK[h["v"]][1][h["k"] - 1][0] if 1 <= h["k"] <= len(BOOK[h["v"]][1]) else ""
            note = f"<div class='hn2'>📝 {e(h['note'])}</div>" if h.get("note") else ""
            body += (f"<div class='row' id='r{h['id']}'><a class='card hlc' href='/v/{h['v']}/{h['k']}'><span class='tx'>"
                     f"<mark class='hl hl-{h['c']}'>{e(h['t'])}</mark>{note}<small>جلد {h['v']} · {e(ct)}</small></span></a>"
                     f"<button class='ib x' onclick=\"delRow('/api/hl','{h['id']}')\">🗑</button></div>")
    else:
        rows = []
        for key, txt in USER["notes"].items():
            try:
                v, k = map(int, key.split(":"))
                rows.append((v, k, BOOK[v][1][k - 1][0], txt))
            except Exception:
                pass
        rows.sort()
        if not rows and not any(h.get("note") for h in USER["hl"]):
            body += "<p class='mut'>هنوز یادداشتی ندارید. زیر هر فصل کادر «یادداشت من» است.</p>"
        for v, k, ct, txt in rows:
            body += (f"<a class='card' href='/v/{v}/{k}#nt'><span class='tx'><b>{e(ct)}</b>"
                     f"<small style='white-space:pre-wrap'>{e(txt[:400])}</small></span></a>")
        for h in USER["hl"]:
            if h.get("note") and h["v"] in BOOK:
                body += (f"<a class='card hlc' href='/v/{h['v']}/{h['k']}'><span class='tx'><mark class='hl hl-{h['c']}'>{e(h['t'][:120])}</mark>"
                         f"<div class='hn2'>📝 {e(h['note'])}</div></span></a>")
    js = ("<script>function delRow(u,id){fetch(u,{method:'POST',body:JSON.stringify({op:'del',id:id})}).then(()=>{"
          "var r=document.getElementById('r'+id);if(r)r.remove()})}</script>")
    return page("بخش من", body + js, "me")


def stats_page():
    q = USER["quiz"]
    att = sum(a[0] for a in q.values())
    ok = sum(a[1] for a in q.values())
    body = "<h1 class='gt'>آمار آزمون</h1>"
    if not att:
        return page("آمار آزمون", body + "<p class='mut'>هنوز آزمونی نداده‌اید. یک آزمون بدهید تا فصل‌های ضعیفتان مشخص شود.</p>"
                    "<div class='nav'><a href='/quiz'>🧠 شروع آزمون</a></div>", "me")
    body += (f"<div class='chips'><span class='chip'><b>{att}</b> پاسخ</span><span class='chip'><b>{ok}</b> درست</span>"
             f"<span class='chip'><b>{round(100 * ok / att)}٪</b> دقت</span></div><div class='sec'>دقت هر جلد</div>")
    for i, (v, chs) in BOOK.items():
        a = sum(x[0] for kk, x in q.items() if kk.startswith(f"{i}:"))
        c = sum(x[1] for kk, x in q.items() if kk.startswith(f"{i}:"))
        pc = round(100 * c / a) if a else 0
        body += (f"<div class='bar2'><span>جلد {i}: {e(v['title'])}</span><div><i style='width:{pc}%'></i></div>"
                 f"<small>{pc}٪ ({c}/{a})</small></div>")
    weak = []
    for kk, (a, c) in q.items():
        try:
            v, k = map(int, kk.split(":"))
            weak.append((c / a, a, v, k, BOOK[v][1][k - 1][0]))
        except Exception:
            pass
    weak.sort()
    body += "<div class='sec'>ضعیف‌ترین فصل‌ها</div><div class='grid'>"
    for r, a, v, k, t in weak[:8]:
        body += (f"<a class='card' href='/v/{v}/{k}'><span class='tx'><b>{e(t)}</b><small>جلد {v} · دقت {round(r * 100)}٪ از {a} پاسخ</small></span></a>")
    body += ("</div><div class='nav'><a href='/quiz?v=0&n=10&smart=1'>🎯 آزمون هوشمند از ضعیف‌ها</a></div><div class='sec'>آخرین آزمون‌ها</div>")
    for h in reversed(USER["hist"][-8:]):
        body += f"<p class='mut' style='margin:2px 0'>{e(h['ts'])} — {h['ok']} از {h['n']}</p>"
    return page("آمار آزمون", body, "me")


CALC_JS = r"""
<script>
function fa(s){return String(s).replace(/[۰-۹]/g,function(d){return '۰۱۲۳۴۵۶۷۸۹'.indexOf(d)}).replace(/[٠-٩]/g,function(d){return '٠١٢٣٤٥٦٧٨٩'.indexOf(d)}).replace(/٫/g,'.').replace(/،/g,',').replace(/,/g,'')}
var SI={p:1e-12,n:1e-9,u:1e-6,'µ':1e-6,m:1e-3,k:1e3,K:1e3,M:1e6,G:1e9};
function pv(id){var s=fa(document.getElementById(id).value).trim();if(!s)return null;var m=s.match(/^([-+]?\d*\.?\d+(?:e[-+]?\d+)?)\s*([pnuµmkKMG]?)/i);if(!m)return NaN;var x=parseFloat(m[1]);var u=m[2];if(u){if(u==='M')x*=1e6;else if(u==='m')x*=1e-3;else x*=SI[u]||SI[u.toLowerCase()]||1}return x}
function f(x,u){if(x===null||isNaN(x))return '—';if(x===0)return '0 '+u;var a=Math.abs(x),p=[[1e9,'G'],[1e6,'M'],[1e3,'k'],[1,''],[1e-3,'m'],[1e-6,'µ'],[1e-9,'n'],[1e-12,'p']];for(var i=0;i<p.length;i++){if(a>=p[i][0]*0.9999){return parseFloat((x/p[i][0]).toPrecision(4))+' '+p[i][1]+u}}return x.toExponential(2)+' '+u}
function out(id,h){document.getElementById(id).innerHTML=h}
function ohm(){var V=pv('ov'),I=pv('oi'),R=pv('or'),P=pv('op');var n=[V,I,R,P].filter(function(x){return x!==null&&!isNaN(x)}).length;if(n<2){out('ohr','حداقل دو مقدار را وارد کنید');return}
if(V!==null&&I!==null){R=V/I;P=V*I}else if(V!==null&&R!==null){I=V/R;P=V*V/R}else if(V!==null&&P!==null){I=P/V;R=V*V/P}else if(I!==null&&R!==null){V=I*R;P=I*I*R}else if(I!==null&&P!==null){V=P/I;R=P/(I*I)}else{V=Math.sqrt(P*R);I=Math.sqrt(P/R)}
out('ohr','ولتاژ: <b>'+f(V,'V')+'</b><br>جریان: <b>'+f(I,'A')+'</b><br>مقاومت: <b>'+f(R,'Ω')+'</b><br>توان: <b>'+f(P,'W')+'</b>')}
function div(){var a=pv('dv'),r1=pv('d1'),r2=pv('d2');if([a,r1,r2].some(function(x){return x===null||isNaN(x)})){out('dvr','هر سه مقدار لازم است');return}
out('dvr','Vout = Vin·R2/(R1+R2) = <b>'+f(a*r2/(r1+r2),'V')+'</b><br>جریان مدار: '+f(a/(r1+r2),'A')+'<br>توان کل: '+f(a*a/(r1+r2),'W'))}
var COL=[['سیاه',0,1,''],['قهوه‌ای',1,10,'±1%'],['قرمز',2,100,'±2%'],['نارنجی',3,1e3,''],['زرد',4,1e4,''],['سبز',5,1e5,'±0.5%'],['آبی',6,1e6,'±0.25%'],['بنفش',7,1e7,'±0.1%'],['خاکستری',8,1e8,'±0.05%'],['سفید',9,1e9,''],['طلایی',null,0.1,'±5%'],['نقره‌ای',null,0.01,'±10%']];
function rc(){var five=document.getElementById('rb5').checked;var b=function(i){return COL[parseInt(document.getElementById('c'+i).value)]};var d=five?[b(1),b(2),b(3)]:[b(1),b(2)];var m=b(five?4:3),t=b(five?5:4);
var ok=d.every(function(x){return x[1]!==null});if(!ok){out('rcr','رقم‌ها باید از رنگ‌های سیاه تا سفید باشند');return}
var v=0;d.forEach(function(x){v=v*10+x[1]});v*=m[2];out('rcr','مقدار: <b>'+f(v,'Ω')+'</b> '+(t[3]?'<b>'+t[3]+'</b>':'<span class=mut>(رنگ تلورانس نامعتبر)</span>'))}
function rcInit(){var h='';for(var i=1;i<=5;i++){h+='<label class=mut style="font-size:13px" id=l'+i+'></label><select class=s id=c'+i+' onchange=rc()>'+COL.map(function(c,j){return '<option value='+j+'>'+c[0]+'</option>'}).join('')+'</select>'}
document.getElementById('rcs').innerHTML=h;rcSync()}
function rcSync(){var five=document.getElementById('rb5').checked;var names=five?['رقم ۱','رقم ۲','رقم ۳','ضریب','تلورانس']:['رقم ۱','رقم ۲','ضریب','تلورانس',''];
for(var i=1;i<=5;i++){document.getElementById('l'+i).textContent=names[i-1];var hide=(!five&&i==5);document.getElementById('l'+i).style.display=hide?'none':'block';document.getElementById('c'+i).style.display=hide?'none':'block'}
var v=five?[1,0,0,2,1]:[1,0,2,10,0];for(var j=1;j<=5;j++)document.getElementById('c'+j).value=v[j-1];rc()}
var E24=[1,1.1,1.2,1.3,1.5,1.6,1.8,2,2.2,2.4,2.7,3,3.3,3.6,3.9,4.3,4.7,5.1,5.6,6.2,6.8,7.5,8.2,9.1];
function e24(x){var dec=Math.pow(10,Math.floor(Math.log10(x)));for(var k=0;k<3;k++){for(var i=0;i<E24.length;i++){var c=E24[i]*dec*Math.pow(10,k-0);if(c>=x*0.999)return c}}return x}
function led(){var vs=pv('ls'),vf=pv('lf'),i=pv('li');if([vs,vf,i].some(function(x){return x===null||isNaN(x)})){out('ldr','هر سه مقدار لازم است (جریان به آمپر؛ مثلاً 20m)');return}
if(vs<=vf){out('ldr','ولتاژ منبع باید از ولتاژ LED بیشتر باشد');return}var r=(vs-vf)/i,st=e24(r);out('ldr','مقاومت محاسبه‌شده: <b>'+f(r,'Ω')+'</b><br>نزدیک‌ترین مقدار استاندارد E24 (بالاتر): <b>'+f(st,'Ω')+'</b><br>توان مقاومت: '+f((vs-vf)*i,'W')+' (حداقل دو برابر آن را انتخاب کنید)')}
function rcc(){var r=pv('tr'),c=pv('tc');if([r,c].some(function(x){return x===null||isNaN(x)})){out('rcc2','R و C لازم است');return}var t=r*c;out('rcc2','ثابت زمانی τ = RC = <b>'+f(t,'s')+'</b><br>فرکانس قطع: <b>'+f(1/(2*Math.PI*t),'Hz')+'</b><br>رسیدن به ۶۳٪: '+f(t,'s')+' · ۹۰٪: '+f(2.303*t,'s')+' · ۹۹٪: '+f(4.605*t,'s'))}
function sp(){var s=fa(document.getElementById('sl').value).split(/[\s,;]+/).filter(Boolean).map(function(x){var m=x.match(/^([-+]?\d*\.?\d+)\s*([pnuµmkKMG]?)/);if(!m)return NaN;var v=parseFloat(m[1]);var u=m[2];if(u){v*=(u==='M'?1e6:u==='m'?1e-3:(SI[u]||1))}return v}).filter(function(x){return !isNaN(x)&&x>0});
if(s.length<2){out('spr','حداقل دو مقدار مثبت وارد کنید');return}var sum=s.reduce(function(a,b){return a+b},0),inv=1/s.reduce(function(a,b){return a+1/b},0);
out('spr','<b>مقاومت یا سلف:</b><br>سری = '+f(sum,'')+'<br>موازی = '+f(inv,'')+'<br><b>خازن:</b><br>سری = '+f(inv,'F')+'<br>موازی = '+f(sum,'F'))}
function bat(){var c=pv('bc'),l=pv('bl'),ef=pv('be');if(ef===null||isNaN(ef))ef=80;if([c,l].some(function(x){return x===null||isNaN(x)})){out('btr','ظرفیت (mAh) و مصرف (mA) لازم است');return}var h=c*(ef/100)/l;out('btr','زمان کارکرد تقریبی: <b>'+Math.floor(h)+' ساعت و '+Math.round((h%1)*60)+' دقیقه</b><br><span class=mut>بازدهٔ '+ef+'٪؛ در عمل به دما و پیر شدن باتری بستگی دارد.</span>')}
window.addEventListener('load',function(){rcInit()});
</script>"""


def calc_page():
    def box(ic, title, inner, res):
        return f"<details class='cc'><summary>{ic} {title}</summary><div class='ci'>{inner}<div class='res' id='{res}'></div></div></details>"

    def inp(id, ph):
        return f"<input class='s' id='{id}' inputmode='text' dir='ltr' placeholder='{ph}'>"
    body = ("<h1 class='gt'>ماشین‌حساب‌های تعمیرکار</h1><div class='box warn'><b class='l'>⚠️ آموزشی:</b>"
            "مقدارها را با واحد پایه (V، A، Ω، W) یا پسوند k، M، m، u وارد کنید؛ مثلاً 4.7k یا 20m. "
            "نتیجهٔ محاسبه جایگزین دیتاشیت و نقشهٔ رسمی همان مدل نیست.</div>")
    body += box("⚡", "قانون اهم و توان", "<p class='mut'>هر دو مقدار را وارد کنید، بقیه حساب می‌شود.</p>" + inp("ov", "ولتاژ V") + inp("oi", "جریان A") + inp("or", "مقاومت Ω") + inp("op", "توان W")
                + "<button class='btn' style='width:100%' onclick='ohm()'>محاسبه</button>", "ohr")
    body += box("➗", "تقسیم‌کنندهٔ ولتاژ", inp("dv", "Vin (V)") + inp("d1", "R1 (Ω)") + inp("d2", "R2 (Ω)") + "<button class='btn' style='width:100%' onclick='div()'>محاسبه</button>", "dvr")
    body += box("🎨", "رنگ مقاومت",
                "<label><input type='radio' name='rb' id='rb4' checked onchange='rcSync()'> ۴ نواری</label> &nbsp; <label><input type='radio' name='rb' id='rb5' onchange='rcSync()'> ۵ نواری</label><div id='rcs'></div>", "rcr")
    body += box("💡", "مقاومت سری LED", inp("ls", "ولتاژ منبع Vs") + inp("lf", "ولتاژ LED (Vf)") + inp("li", "جریان LED (A) مثلاً 20m") + "<button class='btn' style='width:100%' onclick='led()'>محاسبه</button>", "ldr")
    body += box("⏱️", "ثابت زمانی RC", inp("tr", "R (Ω)") + inp("tc", "C (F) مثلاً 100u") + "<button class='btn' style='width:100%' onclick='rcc()'>محاسبه</button>", "rcc2")
    body += box("🔗", "سری و موازی", "<textarea class='s' id='sl' rows='3' dir='ltr' placeholder='10k 4.7k 220'></textarea><button class='btn' style='width:100%' onclick='sp()'>محاسبه</button>", "spr")
    body += box("🔋", "زمان کارکرد باتری", inp("bc", "ظرفیت mAh") + inp("bl", "مصرف mA") + inp("be", "بازده ٪ (پیش‌فرض ۸۰)") + "<button class='btn' style='width:100%' onclick='bat()'>محاسبه</button>", "btr")
    return page("ماشین‌حساب‌ها", body + CALC_JS, "me")


STATUS = {"open": "🟡 باز", "work": "🔵 در حال کار", "ok": "🟢 تعمیر شد", "fail": "🔴 ناموفق"}


def log_page(q=""):
    items = sorted(USER["log"], key=lambda r: r["ts"], reverse=True)
    if q:
        qn = norm(q)
        items = [r for r in items if qn in norm(" ".join(str(r.get(k, "")) for k in ("dev", "sym", "steps", "res")))]
    body = ("<h1 class='gt'>دفتر تعمیرات</h1><div class='box warn'><b class='l'>⚠️ حریم خصوصی:</b>نام، شماره و اطلاعات شخصی مشتری را ننویسید؛ "
            "فقط مدل دستگاه، علائم و اقدام‌ها. دفتر فقط روی همین گوشی ذخیره می‌شود.</div>"
            f"<form action='/log'><input class='s' name='q' value='{e(q)}' placeholder='🔎 جست‌وجو در پرونده‌ها'></form>"
            "<div class='acts'><a class='dl' href='/log/edit'>➕ پروندهٔ جدید</a><a class='wd' href='/log/export'>⬇️ خروجی متنی</a></div><div class='grid' style='margin-top:12px'>")
    if not items:
        body += "<p class='mut'>هنوز پرونده‌ای ثبت نشده است.</p>"
    for r in items:
        body += (f"<a class='card' href='/log/edit?id={r['id']}'><span class='tx'><b>{e(r.get('dev') or 'بدون عنوان')}</b>"
                 f"<small>{STATUS.get(r.get('st'), '')} · {e(r['ts'])}</small><small>{e((r.get('sym') or '')[:90])}</small></span></a>")
    return page("دفتر تعمیرات", body + "</div>", "me")


def log_edit(rid):
    r = next((x for x in USER["log"] if x["id"] == rid), None) or {}
    sel = "".join(f"<option value='{k}' {'selected' if r.get('st', 'open') == k else ''}>{v}</option>" for k, v in STATUS.items())
    fld = lambda n, lb, rows: (f"<label class='mut'>{lb}</label><textarea class='s' name='{n}' rows='{rows}'>{e(r.get(n, ''))}</textarea>")
    body = (f"<h1 class='gt'>{'ویرایش پرونده' if r else 'پروندهٔ جدید'}</h1><form method='post' action='/log/save'>"
            f"<input type='hidden' name='id' value='{e(r.get('id', ''))}'>"
            f"<label class='mut'>مدل دستگاه</label><input class='s' name='dev' value='{e(r.get('dev', ''))}' placeholder='مثلاً مدل و نسخه'>"
            + fld("sym", "علائم عیب", 3) + fld("steps", "اندازه‌گیری‌ها و اقدام‌ها", 5) + fld("res", "نتیجه و نکته‌ها", 3)
            + f"<label class='mut'>وضعیت</label><select class='s' name='st'>{sel}</select>"
            "<button class='btn' style='width:100%;margin-top:10px'>💾 ذخیره</button></form>")
    if r:
        body += (f"<form method='post' action='/log/del' style='margin-top:10px'><input type='hidden' name='id' value='{r['id']}'>"
                 "<button class='btn' style='width:100%;background:rgba(255,93,115,.2);color:var(--red);box-shadow:none;border:1px solid var(--red)'>🗑 حذف پرونده</button></form>")
    return page("دفتر تعمیرات", body, "me")


def log_export():
    lines = ["دفتر تعمیرات", "=" * 30]
    for r in sorted(USER["log"], key=lambda r: r["ts"]):
        lines += [f"تاریخ: {r['ts']}", f"دستگاه: {r.get('dev', '')}", f"وضعیت: {STATUS.get(r.get('st'), '')}",
                  f"علائم: {r.get('sym', '')}", f"اقدام‌ها: {r.get('steps', '')}", f"نتیجه: {r.get('res', '')}", "-" * 30]
    return "﻿" + "\n".join(lines)


def smart_pool(v):
    """سؤال‌های فصل‌های ضعیف، سپس فصل‌های دیده‌نشده"""
    weak, fresh = [], []
    for i, (vol, chs) in BOOK.items():
        if v and i != v: continue
        for k, (t, bl) in enumerate(chs, 1):
            a = USER["quiz"].get(f"{i}:{k}")
            if a and a[0] and a[1] / a[0] < 0.75:
                weak.append((a[1] / a[0], i, k))
            elif not a:
                fresh.append((i, k))
    return [(i, k) for _, i, k in sorted(weak)], fresh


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
            if u.path.startswith(("/api/", "/log/", "/backup/")):
                n = int(self.headers.get("Content-Length") or 0)
                raw_b = self.rfile.read(n) if 0 < n < 5_000_000 else b""
                if u.path.startswith("/api/"):
                    try:
                        d = json.loads(raw_b.decode("utf8") or "{}")
                        return self.send(200, json.dumps(api(u.path, d), ensure_ascii=False).encode(), "application/json")
                    except Exception:
                        return self.send(200, b'{"err":"bad"}', "application/json")
                f = {k: v[0] for k, v in parse_qs(raw_b.decode("utf8")).items()}
                back = lambda loc: self.send(303, b"", "text/plain", {"Location": loc})
                if u.path == "/log/save":
                    rec = {"dev": f.get("dev", "")[:200], "sym": f.get("sym", "")[:3000], "steps": f.get("steps", "")[:6000],
                           "res": f.get("res", "")[:3000], "st": f.get("st", "open") if f.get("st") in STATUS else "open"}
                    old = next((x for x in USER["log"] if x["id"] == f.get("id")), None)
                    if old: old.update(rec)
                    else: USER["log"].append(dict(rec, id=nid(), ts=now_s()))
                    usave()
                    return back("/log")
                if u.path == "/log/del":
                    USER["log"] = [x for x in USER["log"] if x["id"] != f.get("id")]
                    usave()
                    return back("/log")
                if u.path == "/backup/restore":
                    try:
                        d = json.loads(f.get("data", ""))
                        if not isinstance(d, dict): raise ValueError
                        for k in ("bm", "hl", "notes", "quiz", "hist", "log"):
                            if k in d and isinstance(d[k], type(USER[k])):
                                USER[k] = d[k]
                        usave()
                        msg = "<h1 class='gt'>✅ بازیابی شد</h1><div class='nav'><a href='/me'>بخش من</a></div>"
                    except Exception:
                        msg = "<h1>⚠️ فایل پشتیبان معتبر نیست</h1><div class='nav'><a href='/me'>بازگشت</a></div>"
                    return self.send(200, page("بازیابی", msg, "me"))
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
                return self.send(200, quiz_page(make_quiz(int(qs["v"][0] or 0), int(n) if n.isdigit() else 10, "smart" in qs)))
            if p == "/build": return self.send(200, build_page(qs.get("v", [None])[0]))
            if p == "/files": return self.send(200, files_page())
            if p == "/me": return self.send(200, me_page())
            if p == "/mine": return self.send(200, mine_page(qs.get("t", ["bm"])[0]))
            if p == "/stats": return self.send(200, stats_page())
            if p == "/calc": return self.send(200, calc_page())
            if p == "/log": return self.send(200, log_page(qs.get("q", [""])[0].strip()))
            if p == "/log/edit": return self.send(200, log_edit(qs.get("id", [""])[0]))
            if p == "/log/export":
                return self.deliver("repair-log.txt", log_export().encode("utf8"), "text/plain; charset=utf-8")
            if p == "/backup":
                return self.deliver("mobilebook-backup-" + time.strftime("%Y%m%d") + ".json",
                                    json.dumps(USER, ensure_ascii=False, indent=1).encode("utf8"), "application/json")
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
            if p == "/pdf/s":
                return self.send(200, pdf_page("s", "تعمیرات موبایل به زبان ساده", "/pdfdata/s.pdf?dl=1"))
            m = re.fullmatch(r"/pdf/(\d)", p)
            if m and int(m[1]) in BOOK:
                i = int(m[1])
                return self.send(200, pdf_page(str(i), BOOK[i][0]["title"], f"/pdfdata/{i}.pdf?dl=1", (qs.get("p", ["0"])[0] or "0")[:5] if qs.get("p", ["0"])[0].isdigit() else 0))
            m = re.fullmatch(r"/pdf/(u[0-9a-f]+)", p)
            if m and m[1] in UP:
                return self.send(200, pdf_page(m[1], UP[m[1]][1], f"/pdfdata/{m[1]}.pdf?dl=1"))
            m = re.fullmatch(r"/pdfdata/(\d|s|u[0-9a-f]+)\.pdf", p)
            if m:
                k = m[1]
                if k.isdigit() and int(k) in BOOK and os.path.exists(os.path.join(PDFD, f"vol{k}.pdf")):
                    data = open(os.path.join(PDFD, f"vol{k}.pdf"), "rb").read()
                    nm = BOOK[int(k)][0]["out"].replace(".docx", ".pdf")
                elif k == "s" and os.path.exists(os.path.join(PDFD, "simple.pdf")):
                    data = open(os.path.join(PDFD, "simple.pdf"), "rb").read()
                    nm = "Simple-Mobile-Repair.pdf"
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
