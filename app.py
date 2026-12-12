import streamlit as st
from supabase import create_client
from datetime import date, timedelta, datetime
from zoneinfo import ZoneInfo
from report_scope import select_scope, local_day
from uuid import uuid4
from exports import word_report, pdf_report, SECTIONS, report_sections

st.set_page_config(page_title='SISDA | Seguimiento académico', page_icon='📘', layout='wide')

def client():
    if 'db' not in st.session_state:
        st.session_state.db = create_client(st.secrets['supabase']['url'], st.secrets['supabase']['key'])
    return st.session_state.db

def rows(table):
    # Paginate to avoid the default API row limit.
    out=[]
    for offset in range(0, 100000, 500):
        batch=db.table(table).select('*').order('id').range(offset,offset+499).execute().data
        out.extend(batch)
        if len(batch)<500: return out
    raise RuntimeError('Se alcanzó el límite de consulta; acote el periodo.')

def choose(label, records, optional=True, key=None):
    ids={r['id']:r.get('nombre',r.get('titulo','')) for r in records}
    return st.selectbox(label, ([None] if optional else [])+list(ids), format_func=lambda x: ids.get(x,'Sin vincular / nuevo registro'), key=key)

def save(table, payload, record=None):
    if record:
        result=db.table(table).update(payload).eq('id',record['id']).eq('usuario_id',st.session_state.uid).execute()
        if not result.data: raise RuntimeError('No se actualizó el registro.')
    else: db.table(table).insert(payload).execute()
    st.session_state.notice='Registro guardado.'
    st.rerun()

def delete_record(table, record, blocked=False):
    if not record: return
    if blocked:
        st.info('No se puede eliminar: existen registros relacionados. Edite sus relaciones primero.')
        return
    with st.form('delete_'+table+record['id']):
        confirm=st.checkbox('Confirmo la eliminación definitiva de este registro.')
        if st.form_submit_button('Eliminar registro'):
            if not confirm: st.warning('Confirme la eliminación.')
            else:
                result=db.table(table).delete().eq('id',record['id']).eq('usuario_id',st.session_state.uid).execute()
                if not result.data: st.warning('No se eliminó el registro.')
                else:
                    st.session_state.notice='Registro eliminado.'
                    st.rerun()

def parse_date(value):
    if not value: return None
    return date.fromisoformat(str(value)[:10])

try: db=client()
except Exception:
    st.error('Configure [supabase] url y key en Secrets de Streamlit.'); st.stop()

if 'uid' not in st.session_state:
    st.title('SISDA')
    st.caption('Sistema Integral de Seguimiento y Desarrollo Académico')
    with st.form('login'):
        email=st.text_input('Correo electrónico')
        password=st.text_input('Contraseña',type='password')
        if st.form_submit_button('Ingresar'):
            try:
                response=db.auth.sign_in_with_password({'email':email,'password':password})
                st.session_state.uid=response.user.id
                st.rerun()
            except Exception: st.error('No se pudo iniciar sesión. Verifique sus credenciales y la conexión.')
    st.stop()

with st.sidebar:
    st.title('SISDA')
    st.caption('Seguimiento y desarrollo académico')
    page=st.radio('Módulos',['Inicio','Actividades','Proyectos','Vinculación','Evidencias','Reportes','Configuración'])
    if st.button('Cerrar sesión'):
        try: db.auth.sign_out()
        finally:
            st.session_state.clear(); st.rerun()

if 'notice' in st.session_state: st.success(st.session_state.pop('notice'))

def main():
    ejes=rows('ejes_estrategicos'); lineas=rows('lineas_trabajo'); acts=rows('actividades')
    projects=rows('proyectos'); links=rows('vinculaciones'); evidence=rows('evidencias'); profiles=rows('perfiles')
    profile=profiles[0] if profiles else {}
    names={r['id']:r['nombre'] for r in ejes}; project_names={r['id']:r['nombre'] for r in projects}; link_names={r['id']:r['nombre'] for r in links}
    if page=='Inicio':
        st.title('Panel integral de seguimiento académico')
        st.caption('SISDA v1.6 · Docencia, investigación, innovación y cooperación académica')
        today=datetime.now(ZoneInfo('America/Mexico_City')).date()
        period=st.selectbox('Periodo de seguimiento',['Semana actual','Mes actual','Año actual','Periodo personalizado'])
        if period=='Semana actual': start,end=today-timedelta(days=today.weekday()),today
        elif period=='Mes actual': start,end=today.replace(day=1),today
        elif period=='Año actual': start,end=today.replace(month=1,day=1),today
        else:
            c=st.columns(2)
            start=c[0].date_input('Desde',today-timedelta(days=6),key='dash_start')
            end=c[1].date_input('Hasta',today,key='dash_end')
        if start>end:
            st.warning('La fecha inicial debe ser anterior o igual a la final.')
            return
        st.caption(f'Periodo: {start:%d/%m/%Y} – {end:%d/%m/%Y}')
        a=[r for r in acts if start.isoformat()<=r['fecha']<=end.isoformat()]
        pp,ll,ee=select_scope(a,projects,links,evidence,acts,start,end,'Registros del periodo')
        st.subheader('Indicadores del periodo')
        for col,label,value in zip(st.columns(4),['Actividades','Proyectos atendidos','Vinculaciones atendidas','Evidencias'],[len(a),len(pp),len(ll),len(ee)]):
            col.metric(label,value)
        st.caption('Incluye registros creados, actualizados o relacionados durante el periodo; las actividades se filtran por su fecha de realización.')
        for col,label,value in zip(st.columns(3),['Actividades concluidas','Horas registradas','Ejes atendidos'],[sum(r.get('estatus')=='Concluido' for r in a),round(sum(float(r.get('horas') or 0) for r in a),2),len({r['eje_id'] for r in a})]):
            col.metric(label,value)
        st.divider()
        st.subheader('Estado general de la agenda académica')
        active_projects=[p for p in projects if p.get('estatus') in ('Pendiente','En proceso')]
        active_links=[l for l in links if l.get('activo') is True]
        for col,label,value in zip(st.columns(4),['Actividades acumuladas','Proyectos en seguimiento','Vinculaciones activas','Evidencias acumuladas'],[len(acts),len(active_projects),len(active_links),len(evidence)]):
            col.metric(label,value)
        st.caption('Estado actual de todos los registros, independiente del filtro temporal y de las asociaciones.')
        left,right=st.columns(2)
        with left:
            st.markdown('**Proyectos académicos**')
            if projects:
                st.dataframe([{'Proyecto':p['nombre'],'Estatus':p.get('estatus') or 'Sin estatus','En el periodo':'Sí' if p['id'] in {x['id'] for x in pp} else 'No'} for p in projects],hide_index=True,use_container_width=True)
            else: st.info('No hay proyectos registrados.')
        with right:
            st.markdown('**Vinculación y cooperación académica**')
            if links:
                st.dataframe([{'Vinculación':l['nombre'],'Ámbito':l.get('ambito') or '—','Estatus':'Activa' if l.get('activo') is True else 'Inactiva','En el periodo':'Sí' if l['id'] in {x['id'] for x in ll} else 'No'} for l in links],hide_index=True,use_container_width=True)
            else: st.info('No hay vinculaciones registradas.')
        st.divider()
        st.subheader('Gráficas de seguimiento académico')
        import pandas as pd
        from collections import Counter
        st.caption('Todas las gráficas corresponden al periodo seleccionado. Los proyectos y vinculaciones no requieren actividades asociadas.')
        def chart_counts(records, field, categories, title, fallback='Sin clasificar'):
            st.markdown('**'+title+'**')
            counts=Counter(str(field(r) or fallback).strip() or fallback for r in records)
            labels=list(dict.fromkeys([*categories,*counts.keys()]))
            if not labels: labels=[fallback]
            data=pd.DataFrame({'Categoría':labels,'Registros':[counts.get(x,0) for x in labels]})
            st.bar_chart(data,x='Categoría',y='Registros',horizontal=True,height=max(180,35*len(labels)+60))
            if not records: st.caption('Sin registros para el periodo seleccionado.')
        c1,c2=st.columns(2)
        with c1:
            chart_counts(a,lambda r:names.get(r.get('eje_id'),'Sin clasificar'),list(names.values()),'Actividades por eje estratégico')
        with c2:
            chart_counts(pp,lambda r:r.get('estatus'),['Pendiente','En proceso','Concluido','Suspendido'],'Proyectos por estatus','Sin estatus')
        c3,c4=st.columns(2)
        with c3:
            chart_counts(ll,lambda r:'Activa' if r.get('activo') is True else ('Inactiva' if r.get('activo') is False else 'Sin estatus'),['Activa','Inactiva'],'Vinculaciones por estatus')
        with c4:
            chart_counts(ee,lambda r:r.get('tipo'),[],'Evidencias por tipo','Sin tipo')
        st.caption('Los estatus reflejan el estado actual de los registros incluidos, no una reconstrucción histórica.')
        if a:
            with st.expander('Consultar actividades del periodo'):
                st.dataframe([{'Fecha':r['fecha'],'Actividad':r['titulo'],'Estatus':r['estatus']} for r in sorted(a,key=lambda x:x['fecha'],reverse=True)],hide_index=True,use_container_width=True)
        else: st.info('No hay actividades en el periodo seleccionado.')
        st.subheader('Productos y evidencias del periodo')
        products=sorted({str(r.get('producto') or '').strip() for r in a}-{''})
        if products: st.write('Productos registrados: '+ '; '.join(products))
        if ee:
            st.dataframe([{'Evidencia':r['titulo'],'Actividad':r.get('actividad_titulo',''),'Tipo':r.get('tipo') or '—','URL':r.get('url')} for r in ee],hide_index=True,use_container_width=True,column_config={'URL':st.column_config.LinkColumn('URL')})
        elif not products: st.caption('Sin productos ni evidencias para el periodo.')
        st.subheader('Movimientos recientes')
        movements=[]
        for module,records in [('Actividad',acts),('Proyecto',projects),('Vinculación',links),('Evidencia',evidence)]:
            for r in records:
                for field,label in [('creado_en','Nuevo registro'),('actualizado_en','Actualización')]:
                    day=local_day(r.get(field))
                    if day and start<=day<=end:
                        movements.append((str(r[field]),{'Fecha':day.isoformat(),'Módulo':module,'Registro':r.get('titulo') or r.get('nombre') or '—','Movimiento':label}))
        if movements:
            st.dataframe([m[1] for m in sorted(movements,key=lambda m:m[0],reverse=True)[:15]],hide_index=True,use_container_width=True)
        else: st.caption('Sin movimientos fechados en el periodo.')
        st.caption('Los movimientos reflejan la creación y última actualización conocidas, no un historial completo de cambios.')
    elif page=='Actividades':
        st.title('Registro de actividades')
        selected=choose('Editar actividad existente',acts,key='act_edit'); r=next((x for x in acts if x['id']==selected),{})
        def val(k): return r.get(k) or ''
        # Widgets are keyed by selected record, so switching resets defaults.
        key=str(selected)
        ids=[x['id'] for x in ejes]
        eje=st.selectbox('Eje estratégico',ids,index=ids.index(r['eje_id']) if r.get('eje_id') in ids else 0,format_func=lambda x:names[x],key='eje'+key)
        ls=[x for x in lineas if x['eje_id']==eje]; lids=[None]+[x['id'] for x in ls]
        with st.form('actividad'+key):
            linea=st.selectbox('Línea de trabajo',lids,index=lids.index(r.get('linea_id')) if r.get('linea_id') in lids else 0,format_func=lambda x:next((l['nombre'] for l in ls if l['id']==x),'Sin vincular / nuevo registro'))
            f=st.date_input('Fecha',date.fromisoformat(r['fecha']) if r else date.today())
            title=st.text_input('Título',val('titulo')); desc=st.text_area('Actividad realizada',val('descripcion'))
            def assoc(label, records, field):
                opts=[None]+[x['id'] for x in records]; lookup={x['id']:x['nombre'] for x in records}
                return st.selectbox(label,opts,index=opts.index(r.get(field)) if r.get(field) in opts else 0,format_func=lambda x:lookup.get(x,'Sin vincular / nuevo registro'))
            st.markdown('**Articulación académica (opcional)**')
            project=assoc('Proyecto o programa',projects,'proyecto_id'); link=assoc('Vinculación académica (opcional)',links,'vinculacion_id')
            goal=st.text_area('Objetivo',val('objetivo')); contribution=st.text_area('Contribución académica',val('contribucion')); result=st.text_area('Resultados',val('resultados')); product=st.text_input('Producto',val('producto'))
            hours=st.number_input('Horas (opcional)',min_value=0.0,max_value=9999.99,value=float(r['horas']) if r.get('horas') is not None else None,step=0.5)
            progress=st.number_input('Avance porcentual (opcional)',min_value=0,max_value=100,value=r.get('avance'),step=5)
            statuses=['Pendiente','En proceso','Concluido','Suspendido']; status=st.selectbox('Estatus',statuses,index=statuses.index(r.get('estatus','En proceso')))
            notes=st.text_area('Observaciones',val('observaciones'))
            if st.form_submit_button('Guardar actividad'):
                if not title.strip() or not desc.strip(): st.warning('Complete título y descripción.')
                else: save('actividades',dict(fecha=f.isoformat(),eje_id=eje,linea_id=linea,proyecto_id=project,vinculacion_id=link,titulo=title,descripcion=desc,objetivo=goal,contribucion=contribution,resultados=result,producto=product,horas=hours,avance=progress,estatus=status,observaciones=notes),r)
        delete_record('actividades',r,any(e['actividad_id']==selected for e in evidence))
        if acts: st.dataframe([{'Fecha':a['fecha'],'Actividad':a['titulo'],'Eje':names.get(a['eje_id']),'Estatus':a['estatus']} for a in sorted(acts,key=lambda x:x['fecha'],reverse=True)],hide_index=True,use_container_width=True)
    elif page in ['Proyectos','Vinculación']:
        st.title(page)
        table='proyectos' if page=='Proyectos' else 'vinculaciones'; records=projects if table=='proyectos' else links
        selected=choose('Seleccione un registro para editar o deje vacío para crear',records,key=table+'_edit'); r=next((x for x in records if x['id']==selected),{})
        with st.form(table+str(selected)):
            payload={'nombre':st.text_input('Nombre',r.get('nombre') or ''),'descripcion':st.text_area('Descripción',r.get('descripcion') or '')}
            if table=='proyectos':
                payload['objetivo']=st.text_area('Objetivo',r.get('objetivo') or '')
                opts=['Pendiente','En proceso','Concluido','Suspendido']; payload['estatus']=st.selectbox('Estatus',opts,index=opts.index(r['estatus']) if r.get('estatus') in opts else 1)
                for field,label in [('fecha_inicio','Fecha de inicio'),('fecha_fin','Fecha de finalización')]:
                    v=st.date_input(label,value=parse_date(r.get(field))); payload[field]=v.isoformat() if v else None
            else:
                for field,label in [('siglas','Siglas'),('tipo','Tipo de organización o red'),('ambito','Ámbito')]: payload[field]=st.text_input(label,r.get(field) or '')
                payload['activo']=st.checkbox('Vinculación activa',value=r.get('activo') is not False)
                original=r.get('creado_en')
                local_date=datetime.fromisoformat(original.replace('Z','+00:00')).astimezone(ZoneInfo('America/Mexico_City')).date() if original else None
                v=st.date_input('Fecha de registro (si se conoce)',value=local_date if r else date.today())
                if not r or v!=local_date:
                    payload['creado_en']=datetime.combine(v,datetime.min.time(),ZoneInfo('America/Mexico_City')).isoformat() if v else None
            if st.form_submit_button('Actualizar registro' if r else 'Crear registro'):
                if not payload['nombre'].strip(): st.warning('Ingrese un nombre.')
                elif table=='proyectos' and payload['fecha_inicio'] and payload['fecha_fin'] and payload['fecha_inicio']>payload['fecha_fin']: st.warning('Revise las fechas del proyecto.')
                else: save(table,payload,r)
        field='proyecto_id' if table=='proyectos' else 'vinculacion_id'
        delete_record(table,r,any(x.get(field)==selected for x in acts))
        if records: st.dataframe([{'Nombre':x['nombre'],'Descripción':x.get('descripcion'),'Estatus':x.get('estatus') if table=='proyectos' else ('Activa' if x.get('activo') else 'Inactiva'),'Actualización':x.get('actualizado_en')} for x in records],hide_index=True)
    elif page=='Evidencias':
        st.title('Evidencias documentales')
        if not acts: st.info('Registre primero una actividad.'); return
        selected=choose('Seleccione una evidencia para editar o deje vacío para crear',evidence,key='ev_edit'); r=next((x for x in evidence if x['id']==selected),{})
        opts=[x['id'] for x in acts]; labels={x['id']:x['titulo'] for x in acts}
        with st.form('ev'+str(selected)):
            a=st.selectbox('Actividad',opts,index=opts.index(r['actividad_id']) if r.get('actividad_id') in opts else 0,format_func=lambda x:labels[x]); title=st.text_input('Título',r.get('titulo') or ''); kind=st.text_input('Tipo de evidencia',r.get('tipo') or ''); url=st.text_input('Enlace (URL)',r.get('url') or ''); desc=st.text_area('Descripción',r.get('descripcion') or '')
            if st.form_submit_button('Actualizar evidencia' if r else 'Guardar evidencia'):
                if not title.strip() or (url and not url.startswith(('https://','http://'))): st.warning('Ingrese título y un enlace HTTP(S) válido si corresponde.')
                else: save('evidencias',dict(actividad_id=a,titulo=title,tipo=kind,url=url,descripcion=desc),r)
        delete_record('evidencias',r)
        if evidence: st.dataframe([{'Evidencia':x['titulo'],'URL':x.get('url')} for x in evidence],hide_index=True,column_config={'URL':st.column_config.LinkColumn('URL')})
    elif page=='Reportes':
        st.title('Informes de actividades académicas')
        st.caption('SISDA v1.4 · Informe integral e histórico opcional')
        c=st.columns(2); start=c[0].date_input('Fecha inicial',date.today()-timedelta(days=6)); end=c[1].date_input('Fecha final',date.today())
        kind=st.radio('Tipo de informe',['Ejecutivo','Detallado'],horizontal=True)
        sections=st.multiselect('Apartados del informe', list(SECTIONS), default=list(SECTIONS), format_func=lambda x: SECTIONS[x])
        valid=start<=end
        chosen=[dict(r,eje=names.get(r['eje_id'],''),proyecto=project_names.get(r.get('proyecto_id'),''),vinculacion=link_names.get(r.get('vinculacion_id'),''),evidencias=[x for x in evidence if x['actividad_id']==r['id']]) for r in acts if start.isoformat()<=r['fecha']<=end.isoformat()] if valid else []
        chosen.sort(key=lambda r:(r['eje'],r['fecha']))
        scope=st.radio('Alcance',['Registros del periodo','Seguimiento integral','Histórico acumulado'],help='El seguimiento integral incluye también proyectos en curso y vinculaciones activas. Los registros antiguos sin fecha se identifican expresamente.')
        period_projects,period_links,period_evidence=select_scope(chosen,projects,links,evidence,acts,start,end,scope) if valid else ([],[],[])
        st.caption('Las asociaciones son opcionales. Los registros nuevos o actualizados se incluyen por sus propias fechas; los datos actuales no reconstruyen estados históricos.')
        preview=dict(actividades=chosen,proyectos=period_projects,vinculaciones=period_links,evidencias=period_evidence,apartados=sections,tipo=kind,alcance=scope)
        blocks=report_sections(preview)
        for block in blocks:
            if block['key'] in ('proyectos','vinculaciones','evidencias'):
                with st.expander(block['title']):
                    if block['rows']: st.dataframe([dict(zip(block['headers'],r)) for r in block['rows']],hide_index=True,use_container_width=True)
                    else: st.caption('Sin registros para este alcance.')
        if not valid: st.warning('Revise el periodo.')
        st.caption(f'{len(chosen)} actividades en el periodo')
        if chosen: st.dataframe([{'Eje':r['eje'],'Actividad':r['titulo'],'Resultado':r.get('resultados'),'Contribución':r.get('contribucion')} for r in chosen],hide_index=True,use_container_width=True)
        elif valid: st.info('No hay actividades en el periodo; revise los otros apartados.')
        if not profile.get('nombre'): st.warning('Complete su nombre en Configuración antes de generar un informe.')
        if st.button('Generar informe',disabled=not valid or not (chosen or period_projects or period_links or period_evidence) or not profile.get('nombre') or not sections):
            folio=f'SISDA-{end.year}-{uuid4().hex[:10].upper()}'
            data=dict(folio=folio,nombre=profile['nombre'],area=profile.get('area_academica') or '',inicio=start.isoformat(),fin=end.isoformat(),tipo=kind,actividades=chosen,proyectos=period_projects,vinculaciones=period_links,apartados=sections,evidencias=period_evidence,alcance=scope,version=4)
            st.session_state.report_draft=dict(data=data,word=word_report(data),pdf=pdf_report(data),saved=False)
        draft=st.session_state.get('report_draft')
        if draft:
            data=draft['data']
            st.markdown('**Informe generado**')
            st.caption(f"{data['folio']} · {data['inicio']} a {data['fin']} · {data['tipo']}")
            if (data['inicio'],data['fin'],data['tipo'],data.get('apartados'),data.get('alcance'))!=(start.isoformat(),end.isoformat(),kind,sections,scope):
                st.warning('El informe generado corresponde a una selección anterior. Genere otro para actualizarlo.')
            c=st.columns(2)
            c[0].download_button('Descargar Word',draft['word'],data['folio']+'.docx',mime='application/vnd.openxmlformats-officedocument.wordprocessingml.document',key='draft_word')
            c[1].download_button('Descargar PDF',draft['pdf'],data['folio']+'.pdf',mime='application/pdf',key='draft_pdf')
            if draft['saved']: st.success('Informe guardado en el histórico.')
            else:
                st.caption('Este informe permanece temporalmente en la sesión; no ocupa espacio permanente en Supabase.')
                if st.button('Guardar en el histórico (opcional)'):
                    db.table('reportes').insert(dict(folio=data['folio'],titulo='Informe integral de actividades académicas',fecha_inicio=data['inicio'],fecha_fin=data['fin'],tipo_reporte=data['tipo'],formato='Word/PDF',contenido=data)).execute()
                    draft['saved']=True
                    st.rerun()
            if st.button('Descartar informe temporal'):
                st.session_state.pop('report_draft',None); st.rerun()
        st.divider()
        st.subheader('Histórico de informes')
        # Fetch metadata only; retrieve the snapshot on demand for downloads.
        history=[]
        for offset in range(0,100000,500):
            batch=db.table('reportes').select('id,folio,fecha_inicio,fecha_fin,tipo_reporte,fecha_generacion').order('fecha_generacion',desc=True).order('id').range(offset,offset+499).execute().data
            history.extend(batch)
            if len(batch)<500: break
        else: raise RuntimeError('Se alcanzó el límite del histórico.')
        if not history: st.info('No existen reportes guardados.')
        else:
            lookup={r['id']:r for r in history}
            def report_label(i):
                r=lookup[i]; return f"{r['folio']} · {r['fecha_inicio']} a {r['fecha_fin']} · {r.get('tipo_reporte') or ''}"
            st.caption(f'{len(history)} informes guardados')
            selected=st.selectbox('Informe guardado',list(lookup),format_func=report_label,key='history_report')
            if st.button('Preparar descarga del informe guardado'):
                result=db.table('reportes').select('contenido').eq('id',selected).execute().data
                data=result[0]['contenido'] if result else None
                if data: st.session_state.history_download=dict(id=selected,data=data,word=word_report(data),pdf=pdf_report(data))
                else: st.warning('El informe no contiene una instantánea descargable.')
            cached=st.session_state.get('history_download')
            if cached and cached['id']==selected:
                data=cached['data']; c=st.columns(2)
                c[0].download_button('Descargar Word histórico',cached['word'],data['folio']+'.docx',mime='application/vnd.openxmlformats-officedocument.wordprocessingml.document',key='history_word')
                c[1].download_button('Descargar PDF histórico',cached['pdf'],data['folio']+'.pdf',mime='application/pdf',key='history_pdf')
            st.markdown('**Eliminar informes**')
            with st.form('delete_reports'):
                targets=st.multiselect('Seleccione uno o varios reportes',list(lookup),format_func=report_label)
                confirmed=st.checkbox('Confirmo que deseo eliminar definitivamente los reportes seleccionados.')
                if st.form_submit_button('Eliminar seleccionados'):
                    if not targets or not confirmed: st.warning('Seleccione los reportes y confirme la eliminación.')
                    else:
                        deleted=[]
                        for i in targets:
                            response=db.table('reportes').delete().eq('id',i).eq('usuario_id',st.session_state.uid).execute()
                            deleted.extend(r['id'] for r in (response.data or []))
                        st.session_state.pop('history_download',None)
                        # Discard the draft if its saved copy was among the deleted rows.
                        if draft and any(lookup[i]['folio']==draft['data']['folio'] for i in targets if i in deleted):
                            st.session_state.pop('report_draft',None)
                        st.session_state.notice=f'{len(deleted)} reporte(s) eliminado(s) de {len(targets)} seleccionado(s). Las actividades originales no se modificaron.'
                        st.rerun()
    else:
        st.title('Configuración del perfil académico')
        with st.form('profile'):
            name=st.text_input('Nombre y grado',profile.get('nombre') or ''); area=st.text_input('Área o unidad académica (opcional)',profile.get('area_academica') or ''); desc=st.text_area('Descripción de la agenda académica',profile.get('descripcion') or '')
            if st.form_submit_button('Guardar perfil'):
                if name.strip():
                    db.table('perfiles').upsert(dict(id=st.session_state.uid,nombre=name,area_academica=area,descripcion=desc)).execute(); st.session_state.notice='Perfil guardado.'; st.rerun()
                else: st.warning('Ingrese su nombre.')

try: main()
except Exception as exc:
    st.error('No se pudo completar la operación. Verifique la conexión, los permisos y las tablas de Supabase.'); st.caption('Tipo de error: '+type(exc).__name__)
