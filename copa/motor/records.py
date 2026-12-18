"""Lee la hoja de récords del club (xlsx) y escribe copa/motor/records.json:
récords masculinos en piscina de 25 m de las categorías de los nadadores del equipo, y los récords absolutos de relevos (25 m)."""
import json, re, sys, openpyxl
XLSX, OUT = sys.argv[1], sys.argv[2]
CATS = sys.argv[3].split(',')  # p. ej. '15 años,16 años,17 años,Absoluto'
EV = {'libres': 'FR', 'mariposa': 'FLY', 'espalda': 'BK', 'braza': 'BR', 'estilos': 'IM'}
TRX = r'(\d{1,2}(?:[.:/]\d{2}){1,2})'

def tsec(s):
    p = [int(x) for x in re.split(r'[.:/]', s)]
    return round(p[0] * 60 + p[1] + p[2] / 100, 2) if len(p) == 3 else round(p[0] + p[1] / 100, 2)

def parse(cell):
    s = re.sub(r'\s+', ' ', str(cell)).strip()
    m = re.match(r'^(?P<n>.+?)\s+' + TRX + r'\s*(?P<k>[ME])?\s+(?P<f>\d{1,2}/\d{1,2}/\d{4}|\d{4})$', s)
    if not m:
        raise ValueError(s)
    return dict(nombre=m.group('n').strip(), t=tsec(m.group(2)), manual=m.group('k') == 'M', fecha=m.group('f'))

wb = openpyxl.load_workbook(XLSX, data_only=True)
ws = wb['Masc Piscina25']
rows = list(ws.iter_rows(values_only=True))
hi = next(i for i, r in enumerate(rows) if any(str(v).strip() == 'Absoluto' for v in r if v))
col = {re.sub(r'\s+', ' ', str(v)).strip(): j for j, v in enumerate(rows[hi]) if v}
ind = {}
for r in rows[hi + 1:]:
    if not r[1]:
        continue
    m = re.match(r'(\d+)\s+(\w+)', str(r[1]).strip())
    ev = m.group(1) + EV[m.group(2).lower()]
    for c in CATS:
        if r[col[c]]:
            ind.setdefault(ev, {})[c] = parse(r[col[c]])
rel = {}
ws = wb['Relevos Masc']
for r in ws.iter_rows(values_only=True):
    v = [x for x in r if x is not None]
    if len(v) >= 2 and str(v[0]).strip().lower().startswith('4x'):
        m = re.match(r'4x(\d+)\s+(\w+)', str(v[0]).strip())
        ev = '4x' + m.group(1) + EV[m.group(2).lower()]
        if ev in rel:  # la segunda tabla es la de 50 m
            continue
        d = parse(v[1])
        rel[ev] = dict(nombres=[x.strip() for x in d.pop('nombre').split('-')], **d)
out = dict(_info='Récords del CN Castalia Castellón, masculino, piscina de 25 m (hoja de récords del club, diciembre de 2026). '
                 'Solo las categorías de los nadadores del equipo de la Copa (edad = 2026 - año de nacimiento) y los relevos absolutos.',
           categorias=CATS, individual=ind, relevos=rel)
open(OUT, 'w', encoding='utf-8').write(json.dumps(out, indent=1, ensure_ascii=False) + '\n')
print(len(ind), 'pruebas,', sum(len(v) for v in ind.values()), 'récords;', len(rel), 'relevos')
