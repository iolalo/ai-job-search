"""Construye el Networking CRM desde el export completo de LinkedIn.

Fuentes (dentro de <export_dir>): Connections.csv + Jobs/Job Applications*.csv
+ Jobs/Saved Jobs.csv + messages.csv

LinkedIn queda 100% manual (ver vault AI-Job-Search.md): esto solo lee un export estatico.

Uso CLI:  python tools/build_networking_crm.py
  -> escribe documents/linkedin/networking-crm.{md,json}

Importable:  build_records(export_dir) -> dict  |  render_md(data) -> str
Este modulo es el nucleo compartido con el microservicio del server.
"""
import csv, io, os, re, collections, datetime, json

ME = 'alejandro perez'

RECR = re.compile(r'recruit|talent|selecci|rrhh|recursos humanos|\bpeople\b|hrbp|'
                  r'human resources|headhunt|adquisici|sourcer|reclut|capital humano|'
                  r'gesti.n humana|empleos|marca empleadora', re.I)
IT = re.compile(r'\bIT\b|tech|technical|\bsap\b|developer|software|sistemas|\bti\b', re.I)
DATA = re.compile(r'business intelligence|\bB\.?I\.?\b|power ?bi|data analyst|data engineer|'
                  r'analytics|machine learning|analista de datos|inteligencia de negocio|'
                  r'data & analytics|data scientist|analista funcional', re.I)
LEAD = re.compile(r'head|\blead\b|gerent|director|jefe|chief|manager|coordinad|founder|'
                  r'\bceo\b|\bcto\b|vicepres', re.I)
PRIOR = {'gma consultores', 'sms', 'dicsys'}
# Empleador actual de Ale: no son objetivos de networking para irse.
CURRENT_EMPLOYER = re.compile(r'\b(del pilar|el pilar|bai logistica|bai log)\b', re.I)

# Deben coincidir EXACTO con las opciones del multi-select "Señales" en Notion.
SIG_LABELS = {'prior': '\U0001f525 proceso previo',
              'applied': '\U0001f4ee me postulé a la empresa',
              'saved': '\U0001f516 vacante guardada',
              'messaged': '\U0001f4ac ya intercambiamos mensajes'}


def norm(s):
    return re.sub(r'\s+', ' ', (s or '').strip().lower())


def deacc(s):
    return (s.replace('á', 'a').replace('é', 'e').replace('í', 'i')
             .replace('ó', 'o').replace('ú', 'u').replace('ñ', 'n').replace('ü', 'u'))


def stripname(s):
    s = norm(s)
    s = re.sub(r'[~\U0001F000-\U0001FAFF☀-➿]', '', s)
    s = re.sub(r'\b(lic|mg|mgtr|ing|dr|dra|sr|sra|prof|cp)\b\.?', '', s)
    s = re.sub(r'\(.*?\)', '', s)
    s = re.sub(r'[^\w\sà-ÿ]', '', s)
    return deacc(re.sub(r'\s+', ' ', s).strip())


def conorm(s):
    s = deacc(norm(s))
    s = re.sub(r'[.,|]', ' ', s)
    s = re.sub(r'\b(sas|s a s|s a|s r l|srl|inc|argentina|arg|latam|sudamerica|'
               r'group|grupo|co|ltda|ltd|holding|holdings)\b', ' ', s)
    return re.sub(r'\s+', ' ', s).strip()


def pdate(s):
    try:
        return datetime.datetime.strptime(s.strip(), '%d %b %Y')
    except Exception:
        return None


def tier(score):
    return 'A' if score >= 45 else 'B' if score >= 30 else 'C' if score >= 17 else 'D'


def _read_csv(path):
    if not os.path.exists(path):
        return []
    return list(csv.DictReader(open(path, encoding='utf-8')))


def build_records(export_dir):
    """Parsea el export y devuelve el dict que consume el sync a Notion."""
    def p(*a):
        return os.path.join(export_dir, *a)

    raw = open(p('Connections.csv'), encoding='utf-8').read().splitlines()
    start = next(i for i, l in enumerate(raw) if l.startswith('First Name,'))
    conn = list(csv.DictReader(io.StringIO('\n'.join(raw[start:]))))

    ja = _read_csv(p('Jobs', 'Job Applications.csv')) + _read_csv(p('Jobs', 'Job Applications_1.csv'))
    sj = _read_csv(p('Jobs', 'Saved Jobs.csv'))
    msgs = _read_csv(p('messages.csv'))

    applied = collections.Counter(conorm(r['Company Name']) for r in ja if r.get('Company Name'))
    saved = set(conorm(r['Company Name']) for r in sj if r.get('Company Name'))

    partners = set()
    for r in msgs:
        for f in (r.get('FROM'), r.get('TO')):
            n = stripname(f or '')
            if n and n != deacc(ME) and 'linkedin member' not in n:
                partners.add(n)
    msg_from = collections.Counter(stripname(r.get('FROM') or '') for r in msgs)

    rec = []
    for c in conn:
        pos = c['Position'] or ''
        comp = c['Company'] or ''
        if CURRENT_EMPLOYER.search(comp):
            continue
        cn = conorm(comp)
        full = stripname(c['First Name'] + ' ' + c['Last Name'])
        d = pdate(c['Connected On'])
        recent_h2 = bool(d and d >= datetime.datetime(2026, 5, 1))
        recent_2026 = bool(d and d.year == 2026)
        is_recr = bool(RECR.search(pos))
        is_data = bool(DATA.search(pos))
        is_it = bool(IT.search(pos)) or bool(IT.search(comp))
        is_lead = bool(LEAD.search(pos))
        ah = applied.get(cn, 0) if cn else 0
        sh = bool(cn) and cn in saved
        messaged = full in partners
        mymsgs = msg_from.get(full, 0)
        prior = bool(cn) and any(x in cn for x in PRIOR)

        score = 0
        why = []
        if prior:
            score += 32
            why.append('proceso/charla previa')
        if ah:
            score += 20
            why.append('te postulaste a esta empresa (%dx)' % ah)
        elif sh:
            score += 13
            why.append('vacante guardada ahi')
        if is_recr and (is_it or is_data):
            score += 26
            why.append('recruiting IT/Data')
        elif is_recr and is_lead:
            score += 15
            why.append('recruiting senior')
        elif is_recr:
            score += 11
            why.append('recruiting general')
        if (ah or sh) and is_recr:
            score += 8
            why.append('recruiter en empresa que ya te interesa')
        if is_data and not is_recr:
            score += 19 if is_lead else 15
            why.append('lead BI/Data' if is_lead else 'par BI/Data (posible referido)')
        if messaged:
            score += 9
            why.append('ya intercambiaron mensajes' + (' (%d suyos)' % mymsgs if mymsgs > 1 else ''))
        if recent_h2:
            score += 7
            why.append('conexion reciente (2026 H2)')
        elif recent_2026:
            score += 4
            why.append('conexion 2026')

        if not (is_recr or is_data or (is_lead and is_it) or ah or sh or prior):
            continue
        score = min(score, 100)
        sigs = []
        if prior:
            sigs.append(SIG_LABELS['prior'])
        if ah:
            sigs.append(SIG_LABELS['applied'])
        elif sh:
            sigs.append(SIG_LABELS['saved'])
        if messaged:
            sigs.append(SIG_LABELS['messaged'])
        rec.append(dict(
            contacto=(c['First Name'] + ' ' + c['Last Name']).strip(),
            linkedin=c['URL'], email=c['Email Address'] or '',
            grupo=tier(score), score=score,
            empresa=comp, rol=pos, senales=sigs,
            postulaciones_empresa=ah, mensajes_intercambiados=mymsgs,
            conectado_el=c['Connected On'], motivo='; '.join(why),
            _prior=prior, _applied=bool(ah), _saved=sh, _messaged=messaged,
        ))

    rec.sort(key=lambda r: -r['score'])
    counts = dict(collections.Counter(r['grupo'] for r in rec))
    all_urls = sorted({c['URL'].strip() for c in conn if c.get('URL', '').strip()})
    return {'generated': str(datetime.date.today()),
            'source': os.path.basename(os.path.abspath(export_dir)),
            'total_conexiones': len(conn), 'counts': counts,
            'records': rec, 'all_connection_urls': all_urls}


def render_md(data):
    rec = data['records']
    n_rel = len(rec)
    L = ['---', 'type: crm', 'updated: %s' % data['generated'],
         'source: %s (Connections + Job Applications + messages + Saved Jobs)' % data['source'],
         'tags: [job-search, networking]', '---', '',
         '# Networking CRM — Busqueda laboral BI', '',
         'De %d conexiones de LinkedIn, **%d son relevantes** para la busqueda actual '
         '(Power BI / BI Developer / Data Analyst; AR·UY·CL remoto o hibrido). '
         'Generado del export completo, no solo de `Connections.csv`.' % (data['total_conexiones'], n_rel), '',
         '**Score** (prioridad estrategica, no probabilidad de contratacion): proceso/charla previa +32 · '
         'te postulaste a esa empresa +20 · recruiting IT-Data +26 · recruiter donde ya aplicaste +8 · '
         'par/lead BI-Data para referido +15/19 · ya se escribieron +9 · conexion reciente +7.', '',
         'Señales: \U0001f525 proceso o charla previa · \U0001f4ee te postulaste a esa empresa · '
         '\U0001f516 vacante guardada ahi · \U0001f4ac ya intercambiaron mensajes en LinkedIn', '',
         '> **Recorda:** LinkedIn queda 100% manual (ver [[AI-Job-Search]]). Nada de scraping ni '
         'mensajeria automatica.', '',
         '> **Seguimiento en Notion:** los grupos A/B/C viven en la base **Networking CRM - Busqueda BI** '
         '(`https://app.notion.com/p/c1f9add705cb4567b632c7350f33aa48`). Este .md es el snapshot del export; '
         'el seguimiento (Estado / Ultimo contacto / Proxima accion / Notas) se hace en Notion. '
         'El sync (`tools/sync_networking_notion.py`) reescribe solo columnas de datos, nunca las de '
         'seguimiento. Clave = URL de LinkedIn.', '']
    lab = {'A': '\U0001f525 Grupo A — Trabajar primero (contactar esta semana)',
           'B': '\U0001f7e2 Grupo B — Networking activo / nuevas puertas',
           'C': '\U0001f7e1 Grupo C — Guardar y activar cuando aparezca la vacante'}
    for t in ('A', 'B', 'C'):
        g = [r for r in rec if r['grupo'] == t]
        L += ['', '## %s  (%d)' % (lab[t], len(g)), '',
              '| # | Contacto | Empresa · Rol | Score | Señales | Por que | Estado |',
              '|---|---|---|---|---|---|---|']
        for i, r in enumerate(g, 1):
            sig = (('\U0001f525' if r['_prior'] else '')
                   + ('\U0001f4ee' if r['_applied'] else ('\U0001f516' if r['_saved'] else ''))
                   + ('\U0001f4ac' if r['_messaged'] else '')) or '—'
            L.append('| %d | [%s](%s) | %s · %s | %d | %s | %s | |'
                     % (i, r['contacto'], r['linkedin'], r['empresa'], r['rol'],
                        r['score'], sig, r['motivo']))
    dcount = sum(1 for r in rec if r['grupo'] == 'D')
    L += ['', '## ⚪ Grupo D — Relevancia marginal (%d)' % dcount, '',
          '%d contactos mas con alguna señal debil (recruiter de empresa no-tech, mencion generica '
          'de "datos"). No accionables hoy.' % dcount,
          '', '---', '', '## Como se usa', '',
          '- **Grupo A** = puertas calientes. Cruzar cada empresa con sus vacantes abiertas hoy **antes** de escribir.',
          '- **Grupo B** = pedir referido o info de stack/equipo, no "conseguime trabajo".',
          '- **Grupo C** = no contactar ahora; se activan cuando aparezca una vacante compatible en esa empresa.',
          '- El seguimiento se hace en Notion, no aca.']
    return '\n'.join(L)


def _strip_internal(data):
    """Quita las claves _foo antes de serializar a JSON."""
    out = dict(data)
    out['records'] = [{k: v for k, v in r.items() if not k.startswith('_')}
                      for r in data['records']]
    return out


def main():
    here = os.path.dirname(__file__)
    export_dir = os.path.join(here, '..', 'documents', 'linkedin', 'export')
    out_md = os.path.join(here, '..', 'documents', 'linkedin', 'networking-crm.md')
    out_json = os.path.join(here, '..', 'documents', 'linkedin', 'networking-crm.json')
    data = build_records(export_dir)
    open(out_md, 'w', encoding='utf-8').write(render_md(data))
    json.dump(_strip_internal(data), open(out_json, 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('relevantes: %d de %d  tiers=%s'
          % (len(data['records']), data['total_conexiones'], data['counts']))
    for t in ('A', 'B'):
        for r in data['records']:
            if r['grupo'] == t:
                print('  %3d  %-30s | %-26s | %s'
                      % (r['score'], r['contacto'][:30], r['empresa'][:26], r['rol'][:40]))
    print('written', os.path.normpath(out_md))


if __name__ == '__main__':
    main()
