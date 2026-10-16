"""Sincroniza networking-crm.json -> notas de Obsidian (una por contacto).

Reemplaza a sync_networking_notion.py. Misma interfaz publica (sync_data,
sync) para que el microservicio del server pueda intercambiarlos sin tocar
el resto del flujo.

Reglas (identicas a la version Notion):
- Clave = URL de LinkedIn (frontmatter 'linkedin').
- Escribe SOLO campos de datos. NUNCA toca: estado, ultimo_contacto,
  proxima_accion, notas.
- Contacto nuevo -> nota nueva con estado "Sin contactar" (o "A contactar"
  si Grupo A).
- Contacto cuya URL ya no esta en Connections.csv -> sigue_conectado: false
  (no se borra la nota).
- Alcance: Grupos A/B/C. Grupo D se ignora.

Uso:
    python tools/sync_networking_obsidian.py [--dry-run] [--build]

Carpeta destino: env OBSIDIAN_CRM_DIR, si no
    documents/linkedin/obsidian_contactos (relativo al repo, para pruebas
    locales). En el server apunta a la carpeta que el microservicio
    escribe en la share (ver README de este mismo commit).
"""
import json
import os
import sys
import subprocess
import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import obsidian_crm as ocrm  # noqa: E402

HERE = os.path.dirname(__file__)
JSON_PATH = os.path.join(HERE, '..', 'documents', 'linkedin', 'networking-crm.json')
DEFAULT_VAULT_DIR = os.path.join(HERE, '..', 'documents', 'linkedin', 'obsidian_contactos')

MONTHS = {m: i + 1 for i, m in enumerate(
    ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'])}


def vault_dir():
    return os.environ.get('OBSIDIAN_CRM_DIR', DEFAULT_VAULT_DIR)


def iso_date(s):
    try:
        dd, mm, yy = s.split()
        return '%04d-%02d-%02d' % (int(yy), MONTHS[mm], int(dd))
    except Exception:
        return None


def frontmatter_for(rec, existing_fm=None, creating=False):
    fm = {
        'contacto': rec['contacto'],
        'linkedin': rec['linkedin'],
        'conectado_el': iso_date(rec.get('conectado_el', '')) or rec.get('conectado_el'),
        'email': rec.get('email') or '',
        'empresa': rec.get('empresa') or '',
        'rol': rec.get('rol') or '',
        'grupo': rec['grupo'],
        'score': rec['score'],
        'señales': rec.get('senales', []),
        'postulaciones_empresa': rec.get('postulaciones_empresa', 0),
        'motivo': rec.get('motivo') or '',
        'sigue_conectado': True,
        'sync_actualizado': datetime.datetime.utcnow().isoformat(timespec='seconds') + 'Z',
    }
    if existing_fm:
        for k, default in ocrm.MANUAL_DEFAULTS.items():
            fm[k] = existing_fm.get(k, default)
    else:
        fm['estado'] = 'A contactar' if rec['grupo'] == 'A' else 'Sin contactar'
        fm['ultimo_contacto'] = None
        fm['proxima_accion'] = ''
        fm['notas'] = ''
    return fm


def sync_data(data, dry_run=False, out_dir=None):
    out_dir = out_dir or vault_dir()
    os.makedirs(out_dir, exist_ok=True)

    abc = [r for r in data['records'] if r['grupo'] in ('A', 'B', 'C')]
    all_conn = set(data.get('all_connection_urls', []))

    existing = ocrm.index_vault(out_dir)
    existing_paths = set(existing.values())
    created = updated = disconnected = 0

    for rec in abc:
        url = rec['linkedin']
        path = existing.get(url)
        if path is None:
            if dry_run:
                print('CREATE  %-32s %s' % (rec['contacto'], rec['empresa']))
            else:
                fm = frontmatter_for(rec, creating=True)
                new_path = ocrm.unique_path(out_dir, ocrm.slugify_filename(rec['contacto']),
                                             existing_paths)
                ocrm.write_note(new_path, fm)
                existing_paths.add(new_path)
            created += 1
        else:
            if dry_run:
                print('UPDATE  %-32s %s' % (rec['contacto'], rec['empresa']))
            else:
                old_fm, body = ocrm.read_note(path)
                fm = frontmatter_for(rec, existing_fm=old_fm, creating=False)
                ocrm.write_note(path, fm, body)
            updated += 1

    if all_conn:
        for url, path in existing.items():
            fm, body = ocrm.read_note(path)
            if fm.get('sigue_conectado', True) and url not in all_conn:
                if dry_run:
                    print('DISCONNECT  %s' % fm.get('contacto', path))
                else:
                    fm['sigue_conectado'] = False
                    ocrm.write_note(path, fm, body)
                disconnected += 1

    return {'creados': created, 'actualizados': updated,
            'desconectados': disconnected, 'total_abc': len(abc)}


def sync(dry_run=False):
    return sync_data(json.load(open(JSON_PATH, encoding='utf-8')), dry_run=dry_run)


if __name__ == '__main__':
    args = sys.argv[1:]
    if '--build' in args:
        subprocess.run([sys.executable, os.path.join(HERE, 'build_networking_crm.py')], check=True)
    s = sync(dry_run='--dry-run' in args)
    print(json.dumps(s, ensure_ascii=False))
