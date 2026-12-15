import pymupdf as fitz, sys
d=fitz.open(sys.argv[1]); FB="/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"; OR=(1,0xaa/255,0x4a/255)
for pn,old,new in [(1,"08:50","09:30"),(1,"09:00–13:00","10:00–13:00"),(2,"09:00–12:30","09:30–12:30")]:
    p=d[pn]; sp=[s for b in p.get_text('dict')['blocks'] for l in b.get('lines',[]) for s in l['spans'] if s['text']==old]
    assert len(sp)==1,(old,len(sp)); s=sp[0]
    p.add_redact_annot(fitz.Rect(s['bbox']),fill=False); p.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE,graphics=fitz.PDF_REDACT_LINE_ART_NONE)
    p.insert_text(s['origin'],new,fontsize=s['size'],fontfile=FB,fontname="InterXB",color=OR)
d.save(sys.argv[2],garbage=3,deflate=True); print("en ok")
