"""Parser for Splash Meet Manager PDF text (pdftotext -layout) result and entry lists,
plus club normalisation for the Copa de España 2ª División 2026-27 (men)."""
import re, unicodedata

STROKES = {
    'libre': 'FR', 'lliure': 'FR', 'espalda': 'BK', 'esquena': 'BK', 'braza': 'BR', 'braça': 'BR',
    'braca': 'BR', 'mariposa': 'FLY', 'papallona': 'FLY', 'estilos': 'IM', 'estils': 'IM',
}

# Copa program (men): individual + relays, used to validate events
MEN_EVENTS = [
    ('200', 'FR', False), ('50', 'BK', False), ('200', 'FLY', False), ('100', 'BR', False),
    ('1500', 'FR', False), ('4x100', 'FR', True), ('400', 'IM', False), ('50', 'FLY', False),
    ('200', 'BR', False), ('100', 'BK', False), ('4x200', 'FR', True), ('4x50', 'FR', True),
    ('800', 'FR', False), ('100', 'IM', False), ('200', 'BK', False), ('100', 'FR', False),
    ('4x50', 'IM', True), ('50', 'FR', False), ('200', 'IM', False), ('50', 'BR', False),
    ('100', 'FLY', False), ('400', 'FR', False), ('4x100', 'IM', True),
]


def norm(s):
    s = unicodedata.normalize('NFKD', s)
    s = ''.join(c for c in s if not unicodedata.combining(c))
    s = s.lower().replace('·', '.')
    s = re.sub(r'[^a-z0-9 ]+', ' ', s)
    return re.sub(r'\s+', ' ', s).strip()


# (canonical name, federation, regex on normalised club text). Order matters: specific first.
CLUBS_M = [
    # Andalucía
    ('CN Churriana', 'AND', r'churriana'),
    ('C. Náutico Sevilla', 'AND', r'nautico (de )?sevilla|cn sevilla'),
    ('CN Axarquía', 'AND', r'axarquia'),
    # Aragón
    ('Stadium Casablanca', 'ARA', r'casablanca'),
    ('CN Zoiti 89', 'ARA', r'zoiti'),
    ('Stadium Venecia', 'ARA', r'venecia'),
    # Canarias
    ('CN Las Palmas', 'CAN', r'las palmas'),
    ('CN Agaete', 'CAN', r'agaete'),
    ('CD Herbania', 'CAN', r'herbania'),
    ('CN Metropole', 'CAN', r'metropole'),
    ('AD Santa Cruz', 'CAN', r'santa cruz'),
    ('CD Teneteide', 'CAN', r'teneteide'),
    # Castilla y León
    ('CN Máster León', 'CYL', r'master leon'),
    ('CD Acuático León', 'CYL', r'acuatico leon'),
    ('CN León', 'CYL', r'(^|cn |c n |club natacion )leon\b'),
    ('CN Bierzo Ponferrada', 'CYL', r'bierzo'),
    ('CN Parquesol', 'CYL', r'parquesol'),
    ('CDN Zamora', 'CYL', r'c ?d ?n zamora|^zamora|cdn zamora'),
    ('CN Castilla Burgos', 'CYL', r'castilla ?burgos'),
    ('CDF Acuático Soriano', 'CYL', r'soriano'),
    ('CD Casino de la Unión', 'CYL', r'casino (de la )?union'),
    ('CN Río Adaja', 'CYL', r'adaja'),
    ('CN Palencia', 'CYL', r'palencia'),
    ('CN Acuático Salamanca', 'CYL', r'salamanca'),
    ('CN Ciudad de Ávila', 'CYL', r'avila'),
    ('CN Riavall', 'CYL', r'riavall'),
    # Cataluña
    ('CE Inef Lleida', 'CAT', r'inef'),
    ('CN Atlètic-Barceloneta', 'CAT', r'barceloneta'),
    ('CN Granollers', 'CAT', r'granollers'),
    ('CN Sant Boi', 'CAT', r'sant boi'),
    ('CN Sant Feliu', 'CAT', r'sant feliu'),
    ('CN Vallirana', 'CAT', r'vallirana|villarana'),
    ('GEiEG', 'CAT', r'geieg|g e i e g|gimnastic de girona|grup excursionista'),
    ('CN Calella', 'CAT', r'calella'),
    # Comunidad Valenciana
    ('Tenis Elche', 'CV', r'tenis elche'),
    ('CN Delfín', 'CV', r'(^| )delfin( |$)'),
    ('CN San Vicente', 'CV', r'san vicente|sant vicent'),
    ('Castalia Castellón (Cst-Cst)', 'CV', r'cst|castalia'),
    ('CN Xirivella', 'CV', r'xirivella'),
    ('CN Villena', 'CV', r'villena'),
    ('CN Xàtiva', 'CV', r'xativa'),
    ('CN Vila-Real', 'CV', r'^(c n |cn |club natacion )?vila ?real'),
    ('CN Vinaròs', 'CV', r'vinaros|vinaroz'),
    ('C. Valenciano Natación', 'CV', r'valenciano|^c v n$|^cvn$'),
    # Galicia
    ('C. Marina Ferrol', 'GAL', r'marina'),
    ('CN Ferrol', 'GAL', r'ferrol'),
    ('CN Coruña', 'GAL', r'coruna'),
    ('CN Pabellón Ourense', 'GAL', r'pabellon|ourense'),
    ('C. Fluvial de Lugo', 'GAL', r'fluvial|fluvlugo'),
    ('CN Ponteareas', 'GAL', r'ponteareas'),
    ('CN Rías Baixas', 'GAL', r'rias baixas|rbaixas'),
    ('CDN Cidade de Santiago', 'GAL', r'santiago|cidsanti'),
    ('RCN de Vigo', 'GAL', r'vigo'),
    ('CN Galaico', 'GAL', r'galaico'),
    ('CN Redondela', 'GAL', r'redondela'),
    ('C. del Mar San Amaro', 'GAL', r'del mar|delmar|san amaro'),
    # Madrid
    ('CN Leganés', 'MAD', r'leganes'),
    ('CD El Valle', 'MAD', r'el valle'),
    ('CN Alcobendas', 'MAD', r'alcobendas'),
    ('Safa Madrid', 'MAD', r'safa'),
    ('CN Colegio Mirasur', 'MAD', r'mirasur'),
    ('CN San Blas', 'MAD', r'san blas'),
    # País Vasco / Navarra
    ('Tolosaldea Usabal IKT', 'PVN', r'tolosaldea'),
    ('CN Menditxo', 'PVN', r'menditxo'),
    ('Izarraitz IE', 'PVN', r'izarraitz'),
    ('CN Judizmendi', 'PVN', r'judizmendi'),
    ('CN Santurtzi', 'PVN', r'santurtzi'),
    ('SDCR Anaitasuna', 'PVN', r'anaitasuna'),
    # Murcia / Castilla-La Mancha
    ('CN Cartagonova-Cartagena', 'MUR', r'cartagonova|cartagena'),
    ('CN San Javier Mar Menor', 'MUR', r'san javier'),
    ('CN Albacete', 'MUR', r'albacete'),
    ('CN Cuenca', 'MUR', r'cuenca'),
]
_CLUB_RX = [(c, f, re.compile(rx)) for c, f, rx in CLUBS_M]


def club_of(text, fed=None):
    """Map a club string to a canonical 2ª men's club (optionally restricted to a federation)."""
    n = norm(text)
    for c, f, rx in _CLUB_RX:
        if fed and f != fed:
            continue
        if rx.search(n):
            return c
    return None


TIME_RX = r'(?:\d{1,2}:)?\d{1,2}[.,]\d{2}'


def tsec(t):
    t = t.replace(',', '.')
    if ':' in t:
        m, s = t.split(':')
        return int(m) * 60 + float(s)
    return float(t)


def fmt(sec):
    if sec is None:
        return '-'
    m = int(sec // 60)
    s = sec - 60 * m
    return f'{m}:{s:05.2f}' if m else f'{s:.2f}'


EV_RX = re.compile(r'^\s*(?:Prueba|Prova|Event)\s+(\d+)\s*,?\s+(Masc\.|Fem\.|Mixto|Mixte)[,]?\s+(4\s*x\s*)?(\d+)\s*m\s+([A-Za-zçÇ]+)', re.I)


def parse_event_header(line):
    m = EV_RX.search(line)
    if not m:
        return None
    g = 'M' if m.group(2).lower().startswith('masc') else ('F' if m.group(2).lower().startswith('fem') else 'X')
    relay = bool(m.group(3))
    dist = ('4x' if relay else '') + m.group(4)
    stroke = STROKES.get(norm(m.group(5)).split()[0]) if norm(m.group(5)) else None
    return (g, dist, stroke, relay)


IND_RX = re.compile(r'^\s*(?P<place>\d+)\.?\s+(?P<name>[^\d,]+,[^\d]*?)\s*(?P<yy>\d{1,2})\s+(?P<club>.+?)\s*(?P<time>' + TIME_RX + r'|\bNT\b)(?:\s*(?P<course>[SL])\b)?(?P<rest>.*)$')
IND_NOTIME_RX = re.compile(r'^\s*(?P<place>\d+)\.?\s+(?P<name>[^\d,]+,[^\d]*?)\s*(?P<yy>\d{1,2})\s+(?P<club>\S.*?)\s*$')
REL_RX = re.compile(r'^\s*(?P<place>\d+)\.?\s+(?P<text>[^,]+?)\s+(?P<time>' + TIME_RX + r'|\bNT\b)(?:\s*(?P<course>[SL])\b)?(?P<rest>.*)$')
# relevo empatado: Splash no repite el puesto («1. C.N. Alcobendas 14 ... 3:24.03» y debajo «C.N. Leganes 14 ... 3:24.03»)
REL_NOPLACE_RX = re.compile(r'^\s+(?P<text>[^\d\s,][^,]*?)\s+(?P<time>' + TIME_RX + r')(?:\s*(?P<course>[SL])\b)?(?P<rest>.*)$')
# fila de nadador sin puesto delante (pdftotext dejó el puesto en la línea anterior, o empate sin puesto)
NOPLACE_RX = re.compile(r'^\s+[^\d\s,][^\d,]*,[^\d]*?\s*\d{2}\s+[^\d\s].*?\s' + TIME_RX)   # «…, Gonzalo05  C.N. Leganes»: año pegado al nombre
IND2_RX = re.compile(r'^\s*(?P<place>\d+)\.?\s+(?P<name>[^\d,]+?)\s+(?P<yy>\d{2})\s+(?P<club>\S.*?)\s+(?P<time>' + TIME_RX + r')(?:\s*(?P<course>[SL])\b)?(?P<rest>.*)$')


WRAPNAME_RX = re.compile(r'^\s*(?:(?P<place>\d+)\.\s+)?(?P<name>[^\d\s,][^\d,]*,[^\d]*?)\s*$')
WRAPNAME2_RX = re.compile(r'^\s*(?:(?P<place>\d+)\.\s+)?(?P<sur>[^\d\s,][^\d,]*),\s*(?P<yy>\d{2})\s*$')
WRAPREST2_RX = re.compile(r'^\s+(?P<first>[^\d\s][^\d]*?)\s{2,}(?P<rest>[^\d\s].*?\s(?:' + TIME_RX + r')(?:\s.*)?)$')
WRAPREST_RX = re.compile(r'^\s+\d{2}\s+[^\d\s].*?\s(?:' + TIME_RX + r')(?:\s|$)')


def commaname(n):
    w = n.split()
    k = 0
    while k < len(w) and w[k].upper() == w[k]:
        k += 1
    if k == 0 or k == len(w):
        return n
    return ' '.join(w[:k]) + ', ' + ' '.join(w[k:])


TIME_ONLY_RX = re.compile(r'^\s*(?P<time>' + TIME_RX + r')(?:\s*(?P<course>[SL])\b)?')


def pond(m, t):
    """Listados FNCV: '1:58.82 50m 1:55.32' -> usar la marca ponderada (ya convertida a 25 m)."""
    mm = re.match(r'\s*50m\s+(' + TIME_RX + r')', m.group('rest') or '')
    if not mm:
        # Listas de salida de Splash: '2:05.05  2:01.55  50m' (marca de inscripción y la misma convertida a 25 m)
        mm = re.match(r'\s*(' + TIME_RX + r')\s+(?:25|50)m\s*$', m.group('rest') or '')
    return tsec(mm.group(1)) if (mm and t is not None) else t


def parse_lines(text, source, kind):
    """kind: 'result' or 'entry'. Returns list of dict swims (men+women) with event key."""
    out = []
    ev = None
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        h = parse_event_header(line)
        if h:
            ev = h
            i += 1
            continue
        if ev is None or ev[2] is None:
            i += 1
            continue
        g, dist, stroke, relay = ev
        if relay:
            m = REL_RX.match(line)
            if not m and kind == 'result' and out and out[-1]['relay'] and out[-1]['time'] is not None \
                    and (out[-1]['g'], out[-1]['dist'], out[-1]['stroke']) == (g, dist, stroke):
                m0 = REL_NOPLACE_RX.match(line)
                # solo si es un empate de verdad: misma marca que el relevo de encima
                nd = re.fullmatch(r'(\d+)x(\d+)', dist)
                tot_m = int(nd.group(1)) * int(nd.group(2)) if nd else 0
                if m0 and not re.search(r'Splash|Página|Registered|DSQ|DNS|BAJA', line) and tsec(m0.group('time')) == out[-1]['time'] \
                        and tsec(m0.group('time')) >= 0.35 * tot_m:   # marca posible de relevo (no una tabla de puntos)
                    m = REL_RX.match(f"{out[-1]['place']}. " + line.strip())
            if m and not re.search(r'\d{2}/\d{2}/\d{4}\s*-\s*\d', line[:40]):
                txt = m.group('text')
                if ',' not in txt and not re.search(r'Splash|Página|Registered', line):
                    out.append(dict(src=source, kind=kind, g=g, dist=dist, stroke=stroke, relay=True,
                                    place=int(m.group('place')), name=txt.strip(), yy=None,
                                    club_raw=txt.strip(), time=None if m.group('time') == 'NT' else pond(m, tsec(m.group('time'))),
                                    course=m.group('course') or 'S'))
        else:
            # nombre largo: Splash lo deja solo en una línea y el año, el club y la marca van en la siguiente
            # («3. LOPEZ RAMIREZ, Angel Francisco» / «09   C.D. El Valle   1:50.98   62,00»)
            mw = WRAPNAME_RX.match(line)
            if mw and i + 1 < len(lines) and WRAPREST_RX.match(lines[i + 1]):
                place = mw.group('place')
                if not place and kind == 'result' and out and not out[-1]['relay'] \
                        and (out[-1]['g'], out[-1]['dist'], out[-1]['stroke']) == (g, dist, stroke):
                    place = str(out[-1]['place'])   # empate: Splash no repite el puesto
                if place:
                    i += 1
                    line = f"{place}. {mw.group('name').strip()} " + lines[i].strip()
            # otra variante (FEGAN): «1. AMOR DA SILVA E PINHO SARREIRA,21» / «T.   GALAICO   4:32.87   35,00»
            mw2 = WRAPNAME2_RX.match(line)
            m2b = WRAPREST2_RX.match(lines[i + 1]) if (mw2 and i + 1 < len(lines)) else None
            if m2b:
                place = mw2.group('place')
                if not place and kind == 'result' and out and not out[-1]['relay'] \
                        and (out[-1]['g'], out[-1]['dist'], out[-1]['stroke']) == (g, dist, stroke):
                    place = str(out[-1]['place'])
                if place:
                    i += 1
                    line = f"{place}. {mw2.group('sur').strip()}, {m2b.group('first').strip()} {mw2.group('yy')} {m2b.group('rest').strip()}"
            mp = re.match(r'^\s*(\d+)\.\s*$', line)
            if mp and i + 1 < len(lines) and NOPLACE_RX.match(lines[i + 1]):
                i += 1
                line = f'{mp.group(1)}. ' + lines[i].strip()
            elif (kind == 'result' and NOPLACE_RX.match(line) and out and not out[-1]['relay']
                  and (out[-1]['g'], out[-1]['dist'], out[-1]['stroke']) == (g, dist, stroke)
                  and not re.match(r'\s*(DSQ|DNS|DNF|BAJA|EXH|NT)\b', line)):
                # empate: Splash no repite el puesto
                line = f"{out[-1]['place']}. " + line.strip()
            m = IND_RX.match(line)
            if m and 'Splash' not in line:
                out.append(dict(src=source, kind=kind, g=g, dist=dist, stroke=stroke, relay=False,
                                place=int(m.group('place')), name=m.group('name').strip(), yy=m.group('yy'),
                                club_raw=m.group('club').strip(), time=None if m.group('time') == 'NT' else pond(m, tsec(m.group('time'))),
                                course=m.group('course') or 'S'))
            elif IND2_RX.match(line) and 'Splash' not in line:
                m = IND2_RX.match(line)
                out.append(dict(src=source, kind=kind, g=g, dist=dist, stroke=stroke, relay=False,
                                place=int(m.group('place')), name=commaname(m.group('name').strip()), yy=m.group('yy'),
                                club_raw=m.group('club').strip(), time=tsec(m.group('time')),
                                course=m.group('course') or 'S'))
            else:
                m2 = IND_NOTIME_RX.match(line)
                if m2 and i + 1 < len(lines):
                    t2 = TIME_ONLY_RX.match(lines[i + 1])
                    if t2:
                        out.append(dict(src=source, kind=kind, g=g, dist=dist, stroke=stroke, relay=False,
                                        place=int(m2.group('place')), name=m2.group('name').strip(), yy=m2.group('yy'),
                                        club_raw=m2.group('club').strip(), time=tsec(t2.group('time')),
                                        course=t2.group('course') or 'S'))
                        i += 2
                        continue
        i += 1
    return out
