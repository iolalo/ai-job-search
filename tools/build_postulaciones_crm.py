"""Construye el CRM de Postulaciones desde el export completo de LinkedIn.

Fuente (dentro de <export_dir>): Jobs/Job Applications*.csv

Uso CLI:  python tools/build_postulaciones_crm.py
  -> escribe documents/linkedin/postulaciones.{md,json}

Importable:  build_records(export_dir) -> dict  |  render_md(data) -> str
Nucleo compartido con el microservicio del server (mismo patron que
build_networking_crm.py).
"""
import csv
import os
import datetime
import json


def _read_csv(path):
    if not os.path.exists(path):
        return []
    return list(csv.DictReader(open(path, encoding='utf-8')))


def pdate(s):
    try:
        return datetime.datetime.strptime(s.strip(), '%m/%d/%y, %I:%M %p')
    except Exception:
        return None


def build_records(export_dir):
    """Parsea el export y devuelve el dict que consume el sync a Obsidian."""
    def p(*a):
        return os.path.join(export_dir, *a)

    rows = _read_csv(p('Jobs', 'Job Applications.csv')) + _read_csv(p('Jobs', 'Job Applications_1.csv'))

    seen_urls = set()
    rec = []
    for r in rows:
        url = (r.get('Job Url') or '').strip()
        if not url or url in seen_urls:
            continue
        seen_urls.add(url)
        d = pdate(r.get('Application Date') or '')
        rec.append(dict(
            empresa=(r.get('Company Name') or '').strip(),
            puesto=(r.get('Job Title') or '').strip(),
            job_url=url,
            fecha_aplicacion=d.date().isoformat() if d else None,
            resume_usado=(r.get('Resume Name') or '').strip(),
            respuestas=(r.get('Question And Answers') or '').strip(),
        ))

    rec.sort(key=lambda r: r['fecha_aplicacion'] or '')
    return {'generated': str(datetime.date.today()),
            'source': os.path.basename(os.path.abspath(export_dir)),
            'total_postulaciones': len(rec), 'records': rec}


def render_md(data):
    rec = data['records']
    L = ['---', 'type: crm', 'updated: %s' % data['generated'],
         'source: %s (Jobs/Job Applications)' % data['source'],
         'tags: [job-search, postulaciones]', '---', '',
         '# Postulaciones — Busqueda laboral BI', '',
         '%d postulaciones registradas en el export de LinkedIn.' % len(rec), '',
         '> Fuente = LinkedIn Easy Apply / postulaciones via LinkedIn. Las postulaciones '
         'hechas directo en la web de la empresa o por Bumeran/Computrabajo no estan aca '
         '(no hay export para eso) — se agregan a mano en Obsidian.', '',
         '| Fecha | Empresa | Puesto | CV usado |',
         '|---|---|---|---|']
    for r in rec:
        L.append('| %s | %s | %s | %s |' % (
            r['fecha_aplicacion'] or '—', r['empresa'], r['puesto'], r['resume_usado']))
    return '\n'.join(L)


def main():
    here = os.path.dirname(__file__)
    export_dir = os.path.join(here, '..', 'documents', 'linkedin', 'export')
    out_md = os.path.join(here, '..', 'documents', 'linkedin', 'postulaciones.md')
    out_json = os.path.join(here, '..', 'documents', 'linkedin', 'postulaciones.json')
    data = build_records(export_dir)
    open(out_md, 'w', encoding='utf-8').write(render_md(data))
    json.dump(data, open(out_json, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('postulaciones: %d' % data['total_postulaciones'])
    print('written', os.path.normpath(out_md))


if __name__ == '__main__':
    main()
