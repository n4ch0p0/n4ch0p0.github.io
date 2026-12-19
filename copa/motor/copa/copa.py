#!/usr/bin/env python3
"""Copa de España de Clubes 2ª División 2026-27 (masculino): clasificación nacional estimada / en directo.

Uso (desde la carpeta copa-natacion):
  python3 -I copa/copa.py buscar                 # lista competiciones ESP de live.swimrankings.net (para encontrar IDs en directo)
  python3 -I copa/copa.py fetch [--solo ID ...]  # descarga fuentes activas de copa/sources.json (las 'live' siempre se refrescan)
  python3 -I copa/copa.py rank [opciones]        # calcula la clasificación y escribe out/clasificacion.md
  python3 -I copa/copa.py live [--solo ID ...]   # fetch de las fuentes live + rank (lo normal durante la Copa)
Opciones de rank: --relevos oficial|min  --activos-desde AAAAMMDD  --sin-manual  --incluir CLUB  --estricto  --club NOMBRE
"""
import argparse, collections, glob, html, itertools, json, os, re, subprocess, sys, time, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from splash import parse_lines, club_of, norm, fmt, tsec, CLUBS_M, MEN_EVENTS, TIME_RX  # noqa: E402

ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, 'data')
OUT = os.path.join(ROOT, 'out')
CFG = json.load(open(os.path.join(HERE, 'sources.json'), encoding='utf-8'))
FED_OF = {c: f for c, f, _ in CLUBS_M}
FEDN = dict(AND='Andalucía', ARA='Aragón', CAN='Canarias', CYL='Castilla y León', CAT='Cataluña', CV='C. Valenciana',
            GAL='Galicia', MAD='Madrid', PVN='P. Vasco/Navarra', MUR='Murcia/CLM')
IND = [(d, s) for d, s, r in MEN_EVENTS if not r]
REL = [(d, s) for d, s, r in MEN_EVENTS if r]
ORDER = [(d, s) for d, s, r in MEN_EVENTS]
ES = {'FR': 'libre', 'BK': 'espalda', 'BR': 'braza', 'FLY': 'mariposa', 'IM': 'estilos'}
# 50 m -> 25 m (masculino), segundos a restar ("ESP: Conversion Spanish Rules", deducido de la lista gallega)
CONV = {('50', 'FR'): 0.70, ('100', 'FR'): 1.70, ('200', 'FR'): 3.57, ('400', 'FR'): 7.0, ('800', 'FR'): 15.0,
        ('1500', 'FR'): 28.0, ('50', 'BK'): 1.45, ('100', 'BK'): 2.95, ('200', 'BK'): 5.40, ('50', 'BR'): 0.74,
        ('100', 'BR'): 2.25, ('200', 'BR'): 5.0, ('50', 'FLY'): 0.42, ('100', 'FLY'): 1.40, ('200', 'FLY'): 2.65,
        ('200', 'IM'): 3.45, ('400', 'IM'): 9.0, ('4x50', 'FR'): 2.8, ('4x100', 'FR'): 6.8, ('4x200', 'FR'): 14.3,
        ('4x50', 'IM'): 3.0, ('4x100', 'IM'): 9.5}
TAKEOVER = {('4x50', 'FR'): 0.35, ('4x100', 'FR'): 0.45, ('4x200', 'FR'): 0.5, ('4x50', 'IM'): 0.35, ('4x100', 'IM'): 0.45}
LEG = {('4x50', 'FR'): [('50', 'FR')] * 4, ('4x100', 'FR'): [('100', 'FR')] * 4, ('4x200', 'FR'): [('200', 'FR')] * 4,
       ('4x50', 'IM'): [('50', 'BK'), ('50', 'BR'), ('50', 'FLY'), ('50', 'FR')],
       ('4x100', 'IM'): [('100', 'BK'), ('100', 'BR'), ('100', 'FLY'), ('100', 'FR')]}


def evname(ev):
    return f'{ev[0]} {ES[ev[1]]}'


# ------------------------------------------------------------------ descargas
def curl(url, dest, timeout=120):
    u = urllib.parse.urlsplit(url)
    path = urllib.parse.quote(urllib.parse.unquote(u.path), safe='/')
    url2 = urllib.parse.urlunsplit((u.scheme, u.netloc, path, u.query, ''))
    tmp = dest + '.part'
    r = subprocess.run(['curl', '-s', '-L', '--fail', '-m', str(timeout), '-o', tmp, url2])
    if r.returncode == 0 and os.path.exists(tmp) and os.path.getsize(tmp) > 0:
        os.replace(tmp, dest)
        return True
    if os.path.exists(tmp):
        os.remove(tmp)
    return False


def is_pdf(p):
    with open(p, 'rb') as f:
        return f.read(5) == b'%PDF-'


def get_pdf(url, dest, refresh=False, tries=3):
    """Descarga un PDF (reintenta si llega HTML) y crea el .txt con pdftotext -layout."""
    txt = dest[:-4] + '.txt'
    if not refresh and os.path.exists(txt) and os.path.getsize(txt) > 0:
        return txt
    for k in range(tries):
        if curl(url, dest) and is_pdf(dest):
            subprocess.run(['pdftotext', '-layout', dest, txt])
            return txt
        time.sleep(1.5 * (k + 1))
    if os.path.exists(dest) and not is_pdf(dest):
        os.remove(dest)
    return None


def fetch_source(src, refresh=False):
    d = os.path.join(DATA, src['id'])
    os.makedirs(d, exist_ok=True)
    refresh = refresh or src.get('live', False)
    t = src['type']
    got = 0
    if 'PENDIENTE' in src.get('url', ''):
        print(f"  [{src['id']}] URL pendiente: edítala en copa/sources.json")
        return 0
    if t == 'pdf' or t == 'rfen2425':
        got += bool(get_pdf(src['url'], os.path.join(d, 'doc.pdf'), refresh))
    elif t == 'pdfseq':
        a, b = src['n']
        for n in range(a, b + 1):
            got += bool(get_pdf(src['url'].format(n=n), os.path.join(d, f'R{n}.pdf'), refresh))
            time.sleep(0.3)
    elif t == 'splash_index':
        idx = os.path.join(d, 'index.html')
        if not curl(src['url'], idx):
            print(f"  [{src['id']}] no se pudo leer el índice {src['url']}")
            return 0
        page = open(idx, encoding='utf-8', errors='ignore').read()
        files = sorted(set(re.findall(r'href="(ResultList_\d+\.pdf)"', page)), key=lambda x: int(re.findall(r'\d+', x)[0]))
        if src.get('pruebas'):  # solo las pruebas masculinas (menos descargas en directo)
            files = [f for f in files if int(re.findall(r'\d+', f)[0]) in src['pruebas']]
        base = src['url'].rsplit('/', 1)[0] + '/'
        for f in files:
            got += bool(get_pdf(base + f, os.path.join(d, f), refresh))
            time.sleep(0.3)
    elif t == 'fncv_actas':
        got = fetch_fncv(src, d, refresh)
    elif t == 'lsr_json':
        got = fetch_lsr_json(src, d)
    print(f"  [{src['id']}] {got} documentos")
    return got


def get_json(url, dest, tries=3, keep=True):
    """Descarga un JSON y comprueba que lo es (a veces el servidor devuelve otra cosa): si no, reintenta y, si sigue
    fallando, deja el último bueno que hubiera. Devuelve el JSON leído o None."""
    tmp = dest + '.new'
    for k in range(tries):
        if curl(url, tmp, timeout=60):
            try:
                data = json.load(open(tmp, encoding='utf-8-sig'))
                os.replace(tmp, dest)
                return data
            except ValueError:
                head = open(tmp, 'rb').read(80)
                print(f"  aviso: {url} no devolvió JSON ({os.path.getsize(tmp)} bytes: {head!r})")
                if head.lstrip().startswith(b'<'):  # página HTML (p. ej. control anti-bots): no se insiste
                    break
        time.sleep(2 * (k + 1))
    if os.path.exists(tmp):
        os.remove(tmp)
    if not keep:
        return None
    try:
        return json.load(open(dest, encoding='utf-8-sig'))
    except (OSError, ValueError):
        return None


def fetch_lsr_json(src, d):
    """Resultados en JSON de live.swimrankings.net (lo que usa natacion.app): url = https://live.swimrankings.net/meets/{id}/
    Baja la lista de pruebas, su estado, los deportistas y los resultados de las pruebas masculinas empezadas o terminadas."""
    base = src['url'].rstrip('/') + '/'
    ses = get_json(base + 'eventsBySession.json', os.path.join(d, 'eventsBySession.json'), keep=False)
    if not isinstance(ses, dict):
        print(f"  [{src['id']}] {base} no responde con datos: se mantiene lo último descargado")
        return 0
    ev = get_json(base + 'events.json', os.path.join(d, 'events.json'))
    get_json(base + 'athletes.json', os.path.join(d, 'athletes.json'))
    if not isinstance(ev, dict):
        print(f"  [{src['id']}] no se pudo leer la lista de pruebas de {base}")
        return 0
    estado = {str(e['id']): int(e.get('status') or 0) for s in ses.get('sessions', []) for e in s.get('events', [])}
    got = 0
    for k, e in ev.items():
        if not isinstance(e, dict) or str(e.get('gender')) != '1' or not e.get('distance') or estado.get(str(e.get('id')), 0) < 3:
            continue
        got += get_json(f"{base}results/{e['id']}.json", os.path.join(d, f"results_{e['id']}.json")) is not None
        time.sleep(0.2)
    return got


LSR_STROKE = {'1': 'FR', '2': 'BK', '3': 'BR', '4': 'FLY', '5': 'IM'}


def load_lsr_json(src, d):
    def rd(name, default):
        try:
            return json.load(open(os.path.join(d, name), encoding='utf-8-sig'))
        except (OSError, ValueError):
            return default
    ev = {str(e['id']): e for e in rd('events.json', {}).values() if isinstance(e, dict) and e.get('distance')}
    ath = {str(a['id']): a for a in rd('athletes.json', []) if isinstance(a, dict)}
    estado = {str(e['id']): (int(e.get('status') or 0), e.get('official'))
              for s in rd('eventsBySession.json', {}).get('sessions', []) for e in s.get('events', [])}
    out = []
    for f in glob.glob(os.path.join(d, 'results_*.json')):
        eid = f.rsplit('_', 1)[1][:-5]
        e = ev.get(eid)
        if not e or str(e.get('gender')) != '1':
            continue
        est, oficial = estado.get(eid, (0, None))
        parcial = est < 5 and not oficial  # prueba aún en marcha: faltan series por nadar
        m = re.match(r'(?:(\d) x )?(\d+)m$', e['distance'].strip())
        if not m or str(e.get('stroke')) not in LSR_STROKE:
            continue
        relay = bool(e.get('isrelay'))
        dist = (m.group(1) + 'x' if m.group(1) else '') + m.group(2)
        R = rd(os.path.basename(f), {})
        for r in (x for ag in R.get('agegroups', []) for x in ag.get('results', [])):
            st = str(r.get('swimtime') or '')
            if not re.fullmatch(TIME_RX, st) or not r.get('place') or int(r['place']) <= 0 or r.get('qualcode') in ('DSQ', 'DNS', 'DNF', 'DQ'):
                continue
            a = ath.get(str(r.get('athleteid')), {})
            club = r.get('clubname') or r.get('clubtext') or r.get('nametext') or ''
            if relay:
                name = club
            elif a.get('lastname'):
                name = f"{a['lastname']}, {a.get('firstname', '')}".strip(', ')
            else:
                name = r.get('nametext') or ''
            yy = str(r.get('agetext') or a.get('yob') or '')[-2:] or None
            out.append(dict(src=src['id'], kind=src['kind'], g='M', dist=dist, stroke=LSR_STROKE[str(e['stroke'])], relay=relay,
                            place=int(r['place']), name=name, yy=None if relay else yy, club_raw=club,
                            time=tsec(st), course='S', parcial=parcial))
    return out


def fncv_list(d):
    rows = []
    for t in CFG['fncv_seasons']:
        for pg in CFG['fncv_pages']:
            f = os.path.join(d, f'{pg}_{t}.html')
            if not os.path.exists(f) or os.path.getsize(f) == 0:
                curl(f'https://www.fncv.es/{pg}?t={t}', f)
            if not os.path.exists(f):
                continue
            s = open(f, encoding='utf-8', errors='ignore').read()
            for p in re.split(r'<li class="fncv-comp[ "]', s)[1:]:
                name = re.search(r'fncv-comp-nombre">\s*(.*?)\s*<', p, re.S)
                spans = re.findall(r'<span>([^<]*)</span>', p)
                docs = re.findall(r'href="(https://www.fncv.es/archivos[^"]+)"[^>]*>.*?<span>([^<]*)</span>', p, re.S)
                res = [u for u, tx in docs if tx.strip().lower().startswith('result')]
                nm = html.unescape(name.group(1).strip()) if name else '?'
                if not res:
                    continue
                if re.search(r'(?i)benjam|prebenj|alev[ií]n|relevos|social|universitario|m[aá]ster', nm) and \
                        not re.search(r'(?i)mayores|absoluto|junior', nm):
                    continue
                try:
                    dt = mdate(spans[0])
                except Exception:
                    continue
                rows.append(dict(name=nm, date=dt, datestr=spans[0] if spans else '', url=res[0]))
    w0, w1 = CFG['estimate_window']
    rows = [r for r in rows if w0 <= r['date'] <= w1]
    uniq = {}
    for r in rows:
        uniq[r['url']] = r
    return sorted(uniq.values(), key=lambda r: r['date'])


def fetch_fncv(src, d, refresh):
    rows = fncv_list(d)
    got = 0
    for i, r in enumerate(rows):
        fn = os.path.join(d, 'a_' + re.sub(r'[^A-Za-z0-9]+', '_', r['url'].rsplit('/', 1)[1])[:80])
        if not fn.endswith('.pdf'):
            fn += '.pdf'
        r['file'] = os.path.basename(fn)[:-4] + '.txt'
        got += bool(get_pdf(r['url'], fn, refresh))
        time.sleep(0.4)
    json.dump(rows, open(os.path.join(d, 'acts.json'), 'w'), ensure_ascii=False, indent=1)
    return got


MON = dict(ene=1, feb=2, mar=3, abr=4, may=5, jun=6, jul=7, ago=8, sep=9, oct=10, nov=11, dic=12)


def mdate(s):
    y = re.findall(r'(\d{4})', s)[-1]
    d, m = re.search(r'(\d{1,2}) de (\w{3})', s.lower()).groups()
    return int(y) * 10000 + MON[m] * 100 + int(d)


def buscar():
    f = os.path.join(DATA, 'lsr_home.html')
    os.makedirs(DATA, exist_ok=True)
    if not curl('https://live.swimrankings.net/', f):
        print('No se pudo leer live.swimrankings.net')
        return
    s = open(f, encoding='utf-8', errors='ignore').read()
    for r in re.findall(r'<tr[^>]*>(.*?)</tr>', s, re.S):
        t = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', r))).strip()
        href = re.findall(r'href="/(\d+)/"', r)
        if href and ('ESP' in t or '🇪🇸' in t):
            flag = '  <== COPA' if re.search(r'(?i)copa', t) else ''
            print(f"https://live.swimrankings.net/{href[0]}/  {t[:150]}{flag}")


# ------------------------------------------------------------------ carga y normalización
def to_scm(time_s, dist, stroke, course):
    if time_s is None:
        return None
    if course == 'L':
        k = (dist, stroke)
        if k not in CONV:
            return None
        return time_s - CONV[k]
    return time_s


def rows_from(swims, fed, src):
    out = []
    for s in swims:
        if s['g'] != 'M' or s['time'] is None or (s['dist'], s['stroke']) not in ORDER:
            continue
        c = club_of(s['club_raw'], fed)
        if not c:
            continue
        t = to_scm(s['time'], s['dist'], s['stroke'], s.get('course', 'S'))
        if t is None:
            continue
        out.append(dict(fed=FED_OF[c], club=c, ev=(s['dist'], s['stroke']), relay=s['relay'],
                        swimmer=c if s['relay'] else s['name'], yy=s['yy'], time=round(t, 2), src=src['id'],
                        kind=src['kind'], label=src['label'], **({'parcial': True} if s.get('parcial') else {})))
    return out


def load_2425(path):
    out, ev = [], None
    SK = {'LIBRE': 'FR', 'ESPALDA': 'BK', 'BRAZA': 'BR', 'MARIPOSA': 'FLY', 'ESTILOS': 'IM'}
    TRX = r'((?:\d{1,2}:)?\d{1,2}\.\d{2})'
    for line in open(path, encoding='utf-8', errors='ignore'):
        m = re.match(r'^\s+(4x)?(\d+)(?: m\.)? (LIBRE|ESPALDA|BRAZA|MARIPOSA|ESTILOS) MASCULINO', line)
        if m:
            ev = ((m.group(1) or '') + m.group(2), SK[m.group(3)], bool(m.group(1)))
            continue
        if not ev:
            continue
        if ev[2]:
            m = re.match(r'^\s*\d+\s+(.+?)\s{2,}(.+?)\s+' + TRX + r'\s+[\d.]+', line)
            if m:
                out.append(dict(g='M', dist=ev[0], stroke=ev[1], relay=True, name=m.group(2), yy=None,
                                club_raw=m.group(2), time=tsec(m.group(3)), course='S'))
        else:
            m = re.match(r'^\s*\d+\s+\d{6,}\s+(.+?)\s+(\d{4})\s+(.+?)\s+' + TRX + r'\s+[\d.]+', line)
            if m:
                out.append(dict(g='M', dist=ev[0], stroke=ev[1], relay=False, name=m.group(1), yy=m.group(2)[2:],
                                club_raw=m.group(3), time=tsec(m.group(4)), course='S'))
    return out


def load_source(src):
    d = os.path.join(DATA, src['id'])
    if src['type'] == 'rfen2425':
        f = os.path.join(d, 'doc.txt')
        return load_2425(f) if os.path.exists(f) else []
    if src['type'] == 'lsr_json':
        return load_lsr_json(src, d)
    if src['type'] == 'csv':
        # transcripción a mano (p. ej. de capturas de SplashMe): prueba;dist;stroke;relay;place;name;yy;code;club_raw;time
        import csv
        out = []
        for f in sorted(glob.glob(os.path.join(d, '*.csv'))):
            for r in csv.DictReader(open(f, encoding='utf-8'), delimiter=';'):
                out.append(dict(src=src['id'], kind=src['kind'], g='M', dist=r['dist'], stroke=r['stroke'], relay=r['relay'] == '1',
                                place=int(r['place']), name=r['name'], yy=r['yy'] or None, club_raw=r['club_raw'],
                                time=tsec(r['time']), course='S'))
        return out
    files = sorted(glob.glob(os.path.join(d, '*.txt')), key=lambda x: [int(n) if n.isdigit() else n for n in re.split(r'(\d+)', x)])
    sw = []
    for f in files:
        sw += parse_lines(open(f, encoding='utf-8', errors='ignore').read(), src['id'], src['kind'])
    return sw


# ------------------------------------------------------------------ puntuación
def pts_for_place(p, relay):
    if relay:
        return 0.0 if p > 32 else {1: 134, 2: 128, 3: 124}.get(p, 130 - 2 * p)
    return 0.0 if p > 64 else {1: 67, 2: 64, 3: 62}.get(p, 65 - p)


def share_points(p, n, relay):
    return sum(pts_for_place(q, relay) for q in range(p, p + n)) / n


def place_points(times_sorted, t, relay):
    better = sum(1 for x in times_sorted if x < t)
    ties = sum(1 for x in times_sorted if x == t)
    return share_points(better + 1, ties + 1, relay)


def top_per_club(entries, n):
    by = collections.defaultdict(list)
    for e in entries:
        by[e['club']].append(e)
    out = []
    for c, L in by.items():
        L.sort(key=lambda e: e['time'])
        seen = set()
        for e in L:
            if e['swimmer'] in seen:
                continue
            seen.add(e['swimmer'])
            out.append(e)
            if len(seen) == n:
                break
    return out


# ------------------------------------------------------------------ estimación Comunidad Valenciana
def skey(name, yy):
    return (norm(name.split(',')[0]), yy)


def fncv_meta(path):
    t = open(path, errors='ignore').read()
    top = t[:20000]
    pl = None
    for rx in [r'Piscina de (25|50) ?m', r'\bP(25|50)/', r'\b(25|50) ?mts?\.?', r'\b(25|50) ?m\b']:
        m = re.search(rx, top, re.I)
        if m:
            pl = m.group(1)
            break
    manual = bool(re.search(r'Crono Manual|C: Manual|Cr: Manual|CRONOMETRAJE:\s*\n+\s*MANUAL', t, re.I))
    return t, pl, manual


def cv_estimate(src, field, opt, cv_clubs):
    d = os.path.join(DATA, src['id'])
    acts = json.load(open(os.path.join(d, 'acts.json'), encoding='utf-8')) if os.path.exists(os.path.join(d, 'acts.json')) else []
    raw, rel = [], []
    for a in acts:
        f = os.path.join(d, a.get('file', ''))
        if not a.get('file') or not os.path.exists(f):
            continue
        t, pl, manual = fncv_meta(f)
        for s in parse_lines(t, src['id'], 'result'):
            if s['g'] != 'M' or s['time'] is None:
                continue
            c = club_of(s['club_raw'], 'CV')
            if not c or c not in cv_clubs:
                continue
            k = (s['dist'], s['stroke'])
            tt = s['time']
            if s['relay']:
                if k in REL:
                    rel.append(dict(club=c, ev=k, time=round(tt - (CONV[k] if pl == '50' else 0), 2), meet=a['name'], date=a['date']))
                continue
            if k not in IND or (pl == '50' and k not in CONV):
                continue
            if pl == '50':
                tt -= CONV[k]
            if manual and opt.manual:
                tt += 0.29 if s['dist'] == '50' else 0.19
            try:
                yy = int(s['yy'])
            except Exception:
                continue
            raw.append(dict(club=c, ev=k, name=s['name'], yy=yy, time=round(tt, 2), meet=a['name'], date=a['date']))
    sw_club, last = {}, {}
    for s in sorted(raw, key=lambda s: s['date']):
        k = skey(s['name'], s['yy'])
        prev = sw_club.get(k, (None, ''))[1]
        sw_club[k] = (s['club'], s['name'] if len(s['name']) >= len(prev) else prev)
        last[k] = s['date']
    best = {}
    for s in raw:
        k = skey(s['name'], s['yy'])
        if sw_club[k][0] != s['club'] or 14 <= s['yy'] < 30 or last[k] < opt.activos_desde:
            continue
        b = best.get((k, s['ev']))
        if b is None or s['time'] < b['time']:
            best[(k, s['ev'])] = s

    def best_relay(pool_sw, ev):
        legs = LEG[ev]
        if ev[1] == 'FR':
            ts = sorted((best[(k, legs[0])]['time'], k) for k in pool_sw if (k, legs[0]) in best)
            return (round(sum(t for t, _ in ts[:4]), 2), [k for _, k in ts[:4]]) if len(ts) >= 4 else (None, None)
        tops = [sorted((best[(k, lg)]['time'], k) for k in pool_sw if (k, lg) in best)[:6] for lg in legs]
        bv, bc = None, None
        for combo in itertools.product(*tops):
            ks = [k for _, k in combo]
            if len(set(ks)) == 4:
                v = sum(t for t, _ in combo)
                if bv is None or v < bv:
                    bv, bc = v, ks
        return (round(bv, 2), bc) if bv is not None else (None, None)

    out = []
    for club in cv_clubs:
        sws = {k for k, v in sw_club.items() if v[0] == club and not (14 <= k[1] < 30) and last[k] >= opt.activos_desde}
        cand = sorted(((place_points(field[ev], s['time'], False), s['time'], k, ev) for (k, ev), s in best.items() if k in sws),
                      key=lambda x: (-x[0], x[1]))
        sel, young, per_ev, per_sw = set(), set(), collections.Counter(), collections.Counter()
        for v, t, k, ev in cand:
            if v <= 0:
                break
            if per_ev[ev] >= 2 or per_sw[k] >= 4:
                continue
            if k not in sel and (len(sel) >= 14 or (k[1] in (12, 13) and len(young) >= 3)):
                continue
            sel.add(k)
            if k[1] in (12, 13):
                young.add(k)
            per_ev[ev] += 1
            per_sw[k] += 1
            s = best[(k, ev)]
            out.append(dict(fed='CV', club=club, ev=ev, relay=False, swimmer=sw_club[k][1], yy=f'{k[1]:02d}', time=t,
                            src=src['id'], kind='estimate', label='Estimación: mejor marca en ' + s['meet']))
        relpool = set(sel)
        if len(relpool) < 14:
            rest = sorted(((best[(k, ('100', 'FR'))]['time'] if (k, ('100', 'FR')) in best else 999), k) for k in sws if k not in relpool)
            relpool |= {k for _, k in rest[:14 - len(relpool)]}
        for ev in REL:
            est, legs = best_relay(relpool, ev)
            rec = [r for r in rel if r['club'] == club and r['ev'] == ev]
            recb = min(rec, key=lambda r: r['time']) if rec else None
            cands = []
            if opt.relevos == 'oficial':
                if recb:
                    cands.append((recb['time'], 'Estimación: mejor relevo oficial en ' + recb['meet']))
                elif est is not None:
                    cands.append((est, 'Estimación: suma de marcas individuales'))
            else:
                if est is not None:
                    cands.append((round(est - 3 * TAKEOVER[ev], 2), 'Estimación: suma individual - relevos'))
                if recb:
                    cands.append((recb['time'], 'Estimación: mejor relevo oficial en ' + recb['meet']))
            if cands:
                t, how = min(cands)
                out.append(dict(fed='CV', club=club, ev=ev, relay=True, swimmer=club, yy=None, time=t, src=src['id'],
                                kind='estimate', label=how))
    return out


# ------------------------------------------------------------------ cálculo
KIND_ORDER = {'result': 0, 'entry': 1, 'estimate': 2}


def build_pool(opt):
    excluded = set(CFG.get('exclude_clubs', [])) - set(opt.incluir)
    clubs = [c for c, f, _ in CLUBS_M if c not in excluded]
    cur = collections.defaultdict(lambda: collections.defaultdict(list))  # fed -> kind -> rows
    prox = []
    est_src = None
    for src in CFG['sources']:
        if not src.get('enabled'):
            continue
        if src['kind'] == 'estimate':
            est_src = src
            continue
        sw = load_source(src)
        if src['kind'] == 'proxy':
            for fed in CFG['proxy_feds']:
                prox.append((src, rows_from(sw, fed, src)))
        else:
            cur[src['fed']][src['kind']] += rows_from(sw, src['fed'], src)
    status = {}

    def choose(fed, rows_by_kind):
        """por club y prueba: resultado si existe; si no (y no --estricto) la base (inscritos o estimación)."""
        R = rows_by_kind.get('result', [])
        base_kind = 'entry' if rows_by_kind.get('entry') else ('estimate' if rows_by_kind.get('estimate') else None)
        B = rows_by_kind.get(base_kind, []) if base_kind else []
        r_ev = collections.defaultdict(list)
        for r in R:
            r_ev[(r['club'], r['ev'], r['relay'])].append(r)
        ev_done = {(r['ev'], r['relay']) for r in R}
        out = [r for L in r_ev.values() for r in L]
        for b in B:
            key = (b['club'], b['ev'], b['relay'])
            if key in r_ev:
                continue
            if opt.estricto and (b['ev'], b['relay']) in ev_done:
                continue
            out.append(b)
        status[fed] = dict(result=sorted({evname(e) for e, _ in ev_done}, key=lambda x: x), base=base_kind,
                           n_result_events=len(ev_done))
        return out

    pool = []
    for fed in sorted(set(FED_OF.values())):
        if fed == 'CV':
            continue
        if cur.get(fed):
            pool += choose(fed, cur[fed])
        else:
            have = set()
            labels = []
            for src, rows in prox:
                new = [r for r in rows if r['fed'] == fed and r['club'] not in have]
                if new:
                    labels.append(src['id'])
                pool += new
                have |= {r['club'] for r in new}
            status[fed] = dict(result=[], base='proxy ' + '+'.join(labels) if labels else 'sin datos', n_result_events=0)
    # Comunidad Valenciana: resultados > inscritos > estimación
    cvk = cur.get('CV', {})
    if not cvk.get('entry') and est_src:
        field = {}
        for ev in IND + REL:
            rel = ev in REL
            E = top_per_club([p for p in pool if p['ev'] == ev and p['relay'] == rel], 1 if rel else 2)
            field[ev] = sorted(e['time'] for e in E)
        cv_clubs = [c for c in clubs if FED_OF[c] == 'CV']
        cvk = dict(cvk)
        cvk['estimate'] = cv_estimate(est_src, field, opt, cv_clubs)
    pool += choose('CV', cvk) if cvk else []
    pool = [p for p in pool if p['club'] in clubs]
    return pool, clubs, status


def score(pool, clubs):
    club_pts = collections.Counter({c: 0.0 for c in clubs})
    detail = collections.defaultdict(list)
    for ev in ORDER:
        rel = ev in REL
        E = sorted(top_per_club([p for p in pool if p['ev'] == ev and p['relay'] == rel], 1 if rel else 2), key=lambda e: e['time'])
        i = 0
        while i < len(E):
            j = i
            while j < len(E) and E[j]['time'] == E[i]['time']:
                j += 1
            pts = share_points(i + 1, j - i, rel)
            for e in E[i:j]:
                e = dict(e, place=i + 1, pts=pts, n=len(E))
                club_pts[e['club']] += pts
                detail[e['club']].append(e)
            i = j
    ranking = sorted(clubs, key=lambda c: (-club_pts[c], c))
    return ranking, club_pts, detail


def kind_label(rows):
    ks = collections.Counter(r['kind'] for r in rows)
    if not ks:
        return 'sin datos'
    names = dict(result='resultados', entry='inscritos', estimate='estimación', proxy='ref. temporadas anteriores')
    return ' + '.join(f'{names[k]}' for k, _ in ks.most_common())


def rank(opt):
    pool, clubs, status = build_pool(opt)
    ranking, pts, detail = score(pool, clubs)
    focus = opt.club or CFG['focus_club']
    os.makedirs(os.path.join(OUT, 'historial'), exist_ok=True)
    stamp = time.strftime('%Y-%m-%d %H:%M')
    pos = ranking.index(focus) + 1
    L = [f'# Copa de España 2ª División 2026-27 — clasificación masculina ({stamp})\n',
         f'Opciones: relevos={opt.relevos}, activos_desde={opt.activos_desde or "-"}, manual={"sí" if opt.manual else "no"}, '
         f'estricto={"sí" if opt.estricto else "no"}\n',
         f'**{focus}: {pos}º con {pts[focus]:.1f} puntos.** 6º (último ascenso): {ranking[5]} {pts[ranking[5]]:.1f} · '
         f'7º: {ranking[6]} {pts[ranking[6]]:.1f}\n', '## Estado de los datos por federación\n',
         '| Federación | Pruebas con resultados | Resto de pruebas |', '|---|---|---|']
    for fed in sorted(status):
        st = status[fed]
        L.append(f"| {FEDN[fed]} | {st['n_result_events']}/23 | {st['base'] or '-'} |")
    L += ['', '## Clasificación\n', '| # | Club | Fed. | Puntos | Datos |', '|---|---|---|---|---|']
    for i, c in enumerate(ranking, 1):
        b = '**' if c == focus else ''
        L.append(f'| {i} | {b}{c}{b} | {FEDN[FED_OF[c]]} | {b}{pts[c]:.1f}{b} | {kind_label(detail[c])} |')
    L += ['', f'## Detalle de {focus}\n', '| Prueba | Nadador | Año | Tiempo (25 m) | Puesto | Puntos | Origen |', '|---|---|---|---|---|---|---|']
    by = collections.defaultdict(list)
    for e in detail[focus]:
        by[e['ev']].append(e)
    done_pts = 0.0
    for ev in ORDER:
        for e in sorted(by.get(ev, []), key=lambda e: e['time']):
            if e['kind'] == 'result':
                done_pts += e['pts']
            L.append(f"| {evname(ev)} | {'Relevo' if e['relay'] else e['swimmer']} | {e['yy'] or ''} | {fmt(e['time'])} | "
                     f"{e['place']}º/{e['n']} | {e['pts']:.1f} | {e['kind']}: {e['label']} |")
        if ev not in by:
            L.append(f'| {evname(ev)} | — | | | | 0 | sin nadador/marca |')
    L.append(f'\nPuntos ya conseguidos con resultados reales: {done_pts:.1f} · resto: {pts[focus] - done_pts:.1f}\n')
    md = '\n'.join(L)
    open(os.path.join(OUT, 'clasificacion.md'), 'w', encoding='utf-8').write(md)
    snap = dict(stamp=stamp, ranking=[(c, pts[c]) for c in ranking], status=status,
                focus=dict(club=focus, pos=pos, pts=pts[focus], done=done_pts))
    prevf = os.path.join(OUT, 'ultimo.json')
    prev = json.load(open(prevf, encoding='utf-8')) if os.path.exists(prevf) else None
    json.dump(snap, open(prevf, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump(snap, open(os.path.join(OUT, 'historial', time.strftime('%Y%m%d_%H%M%S') + '.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    json.dump({c: detail[c] for c in ranking}, open(os.path.join(OUT, 'detalle.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=0, default=str)
    # salida por pantalla
    print(f'== {stamp}  {focus}: {pos}º, {pts[focus]:.1f} pts (reales {done_pts:.1f})')
    if prev and prev['focus']['club'] == focus:
        print(f"   desde {prev['stamp']}: puesto {prev['focus']['pos']}º -> {pos}º, puntos {prev['focus']['pts']:.1f} -> {pts[focus]:.1f} "
              f"({pts[focus] - prev['focus']['pts']:+.1f})")
    for i, c in enumerate(ranking[:10], 1):
        mark = ' <==' if c == focus else ('   --- línea de ascenso ---' if i == 6 else '')
        print(f'{i:3d}. {c:32s} {FED_OF[c]:4s} {pts[c]:8.1f}{mark}')
    if pos > 10:
        print(f'{pos:3d}. {focus:32s} {FED_OF[focus]:4s} {pts[focus]:8.1f} <==')
    print('Estado:', ', '.join(f"{f} {s['n_result_events']}/23 res. ({s['base']})" for f, s in sorted(status.items())))
    print('Informe:', os.path.join(OUT, 'clasificacion.md'))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('cmd', choices=['buscar', 'fetch', 'rank', 'live'])
    ap.add_argument('--solo', nargs='*', default=None, help='IDs de sources.json a descargar')
    ap.add_argument('--refresh', action='store_true', help='volver a descargar aunque ya exista')
    ap.add_argument('--relevos', choices=['oficial', 'min'], default='oficial')
    ap.add_argument('--activos-desde', type=int, default=0, dest='activos_desde')
    ap.add_argument('--sin-manual', action='store_false', dest='manual')
    ap.add_argument('--incluir', nargs='*', default=[], help='clubes excluidos por defecto a incluir (p.ej. "CN Xirivella")')
    ap.add_argument('--estricto', action='store_true', help='prueba con resultados: no rellenar con inscritos los clubes sin fila (DSQ/baja)')
    ap.add_argument('--club', default=None)
    opt = ap.parse_args()
    if opt.cmd == 'buscar':
        return buscar()
    if opt.cmd in ('fetch', 'live'):
        for src in CFG['sources']:
            if not src.get('enabled'):
                continue
            if opt.solo is not None and src['id'] not in opt.solo:
                continue
            if opt.cmd == 'live' and opt.solo is None and not src.get('live'):
                continue
            fetch_source(src, opt.refresh)
    if opt.cmd in ('rank', 'live'):
        rank(opt)


if __name__ == '__main__':
    main()
