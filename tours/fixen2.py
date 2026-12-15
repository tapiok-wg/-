import pymupdf as fitz, sys
d=fitz.open(sys.argv[1]); I="/usr/share/fonts/opentype/inter/Inter-"
FB=I+"ExtraBold.otf"; FM=I+"Medium.otf"; FS=I+"SemiBold.otf"
OR=(1,0xaa/255,0x4a/255); W=(1,1,1)
def spans(p): return [s for b in p.get_text('dict')['blocks'] for l in b.get('lines',[]) for s in l['spans'] if s['text'].strip()]
def wrap(t,font,sz,maxw):
    F=fitz.Font(fontfile=font); out=[""]
    for w in t.split():
        c=(out[-1]+" "+w).strip()
        if F.text_length(c,fontsize=sz)>maxw and out[-1]: out.append(w)
        else: out[-1]=c
    return out
# Sunday rows (page 3)
p=d[2]; sun=[s for s in spans(p) if 90<s['bbox'][1]<280]
for s in sun: p.add_redact_annot(fitz.Rect(s['bbox']),fill=False)
# cover intro (page 1)
p0=d[0]; intro=[s for s in spans(p0) if 220<s['bbox'][1]<282]
for s in intro: p0.add_redact_annot(fitz.Rect(s['bbox']),fill=False)
for pg in (p,p0): pg.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE,graphics=fitz.PDF_REDACT_LINE_ART_NONE)
rows=[(104.2,"07:30","Breakfast at the hotel."),(128.2,"08:30","Departure to the ski base."),(151.5,"09:30","Buying ski passes."),
      (175.5,"10:00–13:00","Skiing."),(199.5,"14:00–17:00","Skiing."),(223.5,"17:00","We return the rental equipment."),
      (246.8,"18:30–19:00","Departure for Bishkek."),(270.8,"01:00–02:00","Arrival in Bishkek at the meeting point, with a stop in Cholpon-Ata.")]
for y,tm,t in rows:
    p.insert_text((74.2,y),tm,fontsize=11.2,fontfile=FB,fontname="InterXB",color=OR)
    ln=wrap(t,FM,11.2,372); assert len(ln)==1,ln
    p.insert_text((162.8,y),t,fontsize=11.2,fontfile=FM,fontname="InterMd",color=W)
ln=wrap("From Friday evening to late Sunday night, 2 nights: a drive along Lake Issyk-Kul, two full days of skiing at the ski base, and hot springs.",FS,12.8,430)
assert len(ln)<=3,ln
for i,l in enumerate(ln): p0.insert_text((52.5,238.5+i*18.7),l,fontsize=12.8,fontfile=FS,fontname="InterSB",color=W)
d.save(sys.argv[2],garbage=3,deflate=True); print("en ok")
