#!/usr/bin/env python3
"""Genera copa/datos.json para la web https://n4ch0p0.github.io/copa/ (Copa de España 2ª División, Castalia masculino).

  python3 copa/motor/build_web.py base   # en local, con todas las fuentes descargadas: rehace motor/base_pool.json y datos.json
  python3 copa/motor/build_web.py live   # descarga solo lo que está en directo (y lo detecta en live.swimrankings.net) y rehace datos.json
  python3 copa/motor/build_web.py congelar   # Copa terminada: descarga por última vez y guarda todo en motor/final_pool.json

`base` necesita antes `python3 copa/motor/copa/copa.py fetch`. `live` solo necesita lo que hay en git (lo usa GitHub Actions).
Si existe motor/final_pool.json, `live` ya no descarga nada: rehace datos.json con los resultados congelados (así una web que
deje de responder al robot no puede volver a poner marcas de inscripción en lugar de resultados).
En datos.json los nadadores de otros clubes van sin nombre (solo club y tiempo); los de Castalia, con nombre.
"""
import collections, datetime, hashlib, html, json, os, re, sys, types, unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'copa'))
import copa as C  # noqa: E402
from splash import tsec, norm  # noqa: E402

WEB = json.load(open(os.path.join(HERE, 'web.json'), encoding='utf-8'))
CAST = json.load(open(os.path.join(HERE, 'castalia.json'), encoding='utf-8'))
BASE = os.path.join(HERE, 'base_pool.json')
FINAL = os.path.join(HERE, 'final_pool.json')
_rf = os.path.join(HERE, 'records.json')
REC = json.load(open(_rf, encoding='utf-8')) if os.path.exists(_rf) else {'individual': {}, 'relevos': {}}
ANYO = 2026  # año de la Copa: categoría de récords del club = ANYO - año de nacimiento (13-17 años; 18 o más, absoluto)


def record(ek, year, nombre):
    """Récord del club (25 m) de la categoría del nadador y, si no es absoluto, también el absoluto."""
    edad = ANYO - year
    cat = f'{edad} años' if edad <= 17 else 'Absoluto'
    tabla = REC['individual'].get(ek, {})
    def one(c):
        r = tabla.get(c)
        return dict(r, cat=c, tuyo=norm(r['nombre']) == norm(nombre.split(' (')[0])) if r else None
    return one(cat), (one('Absoluto') if cat != 'Absoluto' else None)
OUTF = os.path.join(os.path.dirname(HERE), 'datos.json')
FOCUS = C.CFG['focus_club']
OPT = types.SimpleNamespace(relevos='oficial', activos_desde=0, manual=True, incluir=[], estricto=False, club=None)
STROKE = {'Libre': 'FR', 'Espalda': 'BK', 'Braza': 'BR', 'Mariposa': 'FLY', 'Estilos': 'IM'}
TRX = r'(?:\d{1,2}:)?\d{1,2}\.\d{2}'
KIND = dict(result='R', entry='I', estimate='E', proxy='T')


def now():
    try:
        from zoneinfo import ZoneInfo
        return datetime.datetime.now(ZoneInfo('Europe/Madrid'))
    except Exception:
        return datetime.datetime.utcnow() + datetime.timedelta(hours=1)


def evk(ev):
    return f'{ev[0]}{ev[1]}'


def anon(row):
    """Quita el nombre de los nadadores que no son de Castalia (se mantiene un identificador para no contarlos dos veces)."""
    r = {k: row.get(k) for k in ('fed', 'club', 'ev', 'relay', 'time', 'kind', 'src', 'label')}
    r['ev'] = list(row['ev'])
    if row['club'] == FOCUS or row['relay']:
        r['swimmer'] = row['swimmer']
        r['yy'] = row.get('yy')
    else:
        r['swimmer'] = 'x' + hashlib.sha1(f"{row['club']}|{row['swimmer']}|{row.get('yy')}".encode()).hexdigest()[:10]
    return r


# ------------------------------------------------------------------ programa FNCV (series y horario)
def doc_txt(key):
    d = os.path.join(C.DATA, 'web')
    os.makedirs(d, exist_ok=True)
    return C.get_pdf(WEB[key], os.path.join(d, key + '.pdf'), refresh=False)


def parse_horario(txt):
    out = {}
    for line in open(txt, encoding='utf-8', errors='ignore'):
        m = re.match(r'\s*(\d{1,2}:\d{2})\s+(\d+)\.\s', line)
        if m:
            out[int(m.group(2))] = m.group(1)
    return out


def parse_series(txt):
    events, sess, ev, heat = [], None, None, None
    for line in open(txt, encoding='utf-8', errors='ignore'):
        m = re.match(r'\s*(\d) - .*?Sesi[oó]n\s+(\d{2}/\d{2}/\d{4}) - (\d{1,2}:\d{2})', line)
        if m:
            sess = dict(n=int(m.group(1)), fecha=m.group(2), hora=m.group(3))
            continue
        m = re.match(r'\s*Prueba (\d+)\s+(Masc|Fem)\.,\s*(4 x )?(\d+)m\s+(Libre|Espalda|Braza|Mariposa|Estilos)', line)
        if m:
            ev = None
            if m.group(2) == 'Masc':
                d = ('4x' if m.group(3) else '') + m.group(4)
                ev = dict(prueba=int(m.group(1)), ev=(d, STROKE[m.group(5)]), relay=bool(m.group(3)), sesion=sess, series=[])
                events.append(ev)
            continue
        if ev is None:
            continue
        m = re.match(r'\s*Serie (\d+) de (\d+)', line)
        if m:
            heat = dict(n=int(m.group(1)), de=int(m.group(2)), calles=[])
            ev['series'].append(heat)
            continue
        if heat is None or 'Splash' in line or 'Página' in line:
            continue
        if ev['relay']:
            m = re.match(r'\s*(\d)\s+(\S.*?)\s+(' + TRX + r'|NT)(?:\s+(25m|50m))?\s+_', line)
            if m:
                heat['calles'].append(dict(calle=int(m.group(1)), club=re.sub(r'\s{2,}.*', '', m.group(2)).strip(),
                                           t=None if m.group(3) == 'NT' else tsec(m.group(3)), piscina=m.group(4)))
        else:
            m = re.match(r'\s*(\d)\s+(\S[^\d]*?,[^\d]*?)\s+(\d{2})\s+(\S.*?)\s+(' + TRX + r'|NT)(?:\s+(25m|50m))?\s+_', line)
            if m:
                heat['calles'].append(dict(calle=int(m.group(1)), nombre=m.group(2).strip(), yy=m.group(3), club=m.group(4).strip(),
                                           t=None if m.group(5) == 'NT' else tsec(m.group(5)), piscina=m.group(6)))
    return events


# ------------------------------------------------------------------ pool nacional
def build_base():
    pool, clubs, status = C.build_pool(OPT)
    rows = [anon(r) for r in pool]
    json.dump(dict(generado=now().isoformat(timespec='minutes'), clubs=clubs, status=status, rows=rows),
              open(BASE, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print(f'base_pool.json: {len(rows)} filas')


def discover_live():
    """Busca en live.swimrankings.net las fases de la Copa que se están nadando (o ya nadadas) y las asocia a su federación."""
    found = {}
    f = os.path.join(C.DATA, 'lsr_home.html')
    os.makedirs(C.DATA, exist_ok=True)
    if not C.curl('https://live.swimrankings.net/', f):
        return found
    s = open(f, encoding='utf-8', errors='ignore').read()
    for r in re.findall(r'<tr[^>]*>(.*?)</tr>', s, re.S):
        t = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', r))).strip()
        href = re.findall(r'href="/(\d+)/"', r)
        if not href or not ('ESP' in t or '🇪🇸' in t):
            continue
        low = t.lower()
        if 'copa' not in low or not re.search(r'2ª|2a |segunda|divisi', low) or 'dec 2026' not in low:
            continue
        for fed, rx in WEB['live_detect'].items():
            if re.search(rx, low) and fed not in found:
                found[fed] = f'https://live.swimrankings.net/{href[0]}/'
    return found


def nkey(x):
    """Clave sin acentos ni signos (igual que normTxt de app.js)."""
    x = ''.join(ch for ch in unicodedata.normalize('NFD', str(x or '')) if not unicodedata.combining(ch)).upper()
    return re.sub(r'[^A-Z0-9]+', ' ', x).strip()


def cv_live_cfg(progs):
    """Lo que necesita app.js para leer desde el navegador los resultados de nuestra fase en natacion.app
    (desde GitHub la API devuelve un control anti-bots; desde el navegador de quien mira la web, como natacion.app, sí va)."""
    src = next((s for s in C.CFG['sources'] if s['fed'] == 'CV' and s.get('live') and s.get('type') == 'lsr_json'
                and s.get('enabled') and 'PENDIENTE' not in s.get('url', '')), None)
    if not src:
        return None
    clubes = {}
    for p in progs:
        for h in p['series']:
            for c in h['calles']:
                club = C.club_of(c['club'], 'CV')
                if club:
                    clubes[nkey(re.sub(r'\s+\d+$', '', c['club']))] = club
    return dict(api=src['url'].rstrip('/') + '/', web=src.get('web') or src['url'], clubes=clubes,
                esperados={f'{evk(ev)}|{club}': n for (club, ev, rel), n in esperados(progs).items()},
                castalia={nkey(v['apellidos']): dict(id=k.lower().replace('ñ', 'n'), yy=v['yy'], nombre=v['nombre'])
                          for k, v in CAST['nadadores'].items()})


def esperados(progs, fed='CV'):
    """Cuántos nadadores (o relevos) tiene cada club en cada prueba según el listado de series."""
    n = collections.Counter()
    for p in progs:
        for h in p['series']:
            for c in h['calles']:
                club = C.club_of(c['club'], fed)
                if club:
                    n[(club, tuple(p['ev']), p['relay'])] += 1
    return n


# pruebas ya terminadas en cada federación (las rellena live_pool): ahí un club sin resultado (descalificado, baja...) no puntúa
TERMINADAS = collections.defaultdict(set)


def terminadas(R):
    """(ev, relay) de las pruebas con resultados que ya han acabado: ninguna fila «parcial» (natacion.app marca las pruebas
    en marcha) y, además, ya hay resultados de una prueba posterior del programa o de todas las pruebas (las listas de
    Splash no dicen si la prueba ha acabado, pero el orden de pruebas es obligatorio)."""
    con = {(tuple(r['ev']), r['relay']) for r in R}
    par = {(tuple(r['ev']), r['relay']) for r in R if r.get('parcial')}
    idx = {ev: i for i, ev in enumerate(C.ORDER)}
    con = {k for k in con if k[0] in idx}
    if not con:
        return set()
    last = max(idx[k[0]] for k in con)
    todas = len({k[0] for k in con}) == len(C.ORDER)
    return {k for k in con if k not in par and (idx[k[0]] < last or todas)}


def live_pool(base, n_series=None):
    TERMINADAS.clear()
    rows = [dict(r, ev=tuple(r['ev'])) for r in base['rows']]
    status = {k: dict(v) for k, v in base['status'].items()}
    found = discover_live()
    live = {}
    for src in C.CFG['sources']:
        if not src.get('live'):
            continue
        url = src.get('url', '')
        if 'PENDIENTE' in url or not src.get('enabled'):
            if src['fed'] in found and src['kind'] == 'result':
                src = dict(src, url=found[src['fed']], enabled=True)
            else:
                continue
        try:  # si una fuente falla, las demás se siguen actualizando
            C.fetch_source(src)
            res = C.rows_from(C.load_source(src), src['fed'], src)
        except Exception as ex:
            print(f"  [{src['id']}] fallo al leer la fuente: {type(ex).__name__}: {ex}")
            continue
        if res:
            live.setdefault(src['fed'], []).extend(res)
            live_url = src.get('web') or src['url']
            status.setdefault(src['fed'], {})['live_url'] = live_url
    for fed, R in live.items():
        # prueba aún en marcha: el resultado de un club solo entra cuando han nadado todos sus inscritos en ella
        # (si no, se perdería la estimación de los que faltan); al terminar la prueba entra todo
        n_base = collections.Counter((r['club'], r['ev'], r['relay']) for r in rows if r['fed'] == fed and r['kind'] != 'result')
        if fed == 'CV' and n_series:
            n_base = n_series
        n_live = collections.Counter((r['club'], tuple(r['ev']), r['relay']) for r in R)
        fin = terminadas(R)
        TERMINADAS[fed] |= fin
        R = [r for r in R if not r.get('parcial') or n_live[(r['club'], tuple(r['ev']), r['relay'])] >= n_base[(r['club'], tuple(r['ev']), r['relay'])]]
        if not R:
            continue
        R = [anon(r) for r in R]
        for r in R:
            r['ev'] = tuple(r['ev'])
        keyed = {(r['club'], r['ev'], r['relay']) for r in R}
        done = {(r['ev'], r['relay']) for r in R}
        was_proxy = str(status.get(fed, {}).get('base', '')).startswith('proxy')
        keep = []
        for r in rows:
            if r['fed'] != fed:
                keep.append(r)
            elif not was_proxy and (r['club'], r['ev'], r['relay']) not in keyed and r['kind'] != 'result' \
                    and (r['ev'], r['relay']) not in fin:
                keep.append(r)   # aún no ha nadado: se queda su marca de inscripción
        rows = keep + R
        st = status.setdefault(fed, {})
        st['result'] = sorted({C.evname(e) for e, _ in done})
        st['n_result_events'] = len(done)
        if was_proxy:
            st['base'] = 'sin datos'
    return rows, base['clubs'], status, found


# ------------------------------------------------------------------ datos de la web
ALI = CAST.get('alineacion', {})


def ev_tuple(ek):
    m = re.match(r'(4x)?(\d+)([A-Z]+)$', ek)
    return ((m.group(1) or '') + m.group(2), m.group(3))


def apply_lineup(pool):
    """Cambia en el pool de Castalia a los que causan baja por los que entran (con su mejor marca), salvo que ya haya resultado."""
    out = list(pool)
    for cb in ALI.get('cambios', []):
        ev = ev_tuple(cb['ev'])
        baja, alta = CAST['nadadores'][cb['baja']], CAST['nadadores'][cb['alta']]
        mine = [r for r in out if r['club'] == FOCUS and tuple(r['ev']) == ev and not r['relay']]
        if any(r['kind'] == 'result' for r in mine) or (ev, False) in TERMINADAS['CV']:
            continue
        out = [r for r in out if not (r in mine and norm(r['swimmer'].split(',')[0]) == norm(baja['apellidos']))]
        if any(norm(r['swimmer'].split(',')[0]) == norm(alta['apellidos']) for r in mine):
            continue
        b = alta['best'].get(cb['ev'])
        if b:
            out.append(dict(fed='CV', club=FOCUS, ev=ev, relay=False, time=b['t'], kind='estimate', src='alineacion',
                            label='Alineación Castalia: mejor marca del que entra', swimmer=f"{alta['apellidos']}, {alta['nombre'].split()[0]}",
                            yy=alta['yy']))
    return out


def fill_nt(pool, progs):
    """Nadadores de Castalia inscritos sin marca (NT) en el listado de series: nadan igual, así que se estiman con su
    mejor marca (si la tienen), salvo que ya haya resultado de Castalia en esa prueba."""
    key2nick = {(norm(v['apellidos']), v['yy']): k for k, v in CAST['nadadores'].items()}
    out = list(pool)
    for p in progs:
        if p['relay']:
            continue
        ev = tuple(p['ev'])
        if (ev, False) in TERMINADAS['CV']:
            continue
        for h in p['series']:
            for c in h['calles']:
                if 'Cst-Cst' not in c['club'] or c['t'] is not None:
                    continue
                nick = key2nick.get((norm(c['nombre'].split(',')[0]), c['yy']))
                if not nick:
                    continue
                info = CAST['nadadores'][nick]
                mine = [r for r in out if r['club'] == FOCUS and tuple(r['ev']) == ev and not r['relay']]
                if any(r['kind'] == 'result' for r in mine) or \
                        any(norm(r['swimmer'].split(',')[0]) == norm(info['apellidos']) for r in mine):
                    continue
                b = info['best'].get(evk(ev))
                if b:
                    out.append(dict(fed='CV', club=FOCUS, ev=ev, relay=False, time=b['t'], kind='estimate', src='sin_marca',
                                    label='Castalia: inscrito sin marca (NT), se usa su mejor marca',
                                    swimmer=f"{info['apellidos']}, {info['nombre'].split()[0]}", yy=info['yy']))
    return out


def mejor(best, insc25):
    """La marca de inscripción también es oficial: si es mejor que la que teníamos, manda ella."""
    if insc25 and (not best or insc25 < best['t'] - 0.004):
        return dict(t=insc25, tipo='real', fuente='marca de inscripción (listado FNCV)')
    return best


def congelar(pool, clubs, status, found, progs, hor):
    """Guarda en final_pool.json lo leído por última vez (los nadadores de otros clubes ya van sin nombre, como en
    base_pool.json; del programa se quita el año de nacimiento de los que no son de Castalia, como en datos.json)."""
    n = {f: st.get('n_result_events', 0) for f, st in status.items()}
    print(f'pruebas con resultados por federación: {n}')
    prog = [dict(p, ev=list(p['ev']), series=[dict(h, calles=[c if 'Cst-Cst' in c['club'] else {k: v for k, v in c.items() if k != 'yy'}
                                                              for c in h['calles']]) for h in p['series']]) for p in progs]
    json.dump(dict(generado=now().isoformat(timespec='seconds'), clubs=clubs, status=status, found=found,
                   terminadas=sorted([f, list(ev), rel] for f, S in TERMINADAS.items() for ev, rel in S),
                   programa=prog, horario=hor, rows=[dict(r, ev=list(r['ev'])) for r in pool]),
              open(FINAL, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print(f'final_pool.json: {len(pool)} filas')


def cargar_final():
    F = json.load(open(FINAL, encoding='utf-8'))
    TERMINADAS.clear()
    for f, ev, rel in F['terminadas']:
        TERMINADAS[f].add((tuple(ev), rel))
    progs = [dict(p, ev=tuple(p['ev'])) for p in F['programa']]
    hor = {int(k): v for k, v in F['horario'].items()}
    pool = [dict(r, ev=tuple(r['ev'])) for r in F['rows']]
    return F['generado'], pool, F['clubs'], F['status'], F['found'], progs, hor


def main(mode):
    if mode == 'base':
        build_base()
    if mode == 'live' and os.path.exists(FINAL):
        mode = 'final'
    generado = now().isoformat(timespec='seconds')
    if mode == 'final':
        generado, pool, clubs, status, found, progs, hor = cargar_final()
    else:
        base = json.load(open(BASE, encoding='utf-8'))
        # programa y series (de la FNCV): se leen antes de puntuar por los inscritos de Castalia sin marca
        ser_txt, hor_txt = doc_txt('series_url'), doc_txt('horario_url')
        hor = parse_horario(hor_txt) if hor_txt else {}
        progs = parse_series(ser_txt) if ser_txt else []
    if mode in ('live', 'congelar'):
        pool, clubs, status, found = live_pool(base, esperados(progs))
        if mode == 'congelar':
            congelar(pool, clubs, status, found, progs, hor)
            generado, pool, clubs, status, found, progs, hor = cargar_final()
            mode = 'final'
    elif mode != 'final':
        pool = [dict(r, ev=tuple(r['ev'])) for r in base['rows']]
        clubs, status, found = base['clubs'], base['status'], {}
    pool = apply_lineup(fill_nt(pool, progs))
    ranking, pts, detail = C.score(pool, clubs)
    real = {c: sum(e['pts'] for e in detail[c] if e['kind'] == 'result') for c in clubs}
    kinds = {c: collections.Counter(e['kind'] for e in detail[c]) for c in clubs}

    # campo nacional por prueba (sin Castalia): lo que puntúa (2 por club, 1 relevo)
    campo = {}
    for ev in C.ORDER:
        rel = ev in C.REL
        E = C.top_per_club([p for p in pool if p['ev'] == ev and p['relay'] == rel and p['club'] != FOCUS], 1 if rel else 2)
        campo[evk(ev)] = sorted([[round(e['time'], 2), e['club'], C.FED_OF[e['club']], KIND[e['kind']]] for e in E])

    # programa y series
    programa = []
    for p in progs:
        programa.append(dict(prueba=p['prueba'], ev=evk(p['ev']), nombre=C.evname(p['ev']), relevo=p['relay'],
                             sesion=p['sesion']['n'] if p['sesion'] else None, fecha=p['sesion']['fecha'] if p['sesion'] else None,
                             hora=hor.get(p['prueba']), series=[dict(n=h['n'], de=h['de'], calles=[
                                 {k: v for k, v in c.items() if k != 'yy'} for c in h['calles']]) for h in p['series']]))

    # nadadores de Castalia
    key2nick = {(norm(v['apellidos']), v['yy']): k for k, v in CAST['nadadores'].items()}
    det = collections.defaultdict(list)
    for e in detail[FOCUS]:
        det[(evk(e['ev']), e['relay'])].append(e)
    nad = {}
    for p in progs:
        for h in p['series']:
            for c in h['calles']:
                if p['relay'] or 'Cst-Cst' not in c['club']:
                    continue
                nick = key2nick.get((norm(c['nombre'].split(',')[0]), c['yy']))
                if not nick:
                    continue
                sust = next((cb for cb in ALI.get('cambios', []) if cb['prueba'] == p['prueba'] and cb['baja'] == nick), None)
                if sust:
                    nick = sust['alta']
                info = CAST['nadadores'][nick]
                yy = int(c['yy'])
                if sust:
                    yy = int(info['yy'])
                year = 1900 + yy if yy > 30 else 2000 + yy
                cat = 'ABS' if year <= 2006 else ('SUB20' if year <= 2008 else f'J{year}')
                s = nad.setdefault(nick, dict(id=nick.lower().replace('ñ', 'n'), nombre=info['nombre'], acta=None,
                                              categoria=cat, pruebas=[]))
                if not sust:
                    s['acta'] = s['acta'] or c['nombre']
                ek = evk(p['ev'])
                ape = info['apellidos'] if sust else c['nombre'].split(',')[0]
                mine = [e for e in det.get((ek, False), []) if norm(e['swimmer'].split(',')[0]) == norm(ape)]
                res = [e for e in mine if e['kind'] == 'result']
                ent = [e for e in mine if e['kind'] == 'entry']
                if sust:
                    insc, pisc, insc25 = None, None, None
                else:
                    insc, pisc = c['t'], c['piscina']
                    insc25 = round(ent[0]['time'], 2) if ent else (round(c['t'] - C.CONV.get(p['ev'], 0), 2) if c['t'] and c['piscina'] == '50m' else c['t'])
                rec, rec_abs = record(ek, year, info['nombre'])
                s['pruebas'].append(dict(
                    record=rec, record_abs=rec_abs,
                    prueba=p['prueba'], ev=ek, serie=h['n'], series=h['de'], calle=c['calle'], insc=insc, insc_piscina=pisc, insc25=insc25,
                    mejor=mejor(info['best'].get(ek), insc25), minima=CAST['minimas'].get(cat, {}).get(ek),
                    sustituye=dict(nombre=CAST['nadadores'][sust['baja']]['nombre'], insc=c['t'], insc_piscina=c['piscina'],
                                   sesion=sust['sesion']) if sust else None,
                    resultado=dict(t=res[0]['time'], puesto=res[0]['place'], pts=res[0]['pts']) if res else None))
    relevos = []
    for p in progs:
        if not p['relay']:
            continue
        for h in p['series']:
            for c in h['calles']:
                if 'Cst-Cst' in c['club']:
                    res = [e for e in det.get((evk(p['ev']), True), []) if e['kind'] == 'result']
                    comp = [dict(nombre=CAST['nadadores'][n]['nombre'], estilo=e) for n, e in ALI.get('relevos', {}).get(evk(p['ev']), [])]
                    rr = REC['relevos'].get(evk(p['ev']))
                    relevos.append(dict(record=dict(rr, cat='Absoluto') if rr else None, prueba=p['prueba'], ev=evk(p['ev']), serie=h['n'], series=h['de'], calle=c['calle'], componentes=comp,
                                        insc=round(c['t'], 2) if c['t'] else None, minima=CAST['minimas_relevos']['ABS'].get(evk(p['ev'])),
                                        resultado=dict(t=res[0]['time'], puesto=res[0]['place'], pts=res[0]['pts']) if res else None))

    def nice(sw):
        n = key2nick.get((norm(sw.split(',')[0]), next((v['yy'] for v in CAST['nadadores'].values()
                                                         if norm(v['apellidos']) == norm(sw.split(',')[0])), None)))
        return CAST['nadadores'][n]['nombre'] if n else sw.split(',')[0].title()
    castalia = [dict(ev=evk(e['ev']), nombre=C.evname(e['ev']), relevo=e['relay'], nadador=None if e['relay'] else nice(e['swimmer']),
                     t=round(e['time'], 2), puesto=e['place'], pts=e['pts'], tipo=e['kind']) for ev in C.ORDER
                for e in sorted(detail[FOCUS], key=lambda x: x['time']) if e['ev'] == ev]
    feds = []
    for fed, cal in WEB['calendario'].items():
        st = status.get(fed, {})
        feds.append(dict(fed=fed, nombre=C.FEDN[fed], fechas=cal['fechas'], lugar=cal.get('lugar', ''), nota=cal.get('nota', ''),
                         con_resultados=st.get('n_result_events', 0), base=st.get('base'), directo=st.get('live_url') or found.get(fed),
                         oficial=cal.get('oficial', []), oficial_nota=cal.get('oficial_nota', '')))
    out = dict(
        generado=generado, modo=mode, final=mode == 'final', club=FOCUS,
        ranking=[dict(club=c, fed=C.FED_OF[c], pts=round(pts[c], 1), reales=round(real[c], 1),
                      datos={k: v for k, v in kinds[c].items()}) for c in ranking],
        federaciones=feds, castalia=castalia, campo=campo,
        eventos={evk(ev): C.evname(ev) for ev in C.ORDER}, orden=[evk(ev) for ev in C.ORDER], relevos_ev=[evk(ev) for ev in C.REL],
        programa=programa, nadadores=sorted(nad.values(), key=lambda s: s['nombre']), relevos=relevos,
        categorias=CAST['categorias'], minimas_fuente=CAST['minimas_fuente'], minimas_url=CAST['minimas_url'],
        fuentes=dict(series=WEB['series_url'], horario=WEB['horario_url'], inscritos=WEB['inscritos_url']),
        cv_live=None if mode == 'final' else cv_live_cfg(progs))
    json.dump(out, open(OUTF, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    pos = ranking.index(FOCUS) + 1
    print(f'datos.json ({mode}): Castalia {pos}º con {pts[FOCUS]:.1f} (reales {real[FOCUS]:.1f}); nadadores {len(nad)}, relevos {len(relevos)}; '
          f'directo detectado: {found or "-"}')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'live')
