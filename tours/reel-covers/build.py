# Generates reel-covers.html: 1080x1920 reel covers in the style of the TANDA.KG "АЛА-ТОО РЕЗОРТ" post.
# All text sits inside the central 1080x1440 zone so it survives the 3:4 profile-grid crop.
C = [
 ("r1", "[ 18 ДЕКАБРЯ · 3 ДНЯ ]", "ГОРНОЛЫЖНЫЙ ТУР", "МОЖЕТ<br>ПОТОМ?", "ОТ 5 900 СОМ", "Потом мы умрём.", "ЕДЕМ В КАРАКОЛ", "🎁 6 ДРУЗЕЙ — МЕСТО БЕСПЛАТНО"),
 ("r2", "[ АЛА-ТОО · КАРАКОЛ ]", "ВЫЕЗД КАЖДУЮ ПЯТНИЦУ", "ЧЕЛ,<br>ПРОСНИСЬ", "+ КАРАКОЛ", "Турция подождёт", "3 ДНЯ ИЗ БИШКЕКА", "💬 НАПИШИ «КАРАКОЛ» В КОММЕНТАХ"),
 ("r3", "[ 3 ДНЯ · 2 КУРОРТА ]", "ИСТОЧНИКИ · КОСТЁР", "НУЖНО<br>ОТДОХНУТЬ", "Я В КАРАКОЛЕ", "Психолог одобрил", "ВЫЕЗД КАЖДУЮ ПЯТНИЦУ", "🎿 НОВИЧКОВ НАУЧИМ БЕСПЛАТНО"),
 ("r4", "[ 11 ДЕКАБРЯ · 3 ДНЯ ]", "ГОРНОЛЫЖНЫЙ ТУР", "ВЫБРАЛСЯ<br>В ГОРЫ", "ОТ 5 900 СОМ", "Сохрани, чтобы не потерять", "АЛА-ТОО + КАРАКОЛ", "🎁 6 ДРУЗЕЙ — МЕСТО БЕСПЛАТНО"),
 ("r5", "[ 3 ДНЯ · 2 КУРОРТА ]", "ГОРНОЛЫЖНЫЙ ТУР", "АЛА-ТОО<br>РЕЗОРТ", "+ КАРАКОЛ", "Повторим этой зимой?", "ВЫЕЗД КАЖДУЮ ПЯТНИЦУ", "🎿 НОВИЧКОВ НАУЧИМ БЕСПЛАТНО"),
 ("r6", "[ 3 ДНЯ · 2 НОЧИ ]", "ПЯТНИЦА — ВОСКРЕСЕНЬЕ", "ЧТО<br>ВХОДИТ", "ГИД · ТРАНСФЕР · ОТЕЛЬ", "Катаемся в 2 местах", "КАРАКОЛ + АЛА-ТОО", "📩 ПОДРОБНОСТИ В ДИРЕКТ"),
 ("r7", "[ 3 ДНЯ ИЗ БИШКЕКА ]", "ЖИЛЬЁ · СКИ-ПАСС · ИСТОЧНИКИ", "ЦЕНЫ<br>НА ТУР", "ЭКОНОМ 5 900", "Стандарт — 7 500 сом", "ТРАНСФЕР УЖЕ ВКЛЮЧЁН", "💬 WHATSAPP +996 708 470 500"),
 ("r8", "[ КАРАКОЛ · ЗИМА ]", "ГОРНОЛЫЖНЫЙ ТУР", "КАЖДУЮ<br>ЗИМУ", "СЮДА ВОЗВРАЩАЮТСЯ", "Отметь, с кем поедешь", "ОТ 5 900 СОМ", "💬 ПИШИ В WHATSAPP"),
 ("r9", "[ ЗИМНИЕ ТУРЫ ]", "ПО КЫРГЫЗСТАНУ", "СОБИРАЕМ<br>ГРУППЫ", "+ КАРАКОЛ", "Новые знакомства", "ГОРЫ · СНЕГ · ЭМОЦИИ", "📩 БРОНЬ В ДИРЕКТ"),
]
css = """*{box-sizing:border-box;margin:0;padding:0}
body{font-family:Inter,sans-serif;background:#111}
.c{width:1080px;height:1920px;position:relative;overflow:hidden;background-size:cover;background-position:center;color:#fff;margin-bottom:20px}
.c::before{content:"";position:absolute;inset:0;background:linear-gradient(180deg,rgba(1,26,21,.80) 0%,rgba(2,42,34,.58) 32%,rgba(2,42,34,.50) 62%,rgba(1,26,21,.78) 100%)}
.c::after{content:"";position:absolute;inset:0;background:#0A6B52;mix-blend-mode:color;opacity:.55}
.in{z-index:2;position:absolute;left:0;right:0;top:300px;height:1320px;display:flex;flex-direction:column;align-items:center;text-align:center}
.brand{display:flex;flex-direction:column;align-items:center;margin-top:-40px}
.brand svg{width:190px;height:70px}
.brand .w{font-weight:900;font-style:italic;font-size:50px;letter-spacing:-1px;line-height:1;margin-top:4px}
.brand .w b{color:#F57C00}
.brand .tc{display:flex;align-items:center;gap:14px;font-weight:600;font-size:17px;letter-spacing:5px;margin-top:8px}
.brand .tc i{width:36px;height:2px;background:#fff;opacity:.8}
.l1{margin-top:86px;font-weight:800;font-size:40px;letter-spacing:12px}
.l2{margin-top:14px;font-weight:700;font-size:34px;letter-spacing:12px}
h1{margin-top:30px;font-weight:800;font-size:132px;line-height:.93;letter-spacing:-3px;text-shadow:0 4px 30px rgba(0,0,0,.25)}
.pill{margin-top:34px;background:#fff;color:#033529;border-radius:60px;padding:16px 60px;font-weight:800;font-size:50px;letter-spacing:2px}
.or{margin-top:42px;color:#FF8A1A;font-weight:800;font-size:52px;letter-spacing:-1.5px;text-shadow:0 2px 16px rgba(0,0,0,.35)}
.wh{margin-top:20px;font-weight:800;font-size:40px;letter-spacing:-1px}
.cta{position:absolute;bottom:0;left:72px;background:#F57C00;border-radius:60px;padding:20px 38px;font-weight:800;font-size:34px;box-shadow:0 8px 30px rgba(0,0,0,.25)}
"""
out = ["<!DOCTYPE html><html><head><meta charset='utf-8'><style>", css, "</style></head><body>"]
for n, l1, l2, h, pill, orng, wh, cta in C:
    out.append(f"""<div class="c" id="{n}" style="background-image:url(bg-{n}.jpg)"><div class="in">
<div class="brand"><svg viewBox="160 590 640 250"><defs><clipPath id="sk{n}"><path d="M170 818 C280 760 400 690 465 668 C500 660 560 720 640 755 C700 775 750 790 785 808 L941 808 L941 0 L0 0 L0 818Z"/></clipPath></defs><circle cx="618" cy="690" r="88" fill="#F57C00" clip-path="url(#sk{n})"/><g fill="none" stroke="#fff" stroke-linecap="round"><path stroke-width="16" d="M170 818 C280 760 400 690 465 668 C500 660 560 720 640 755 C700 775 750 790 785 808"/><path stroke-width="13" d="M285 808 C340 760 380 735 420 712"/><path stroke-width="14" d="M470 830 C540 795 640 772 785 808"/></g></svg><div class="w">TANDA<b>.KG</b></div><div class="tc"><i></i>TRAVEL CLUB<i></i></div></div><div class="l1">{l1}</div><div class="l2">{l2}</div>
<h1>{h}</h1><div class="pill">{pill}</div><div class="or">{orng}</div><div class="wh">{wh}</div><div class="cta">{cta}</div></div></div>""")
out.append("</body></html>")
open(__file__.replace("build.py", "reel-covers.html"), "w").write("\n".join(out))
