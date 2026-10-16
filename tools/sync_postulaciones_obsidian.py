"""Sincroniza postulaciones.json -> notas de Obsidian (una por postulacion).

Mismo patron que sync_networking_obsidian.py, pero clave = Job Url y el
pipeline es de seguimiento de postulaciones, no de contactos.

Reglas:
- Clave = URL de la vacante en LinkedIn (frontmatter 'job_url').
- Escribe SOLO campos de datos (empresa/puesto/fuente/job_url/fecha_aplicacion/
  resume_usado/respuestas). NUNCA toca: estado, proxima_accion, notas,
  contacto_relacionado, chatgpt_prep.
- Postulacion nueva -> nota nueva con estado "Aplicado" (ya fue enviada,
  a diferencia de un contacto nuevo que arranca "Sin contactar").
- No hay "desconexion": una postulacion enviada no deja de haber sido enviada.

Uso:
    python tools/sync_postulaciones_obsidian.py [--dry-run] [--build]

Carpeta destino: env POSTULACIONES_DIR, si no
    documents/linkedin/obsidian_postulaciones (relativo al repo, para pruebas
    locales).
"""
import json
import os
import sys
import subprocess
import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import obsidian_crm as ocrm  # noqa: E402

HERE = os.path.dirname(__file__)
JSON_PATH = os.path.join(HERE, '..', 'documents', 'linkedin', 'postulaciones.json')
DEFAULT_VAULT_DIR = os.path.join(HERE, '..', 'documents', 'linkedin', 'obsidian_postulaciones')

MANUAL_DEFAULTS = {
    'estado': 'Aplicado',
    'proxima_accion': '',
    'notas': '',
    'contacto_relacionado': '',
    'chatgpt_prep': '',
}


def vault_dir():
    return os.environ.get('POSTULACIONES_DIR', DEFAULT_VAULT_DIR)


def frontmatter_for(rec, existing_fm=None):
    fm = {
        'empresa': rec['empresa'],
        'puesto': rec['puesto'],
        'fuente': 'LinkedIn',
        'job_url': rec['job_url'],
        'fecha_aplicacion': rec.get('fecha_aplicacion'),
        'resume_usado': rec.get('resume_usado') or '',
        'respuestas': rec.get('respuestas') or '',
        'sync_actualizado': datetime.datetime.utcnow().isoformat(timespec='seconds') + 'Z',
    }
    if existing_fm:
        for k, default in MANUAL_DEFAULTS.items():
            fm[k] = existing_fm.get(k, default)
    else:
        fm.update(MANUAL_DEFAULTS)
    return fm


def sync_data(data, dry_run=False, out_dir=None):
    out_dir = out_dir or vault_dir()
    os.makedirs(out_dir, exist_ok=True)

    existing = ocrm.index_vault(out_dir, key='job_url')
    existing_paths = set(existing.values())
    created = updated = 0

    for rec in data['records']:
        url = rec['job_url']
        path = existing.get(url)
        if path is None:
            if dry_run:
                print('CREATE  %-40s %s' % (rec['empresa'][:40], rec['puesto']))
            else:
                fm = frontmatter_for(rec)
                base_name = ocrm.slugify_filename('%s - %s' % (rec['empresa'], rec['puesto']))
                new_path = ocrm.unique_path(out_dir, base_name, existing_paths)
                ocrm.write_note(new_path, fm)
                existing_paths.add(new_path)
            created += 1
        else:
            if dry_run:
                print('UPDATE  %-40s %s' % (rec['empresa'][:40], rec['puesto']))
            else:
                old_fm, body = ocrm.read_note(path)
                fm = frontmatter_for(rec, existing_fm=old_fm)
                ocrm.write_note(path, fm, body)
            updated += 1

    return {'creados': created, 'actualizados': updated, 'total': len(data['records'])}


def sync(dry_run=False):
    return sync_data(json.load(open(JSON_PATH, encoding='utf-8')), dry_run=dry_run)


if __name__ == '__main__':
    args = sys.argv[1:]
    if '--build' in args:
        subprocess.run([sys.executable, os.path.join(HERE, 'build_postulaciones_crm.py')], check=True)
    s = sync(dry_run='--dry-run' in args)
    print(json.dumps(s, ensure_ascii=False))
