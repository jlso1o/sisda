from io import BytesIO
from collections import Counter
from datetime import date
from xml.sax.saxutils import escape
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import letter

BLUE='24465D'; GRAY='475569'; PALE='F1F5F9'; LINE='CBD5E1'
MONTHS='enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre'.split()

def txt(v): return '' if v is None else str(v)
def fecha(v):
    try:
        x=date.fromisoformat(str(v)); return f'{x.day} de {MONTHS[x.month-1]} de {x.year}'
    except (ValueError, TypeError): return txt(v)
def content(data):
    acts=sorted(data['actividades'], key=lambda r:(txt(r.get('eje')),txt(r.get('fecha')),txt(r.get('titulo'))))
    counts=Counter(r.get('estatus') for r in acts)
    axes=sorted({r['eje'] for r in acts if r.get('eje')})
    summary=(f'Se registraron {len(acts)} actividades en {len(axes)} ejes estratégicos: '+', '.join(axes)+'. ' if acts else 'No se registraron actividades en el periodo seleccionado. ')
    if acts: summary+=f"Concluidas: {counts['Concluido']}; en proceso: {counts['En proceso']}; pendientes: {counts['Pendiente']}; suspendidas: {counts['Suspendido']}."
    metrics=[(len(acts),'Actividades'),(len(axes),'Ejes atendidos'),(sum(bool(txt(r.get('producto')).strip()) for r in acts),'Actividades con producto')]
    rows=[]
    for r in acts:
        a=[txt(r.get('titulo')),txt(r.get('descripcion'))]; b=[f'{label}: {r[k]}' for k,label in [('resultados','Resultados'),('contribucion','Contribución'),('producto','Producto')] if r.get(k)]
        if data.get('tipo')=='Detallado':
            a += [f'{label}: {r[k]}' for k,label in [('fecha','Fecha'),('proyecto','Proyecto'),('vinculacion','Vinculación'),('objetivo','Objetivo'),('estatus','Estatus'),('horas','Horas'),('avance','Avance (%)'),('observaciones','Observaciones')] if r.get(k) not in (None,'')]
            b += ['Evidencia: '+txt(e.get('titulo'))+(' — '+txt(e['url']) if e.get('url') else '') for e in r.get('evidencias',[])]
        rows.append([txt(r.get('eje')) or 'Sin clasificar','\n'.join(x for x in a if x),'\n'.join(b) or 'Sin información registrada'])
    follow=[f"{r.get('titulo','Actividad')} — {r.get('estatus')}" for r in acts if r.get('estatus') in ('Pendiente','En proceso','Suspendido')]
    hours=[float(r['horas']) for r in acts if r.get('horas') is not None]
    if data.get('tipo')=='Detallado': summary+=f' Horas registradas: {sum(hours):g} ({len(hours)} de {len(acts)} actividades con dato).'
    return summary,rows,metrics,follow

def title(data):
    try: days=(date.fromisoformat(data['fin'])-date.fromisoformat(data['inicio'])).days+1
    except (ValueError,TypeError): days=0
    return 'Informe semanal de actividades' if 1<=days<=8 else 'Informe de actividades académicas'

def shade(cell,color):
    x=OxmlElement('w:shd'); x.set(qn('w:fill'),color); cell._tc.get_or_add_tcPr().append(x)
def border(p,color=BLUE):
    b=OxmlElement('w:pBdr'); x=OxmlElement('w:bottom'); x.set(qn('w:val'),'single'); x.set(qn('w:sz'),'12'); x.set(qn('w:color'),color); b.append(x); p._p.get_or_add_pPr().append(b)
def run(p,t,bold=False,size=None,color=None):
    r=p.add_run(txt(t)); r.bold=bold
    if size: r.font.size=Pt(size)
    if color: r.font.color.rgb=RGBColor.from_string(color)
    return r

def word_report(data):
    summary,rows,metrics,follow=content(data)
    d=Document(); sec=d.sections[0]; sec.page_width=Inches(8.5); sec.page_height=Inches(11)
    sec.top_margin=Inches(.7); sec.bottom_margin=Inches(.65); sec.left_margin=sec.right_margin=Inches(.7)
    sec.header_distance=Inches(.28); sec.footer_distance=Inches(.28)
    for name in ['Normal','Title','Heading 1']:
        st=d.styles[name]; st.font.name='Arial'; st.font.color.rgb=RGBColor.from_string(BLUE if name!='Normal' else GRAY)
    n=d.styles['Normal']; n.font.size=Pt(10); n.paragraph_format.space_after=Pt(5); n.paragraph_format.line_spacing=1.12
    h=d.styles['Heading 1']; h.font.size=Pt(12); h.paragraph_format.space_before=Pt(12); h.paragraph_format.space_after=Pt(5)
    p=sec.header.paragraphs[0]; run(p,'SISDA',True,13,BLUE); run(p,'  |  Sistema Integral de Seguimiento y Desarrollo Académico',False,8,GRAY); border(p)
    p=d.add_paragraph(); run(p,title(data),True,23,BLUE)
    d.add_paragraph(f"Periodo: {fecha(data['inicio'])} al {fecha(data['fin'])}")
    p=d.add_paragraph(); run(p,'Responsable: ',True); run(p,data['nombre']); run(p,'\nFolio: ',True); run(p,data['folio'])
    if data.get('area'): d.add_paragraph(data['area'])
    d.add_heading('01. Síntesis ejecutiva',1); d.add_paragraph(summary)
    d.add_heading('02. Actividades y resultados',1)
    t=d.add_table(rows=1,cols=3); t.autofit=False
    for c,w in zip(t.columns,[1.55,2.77,2.78]): c.width=Inches(w)
    header=t.rows[0]; header._tr.get_or_add_trPr().append(OxmlElement('w:tblHeader'))
    for c,w,v in zip(header.cells,[1.55,2.77,2.78],['Eje estratégico','Actividad desarrollada','Resultados y contribuciones']):
        c.width=Inches(w); shade(c,BLUE); run(c.paragraphs[0],v,True,9,'FFFFFF')
    for i,row in enumerate(rows or [['—','Sin actividades registradas','—']]):
        for j,(c,w,v) in enumerate(zip(t.add_row().cells,[1.55,2.77,2.78],row)):
            c.width=Inches(w); shade(c,PALE if i%2==0 else 'FFFFFF'); p=c.paragraphs[0]; p.paragraph_format.space_before=Pt(4); p.paragraph_format.space_after=Pt(4); run(p,v,j==0,9,GRAY)
    d.add_heading('03. Indicadores del periodo',1)
    t=d.add_table(rows=1,cols=3)
    for c,(v,label) in zip(t.rows[0].cells,metrics):
        shade(c,PALE); p=c.paragraphs[0]; p.alignment=WD_ALIGN_PARAGRAPH.CENTER; run(p,v,True,21,BLUE); p=c.add_paragraph(label); p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    d.add_heading('04. Continuidad y seguimiento',1)
    for item in follow or ['No se registraron actividades pendientes, suspendidas o en proceso.']: d.add_paragraph(item)
    p=d.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.space_before=Pt(22); run(p,'____________________________\n',False,10,GRAY); run(p,data['nombre'],True,10,BLUE); run(p,'\nResponsable académico',False,9,GRAY)
    p=sec.footer.paragraphs[0]; border(p); run(p,'SISDA | '+data['folio']+'  ·  Página ',False,8,GRAY); field=OxmlElement('w:fldSimple'); field.set(qn('w:instr'),'PAGE'); p._p.append(field)
    b=BytesIO(); d.save(b); return b.getvalue()

def pdf_report(data):
    summary,rows,metrics,follow=content(data); b=BytesIO()
    doc=SimpleDocTemplate(b,pagesize=letter,leftMargin=50,rightMargin=50,topMargin=55,bottomMargin=46)
    # Helvetica is the portable PDF equivalent of Arial; no external fonts required.
    def style(name,**kw): return ParagraphStyle(name,fontName='Helvetica',fontSize=10,leading=13,textColor=HexColor('#'+GRAY),spaceAfter=5,**kw)
    body=style('body'); small=ParagraphStyle('small',parent=body,fontSize=9,leading=12,spaceAfter=0); head=ParagraphStyle('head',parent=small,fontName='Helvetica-Bold',textColor=white); heading=ParagraphStyle('heading',parent=body,fontName='Helvetica-Bold',fontSize=12,textColor=HexColor('#'+BLUE),spaceBefore=12,keepWithNext=True); big=ParagraphStyle('big',parent=body,fontName='Helvetica-Bold',fontSize=22,leading=26,textColor=HexColor('#'+BLUE)); center=ParagraphStyle('center',parent=body,alignment=1); num=ParagraphStyle('num',parent=center,fontName='Helvetica-Bold',fontSize=21,leading=25,textColor=HexColor('#'+BLUE))
    def p(v,s=body): return Paragraph(escape(txt(v)).replace('\n','<br/>'),s)
    story=[p(title(data),big),p(f"Periodo: {fecha(data['inicio'])} al {fecha(data['fin'])}"),p('Responsable: '+data['nombre']),p('Folio: '+data['folio'])]
    if data.get('area'): story.append(p(data['area']))
    story.extend([p('01. Síntesis ejecutiva',heading),p(summary),p('02. Actividades y resultados',heading)])
    table=Table([[p(x,head) for x in ['Eje estratégico','Actividad desarrollada','Resultados y contribuciones']]]+[[p(x,small) for x in row] for row in rows or [['—','Sin actividades registradas','—']]],colWidths=[112,194,206],repeatRows=1,splitByRow=1,splitInRow=1)
    table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),HexColor('#'+BLUE)),('ROWBACKGROUNDS',(0,1),(-1,-1),[HexColor('#'+PALE),white]),('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),8),('BOTTOMPADDING',(0,0),(-1,-1),8),('LINEBELOW',(0,0),(-1,-1),.35,HexColor('#'+LINE))])); story.append(table)
    story.append(p('03. Indicadores del periodo',heading)); mt=Table([[[p(v,num),p(label,center)] for v,label in metrics]],colWidths=[512/3]*3); mt.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),HexColor('#'+PALE)),('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),8)])); story.append(mt)
    story.append(p('04. Continuidad y seguimiento',heading)); story.extend(p(x) for x in follow or ['No se registraron actividades pendientes, suspendidas o en proceso.'])
    story.append(KeepTogether([Spacer(1,20),p('____________________________',center),p(data['nombre'],center),p('Responsable académico',center)]))
    def frame(c,d):
        c.setFillColor(HexColor('#'+BLUE)); c.setFont('Helvetica-Bold',12); c.drawString(50,760,'SISDA'); c.setFont('Helvetica',8); c.drawString(94,760,'Sistema Integral de Seguimiento y Desarrollo Académico'); c.setStrokeColor(HexColor('#'+BLUE)); c.line(50,751,562,751); c.line(50,36,562,36); c.drawString(50,24,'SISDA | '+data['folio']); c.drawRightString(562,24,f'Página {d.page}')
    doc.build(story,onFirstPage=frame,onLaterPages=frame); return b.getvalue()
