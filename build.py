"""Build the site from the podcast's RSS feed: python3 build.py [config.json] [output folder]"""
import datetime, email.utils, hashlib, html, io, json, logging, math, os, random, re, sys, urllib.request, xml.etree.ElementTree as ET
import jieba; jieba.setLogLevel(logging.WARNING)
HERE = os.path.dirname(os.path.abspath(__file__)); D = sys.argv[2] if len(sys.argv) > 2 else HERE
CFG = json.load(open(sys.argv[1] if len(sys.argv) > 1 else HERE + '/config.json', encoding='utf-8')); IC = json.load(open(HERE + '/icons.json', encoding='utf-8')); E = html.escape
IT = '{http://www.itunes.com/dtds/podcast-1.0.dtd}'; CN = datetime.timezone(datetime.timedelta(hours=8)); web = lambda u: bool(re.match(r'https?://', u or ''))
fmt = lambda s: f'{int(s) // 3600}:{int(s) % 3600 // 60:02d}:{int(s) % 60:02d}' if s >= 3600 else f'{int(s) // 60}:{int(s) % 60:02d}'

def get(url, limit):
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (podcast site builder)'}), timeout=40) as r: b = r.read(limit + 1)
    if len(b) > limit: raise SystemExit(f'too large: {url}')
    return b
def secs(t): return sum(int(float(x)) * 60 ** i for i, x in enumerate(reversed((t or '0').strip().split(':'))))
def plain(h): return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', h)).replace('\u200b', '')).strip()
def clean(h):
    """Keep text and web links only; everything else in the feed's HTML is dropped."""
    out, link = '', False
    for part in re.split(r'(<[^>]*>)', h):
        if not part.startswith('<'): out += E(html.unescape(part)); continue
        m = re.match(r"""(?is)<a\s[^>]*?href=["']([^"']+)["']""", part)
        if m and not link and web(html.unescape(m[1])): out += f'<a href="{E(html.unescape(m[1]))}">'; link = True
        elif link and re.match(r'(?i)</a', part): out += '</a>'; link = False
    return out.strip() + ('</a>' if link else '')
STAMP = re.compile(r'^[(（\[]?((?:\d{1,2}:)?\d{1,3}:\d{2})[)）\]]?\s*[-–—|]?\s*(\S.*)$')
def notes(h, total):
    """Split a description into the text before the chapters, the chapters, and the text after."""
    h = re.sub(r'(?is)<(script|style)\b.*?</\1>', '', h or ''); intro, ch, after = [], [], []
    for l in re.split(r'(?i)</p>|<p\b[^>]*>|<br\s*/?>|</?div[^>]*>|</?[uo]l[^>]*>|</?li[^>]*>|\n', h):
        t = plain(l); m = STAMP.match(t)
        if not t: continue
        if m and secs(m[1]) < total and (not ch or secs(m[1]) > ch[-1][0]): ch.append((secs(m[1]), m[2]))
        else: (after if ch else intro).append(clean(l))
    return intro, ch, after
def picture(url, key):
    """Fetch a cover from the feed and save web sizes of it; a local path is already in img/."""
    if not web(url): return os.path.splitext(os.path.basename(url))[0] if url else 'show'
    from PIL import Image
    im = Image.open(io.BytesIO(get(url, 30_000_000))).convert('RGB'); s = min(im.size); im = im.crop(((im.width - s) // 2, (im.height - s) // 2, (im.width + s) // 2, (im.height + s) // 2)); os.makedirs(D + '/img', exist_ok=True)
    for size, tail in ((720, ''), (1200, '-large')): im.resize((size, size), Image.LANCZOS).save(f'{D}/img/{key}{tail}.jpg', quality=87, optimize=True)
    return key

ch = ET.fromstring(get(CFG['rss'], 30_000_000) if CFG['rss'] else open(HERE + '/feed.xml', 'rb').read()).find('channel')
txt = lambda n, *tags: next((n.findtext(t).strip() for t in tags if (n.findtext(t) or '').strip()), '')
art = lambda n: n.find(IT + 'image').get('href') if n.find(IT + 'image') is not None else ''
S = {'name': txt(ch, 'title'), 'en': CFG['english_name'], 'about': plain(txt(ch, 'description', IT + 'summary')), 'url': CFG['site'], 'image': picture(art(ch) or txt(ch, 'image/url'), 'show'),
     'platforms': [*CFG['platforms'].items(), ('RSS', CFG['rss'])]}
items = sorted(ch.findall('item'), key=lambda i: email.utils.parsedate_to_datetime(txt(i, 'pubDate'))); EPS, used = [], set()
if not items and CFG['rss']: raise SystemExit('the feed has no episodes; keeping the site as it is')
for k, i in enumerate(items, 1):
    title = txt(i, 'title', IT + 'title'); m = re.match(r'[#＃]?(\d{1,4})\s*[.．|｜:：、\u2002]', title); n = int(m[1]) if m else int(txt(i, IT + 'episode') or k)
    while n in used: n += 1000
    used.add(n); total = max(1, secs(txt(i, IT + 'duration'))); x = i.find('enclosure'); a = x.get('url') if x is not None else ''
    intro, chapters, after = notes(txt(i, 'description', '{http://purl.org/rss/1.0/modules/content/}encoded'), total)
    EPS.append({'n': n, 'title': title, 'date': email.utils.parsedate_to_datetime(txt(i, 'pubDate')).astimezone(CN).date().isoformat(), 'seconds': total, 'audio': a if web(a) else '', 'image': picture(art(i), f'ep{n}') if art(i) and art(i) != art(ch) else S['image'],
                'intro': intro, 'chapters': chapters, 'notes': after})
EPS.reverse()
BODY = "M6 -58C-34 -88 -98 -66 -97 -4C-96 54 -58 100 -26 98C-10 97 -6 90 4 91C16 92 20 100 36 96C72 84 100 40 96 -10C92 -62 58 -82 26 -68"
APPLE = f'<svg viewBox="-115 -140 230 250"><g style="transform-origin:0 12px"><path fill="#86c93c" stroke="none" d="{BODY}Z"/><path fill="none" stroke="var(--ink,#14150f)" stroke-width="19" stroke-linecap="round" stroke-linejoin="round" d="{BODY}M6 -56C4 -84 10 -106 22 -124"/></g></svg>'
# Icons are drawn as loose marker strokes: straight lines bow a little, corners overshoot, circles do not quite close.
rnd = random.Random(27)
def stroke(pts, w=.45, over=.5):
    j = lambda v: v + rnd.uniform(-w, w) * .6; q = [(j(x), j(y)) for x, y in pts]
    def past(a, b): d = math.dist(a, b) or 1; return a[0] + (a[0] - b[0]) / d * over, a[1] + (a[1] - b[1]) / d * over
    q[0], q[-1] = past(q[0], q[1]), past(q[-1], q[-2]); d = f'M{q[0][0]:.1f} {q[0][1]:.1f}'
    for a, b in zip(q, q[1:]):
        n = math.dist(a, b) or 1; k = rnd.uniform(-1, 1) * min(1, n / 9); d += f'Q{(a[0] + b[0]) / 2 - (b[1] - a[1]) / n * k:.1f} {(a[1] + b[1]) / 2 + (b[0] - a[0]) / n * k:.1f} {b[0]:.1f} {b[1]:.1f}'
    return d
def ring(cx, cy, rx, ry, a0, a1, w=.35):
    n = max(6, int(abs(a1 - a0) / 30)); P = [(cx + (rx + rnd.uniform(-w, w)) * math.cos(math.radians(a0 + (a1 - a0) * k / n)), cy + (ry + rnd.uniform(-w, w)) * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]
    d = f'M{P[0][0]:.1f} {P[0][1]:.1f}'
    for k in range(n):
        a, b, c, e = P[max(0, k - 1)], P[k], P[k + 1], P[min(n, k + 2)]; d += f'C{b[0] + (c[0] - a[0]) / 6:.1f} {b[1] + (c[1] - a[1]) / 6:.1f} {c[0] - (e[0] - b[0]) / 6:.1f} {c[1] - (e[1] - b[1]) / 6:.1f} {c[0]:.1f} {c[1]:.1f}'
    return d
icon = lambda *d, thin='', cls='i': f'<svg class="{cls}" viewBox="0 0 24 24" aria-hidden="true"><path d="{"".join(d)}"/>{f"<path class=thin d={chr(34)}{thin}{chr(34)}/>" if thin else ""}</svg>'
PLAY = '<svg class="a" viewBox="0 0 24 24" aria-hidden="true"><path d="M7.4 4.3Q7 12 7.7 20.2Q14.2 16.9 20.4 12.3Q14.6 7.4 7.4 4.3ZM6.9 3.5Q7.9 9 7.2 13"/></svg><svg class="b" viewBox="0 0 24 24" aria-hidden="true"><path class="w" d="M8 4.6Q7.3 12 8.3 19.5M16.3 4.2Q15.7 11.5 15.9 19.9"/></svg>'
tri = lambda s: stroke([(12 + s * 5.5, 5.4), (12 - s * 4.5, 12.2), (12 + s * 5.8, 18.8), (12 + s * 5.2, 5)])
PREV, NEXT = icon(tri(1), stroke([(4.6, 5), (4.9, 19)])), icon(tri(-1), stroke([(19.4, 5), (19.1, 19)]))
one, five, three = stroke([(8.3, 10.5), (9.6, 9.3), (9.7, 15.8)], .15, .1), stroke([(15.6, 9.3), (12.7, 9.5), (12.5, 12), (14.5, 11.8), (15.5, 13.5), (14.3, 15.6), (12.2, 15.3)], .15, .1), stroke([(7.7, 9.7), (10.2, 9.4), (8.9, 11.9), (10.6, 13.4), (9.5, 15.6), (7.5, 15.2)], .15, .1)
BACK = icon(ring(12, 12.7, 9, 8.8, -100, -395), stroke([(12.8, .9), (9.3, 4), (13, 7)]), thin=one + five)
FWD = icon(ring(12, 12.7, 9, 8.8, -80, 215), stroke([(11.2, .9), (14.7, 4), (11, 7)]), thin=three + ring(14.3, 12.5, 1.8, 3.2, -70, 300, .15))
SHARE = icon(stroke([(12, 15.2), (12.2, 3.2)]), stroke([(7.3, 7.8), (12.1, 2.8), (16.9, 7.6)]), stroke([(6.3, 11.3), (4.8, 11.5), (5.1, 20.7), (19.2, 20.4), (19.3, 11.2), (17.5, 11.3)]))
SUN = icon(ring(12, 12, 4.2, 4.2, -80, 300), *(stroke([(12 + 7.4 * math.cos(a), 12 + 7.4 * math.sin(a)), (12 + 10 * math.cos(a), 12 + 10 * math.sin(a))], .4, 0) for a in (math.pi * k / 4 for k in range(8))))
MOON = icon('M20.3 14.8C14.5 16.6 7.9 11.5 9.9 3.6C3.2 5.5 1.8 13.3 6 17.9C10.6 22.7 18.4 21.1 20.7 14.3')
LIST, GRID = icon(*(stroke([(4, y), (20, y)], .7) for y in (6, 12.2, 18))), icon(*(stroke([(x, y), (x + 6.2, y), (x + 6.2, y + 6.2), (x, y + 6.2), (x, y - .4)], .5) for x in (3.6, 14) for y in (3.8, 14)))

def waste():
    """The empty list: a bare apple tree, a lone agent and nothing else out to the horizon."""
    s = lambda *p, w=3, o=2: stroke(p, w, o)
    ground = s((14, 236), (120, 228), (250, 234), (380, 226), (520, 233), (690, 227), w=4)
    tree = s((520, 232), (527, 190), (520, 150), (528, 112), w=3) + s((522, 172), (488, 142), (470, 104)) + s((492, 146), (462, 140), (446, 122)) + s((524, 150), (560, 124), (574, 82)) + s((556, 128), (590, 118), (606, 98)) + s((527, 116), (514, 84), (520, 56)) + s((528, 112), (548, 84), (546, 62)) + s((506, 236), (520, 214)) + s((541, 235), (528, 212))
    bot = s((150, 132), (206, 128), (210, 170), (152, 173), (149, 130)) + s((180, 128), (181, 112)) + s((166, 145), (167, 156)) + s((193, 144), (193, 155)) + s((172, 176), (166, 229)) + s((190, 175), (195, 229)) + s((170, 190), (152, 212)) + s((192, 190), (210, 211))
    weed = ring(338, 212, 17, 16, 0, 340, 3) + ring(340, 211, 10, 12, 80, 420, 3) + ring(334, 214, 13, 8, 200, 520, 2) + s((294, 206), (308, 204)) + s((288, 218), (306, 217))
    far = s((30, 268), (96, 264)) + s((250, 274), (330, 270)) + s((470, 272), (520, 269)) + s((610, 262), (668, 259)) + ring(330, 62, 26, 25, -60, 285, 2)
    return f'<svg viewBox="0 0 704 290" aria-hidden="true"><path d="{ground}{tree}{bot}"/><path class="thin" d="{weed}{far}"/></svg>'
WASTE = waste()

def marks(e):
    c = e['chapters'] or [(0, e['title'])]
    return c if c[0][0] == 0 else [(0, '开场'), *c]

def curve(e):
    """A loss curve: every chapter is one valley, and the whole line drifts downhill."""
    xs = [c[0] / e['seconds'] * 1000 for c in marks(e)] + [1000]; base = lambda x: 62 + x * .075
    d = f'M0 {base(0):.0f}'; x, y = 0, base(0)
    for a, b in zip(xs, xs[1:]):
        for nx, ny in ((a + (b - a) * .5, base(a) + min(58, 8 + (b - a) * .42)), (b, base(b))):
            m = (x + nx) / 2; d += f'C{m:.1f} {y:.1f} {m:.1f} {ny:.1f} {nx:.1f} {ny:.1f}'; x, y = nx, ny
    return d

ERR = '音频没有加载出来，检查一下网络，再点一次播放。'
def name(e): return e['title']

# Chinese has no spaces, so browsers break lines anywhere, even inside a word. Mark the places between words instead.
def words(s):
    """Split text into the pieces a line may break between: words, with particles and punctuation kept attached."""
    out, glue = [], False
    for run in re.findall(r'[!-~]+|\s+|[^!-~\s]+', s):          # names such as GPT-6.3 stay whole
        cut = list(jieba.cut(run, HMM=False)) if '\u2e80' < run[0] else [run]
        for w, then in zip(cut, cut[1:] + ['']):
            han = '\u4e00' <= w[0] <= '\u9fff'; lone = han and len(w) == 1; opens = w[-1] in '（「『《“‘([' or (w == '"' and bool(out) and out[-1].endswith(' '))
            fresh = not out or out[-1][-1] in '，。！？；：、'       # a clause starts here
            ahead = opens or w in tuple('从到把被在向和与对给让用比是') or (lone and fresh) or (w in tuple('上下这那哪每') and then[:1] in tuple('一两几半')) or w in ('大', '小')
            if out and (glue or (not ahead and (lone or w.isspace() or not (han or w[0].isalnum() or w[0] in '@#')))): out[-1] += w
            else: out.append(w)
            glue = ahead
    return out
def pieces(s):
    """A clause typed with zero-width spaces (U+200B) breaks exactly there; every other clause is split automatically."""
    out = []
    for c in re.findall(r'[^，。！？；：]+[，。！？；：]*|[，。！？；：]+', s) if '\u200b' in s else [s]: out += [x for x in c.split('\u200b') if x] if '\u200b' in c.strip('\u200b') else words(c.strip('\u200b'))
    return out
def seg(markup):
    """Put <wbr> between the words of every text in the markup."""
    markup = re.sub(r'(<time[^>]*>)([^<]*[\u4e00-\u9fff][^<]*)(</time>)', lambda m: m[1] + m[2].replace(' ', '\u00a0') + m[3], markup)   # dates stay on one line
    return ''.join(x if x.startswith('<') or '\u00a0' in x else '<wbr>'.join(map(E, pieces(html.unescape(x)))) if re.search('[\u4e00-\u9fff]', x) else x for x in re.split(r'(<[^>]+>)', markup))
def heading(e): return ''.join(f'<span class="cl">{E(c)}</span>' for c in re.findall(r'[^，。！？；：]+[，。！？；：]*|[，。！？；：]+', name(e)))
def day(e): y, m, d = e['date'].split('-'); return f'{y} 年 {int(m)} 月 {int(d)} 日'
def meta(e): return f'<p class="meta"><span class="no">第 {e["n"]} 期 · </span>{fmt(e["seconds"])} · <time datetime="{e["date"]}">{day(e)}</time></p>'

def ver(name):
    """Changes with the file, so a browser never pairs a new page with an old stylesheet or script."""
    return hashlib.sha1(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), name), 'rb').read()).hexdigest()[:8]

def shell(r, url, title, desc, img, main, home):
    links = ''.join(f'<li>{"<a href=" + chr(34) + E(u) + chr(34) + ">" if u else "<span>"}<svg viewBox="0 0 24 24" aria-hidden="true"><path d="{IC[n]}"/></svg>{E(n)}{"</a>" if u else "</span>"}</li>' for n, u in sorted(S['platforms'], key=lambda x: not x[1]))
    rss = dict(S['platforms']).get('RSS'); feed = f'<link rel="alternate" type="application/rss+xml" title="{E(S["name"])}" href="{E(rss)}">' if rss else ''
    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(title)}</title><meta name="description" content="{E(desc)}"><link rel="canonical" href="{url}">{feed}
<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}"><meta property="og:image" content="{S['url']}img/{img}-large.jpg"><meta property="og:url" content="{url}"><meta property="og:type" content="website"><meta name="twitter:card" content="summary">
<link rel="icon" href="{r}img/apple.svg" type="image/svg+xml"><link rel="stylesheet" href="{r}style.css?v={ver("style.css")}">
<script>try{{var h=document.documentElement;h.dataset.theme=localStorage.theme||(matchMedia('(prefers-color-scheme:dark)').matches?'dark':'light');h.dataset.view=localStorage.view||'list'}}catch(e){{}}</script></head>
<body{"" if home else " class=compact"}><button id="theme" type="button" aria-label="切换深浅色"><i>{SUN}{MOON}</i></button><div class="page"><header class="side"><a href="{r or './'}"><img class="lt" src="{r}img/{S['image']}.jpg" width="720" height="720" loading="lazy" alt="{E(S['name'])}封面"><img class="dk" src="{r}img/show-dark.jpg" width="720" height="720" loading="lazy" alt="{E(S['name'])}封面"><span class="word"><b>{E(S['name'])}</b> <span>{E(S['en'])}</span></span></a>
{f"<h1 class=vh>{E(S['name'])}</h1>" if home else ""}<p class="about">{seg(E(S['about']))}</p><ul class="links">{links}</ul><p class="more"><a href="{r}guide/">收听指南</a></p></header>
<main>{seg(main)}</main></div>
<div class="bar" role="region" aria-label="正在播放"><button class="play" type="button" aria-label="播放">{PLAY}</button><div class="now"><b></b><span></span></div><input type="range" min="0" max="1" step="5" value="0" aria-label="播放进度"></div>
<script src="{r}player.js?v={ver("player.js")}"></script></body></html>
""".replace('\u200b', '')

def item(e, r=''):
    play = f'<button class="go" type="button" data-n="{e["n"]}" data-src="{E(e["audio"])}" data-s="{e["seconds"]}" data-title="{E(name(e))}" aria-label="播放第 {e["n"]} 期">{PLAY}</button>' if e['audio'] else ''
    return f"""<li class="ep"><div class="art"><img src="{r}img/{e['image']}.jpg" width="720" height="720" alt="" loading="lazy">{play}</div><div class="tx">{meta(e)}<h2><a href="{r}episodes/{e['n']}/">{heading(e)}</a></h2></div></li>"""

def home():
    return shell('', S['url'], f"{S['name']} · {S['en']}", S['about'], S['image'], (
        f"""<div class="tools"><p>全部节目，共 {len(EPS)} 期</p><div class="views" role="group" aria-label="切换视图"><button type="button" data-view="list" aria-label="列表视图" title="列表视图">{LIST}</button><button type="button" data-view="grid" aria-label="封面视图" title="封面视图">{GRID}</button></div></div>
<audio preload="none"></audio><ol class="eps">{''.join(map(item, EPS))}</ol>""" if EPS else f'<div class="box empty">{WASTE}<p>你来到了没有「大理论」的荒原</p></div>'), True)

def episode(e):
    r = '../../'; d = curve(e); on = bool(e['audio']); M = marks(e)
    ch = ''.join(f'<li><{"a" if on else "div"} href="#t={int(c[0])}" data-t="{c[0]}"><time>{fmt(c[0])}</time><span>{E(c[1])}</span></{"a" if on else "div"}></li>'.replace('<div href="#t=' + str(int(c[0])) + '"', '<div') for c in M)
    B = lambda i, t, x: f'<button id="{i}" type="button" aria-label="{t}" title="{t}">{x}</button>'
    svg = lambda c, x: f'<svg class="l{c}" viewBox="0 0 1000 200" preserveAspectRatio="none" aria-hidden="true"><path {x}d="{d}"/></svg>'
    player = f"""<section class="box player" aria-label="播放器"><audio src="{E(e['audio'])}" preload="metadata" data-n="{e['n']}"></audio>
<div class="curve">{svg('', 'id="curve" ')}{svg(' done', '')}<div class="apple" aria-hidden="true">{APPLE}</div><input type="range" min="0" max="{e['seconds']}" step="5" value="0" aria-label="播放进度"></div>
<div class="time"><span id="at">0:00</span><b id="chap">{E(M[0][1])}</b><span>{fmt(e['seconds'])}</span></div>
<div class="ctl">{B('rate', '播放速度', '1×')}{B('prev', '上一章', PREV)}{B('back', '后退 15 秒', BACK)}<button class="play" type="button" aria-label="播放">{PLAY}</button>{B('fwd', '前进 30 秒', FWD)}{B('next', '下一章', NEXT)}{B('share', '复制当前时间的链接', SHARE)}</div>
<p class="err" role="alert" hidden>{ERR}</p></section>""" if on else '<p class="box soon">音频正在上架，很快就能在这里听。</p>'
    i = EPS.index(e); near = [(x, t) for x, t in ((EPS[i - 1] if i else None, '下一期'), (EPS[i + 1] if i + 1 < len(EPS) else None, '上一期')) if x]
    more = '<nav class="near" aria-label="其他节目">' + ''.join(f'<a href="{r}episodes/{x["n"]}/"><small>{t}</small>{E(name(x))}</a>' for x, t in near) + '</nav>' if near else ''
    return shell(r, S['url'] + f"episodes/{e['n']}/", f"{name(e)} · {S['name']}", plain(' '.join(e['intro']))[:200] or e['title'], e['image'], f"""<article>{meta(e)}<h1 class="title">{heading(e)}</h1>
{player}
{''.join(f'<p class="intro">{x}</p>' for x in e['intro'])}
<div{'' if e['chapters'] else ' hidden'}><h2 class="h">章节</h2><ol class="ch">{ch}</ol></div>
{'<div class="cr">' + ''.join(f'<p>{x}</p>' for x in e['notes']) + '</div>' if e['notes'] else ''}</article>{more}""", False)

def guide():
    m = CFG['music']
    return shell('../', S['url'] + 'guide/', f"收听指南 · {S['name']}", f"怎么收听{S['name']}", S['image'], f"""<article class="text"><h1 class="title">收听指南</h1>
<p>按封面上的播放键就能听。点标题进去，苹果会沿着一条线往前滚，每个低谷是一章，想听哪儿就点哪儿。</p>
<p>赶时间就调快一点，倍速在左下角。听到好玩的地方，按右下角的分享，把链接发给朋友，对方会从那儿开始听。</p>
<p>听到一半关掉也行，下次接着放。</p>
<p>{E(m['text'])}<a href="{E(m['url'])}">{E(m['title'])}</a>。</p>
<p>听完有话想说，<a href="{E(CFG['issues'])}feedback.yml">来 GitHub 留言</a>。</p></article>""", False)

def hand():
    """The handwriting font of the large player, cut down to the characters it can show."""
    from fontTools import subset
    from fontTools.ttLib import TTFont
    here = os.path.dirname(os.path.abspath(__file__)); f = TTFont(here + '/fonts/Xiaolai-GB2312.woff2')
    text = {c for e in EPS for c in name(e) + ''.join(x[1] for x in marks(e))} | set(open(here + '/player.js', encoding='utf-8').read() + ERR) | set(map(chr, range(32, 127)))
    lost = sorted(c for c in text if ord(c) not in f.getBestCmap() and c.isprintable() and ord(c) > 0x2e7f)
    if lost: print('not in the handwriting font:', ''.join(lost))
    o = subset.Options(); o.hinting = False; s = subset.Subsetter(o); s.populate(unicodes=map(ord, text)); s.subset(f); f.flavor = 'woff2'
    os.makedirs(D + '/img', exist_ok=True); f.save(D + '/img/hand.woff2'); print('img/hand.woff2', os.path.getsize(D + '/img/hand.woff2'))

def write(p, s):
    os.makedirs(os.path.dirname(D + '/' + p) or D, exist_ok=True); open(D + '/' + p, 'w', encoding='utf-8').write(s); print(p, len(s))
write('index.html', home()); write('guide/index.html', guide())
for e in EPS: write(f"episodes/{e['n']}/index.html", episode(e))
write('img/apple.svg', APPLE.replace('<svg ', '<svg xmlns="http://www.w3.org/2000/svg" ').replace('var(--ink,#14150f)', '#14150f').replace('<g ', '<style>path[stroke="#14150f"]{stroke:#14150f}@media(prefers-color-scheme:dark){path[stroke="#14150f"]{stroke:#f6f3ea}}</style><g '))
hand()
