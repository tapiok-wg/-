from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
O="/home/user/-/tandatravel-logo/v3/"
MID="#0B1633"; IV="#F4EEE2"; VER="#F2471C"
FF={}
def txt(s,w,size,x,y,track=0,fill="#000",anchor="start"):
    if w not in FF: FF[w]=TTFont(f"/usr/share/fonts/opentype/inter/Inter-{w}.otf")
    f=FF[w]; gs=f.getGlyphSet(); cm=f.getBestCmap(); sc=size/f['head'].unitsPerEm
    tw=sum(gs[cm[ord(c)]].width*sc for c in s)+track*(len(s)-1)
    if anchor=="middle": x-=tw/2
    if anchor=="end": x-=tw
    pen=SVGPathPen(gs); cx=0
    for c in s:
        g=cm[ord(c)]; gs[g].draw(TransformPen(pen,(sc,0,0,-sc,x+cx,y))); cx+=gs[g].width*sc+track
    return f'<path fill="{fill}" d="{pen.getCommands()}"/>',tw

# ---------- SYMBOL (240 grid): T whose stem turns and leaves the frame + vermilion point
def symbol(ink,dot,x=0,y=0,s=1):
    p=(f'<g transform="translate({x},{y}) scale({s})">'
       f'<path fill="{ink}" d="M0 0H240V60H210V150A90 90 0 0 0 0 0 0 0 0 0Z"/>'.replace('A90 90 0 0 0 0 0 0 0 0 0','') +
       '</g>')
    d=("M0 0H240V60H210V150"            # bar + right edge of stem
       "A30 30 0 0 0 240 180"           # inner turn
       "V240"
       "A90 90 0 0 1 150 150"           # outer turn back up
       "V60H0Z")
    return (f'<g transform="translate({x},{y}) scale({s})"><path fill="{ink}" d="{d}"/>'
            f'<circle cx="72" cy="168" r="42" fill="{dot}"/></g>')

# ---------- CUSTOM WORDMARK "tanda" (x-height 120, stroke 30)
def L_t(x,B):
    return (f'M{x} {B-165}h30v90'
            f'A45 45 0 0 0 {x+75} {B-30}V{B}'
            f'A75 75 0 0 1 {x} {B-75}Z'
            f'M{x+30} {B-120}h45v30h-45Z'),75
def ring(cx,cy):
    return f'M{cx-60} {cy}a60 60 0 1 0 120 0a60 60 0 1 0 -120 0Z M{cx-30} {cy}a30 30 0 1 1 60 0a30 30 0 1 1 -60 0Z'
def L_a(x,B): return ring(x+60,B-60)+'|'+f'M{x+90} {B-120}h30v120h-30Z',120
def L_d(x,B): return ring(x+60,B-60)+'|'+f'M{x+90} {B-195}h30v195h-30Z',120
def L_n(x,B):
    return (f'M{x} {B-120}h30v120h-30Z|'
            f'M{x} {B-60}A60 60 0 0 1 {x+120} {B-60}V{B}h-30V{B-60}A30 30 0 0 0 {x+30} {B-60}Z'),120
def wordmark(ink,x=0,B=195,s=1,acc=None):
    d='';cx=0
    for f,gap in ((L_t,14),(L_a,16),(L_n,16),(L_d,16),(L_a,0)):
        p,w=f(cx,B); d+=p+'|'; cx+=w+gap
    d=d.replace('Z M','Z|M').replace('ZM','Z|M') if False else d
    parts=[p for p in d.split('|') if p]
    out=f'<g transform="translate({x},0) scale({s})">'+''.join(f'<path fill="{ink}" fill-rule="evenodd" d="{p}"/>' for p in parts)
    if acc: out+=f'<circle cx="{cx+28}" cy="{B-15}" r="15" fill="{acc}"/>'
    return out+'</g>',cx+(58 if acc else 0)

def svg(W,H,c): return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">{c}</svg>'

# ---------- standalone files
open(O+"symbol-midnight.svg","w").write(svg(240,240,symbol(MID,VER)))
open(O+"symbol-ivory.svg","w").write(svg(400,400,f'<rect width="400" height="400" fill="{MID}"/>'+symbol(IV,VER,80,80)))
def lockup(bg,ink,fn):
    wm,ww=wordmark(ink,330,195,1,VER)
    sub,_=txt("TRAVEL.KG","Medium",30,334,320,track=12,fill=ink)
    W=330+ww+60
    c=(f'<rect width="{W}" height="380" fill="{bg}"/>' if bg else '')+symbol(ink,VER,40,70,0.95)+wm.replace('translate(330,0)','translate(330,45) ')+sub
    open(O+fn,"w").write(svg(W,380,c))
lockup(IV,MID,"lockup-ivory.svg"); lockup(MID,IV,"lockup-midnight.svg")
open(O+"avatar.svg","w").write(svg(1080,1080,f'<rect width="1080" height="1080" fill="{MID}"/>'+symbol(IV,VER,270,270,2.25)))

# ---------- BEHANCE BOARD 1600 x 2400
W=1600; c=f'<rect width="{W}" height="2400" fill="{IV}"/>'
def lab(s,x,y,col,anchor="start",size=15,w="Medium",tr=2): return txt(s,w,size,x,y,track=tr,fill=col,anchor=anchor)[0]
# 01 hero
c+=f'<rect width="{W}" height="1000" fill="{MID}"/>'
c+=symbol(IV,VER,560,250,2.0)
c+=lab("TANDA TRAVEL.KG",60,80,IV)+lab("VISUAL IDENTITY",W/2,80,IV,"middle")+lab("2027",W-60,80,IV,"end")
c+=lab("01 — SYMBOL",60,950,IV)+lab("EXPLORE / MOVE / DISCOVER",W-60,950,IV,"end")
c+=f'<rect x="60" y="100" width="{W-120}" height="1" fill="{IV}" opacity="0.25"/>'
# 02 wordmark
wm,ww=wordmark(MID,0,195,1.55,VER)
c+=wm.replace('translate(0,0)',f'translate({(W-ww*1.55)/2},1110)')
c+=lab("02 — WORDMARK",60,1500,MID)+lab("CUSTOM GEOMETRIC LETTERFORMS",W-60,1500,MID,"end")
c+=f'<rect x="60" y="1460" width="{W-120}" height="1" fill="{MID}" opacity="0.25"/>'
# 03 palette
pw=(W-120-40)/3; py=1560; ph=420
for i,(col,name,hx,tc) in enumerate(((MID,"MIDNIGHT","#0B1633",IV),(IV,"IVORY","#F4EEE2",MID),(VER,"VERMILION","#F2471C",IV))):
    x=60+i*(pw+20)
    c+=f'<rect x="{x}" y="{py}" width="{pw}" height="{ph}" fill="{col}"' + (f' stroke="{MID}" stroke-opacity="0.2"' if col==IV else '') + '/>'
    c+=lab(name,x+30,py+60,tc,size=26,w="SemiBold",tr=3)+lab(hx,x+30,py+ph-34,tc,size=18)
c+=lab("03 — COLOUR",60,2040,MID)
# 04 applications: avatar + poster + card
ay=2080; c+=f'<rect x="60" y="{ay}" width="{W-120}" height="260" fill="{MID}"/>'
c+=f'<circle cx="230" cy="{ay+130}" r="100" fill="{VER}"/>'+symbol(IV,MID,230-60,ay+70,0.5)
wm2,ww2=wordmark(IV,0,195,0.7,VER)
c+=wm2.replace('translate(0,0)',f'translate(420,{ay+20})')
c+=lab("TRAVEL.KG",425,ay+215,IV,size=20,tr=8)
c+=f'<rect x="{W-460}" y="{ay+40}" width="340" height="180" fill="{IV}"/>'+symbol(MID,VER,W-440,ay+60,0.25)
c+=lab("TANDATRAVEL.KG",W-140,ay+200,MID,"end",size=13)+lab("BISHKEK · KYRGYZSTAN",W-140,ay+178,MID,"end",size=11)
c+=lab("04 — APPLICATIONS",60,2380,MID)
open(O+"identity-board.svg","w").write(svg(W,2400,c))
print("ok")
