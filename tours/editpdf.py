import pymupdf as fitz
src,dst=__import__('sys').argv[1:3]
d=fitz.open(src); p=d[1]
FM="/usr/share/fonts/opentype/inter/Inter-Medium.otf"; FB="/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
WHITE=(1,1,1); ORANGE=(0xff/255,0xaa/255,0x4a/255)
spans=[]
for b in p.get_text('dict')['blocks']:
  for l in b.get('lines',[]):
    for s in l['spans']: spans.append(s)
def find(txt):
  r=[s for s in spans if s['text']==txt]; assert len(r)==1,(txt,len(r)); return r[0]
# (old text, new text, is_time)
edits=[
 ("Arrival in Karakol, check-in, rest.","Arrival in Karakol, equipment fitting at the rental, check-in.",0),
 ("09:00","07:30",1),
 ("Breakfast. After the late arrival, we let you sleep in.","Breakfast at the hotel.",0),
 ("09:45","08:30",1),
 ("Transfer to the ski base (15–20 minutes).","Departure to the ski base (15–20 minutes).",0),
 ("10:05","08:50",1),
 ("Picking up rental equipment, buying ski passes. Beginners start their","Buying ski passes: the equipment is already fitted. Beginners start",0),
 ("lesson with an instructor.","their lesson with an instructor.",0),
 ("10:45–13:00","09:00–13:00",1),
 ("14:00–16:00","14:00–15:45",1),
 ("16:15","16:00",1),
]
plan=[]
for old,new,t in edits:
  s=find(old); plan.append((s,new,t))
  p.add_redact_annot(fitz.Rect(s['bbox']),fill=False)
p.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE,graphics=fitz.PDF_REDACT_LINE_ART_NONE)
for s,new,t in plan:
  f=FB if t else FM; name="InterXB" if t else "InterMd"
  w=fitz.Font(fontfile=f).text_length(new,fontsize=s['size'])
  assert s['origin'][0]+w<540,(new,s['origin'][0]+w)
  p.insert_text(s['origin'],new,fontsize=s['size'],fontfile=f,fontname=name,color=ORANGE if t else WHITE)
d.save(dst,garbage=3,deflate=True)
print("saved")
