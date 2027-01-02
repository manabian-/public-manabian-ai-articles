import json,sys,html
from pathlib import Path
def render(data,out,ext):
 out=Path(out);out.mkdir(exist_ok=True,parents=True)
 f=out/('report_'+ext+'.'+ext)
 font='Noto Sans CJK JP';navy='183153';title='月次売上報告';month=data['month'];note='検証用の架空データ'
 a=data['items'];n=len(a);miss=sum(i['yen']==None for i in a);tot=sum(i['yen'] or 0 for i in a)
 label='暫定合計' if miss else '合計'
 head=['番号','部門','売上（円）']
 rows=[[str(i['id']),i['department'],'未入力' if i['yen']==None else format(i['yen'],',')] for i in a]
 info=f'{label}　{tot:,} 円　　全 {n} 行　　未入力 {miss} 件'
 if ext=='html':
  tr=lambda row,t:'<tr>'+''.join(f'<{t}>{html.escape(v)}</{t}>' for v in row)+'</tr>'
  f.write_text(f'''<!doctype html><html lang="ja"><meta charset="utf-8"><title>{title}</title><style>
@page{{size:A4;margin:15mm}}body{{font:11pt "{font}",sans-serif;color:#183153;max-width:180mm;margin:auto;padding:12mm 0}}
h1{{border-top:5px solid #137a78;padding-top:14px}}h2{{font-size:14pt;margin:22px 0 8px;break-after:avoid}}section{{background:#e9f5f4;padding:14px;font-weight:bold}}
table{{width:100%;border-collapse:collapse;font-size:10pt}}th,td{{padding:7px;text-align:left;border-bottom:1px solid #cbdde0}}th{{background:#183153;color:white}}td:last-child,th:last-child{{text-align:right}}tr{{break-inside:avoid}}@media print{{body{{padding:0}}}}</style>
<h1>{title}</h1>{month}<h2>概要</h2><section>{info}</section><h2>明細</h2><table><thead>{tr(head,'th')}</thead><tbody>{''.join(tr(r,'td') for r in rows)}</tbody></table><h2>注記</h2>{note}</html>''')
 elif ext=='docx':
  from docx import Document
  from docx.shared import Mm,Pt,RGBColor
  from docx.oxml import OxmlElement
  from docx.oxml.ns import qn
  d=Document();s=d.sections[0];s.page_width=Mm(210);s.page_height=Mm(297);s.top_margin=s.bottom_margin=s.left_margin=s.right_margin=Mm(15)
  for k,size in zip(['Normal','Title','Heading 1'],[10,24,15]):
   st=d.styles[k];st.font.name=font;st.font.size=Pt(size);st.font.color.rgb=RGBColor.from_string(navy)
   st.element.rPr.rFonts.set(qn('w:eastAsia'),font)
  d.add_heading(title,0);d.add_paragraph(month);d.add_heading('概要',1);d.add_paragraph(info);d.add_heading('明細',1)
  t=d.add_table(rows=0,cols=3);t.autofit=False;t.style='Light Shading Accent 1'
  for c,w in zip(t.columns,[18,122,39]):c.width=Mm(w)
  for j,row in enumerate([head]+rows):
   r=t.add_row();r.height=Mm(9)
   if j==0:r._tr.get_or_add_trPr().append(OxmlElement('w:tblHeader'))
   for k,(c,v,w) in enumerate(zip(r.cells,row,[18,122,39])):
    if not j:
     bg=OxmlElement("w:shd");bg.set(qn("w:val"),"clear");bg.set(qn("w:color"),"auto");bg.set(qn("w:fill"),navy);c._tc.get_or_add_tcPr().append(bg)
    c.width=Mm(w);c.text=v;p=c.paragraphs[0];p.alignment=2 if k==2 else 0;p.paragraph_format.space_after=Pt(1)
    p.runs[0].font.color.rgb=RGBColor.from_string(navy if j else 'FFFFFF')
  d.add_heading('注記',1);d.add_paragraph(note);d.save(f)
 elif ext=='xlsx':
  import xlsxwriter
  b=xlsxwriter.Workbook(f);ss=[]
  def fmt(bg='FFFFFF',color=navy,bold=False,num='General'):
   return b.add_format(dict(font_name=font,font_size=11,bg_color='#'+bg,font_color='#'+color,bold=bold,valign='vcenter',num_format=num))
  h=fmt(navy,'FFFFFF',True);z=fmt('E9F5F4',navy,True);v=fmt();money=fmt(num='#,##0;[Red]-#,##0;0')
  for name in ['概要','明細','注記']:
   s=b.add_worksheet(name);ss.append(s);s.hide_gridlines(2);s.set_paper(9);s.fit_to_pages(1,0);s.set_default_row(26);s.set_column('A:A',16);s.set_column('B:B',65);s.set_column('C:C',19)
  s,t,u=ss
  s.merge_range('A1:C1',title+'　'+month+'　概要',h);s.write('A2',label+'（円）',z);s.write_formula('B2',f"=SUM('明細'!C2:C{n+1})",money,tot)
  for j,(k,value) in enumerate([('全行数',n),('未入力件数',miss)],2):s.write(j,0,k,z);s.write(j,1,value,v)
  s.write_formula('A2','=IF(B4>0,"暫定合計（円）","合計（円）")',z,label+'（円）')
  s.write_formula('B4',f"=ROWS('明細'!C2:C{n+1})-COUNT('明細'!C2:C{n+1})",v,miss)
  t.write_row(0,0,head,h);t.repeat_rows(0);t.freeze_panes(1,0)
  for j,i in enumerate(a,1):
   t.write_number(j,0,i['id'],v);t.write_string(j,1,i['department'],v)
   if i['yen']==None:t.write_string(j,2,'未入力',v)
   else:t.write_number(j,2,i['yen'],money)
  u.merge_range('A1:C1','注記',h);u.merge_range('A2:C2',note,v);b.close()
 elif ext=='pptx':
  from pptx import Presentation
  from pptx.util import Inches as I,Pt
  from pptx.dml.color import RGBColor as RGB
  from pptx.enum.text import PP_ALIGN
  from pptx.oxml.xmlchemy import OxmlElement
  d=Presentation();d.slide_width=I(13.33333);d.slide_height=I(7.5)
  def put(box,txt,sz,col=navy,bold=False,right=False):
   p=box.text_frame.paragraphs[0];p.alignment=PP_ALIGN.RIGHT if right else PP_ALIGN.LEFT
   r=p.add_run();r.text=txt;r.font.name=font;r.font.size=Pt(sz);r.font.bold=bold;r.font.color.rgb=RGB.from_string(col)
   ea=OxmlElement('a:ea');ea.set('typeface',font);r._r.get_or_add_rPr().append(ea)
  def box(x,y,w,txt,sz,col=navy):put(sl.shapes.add_textbox(I(x),I(y),I(w),I(.7)),txt,sz,col,True)
  def slide(sub):
   nonlocal sl
   sl=d.slides.add_slide(d.slide_layouts[6]);box(.7,.35,11,title+'　/　'+month,16,'137A78');box(.7,1,11,sub,30);box(12,6.85,1,str(len(d.slides)),12)
  sl=None;slide('概要');box(.7,2.6,11,f'{label}　{tot:,} 円',44);box(.7,4.3,11,f'全 {n} 行　　未入力 {miss} 件',24,'137A78')
  for j in range(0,n,8):
   slide('明細'+(f'　{1+j//8} / {(n+7)//8}' if n>8 else ''))
   rr=[head]+rows[j:j+8];t=sl.shapes.add_table(len(rr),3,I(.8),I(2),I(11.7),I(.51*len(rr))).table
   for c,w in zip(t.columns,[1.2,8.1,2.4]):c.width=I(w)
   for y,row in enumerate(rr):
    for x,val in enumerate(row):
     c=t.cell(y,x);c.fill.solid();c.fill.fore_color.rgb=RGB.from_string(navy if not y else ('EDF5F6' if y%2 else 'F8FAFB'));put(c,val,14,'FFFFFF' if not y else navy,not y,x==2)
  slide('注記');box(.7,2.7,11,note,28);d.save(f)
 return f
if __name__=='__main__':
 for ext in sys.argv[3:]:render(json.loads(Path(sys.argv[1]).read_text()),sys.argv[2],ext)
