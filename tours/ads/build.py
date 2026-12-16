# Ad creatives for Meta targeting: 3 offers x 3 formats (1080x1080, 1080x1350, 1080x1920).
# Story format keeps text out of the top 270px and bottom 380px (Meta UI safe zones).
import os
LOGO = ('<svg viewBox="160 590 640 250"><defs><clipPath id="sk{id}"><path d="M170 818 C280 760 400 690 465 668 '
        'C500 660 560 720 640 755 C700 775 750 790 785 808 L941 808 L941 0 L0 0 L0 818Z"/></clipPath></defs>'
        '<circle cx="618" cy="690" r="88" fill="#F57C00" clip-path="url(#sk{id})"/><g fill="none" stroke="#fff" '
        'stroke-linecap="round"><path stroke-width="16" d="M170 818 C280 760 400 690 465 668 C500 660 560 720 640 755 '
        'C700 775 750 790 785 808"/><path stroke-width="13" d="M285 808 C340 760 380 735 420 712"/><path stroke-width="14" '
        'd="M470 830 C540 795 640 772 785 808"/></g></svg>')

OFFERS = {
 "tour": dict(bg="bg1.jpg", l1="[ 3 ДНЯ · 2 КУРОРТА ]", l2="ВЫЕЗД КАЖДУЮ ПЯТНИЦУ",
   h="ГОРНОЛЫЖНЫЙ<br>ТУР В КАРАКОЛ", pill="ОТ 5 900 СОМ",
   body='<div class="list"><span>Трансфер</span><span>Жильё</span><span>Ски-пасс</span><span>Горячие источники</span></div>',
   orng="Ала-Тоо Резорт + база «Каракол»", cta="Забронировать в WhatsApp"),
 "prices": dict(bg="bg3.jpg", l1="[ ГОРНОЛЫЖНЫЙ ТУР ]", l2="КАРАКОЛ · 3 ДНЯ",
   h="ВЫБЕРИ<br>СВОЙ ТАРИФ", pill=None,
   body='<div class="tar"><div><b>Эконом</b><s>5 900</s></div><div class="hot"><b>Стандарт</b><s>7 500</s></div><div><b>VIP</b><s>11 900</s></div></div><div class="som">сом за человека</div>',
   orng="6 друзей — 1 место бесплатно", cta="Узнать подробности"),
 "beginner": dict(bg="bg2.jpg", l1="[ АЛА-ТОО · КАРАКОЛ ]", l2="ГОРНОЛЫЖНЫЙ ТУР",
   h="НИКОГДА<br>НЕ КАТАЛСЯ?", pill="НАУЧИМ БЕСПЛАТНО",
   body='<div class="sub">Инструктор поставит на лыжи<br>и поможет сделать первые шаги</div>',
   orng="Костёр у Иссык-Куля и дискотека", cta="Записаться в группу"),
}
SIZES = {"1x1": (1080, 1080), "4x5": (1080, 1350), "9x16": (1080, 1920)}

css = """*{box-sizing:border-box;margin:0;padding:0}body{font-family:Inter,sans-serif;background:#111}
.c{width:1080px;position:relative;overflow:hidden;background-size:cover;background-position:center;color:#fff;margin-bottom:20px}
.c::before{content:"";position:absolute;inset:0;background:linear-gradient(180deg,rgba(1,26,21,.78) 0%,rgba(2,42,34,.45) 45%,rgba(2,42,34,.38) 70%,rgba(1,26,21,.75) 100%)}
.c::after{content:"";position:absolute;inset:0;background:#0A6B52;mix-blend-mode:color;opacity:.18}
.in{position:absolute;left:0;right:0;z-index:2;display:flex;flex-direction:column;align-items:center;text-align:center}
.brand{display:flex;flex-direction:column;align-items:center}
.brand svg{width:170px;height:64px}.brand .w{font-weight:900;font-style:italic;font-size:44px;letter-spacing:-1px;line-height:1;margin-top:4px}
.brand .w b{color:#F57C00}.brand .tc{display:flex;align-items:center;gap:12px;font-weight:600;font-size:15px;letter-spacing:5px;margin-top:8px}
.brand .tc i{width:30px;height:2px;background:#fff;opacity:.8}
.l1{font-weight:800;font-size:36px;letter-spacing:11px}.l2{margin-top:12px;font-weight:700;font-size:28px;letter-spacing:10px;opacity:.95}
h1{text-shadow:0 4px 30px rgba(0,0,0,.45);font-weight:800;font-size:104px;line-height:.95;letter-spacing:-3px;text-shadow:0 4px 30px rgba(0,0,0,.3)}
.pill{background:#fff;color:#033529;border-radius:60px;padding:16px 56px;font-weight:800;font-size:50px;letter-spacing:1px}
.list{display:flex;flex-wrap:wrap;justify-content:center;gap:14px;max-width:900px}
.list span{border:2px solid rgba(255,255,255,.75);border-radius:40px;padding:10px 26px;font-weight:700;font-size:30px;background:rgba(1,26,21,.35)}
.tar{display:flex;gap:18px}.tar div{width:270px;background:rgba(255,255,255,.96);color:#033529;border-radius:28px;padding:22px 0 20px;display:flex;flex-direction:column;align-items:center}
.tar b{font-size:30px;font-weight:700}.tar s{text-decoration:none;font-size:62px;font-weight:900;letter-spacing:-2px;margin-top:2px}
.tar .hot{background:#F57C00;color:#fff;transform:scale(1.06)}.som{margin-top:14px;font-weight:600;font-size:28px;opacity:.9}
.sub{font-weight:600;font-size:38px;line-height:1.3;text-shadow:0 2px 14px rgba(0,0,0,.5)}
.or{color:#FF9A2E;background:rgba(1,26,21,.72);border-radius:20px;padding:8px 26px;font-weight:800;font-size:42px;letter-spacing:-1px;text-shadow:0 2px 16px rgba(0,0,0,.4)}
.cta{background:#F57C00;border-radius:60px;padding:24px 56px;font-weight:800;font-size:38px;box-shadow:0 10px 30px rgba(0,0,0,.3);display:flex;align-items:center;gap:14px}
.ph{font-weight:700;font-size:30px;letter-spacing:1px;opacity:.95}
"""
# vertical rhythm per format: (top, gaps scale)
LAY = {"1x1": (60, .62), "4x5": (130, .9), "9x16": (330, 1.1)}
out = ["<!DOCTYPE html><html><head><meta charset='utf-8'><style>", css, "</style></head><body>"]
for k, o in OFFERS.items():
    for sz, (w, h) in SIZES.items():
        i = f"{k}-{sz}"; top, g = LAY[sz]
        m = lambda px: f'style="margin-top:{round(px*g)}px"'
        pill = f'<div class="pill" {m(34)}>{o["pill"]}</div>' if o["pill"] else ""
        hs = 92 if sz == "1x1" else 104
        out.append(f'''<div class="c" id="{i}" style="height:{h}px;background-image:url({o["bg"]})"><div class="in" style="top:{top}px">
<div class="brand">{LOGO.format(id=i)}<div class="w">TANDA<b>.KG</b></div><div class="tc"><i></i>TRAVEL CLUB<i></i></div></div>
<div class="l1" {m(70)}>{o["l1"]}</div><div class="l2">{o["l2"]}</div>
<h1 style="margin-top:{round(26*g)}px;font-size:{hs}px">{o["h"]}</h1>{pill}
<div {m(36)}>{o["body"]}</div><div class="or" {m(40)}>{o["orng"]}</div>
<div class="cta" {m(44)}>{o["cta"]} →</div><div class="ph" {m(22)}>WhatsApp +996 708 470 500</div></div></div>''')
out.append("</body></html>")
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ads.html"), "w").write("\n".join(out))
print([f"{k}-{s}" for k in OFFERS for s in SIZES])
