import pymupdf as fitz, sys
src,dst=sys.argv[1:3]
d=fitz.open(src); p=d[1]
FM="/usr/share/fonts/opentype/inter/Inter-Medium.otf"; FB="/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
WHITE=(1,1,1); ORANGE=(1,0xaa/255,0x4a/255); DOT=(0.949,0.5412,0.1176)
spans=[s for b in p.get_text('dict')['blocks'] for l in b.get('lines',[]) for s in l['spans'] if s['text'].strip()]
sat=[s for s in spans if 460<s['bbox'][1]<690 and s['bbox'][0]<540]
# rows keyed by baseline y
rows={}
for s in sat: rows.setdefault(round(s['origin'][1],1),[]).append(s)
ys=sorted(rows); print(ys)
# row baselines in order; lunch row is the one whose text says Lunch
lunch=[y for y in ys if any('Lunch' in s['text'] for s in rows[y])][0]
li=ys.index(lunch)
move=ys[li+1:]; targets=ys[li:-1]
redact=[s for y in ys[li:] for s in rows[y]]
dep=[s for s in sat if s['text']=='Departure to the ski base (15–20 minutes).'][0]
redact.append(dep)
for s in redact: p.add_redact_annot(fitz.Rect(s['bbox']),fill=False)
# timeline line + dots (fully covered -> removed; panel is not fully covered)
p.add_redact_annot(fitz.Rect(55,465,65,690),fill=False)
p.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE,graphics=fitz.PDF_REDACT_LINE_ART_REMOVE_IF_COVERED)
def put(s,y,text=None):
    t=text or s['text']; bold='ExtraBold' in s['font'] or s['font']=='InterXB' or s['color']==0xffaa4a
    p.insert_text((s['origin'][0],y),t,fontsize=s['size'],fontfile=FB if bold else FM,fontname='InterXB' if bold else 'InterMd',color=ORANGE if bold else WHITE)
put(dep,dep['origin'][1],'Departure to the ski base.')
for y_from,y_to in zip(move,targets):
    for s in rows[y_from]: put(s,y_to)
# redraw timeline: dots at original positions minus the last one
dots=[468.75,492.75,516.75,556.5,580.5,604.5,628.5,651.75,675.75][:-1]
sh=p.new_shape(); sh.draw_rect(fitz.Rect(59.25,471.0,60.75,dots[-1]+3.75+1.5)); sh.finish(fill=WHITE,color=None,fill_opacity=0.2196); sh.commit()
for y in dots:
    sh=p.new_shape(); sh.draw_circle((60,y+3.75),3.75); sh.finish(fill=DOT,color=None); sh.commit()
d.save(dst,garbage=3,deflate=True); print("saved")
