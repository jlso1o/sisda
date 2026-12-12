from io import BytesIO
from collections import Counter
from xml.sax.saxutils import escape
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, KeepTogether
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import letter

TITLE='Informe de actividades académicas'
def blocks(data):
    yield ('meta',f"Periodo: {data['inicio']} al {data['fin']}  |  Folio: {data['folio']}")
    yield ('meta',data['nombre'] + (' · '+data['area'] if data.get('area') else ''))
    acts=data['actividades']; counts=Counter(r['estatus'] for r in acts)
    yield ('h','Síntesis del periodo')
    yield ('p',f"Actividades registradas: {len(acts)}. Concluidas: {counts['Concluido']}. En proceso: {counts['En proceso']}. Pendientes: {counts['Pendiente']}. Suspendidas: {counts['Suspendido']}.")
    if data['tipo']=='Detallado':
        hours=[float(r['horas']) for r in acts if r.get('horas') is not None]
        yield ('p',f'Horas registradas: {sum(hours):g} ({len(hours)} de {len(acts)} actividades con dato).')
    current=None
    for r in acts:
        if current!=r['eje']: current=r['eje']; yield ('h',current)
        yield ('sub',r['titulo'])
        yield ('p',r['descripcion'])
        for k,label in [('resultados','Resultados'),('contribucion','Contribución académica'),('producto','Producto')]:
            if r.get(k): yield ('p',label+': '+r[k])
        if data['tipo']=='Detallado':
            for k,label in [('fecha','Fecha'),('proyecto','Proyecto'),('vinculacion','Vinculación'),('objetivo','Objetivo'),('estatus','Estatus'),('horas','Horas'),('avance','Avance (%)'),('observaciones','Observaciones')]:
                if r.get(k) not in (None,''): yield ('p',label+': '+str(r[k]))
            for e in r.get('evidencias',[]): yield ('p','Evidencia: '+e['titulo']+(' — '+e['url'] if e.get('url') else ''))
    yield ('h','Responsable del informe')
    yield ('p',data['nombre'])

def word_report(data):
    d=Document(); sec=d.sections[0]; sec.top_margin=Inches(.7); sec.bottom_margin=Inches(.7)
    normal=d.styles['Normal']; normal.font.name='Calibri'; normal.font.size=Pt(10); normal.paragraph_format.space_after=Pt(5)
    for n in ['Title','Heading 1','Heading 2']: d.styles[n].font.color.rgb=RGBColor.from_string('183D54')
    d.add_paragraph('SISDA  |  SEGUIMIENTO Y DESARROLLO ACADÉMICO'); d.add_heading(TITLE,0)
    for k,t in blocks(data):
        if k=='h': d.add_heading(t,1)
        elif k=='sub': d.add_heading(t,2)
        else: d.add_paragraph(t)
    sec.footer.paragraphs[0].text='SISDA · '+data['folio']; b=BytesIO(); d.save(b); return b.getvalue()

def pdf_report(data):
    b=BytesIO(); doc=SimpleDocTemplate(b,pagesize=letter,rightMargin=48,leftMargin=48,topMargin=42,bottomMargin=48)
    s=getSampleStyleSheet(); color=HexColor('#183D54')
    styles={'h':ParagraphStyle('H',parent=s['Heading2'],textColor=color,keepWithNext=True,spaceBefore=12),'sub':ParagraphStyle('Sub',parent=s['Heading3'],textColor=color,keepWithNext=True),'p':ParagraphStyle('P',parent=s['BodyText'],fontSize=10,leading=14,spaceAfter=5,splitLongWords=True),'meta':s['BodyText']}
    story=[Paragraph('SISDA | SEGUIMIENTO Y DESARROLLO ACADÉMICO',s['BodyText']),Paragraph(TITLE,ParagraphStyle('T',parent=s['Title'],textColor=color)),Spacer(1,8)]
    for k,t in blocks(data): story.append(Paragraph(escape(str(t)).replace('\n','<br/>'),styles[k]))
    def footer(c,d):
        c.setFont('Helvetica',8); c.setFillColor(color); c.drawString(48,28,'SISDA · '+data['folio']); c.drawRightString(564,28,str(d.page))
    doc.build(story,onFirstPage=footer,onLaterPages=footer); return b.getvalue()
