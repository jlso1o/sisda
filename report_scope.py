"""Pure date and scope logic; dates of timestamps are interpreted in Mexico City."""
from datetime import datetime,date
from zoneinfo import ZoneInfo
ZONE=ZoneInfo('America/Mexico_City')
def local_day(value):
    if not value: return None
    if isinstance(value,date) and not isinstance(value,datetime): return value
    try:
        if len(str(value))==10: return date.fromisoformat(str(value))
        d=datetime.fromisoformat(str(value).replace('Z','+00:00'))
        return d.astimezone(ZONE).date() if d.tzinfo else d.date()
    except (ValueError,TypeError): return None

def select_scope(chosen,projects,links,evidence,acts,start,end,scope):
    ids={r['id'] for r in chosen}; pids={r.get('proyecto_id') for r in chosen}; lids={r.get('vinculacion_id') for r in chosen}
    titles={r['id']:r.get('titulo','') for r in acts}
    def include(records,related,active):
        out=[]
        for r in records:
            created=local_day(r.get('creado_en')); updated=local_day(r.get('actualizado_en'))
            reasons=[]
            if created and start<=created<=end: reasons.append('Registro nuevo')
            if updated and start<=updated<=end: reasons.append('Actualizado en el periodo')
            if related(r): reasons.append('Relacionado con actividad del periodo')
            if scope=='Seguimiento integral' and active(r) and (created is None or created<=end): reasons.append('Seguimiento (estado actual)')
            if scope=='Histórico acumulado' and (created is None or created<=end): reasons.append('Registro acumulado')
            if not reasons: continue
            if created is None: reasons.append('Fecha de registro desconocida')
            if updated and updated>end: reasons.append('Datos modificados después del periodo')
            out.append(dict(r,motivo_inclusion='; '.join(reasons)))
        return out
    p=include(projects,lambda r:r['id'] in pids,lambda r:r.get('estatus') in ('Pendiente','En proceso'))
    l=include(links,lambda r:r['id'] in lids,lambda r:r.get('activo') is True)
    e=include(evidence,lambda r:r['actividad_id'] in ids,lambda r:False)
    return p,l,[dict(r,actividad_titulo=titles.get(r['actividad_id'],'Actividad')) for r in e]
