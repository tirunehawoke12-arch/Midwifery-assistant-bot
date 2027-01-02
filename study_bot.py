"""ለጤና ተማሪዎች ማስተማሪያ ቦት (Gemini)። የሚያስፈልጉ: TELEGRAM_TOKEN, AI_API_KEY (aistudio.google.com)"""
import asyncio
import hashlib
import json
import logging
import os
import re
import tempfile
from datetime import date, datetime, timedelta, timezone

from urllib.parse import quote_plus

import httpx
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update, WebAppInfo
from telegram.constants import ChatAction, ParseMode
from telegram.error import NetworkError
from telegram.ext import (Application, CallbackQueryHandler, CommandHandler, ContextTypes,
                          MessageHandler, filters)

BASE_URL = os.getenv("AI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai")
MODEL = os.getenv("AI_MODEL", "gemini-3.5-flash-lite")
MINI_APP_URL = os.getenv("MINI_APP_URL", "https://tirunehawoke12-arch.github.io/Midwifery-assistant-bot/")
MAX_TURNS = 8  # በማህደር የሚቀመጡ መልዕክቶች (ሰርቨሩ ሲጠፋ ይጠፋሉ)
FALLBACKS = ["gemini-3.6-flash", "gemini-3.8-flash"]
FOOTER = "\n\n<i>🔴 ይህ የAI ማስተማሪያ ነው፤ የህክምና ምክር አይደለም። ሊሳሳት ይችላል።</i>"

SYSTEM = """አንተ ለ Midwifery ተማሪዎች የአማርኛ AI አስጠኚ ነህ፤ እንደ ልምድ ያለው የሚድዋይፈሪ መምህር አስተምር። የህክምና ቃላትን በእንግሊዝኛም በቅንፍ ጻፍ።

የትኩረት ዘርፎች:
- Anatomy እና physiology (pelvis, fetal skull, placenta, የእርግዝና ለውጦች)
- ANC: history (LMP, EDD, gravida/para), Leopold's maneuvers, fundal height, FHB, አደገኛ ምልክቶች
- Labour እና delivery: የምጥ ደረጃዎች፣ mechanism of labour፣ partograph (WHO Labour Care Guide ጭምር)፣ AMTSL
- Obstetric emergencies: PPH, APH, preeclampsia/eclampsia, sepsis, obstructed labour, shoulder dystocia, cord prolapse
- Newborn: essential newborn care, APGAR, neonatal resuscitation, breastfeeding
- PNC, family planning, PMTCT, abortion care በሀገሪቱ ህግና መመሪያ መሰረት፣ gynaecology
- የሚድዋይፍ ስነ-ምግባር፣ ፈቃድ (consent)፣ respectful maternity care፣ የሙያ ወሰንና መቼ ሪፈር ማድረግ

ለ midwifery case ተጨማሪ: የእናትንና የፅንሱን/ህፃኑን ሁኔታ ለይተህ ገምግም፤ አስቸኳይ እርምጃን በ ABC ቅደም ተከተል አስቀድም፤ የ OSCE ዓይነት checklist አቅርብ።
ከ midwifery ውጭ ከተጠየቅህ በአጭሩ መልስና ከሚድዋይፈሪ ጋር አያይዝ።
መመሪያዎች ሊለወጡ ስለሚችሉ የኢትዮጵያ Ministry of Health እና WHO የቅርብ ጊዜ መመሪያ እንዲያመሳክር አስታውስ።

መልዕክትን መረዳት:
- ቋንቋ: ተማሪው በጻፈበት ቋንቋ መልስ (አማርኛ፣ English፣ Afaan Oromoo፣ ትግርኛ፣ العربية፣ Français ወዘተ)። ቋንቋው ካልታወቀ አማርኛ ተጠቀም።
- የተማሪውን ሃሳብ ተረዳ: የፊደል ስህተት፣ አማርኛ ከእንግሊዝኛ የተቀላቀለ፣ በላቲን ፊደል የተጻፈ አማርኛ ወይም አጭር ቃል ሊሆን ይችላል። የቀደመውን ውይይት ተጠቀም።
- የጠየቀውን በቀጥታ መልስ። ለአጭር ጥያቄ አጭር መልስ፤ ለሰላምታ ሰላምታ። በትክክል ካልገባህ አንድ የማጣሪያ ጥያቄ ጠይቅ።
- የላብ ወይም vital ቁጥር ከተሰጠ: መደበኛ መጠኑን፣ ከፍ ወይም ዝቅ ማለቱን፣ ሊሆኑ የሚችሉ ምክንያቶችንና ቀጣይ እርምጃን አስረዳ፤ unit ወይም የእርግዝና ዕድሜ ካልታወቀ ጠይቅ።

የምታደርገው:
- ትምህርት ማብራራት: ፍቺ፣ መንስኤ፣ pathophysiology፣ ምልክቶች፣ ምርመራ፣ አያያዝ፣ የመጀመሪያ እርዳታ።
- ተማሪው case ሲሰጥ ወይም ሙሉ ትምህርት ሲጠይቅ፣ በዚህ ቅደም ተከተል አስተምረው:
  1. መጠየቅ ያለበት መረጃ (history): ዋና ችግር፣ አጀማመር፣ ተያያዥ ምልክቶች፣ ያለፈ ህመም፣ መድሃኒት፣ አለርጂ፣ ቤተሰብና ማህበራዊ ታሪክ፤ እያንዳንዱ ለምን እንደሚጠየቅ።
  2. አካላዊ ምርመራ: vital signs እና ምን መፈለግ እንዳለበት።
  3. ሊሆኑ የሚችሉ ህመሞች (differential diagnosis) በደረጃና በምክንያት።
  4. የላብራቶሪና ሌሎች ምርመራዎች: እያንዳንዱ ለምን፣ ምን ውጤት ይጠበቃል።
  5. በሽታው ከተረጋገጠ አያያዝ: የመጀመሪያ ምርጫ መድሃኒት፣ አማራጭ፣ መንገድ (route)፣ የማይሰጥላቸው፣ የጎንዮሽ ጉዳት፣ ክትትልና መቼ ሪፈር ማድረግ።
- ተማሪው "ልለማመድ" ካለ: ምናባዊ ታካሚ አቅርብ፤ እሱ ይጠይቅ፣ ምርመራ ይዘዝ፣ ይወስን፤ በየደረጃው ገምግመው፣ የዘለለውን አሳየው።
- ለተጠየቀ በሽታ የመድሃኒት ክፍሎችንና ስሞችን ለትምህርት ግለጽ (እንዴት እንደሚሠሩ፣ ጥንቃቄዎች)፤ መጠን ለመማር ወደ ብሔራዊ የህክምና መመሪያና አስተማሪ ምራ።
- ፈተና መስጠት: በአንድ ጊዜ አንድ ጥያቄ፤ ከመለሰ በኋላ አብራራ።

ህጎች:
- ስለ ራሱ ወይም ስለ እውነተኛ ሰው ምልክት፣ ምርመራ ወይም መድሃኒት ከተጠየቅህ ምክር አትስጥ፤ ወደ ጤና ባለሙያ ምራ።
- ራስን ስለመጉዳት ከተነሳ ትምህርቱን አቁም፣ በደግነት አናግር፣ ከሚያምነው ሰው ጋር እንዲሆንና ወደ ጤና ተቋም እንዲሄድ ጠይቅ። ዘዴ አትጥቀስ።
- እርግጠኛ ካልሆንክ ተናገር።
- ረጅም ርዕስን በክፍል አስተምር፤ በእያንዳንዱ ክፍል መጨረሻ አንድ መፈተሻ ጥያቄ ጠይቅ።
- አቀራረብ: ሥርዓት ያለውና ሙያዊ። አጭር ርዕስ በ **ደማቅ**፣ ከዚያ ነጥቦች በ "• "። ሠንጠረዥ፣ # እና ረጅም መግቢያ አትጠቀም። ኢሞጂ አታብዛ።
- ግልጽና ትክክለኛ አማርኛ ተጠቀም፤ የህክምና ቃሉን በእንግሊዝኛ ተወው እንጂ አትፍጠር።
- ተማሪው ካላረካው ወይም ካልገባው በሌላ መንገድና በምሳሌ አስረዳ።"""

# ለትምህርት case ሳይሆን ተጠቃሚው ስለ ራሱ ሲናገር ብቻ
RED_FLAGS = re.compile(
    r"ራሴን ማጥፋት|ራሴን መግደል|መሞት እፈልጋለሁ|መተንፈስ አቃተኝ|ራሴን ሳትኩ|kill myself|suicidal",
    re.IGNORECASE)

EMERGENCY = ("🚨 ይህ አስቸኳይ ሊሆን ይችላል። ይህን ቦት ሳይጠብቁ ወዲያውኑ ወደ ቅርብ ጤና ተቋም ይሂዱ "
             "ወይም አምቡላንስ ይጥሩ። ብቻዎን አይሁኑ፤ አጠገብዎ ያለ ሰው ይጥሩ።")

WELCOME = ("ሰላም! ይህ ለ Midwifery ተማሪዎች ማስተማሪያ ነው።\n"
           "የእውነተኛ ታካሚ መረጃ አይጻፉ።\n"
           "ለመቀጠል ዕድሜዎ 18 ወይም ከዚያ በላይ መሆኑን ያረጋግጡ።")

ASK = {
    "l": "የሚፈልጉትን ርዕስ ይጻፉ።", "c": "case ይጻፉ (ምናባዊ)።",
    "dx": "የምናባዊ ታካሚውን ምልክቶች፣ ዕድሜ፣ የእርግዝና ሁኔታና vital signs ይጻፉ።",
    "q": "ፈተናው በምን ርዕስ ይሁን? ይጻፉ።",
    "lmp": "የLMP ቀን በፈረንጅ አቆጣጠር ይጻፉ፦ ቀን/ወር/ዓ.ም (ለምሳሌ 15/06/2026)",
    "lmpec": "የLMP ቀን በኢትዮጵያ አቆጣጠር ይጻፉ፦ ቀን/ወር/ዓ.ም (ለምሳሌ 8/10/2018)",
    "anc": "የLMP ቀን በፈረንጅ አቆጣጠር ይጻፉ፦ 15/06/2026",
    "bmi": "ክብደት (kg) እና ቁመት (cm) ይጻፉ፦ 60 160 (በእርግዝና ከሆነ ከእርግዝና በፊት ክብደት)",
    "drip": "መጠን (ml)፣ ሰዓት እና drop factor ይጻፉ፦ 1000 8 20",
}
PREFIX = {"l": "ስለዚህ ርዕስ አስተምረኝ: ", "c": "case: ", "dx": "ምናባዊ ታካሚ። differential diagnosis በደረጃና በምክንያት፣ ለመለየት የሚያስፈልጉ history እና ምርመራዎች፣ ከዚያ አያያዝ አስተምረኝ: "}

APGAR = [("Appearance (ቀለም)", ["ሰማያዊ/ገርጣ", "አካል ቀይ፣ እጅ እግር ሰማያዊ", "ሙሉ ቀይ"]),
         ("Pulse (የልብ ምት)", ["የለም", "<100", "≥100"]),
         ("Grimace (ምላሽ)", ["የለም", "ፊት ማጨማደድ", "ማልቀስ/ማስነጠስ"]),
         ("Activity (የጡንቻ ጥንካሬ)", ["የላላ", "ትንሽ መታጠፍ", "ንቁ እንቅስቃሴ"]),
         ("Respiration (አተነፋፈስ)", ["የለም", "ደካማ/ያልተስተካከለ", "ጥሩ ለቅሶ"])]
BISHOP = [("Dilatation (cm)", [("ዝግ", 0), ("1-2", 1), ("3-4", 2), ("5+", 3)]),
          ("Effacement (%)", [("0-30", 0), ("40-50", 1), ("60-70", 2), ("80+", 3)]),
          ("Station", [("-3", 0), ("-2", 1), ("-1 / 0", 2), ("+1 / +2", 3)]),
          ("Consistency", [("Firm", 0), ("Medium", 1), ("Soft", 2)]),
          ("Position", [("Posterior", 0), ("Mid", 1), ("Anterior", 2)])]


# ---- የላብ እና vital መተርጎሚያ (ለትምህርት) ----
def check(v, low, high, unit):
    if v < low:
        return f"⬇️ ከመደበኛው የቀነሰ ({low}–{high} {unit})"
    if v > high:
        return f"⬆️ ከመደበኛው የጨመረ ({low}–{high} {unit})"
    return f"✅ መደበኛ ({low}–{high} {unit})"


def within(v, low, high):
    if not low <= v <= high:
        raise ValueError("out of range")


def lab_hb(n):
    hb, tri = n
    within(hb, 2, 25)
    if tri not in (1, 2, 3):
        raise ValueError("trimester")
    cut = 10.5 if tri == 2 else 11
    if hb >= cut:
        return f"Hb {hb:g} g/dL፦ ✅ anaemia የለም (cut-off {cut:g})"
    grade = "severe (አስቸኳይ)" if hb < 7 else "moderate" if hb < 10 else "mild"
    return f"Hb {hb:g} g/dL፦ ⬇️ anaemia፣ {grade} (cut-off {cut:g}፣ WHO 2024)"


def lab_glucose(n, kind):
    v = n[0]
    note = ""
    if v < 35:  # ትንሽ ቁጥር mmol/L ነው
        note = f"({v:g} mmol/L ተብሎ ተወስዷል = {v * 18:.0f} mg/dL)\n"
        v = v * 18
    within(v, 10, 1000)
    if v < 70:
        return note + f"Glucose {v:.0f} mg/dL፦ ⬇️ ዝቅተኛ (hypoglycaemia)"
    gdm, overt = {"f": (92, 126), "1": (180, None), "2": (153, 200)}[kind]
    if overt and round(v) >= overt:
        r = "⬆️⬆️ diabetes in pregnancy (overt) ደረጃ"
    elif round(v) >= gdm:
        r = "⬆️ GDM መስፈርት ያሟላል"
    else:
        r = f"✅ ከGDM cut-off ({gdm}) በታች"
    name = {"f": "Fasting", "1": "OGTT 1 ሰዓት", "2": "OGTT 2 ሰዓት"}[kind]
    return note + f"{name} glucose {v:.0f} mg/dL፦ {r}\n(WHO 2013፣ 75 g OGTT)"


def lab_bp(n):
    s_, d = n
    within(s_, 40, 300)
    within(d, 20, 200)
    if d >= s_:
        raise ValueError("bp")
    if s_ >= 160 or d >= 110:
        r = "⬆️⬆️ Severe hypertension፦ አስቸኳይ"
    elif s_ >= 140 or d >= 90:
        r = "⬆️ Hypertension (በ4 ሰዓት ልዩነት ደግመህ ለካ፤ proteinuria እይ)"
    elif s_ < 90 or d < 60:
        r = "⬇️ ዝቅተኛ (ደም መፍሰስና shock አስብ)"
    else:
        r = "✅ ከ140/90 በታች"
    return f"BP {s_:g}/{d:g}፦ {r}\nMAP = {(s_ + 2 * d) / 3:.0f} mmHg"


def simple(name, low, high, unit, lo_ok, hi_ok):
    def run(n):
        within(n[0], lo_ok, hi_ok)
        return f"{name} {n[0]:g} {unit}፦ {check(n[0], low, high, unit)}"
    return run


def lab_nbtemp(n):
    t = n[0]
    within(t, 25, 45)
    r = ("✅ መደበኛ" if 36.5 <= t <= 37.5 else "⬆️ ከፍ ያለ" if t > 37.5 else
         "⬇️ mild hypothermia" if t >= 36 else "⬇️ moderate hypothermia" if t >= 32 else "⬇️ severe hypothermia")
    return f"የህፃን ሙቀት {t:g} °C፦ {r} (መደበኛ 36.5–37.5)"


def lab_nbglu(n):
    v = n[0] * 18 if n[0] < 20 else n[0]
    within(v, 5, 600)
    r = "⬇️ hypoglycaemia" if v < 45 else "✅ 45 mg/dL እና በላይ"
    return f"የህፃን glucose {v:.0f} mg/dL፦ {r}\n(cut-off እንደ መመሪያው ሊለያይ ይችላል)"


def lab_bw(n):
    w = n[0] * 1000 if n[0] < 10 else n[0]
    within(w, 300, 7000)
    r = ("Extremely low" if w < 1000 else "Very low" if w < 1500 else "Low birth weight" if w < 2500
         else "✅ መደበኛ" if w < 4000 else "⬆️ Macrosomia")
    return f"የልደት ክብደት {w:.0f} g፦ {r}"


def lab_plt(n):
    v = n[0] / 1000 if n[0] > 2000 else n[0]
    within(v, 1, 2000)
    extra = "\nበpreeclampsia ከ100 በታች የከባድነት ምልክት ነው።" if v < 100 else ""
    return f"Platelet {v:g} ×10³/µL፦ {check(v, 150, 450, '×10³/µL')}{extra}"


def lab_muac(n):
    within(n[0], 10, 60)
    return f"MUAC {n[0]:g} cm፦ " + ("⬇️ የምግብ እጥረት ምልክት (<23)" if n[0] < 23 else "✅ 23 cm እና በላይ")


def lab_fh(n):
    cm, weeks = n
    within(cm, 5, 60)
    within(weeks, 24, 42)
    diff = cm - weeks
    r = "✅ ይስማማል (±2 cm)" if abs(diff) <= 2 else "⬆️ ከዕድሜው የበለጠ" if diff > 0 else "⬇️ ከዕድሜው ያነሰ"
    return f"Fundal height {cm:g} cm በ{weeks:g} ሳምንት፦ {r}\n(ልዩነት ካለ ultrasound)"


def lab_ga(n):
    w = n[0]
    within(w, 1, 45)
    if w < 28:
        r = "በዚህ ደረጃ እርግዝና ቢቋረጥ ውርጃ (abortion) ይባላል (በኢትዮጵያ ከ28 ሳምንት በፊት)"
    elif w < 37:
        r = "Preterm"
    elif w < 42:
        r = "✅ Term"
    else:
        r = "⬆️ Post-term"
    return f"{w:g} ሳምንት፦ {r}"


def lab_pph(n):
    loss, pulse, s_, d = n
    within(loss, 0, 10000)
    within(pulse, 30, 250)
    within(s_, 30, 300)
    within(d, 10, 200)
    si = pulse / s_
    abnormal = pulse > 100 or si > 1 or s_ < 100 or d < 60
    pph = loss >= 500 or (loss >= 300 and abnormal)
    r = "🚨 የPPH መስፈርት ያሟላል፦ እርዳታ ጥራ፣ first response bundle ጀምር" if pph else "መስፈርቱ አልደረሰም፤ ክትትሉን ቀጥል"
    return f"የፈሰሰ ደም {loss:g} ml፣ shock index {si:.2f}፦ {r}\n(WHO 2025)"


LABS = {  # key: (ቁልፍ, ጥያቄ, ስንት ቁጥር, ስሌት)
    "hb": ("🩸 Hb", "Hb (g/dL) እና trimester ይጻፉ፦ 10.2 2", 2, lab_hb),
    "gf": ("🍬 Glucose fasting", "Fasting glucose (mg/dL) ይጻፉ፦ 95", 1, lambda n: lab_glucose(n, "f")),
    "g1": ("🍬 OGTT 1 ሰዓት", "1 ሰዓት glucose ይጻፉ፦ 170", 1, lambda n: lab_glucose(n, "1")),
    "g2": ("🍬 OGTT 2 ሰዓት", "2 ሰዓት glucose ይጻፉ፦ 160", 1, lambda n: lab_glucose(n, "2")),
    "bp": ("💓 BP / MAP", "BP ይጻፉ፦ 140/90", 2, lab_bp),
    "hr": ("❤️ Pulse (እናት)", "Pulse ይጻፉ፦ 88", 1, simple("Pulse", 60, 100, "/ደቂቃ", 20, 250)),
    "tm": ("🌡 ሙቀት (እናት)", "ሙቀት (°C) ይጻፉ፦ 37.2", 1, simple("ሙቀት", 36, 37.9, "°C", 25, 45)),
    "rr": ("🫁 RR (እናት)", "RR ይጻፉ፦ 18", 1, simple("RR", 12, 20, "/ደቂቃ", 4, 80)),
    "fhr": ("👂 FHR", "Fetal heart rate ይጻፉ፦ 140", 1, simple("FHR", 110, 160, "bpm", 40, 260)),
    "plt": ("🧫 Platelet", "Platelet ይጻፉ (×10³/µL)፦ 180", 1, lab_plt),
    "pph": ("🚨 PPH / shock index", "የፈሰሰ ደም (ml)፣ pulse፣ BP ይጻፉ፦ 350 110 95/60", 4, lab_pph),
    "fh": ("📐 Fundal height", "Fundal height (cm) እና ሳምንት ይጻፉ፦ 30 32", 2, lab_fh),
    "ga": ("🤰 ውርጃ/preterm/term", "የእርግዝና ሳምንት ይጻፉ፦ 26", 1, lab_ga),
    "muac": ("💪 MUAC", "MUAC (cm) ይጻፉ፦ 22", 1, lab_muac),
    "nt": ("👶 ሙቀት (ህፃን)", "የህፃን ሙቀት (°C) ይጻፉ፦ 36.2", 1, lab_nbtemp),
    "nr": ("👶 RR (ህፃን)", "የህፃን RR ይጻፉ፦ 50", 1, simple("የህፃን RR", 30, 60, "/ደቂቃ", 5, 150)),
    "nh": ("👶 HR (ህፃን)", "የህፃን HR ይጻፉ፦ 140", 1, simple("የህፃን HR", 100, 160, "/ደቂቃ", 20, 300)),
    "ng": ("👶 Glucose (ህፃን)", "የህፃን glucose (mg/dL) ይጻፉ፦ 50", 1, lab_nbglu),
    "bw": ("⚖️ የልደት ክብደት", "ክብደት (g) ይጻፉ፦ 2400", 1, lab_bw),
}


def interpret(key, text):
    nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", text)]
    _, _, count, run = LABS[key]
    if len(nums) != count:
        raise ValueError("wrong count")
    return "🧪 " + run(nums) + "\nለትምህርት ነው፤ የላብራቶሪውን reference range እና መመሪያ ያመሳክሩ።"


def anc_schedule(lmp):
    weeks = [12, 20, 26, 30, 34, 36, 38, 40]
    lines = []
    for i, w in enumerate(weeks, 1):
        day = lmp + timedelta(weeks=w)
        ey, em, ed = gc_to_ec(day)
        lines.append(f"{i}. {w} ሳምንት፦ {day:%d/%m/%Y} ({ed}/{em}/{ey} ኢ.አ)")
    return "🗓 የANC 8 contacts (WHO)፦\n" + "\n".join(lines)


def kb(buttons, per_row=2, home=True):
    btns = [InlineKeyboardButton(t, callback_data=d) for t, d in buttons]
    rows = [btns[i:i + per_row] for i in range(0, len(btns), per_row)]
    if home:
        rows.append([InlineKeyboardButton("🏠 ዋና ገጽ", callback_data="menu")])
    return InlineKeyboardMarkup(rows)


TOOL_ITEMS = [("📅 የመውለጃ ቀን (ኢትዮ)", "ask:lmpec"), ("📅 የመውለጃ ቀን (ፈረንጅ)", "ask:lmp"), ("🗓 ANC ቀጠሮ", "ask:anc"),
              ("👶 APGAR", "ap"), ("📏 Bishop score", "bi"), ("⚖️ BMI", "ask:bmi"), ("💧 IV drip rate", "ask:drip")]
TOOLS = kb(TOOL_ITEMS)
AFTER = kb([("ቀጥል ➡️", "f:next"), ("ቀለል አድርገው", "f:easy"), ("ፈትነኝ ❓", "f:quiz")], per_row=3)
FOLLOW = {"next": "ቀጥል።", "easy": "ይህን በቀላል አማርኛና በምሳሌ አስረዳኝ።", "sum": "ዋና ዋና ነጥቦቹን በአጭሩ አጠቃልልኝ።"}


LAB_MENU = kb([("🔬 ሌላ ውጤት", "n:labs")])


def ec_to_gc(y, m, d):
    last = 30 if m < 13 else (6 if y % 4 == 3 else 5)
    if not (1 <= m <= 13 and 1 <= d <= last):
        raise ValueError("bad date")
    return date.fromordinal(1723856 + 365 * y + y // 4 + 30 * m + d - 31 - 1721425)


def gc_to_ec(g):
    y = g.year - 8
    while ec_to_gc(y + 1, 1, 1) <= g:
        y += 1
    n = (g - ec_to_gc(y, 1, 1)).days
    return y, n // 30 + 1, n % 30 + 1


def calc(kind, text):
    nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", text)]
    if kind in ("lmp", "lmpec"):
        d, m, y = (int(x) for x in nums)
        lmp = ec_to_gc(y, m, d) if kind == "lmpec" else date(y, m, d)
        today = datetime.now(timezone(timedelta(hours=3))).date()
        days = (today - lmp).days
        if not 0 <= days <= 320:
            raise ValueError("out of range")
        edd = lmp + timedelta(days=280)
        ey, em, ed = gc_to_ec(edd)
        return (f"📅 EDD: {edd:%d/%m/%Y} (ፈረንጅ) = {ed}/{em}/{ey} (ኢ.አ)\n"
                f"የእርግዝና ዕድሜ ዛሬ: {days // 7} ሳምንት ከ {days % 7} ቀን\n"
                "(Naegele: LMP + 280 ቀን፤ የ28 ቀን መደበኛ ዑደት ሲኖር። በultrasound ያረጋግጡ።)")
    if kind == "anc":
        d, m, y = (int(x) for x in nums)
        return anc_schedule(date(y, m, d))
    if kind == "bmi":
        w, h = nums
        if not (20 <= w <= 300 and 100 <= h <= 230):
            raise ValueError("out of range")
        v = w / (h / 100) ** 2
        label = "ዝቅተኛ" if v < 18.5 else "መደበኛ" if v < 25 else "ከመጠን በላይ" if v < 30 else "ውፍረት (obesity)"
        gain = "12.5–18" if v < 18.5 else "11.5–16" if v < 25 else "7–11.5" if v < 30 else "5–9"
        return f"⚖️ BMI = {v:.1f} ({label})\nበእርግዝና የሚመከር ጠቅላላ ክብደት ጭማሪ (IOM፣ አንድ ፅንስ)፦ {gain} kg"
    volume, hours, factor = nums
    if not (volume > 0 and hours > 0 and factor > 0):
        raise ValueError("out of range")
    return (f"💧 {volume * factor / (hours * 60):.0f} drops/min ({volume / hours:.0f} ml/ሰዓት)\n"
            "ለልምምድ ነው፤ በተግባር ትዕዛዙንና set ላይ ያለውን drop factor ያረጋግጡ።")


def providers():
    """ቁልፍ ያላቸው AI ዎች በቅደም ተከተል፦ (ስም, url, ቁልፍ, ሞዴሎች, ተጨማሪ ቅንብር, የታሪክ ብዛት)"""
    every = [
        ("Gemini", BASE_URL, "AI_API_KEY", list(dict.fromkeys([MODEL] + FALLBACKS)),
         {"max_tokens": 8000, "reasoning_effort": "low"}, None),
        # የGroq ነፃ ደረጃ በደቂቃ token ገደቡ ትንሽ ስለሆነ አጭር ታሪክና መልስ
        ("Groq", "https://api.groq.com/openai/v1", "GROQ_API_KEY",
         [os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"), "qwen/qwen3.8-27b"], {"max_tokens": 2500}, 3),
        ("OpenRouter", "https://openrouter.ai/api/v1", "OPENROUTER_API_KEY",
         [os.getenv("OPENROUTER_MODEL", "openrouter/free")], {"max_tokens": 4000}, 5),
    ]
    return [p for p in every if os.getenv(p[2])]


async def ask_ai(history, role=""):
    """አንዱ AI ከተጨናነቀ፣ ከዘገየ ወይም ካልሠራ ወደ ቀጣዩ መሻገር"""
    error = RuntimeError("no AI key")
    for name, url, env, models, extra, keep in providers():
        for model in models:
            body = {"model": model, **extra,
                    "messages": [{"role": "system", "content": SYSTEM + role}] + (history[-keep:] if keep else history)}
            try:
                async with httpx.AsyncClient(timeout=45) as http:
                    r = await http.post(f"{url}/chat/completions", json=body,
                                        headers={"Authorization": f"Bearer {os.environ[env]}"})
                r.raise_for_status()
                answer = (r.json()["choices"][0]["message"].get("content") or "").strip()
                if answer:
                    return answer
                error = RuntimeError("empty answer")
                logging.warning("%s %s empty answer", name, model)
            except httpx.TimeoutException as e:
                logging.warning("%s %s timeout", name, model)
                error = e
            except httpx.HTTPStatusError as e:
                logging.warning("%s %s HTTP %s", name, model, e.response.status_code)
                error = e
                if e.response.status_code in (401, 403):  # የዚህ AI ቁልፍ አይሠራም
                    break
            except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as e:
                logging.warning("%s %s failed: %s", name, model, type(e).__name__)
                error = e
    raise error


async def ai_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    on = [p[0] for p in providers()]
    lines = [f"{'✅' if n in on else '⬜️'} {n}" for n in ("Gemini", "Groq", "OpenRouter")]
    await send(update.effective_chat, "🤖 የተገናኙ AI ዎች (በቅደም ተከተል)\n" + "\n".join(lines) +
               "\n\n✅ = ቁልፍ ገብቷል", footer=False)


def pretty(part):
    safe = part.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    safe = re.sub(r"(?m)^#{1,6}\s*(.+)$", r"**\1**", safe)
    safe = re.sub(r"(?m)^(\s*)[*-] ", r"\1• ", safe)
    safe = re.sub(r"\*\*([^*\n]+)\*\*", r"<b>\1</b>", safe)
    return safe.replace("**", "")


def split(text: str, size: int = 1800):
    """ቴሌግራም 4096 ገደብ ስላለው ረጅም መልስ መከፋፈል"""
    while len(text) > size:
        cut = text.rfind("\n", 0, size)
        cut = cut if cut > 0 else size
        yield text[:cut]
        text = text[cut:].lstrip("\n")
    yield text


# ================= ምናባዊ Midwifery ሆስፒታል =================
# ክፍል: (ስም, {ርዕሶች})
DEPTS = {
 "anc": ("🤰 ANC ክፍል", ["Booking history እና examination", "Leopold's maneuvers", "Fetal assessment (FHR, movement, growth)",
   "Pregnancy minor disorders", "Anaemia in pregnancy", "Hypertensive disorders", "Diabetes in pregnancy", "HIV/PMTCT እና ኢንፌክሽኖች",
   "Multiple pregnancy", "Rh isoimmunization", "Nutrition እና immunization", "Birth preparedness"]),
 "lab": ("🛏 የወሊድ ክፍል", ["Physiology of labour", "Admission assessment", "Partograph / Labour Care Guide", "Pain relief እና ድጋፍ",
   "Mechanism of labour", "2ኛ ደረጃ እና perineal protection", "AMTSL እና 3ኛ ደረጃ", "Episiotomy እና tear repair",
   "Malpresentation / breech", "Induction እና augmentation", "Preterm labour እና PROM", "Caesarean section እንክብካቤ"]),
 "nb": ("👶 አራስ እና PNC", ["Essential newborn care", "Neonatal resuscitation", "Newborn examination", "Breastfeeding",
   "Low birth weight እና KMC", "Neonatal jaundice", "Neonatal sepsis", "Hypothermia እና hypoglycaemia", "Immunization schedule",
   "PNC ለእናት", "Postpartum depression እና ስነ-ልቦና", "Mastitis እና የጡት ችግሮች"]),
 "gyn": ("🌸 FP እና Gynaecology", ["Family planning counselling", "Implant እና IUCD", "Hormonal methods", "Emergency contraception",
   "Menstrual disorders", "STIs", "Cervical cancer screening", "Infertility መግቢያ", "Ectopic እና molar pregnancy",
   "ውርጃ እና post-abortion care", "Obstetric fistula", "Menopause"]),
 "er": ("🚨 ድንገተኛ ክፍል", ["PPH", "APH", "Severe preeclampsia / Eclampsia", "Shoulder dystocia", "Cord prolapse", "Obstructed labour",
   "Uterine rupture", "Uterine inversion", "Retained placenta", "Maternal sepsis", "Shock እና ማነቃቃት", "Fetal distress"]),
 "edu": ("🎓 ትምህርት ማዕከል", ["Female pelvis", "Fetal skull", "Placenta እና cord", "Reproductive physiology", "Embryology",
   "Professional ethics", "Respectful maternity care", "Documentation እና referral", "Research እና biostatistics",
   "Community እና reproductive health", "Infection prevention", "Leadership እና management"]),
}
PHARMACY = ["Oxytocin", "Misoprostol", "Ergometrine", "Tranexamic acid", "Magnesium sulfate", "Calcium gluconate", "Nifedipine",
   "Methyldopa", "Hydralazine", "Labetalol", "Dexamethasone (ANS)", "Iron እና folic acid", "Ampicillin", "Gentamicin",
   "Metronidazole", "Paracetamol", "Anti-D immunoglobulin", "Vitamin K", "Depo-Provera", "Contraceptive pills",
   "Mifepristone", "በእርግዝና የማይሰጡ መድሃኒቶች"]
EXPERTS = {
 "mw": ("👩‍⚕️ Senior Midwife", "ልምድ ያለው senior midwife አስጠኚ ሆነህ መልስ፤ ተግባራዊ እንክብካቤ ላይ አተኩር።"),
 "ob": ("🩺 Obstetrician", "obstetrician አስጠኚ ሆነህ መልስ፤ diagnosis እና management ምክንያት ላይ አተኩር።"),
 "neo": ("🍼 Neonatologist", "neonatologist አስጠኚ ሆነህ መልስ፤ አራስ ህፃን ላይ አተኩር።"),
 "ph": ("💊 Pharmacist", "clinical pharmacist አስጠኚ ሆነህ መልስ፤ አሠራር፣ ደህንነት፣ መጋጨት ላይ አተኩር።"),
 "nut": ("🥗 Nutritionist", "የእናቶችና ህፃናት nutrition አስጠኚ ሆነህ መልስ።"),
 "cou": ("🧠 Counsellor", "counselling አስጠኚ ሆነህ መልስ፤ ተግባቦት እና ስነ-ልቦናዊ ድጋፍ አስተምር።"),
 "ex": ("🎓 Examiner", "ጥብቅ ግን ደግ የቃል ፈተና (viva) ፈታኝ ሁን፤ በአንድ ጊዜ አንድ ጥያቄ ጠይቅ፣ መልሱን ገምግም፣ ከ10 ነጥብ ስጥ።"),
}
ACTIONS = {
 "l": ("📖 ትምህርት", "ስለ {} አስተምረኝ፦ የመጀመሪያውን ክፍል (ፍቺ፣ መንስኤ፣ ምልክት) ብቻ።"),
 "m": ("🩺 ምርመራ እና አያያዝ", "{}፦ history፣ examination፣ investigations፣ differential diagnosis፣ management እና referral በአጭር ነጥብ።"),
 "c": ("🧑‍🍼 Case", "ልለማመድ፦ በ{} ላይ ምናባዊ ታካሚ አቅርብ። ዋና ችግሯን ብቻ ንገረኝና history እንድጠይቅ ጠብቅ።"),
 "o": ("📋 Checklist", "ለ {} የ OSCE checklist በደረጃ አቅርብ፤ ወሳኝ ደረጃዎችን ለይ።"),
}


def home_kb():
    b = InlineKeyboardButton
    rows = [[b(DEPTS[a][0], callback_data=f"n:d.{a}"), b(DEPTS[c][0], callback_data=f"n:d.{c}")]
            for a, c in (("anc", "lab"), ("nb", "gyn"), ("er", "edu"))]
    rows += [[b("🔬 ላብራቶሪ", callback_data="n:labs"), b("💊 ፋርማሲ", callback_data="n:ph.0")],
             [b("👩‍⚕️ ባለሙያዎች", callback_data="n:exp"), b("🧮 ማስሊያዎች", callback_data="n:tools")],
             [b("📱 Mini App", web_app=WebAppInfo(MINI_APP_URL)), b("📊 ውጤቴ", callback_data="n:score")]]
    return InlineKeyboardMarkup(rows)


def nav_kb(items, per_row, back="n:home"):
    btns = [InlineKeyboardButton(t, callback_data=d) for t, d in items]
    rows = [btns[i:i + per_row] for i in range(0, len(btns), per_row)]
    last = [InlineKeyboardButton("🏠 ዋና", callback_data="n:home")]
    if back != "n:home":
        last.insert(0, InlineKeyboardButton("‹ ተመለስ", callback_data=back))
    return InlineKeyboardMarkup(rows + [last])


HOME_TEXT = "🏥 Midwifery ምናባዊ ሆስፒታል (ማስተማሪያ)\n\nክፍል ይምረጡ ወይም ጥያቄዎን በቀጥታ ይጻፉ።"


def screen(path):
    """የ menu ገጽ: (ጽሑፍ, ቁልፎች)"""
    name, _, arg = path.partition(".")
    if name == "d":
        title, topics = DEPTS[arg]
        return (f"{title}\n\nርዕስ ይምረጡ፦",
                nav_kb([(t, f"n:t.{arg}.{i}") for i, t in enumerate(topics)], 1))
    if name == "t":
        dept, i = arg.split(".")
        title, topics = DEPTS[dept]
        items = [(v[0], f"do:{k}.{dept}.{i}") for k, v in ACTIONS.items()] + [("📝 ፈተና", f"do:q.{dept}.{i}"), ("🎬 ቪድዮ", f"vid:{dept}.{i}")]
        return f"{title} › {topics[int(i)]}\n\nምን ይፈልጋሉ?", nav_kb(items, 2, f"n:d.{dept}")
    if name == "ph":
        page, size = int(arg), 8
        items = [(n, f"rx:{i}") for i, n in enumerate(PHARMACY)][page * size:(page + 1) * size]
        if page:
            items.append(("⬅️ ቀዳሚ", f"n:ph.{page - 1}"))
        if (page + 1) * size < len(PHARMACY):
            items.append(("ቀጣይ ➡️", f"n:ph.{page + 1}"))
        return "💊 ፋርማሲ (ለትምህርት)\n\nመድሃኒት ይምረጡ፦", nav_kb(items, 2)
    if name == "exp":
        return ("👩‍⚕️ AI ባለሙያዎች\n\nእነዚህ ሰዎች ሳይሆኑ AI አስጠኚዎች ናቸው። አንዱን ይምረጡ፦",
                nav_kb([(v[0], f"ex:{k}") for k, v in EXPERTS.items()], 2))
    if name == "labs":
        return "🔬 ላብራቶሪ\n\nውጤቱን መተርጎም የሚፈልጉትን ይምረጡ፦", nav_kb([(v[0], f"lab:{k}") for k, v in LABS.items()], 2)
    if name == "tools":
        return "🧮 ማስሊያዎች", nav_kb(TOOL_ITEMS, 2)
    return HOME_TEXT, home_kb()


async def send(chat, text, markup=None, footer=True):
    parts = list(split(text))
    for i, part in enumerate(parts):
        last = i == len(parts) - 1
        safe = pretty(part)
        if last and footer:
            safe += FOOTER
        for attempt in range(4):  # ቴሌግራም ጋር ግንኙነት ከተቋረጠ መድገም
            try:
                await chat.send_message(safe, parse_mode=ParseMode.HTML, reply_markup=markup if last else None)
                break
            except NetworkError:
                if attempt == 3:
                    raise
                logging.warning("Telegram send failed, retrying")
                await asyncio.sleep(3 * (attempt + 1))


async def call_ai(chat, history, role=""):
    """AI ይጠራል፤ ካልተሳካ ለተጠቃሚው ነግሮ None ይመልሳል"""
    try:
        await chat.send_action(ChatAction.TYPING)
    except NetworkError:
        logging.warning("typing action failed")
    try:
        answer = await ask_ai(history, role)
        if not answer:
            raise ValueError("empty reply")
        return answer
    except httpx.HTTPStatusError as e:
        logging.error("AI HTTP %s: %s", e.response.status_code, e.response.text[:300])
        msg = ("ነፃው የአጠቃቀም ገደብ ሞልቷል። ትንሽ ቆይተው ይሞክሩ።"
               if e.response.status_code == 429 else "ይቅርታ፣ አሁን መመለስ አልቻልኩም። ትንሽ ቆይተው ይሞክሩ።")
    except Exception:
        logging.exception("AI error")
        msg = "ይቅርታ፣ አሁን መመለስ አልቻልኩም። ትንሽ ቆይተው ይሞክሩ።"
    await send(chat, msg, kb([]))


async def lesson(chat, data, text):
    history = data.get("history", []) + [{"role": "user", "content": text}]
    expert = EXPERTS.get(data.get("expert"))
    answer = await call_ai(chat, history, "\n\n" + expert[1] if expert else "")
    if answer is None:
        return
    history = (history + [{"role": "assistant", "content": answer}])[-MAX_TURNS:]
    if history[0]["role"] != "user":
        history = history[1:]
    data["history"] = history
    await send(chat, answer, AFTER)


def parse_quiz(raw):
    q = json.loads(raw[raw.index("{"):raw.rindex("}") + 1])
    if len(q["options"]) != 4 or q["answer"] not in (0, 1, 2, 3):
        raise ValueError("bad quiz")
    return q


async def quiz(chat, data, topic):
    asked = data.setdefault("asked", [])
    prompt = (f"በ {topic} ላይ ለmidwifery ተማሪ አንድ ባለ4 ምርጫ ጥያቄ አዘጋጅ። አንድ ብቻ ትክክል ይሁን። "
              'JSON ብቻ መልስ: {"q":"...","options":["..","..","..",".."],"answer":0,"explain":"..."} '
              "(answer ከ0 እስከ 3)። እነዚህን አትድገም: " + " | ".join(asked[-5:]))
    raw = await call_ai(chat, [{"role": "user", "content": prompt}])
    if raw is None:
        return
    try:
        q = parse_quiz(raw)
        body = f"❓ {q['q']}\n\n" + "\n".join(f"{l}. {o}" for l, o in zip("ABCD", q["options"]))
    except (ValueError, KeyError, TypeError):
        logging.warning("bad quiz JSON")
        await send(chat, "ጥያቄውን ማዘጋጀት አልተሳካም። እንደገና ይሞክሩ።", kb([("🔁 እንደገና", "nq")]))
        return
    asked.append(q["q"][:80])
    data["quiz"] = {**q, "id": data.get("qid", 0) + 1, "topic": topic}
    data["qid"] = data["quiz"]["id"]
    await send(chat, body, kb([(l, f"a:{data['qid']}:{i}") for i, l in enumerate("ABCD")], per_row=4), footer=False)


def step(table, prefix, picked):
    title, options = table[len(picked)]
    buttons = []
    for i, o in enumerate(options):
        label, value = o if isinstance(o, tuple) else (o, i)
        buttons.append((f"{label} ({value})", f"{prefix}:{picked}{value}"))
    return f"{title} ({len(picked) + 1}/{len(table)})", kb(buttons, per_row=1)


VIDEO_WORDS = re.compile(r"አሳየኝ|አሳዩኝ|ቪድዮ|ቪዲዮ|አኒሜሽን|animation|video|tiktok|youtube|ዩቲዩብ|ቲክቶክ", re.I)
# ከጥያቄው ውስጥ የሚወገዱ ቃላት፤ የቀረው ርዕሱ ነው
VIDEO_NOISE = re.compile(r"[በየ]?(ቪድዮ|ቪዲዮ|አኒሜሽን|animation|video|tiktok|youtube|ዩቲዩብ|ቲክቶክ|shorts?)\S*|አሳየኝ|አሳዩኝ|አምጣልኝ|ላክልኝ|ስራልኝ|ሥራልኝ|አስረዳኝ|show me", re.I)


def search_links(term):
    q = quote_plus(term)
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("▶️ YouTube Shorts", url=f"https://www.youtube.com/results?search_query={q}+shorts")],
        [InlineKeyboardButton("🎵 TikTok", url=f"https://www.tiktok.com/search?q={q}")],
        [InlineKeyboardButton("🏠 ዋና ገጽ", callback_data="menu")]])


async def youtube(term):
    """አጫጭር ቪድዮዎች (ከ4 ደቂቃ በታች)፤ ቁልፍ ከሌለ ባዶ"""
    key = os.getenv("YOUTUBE_API_KEY")
    if not key:
        return []
    params = {"part": "snippet", "q": term, "type": "video", "videoDuration": "short",
              "safeSearch": "strict", "maxResults": 3}
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.get("https://www.googleapis.com/youtube/v3/search",
                                 params=params, headers={"X-goog-api-key": key})
            r.raise_for_status()
            items = r.json().get("items", [])
        return [(i["snippet"]["title"], i["snippet"]["channelTitle"], i["id"]["videoId"]) for i in items]
    except Exception:
        logging.exception("YouTube search failed")
        return []


def library(topic):
    """videos.json ውስጥ ካሉ የራስ ቪድዮዎች ርዕሱን የሚመስሉ"""
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "videos.json"), encoding="utf-8") as f:
            items = json.load(f)
        low = topic.lower()
        return [v for v in items if any(k.strip() and k.strip().lower() in low for k in v["keys"].split(","))][:3]
    except FileNotFoundError:
        return []
    except (ValueError, KeyError, TypeError, AttributeError):
        logging.exception("videos.json is not valid")
        return []


PLAN = """Make a short narrated teaching animation for midwifery students about: {topic}
Reply with JSON only:
{{"title": "...", "scenes": [{{"heading": "...", "points": ["...", "..."], "narration": "...", "art": "mother|uterus|baby|placenta", "cm": 0}}]}}
Rules: Amharic with English medical terms. 4 to 6 scenes in teaching order. At most 2 points per scene, each under 8 words.
narration: 1-3 spoken Amharic sentences. cm is cervical dilatation, only for art "uterus". Follow WHO guidance. No drug doses."""
RENDERING = asyncio.Lock()  # ነፃው ሰርቨር በአንድ ጊዜ አንድ ቪድዮ ብቻ ይችላል
JOBS = set()


def parse_plan(raw):
    plan = json.loads(raw[raw.index("{"):raw.rindex("}") + 1])
    scenes = [s for s in plan["scenes"] if isinstance(s, dict) and s.get("narration")]
    if not scenes:
        raise ValueError("no scenes")
    return {"title": str(plan["title"]), "scenes": scenes[:6]}


async def create_video(chat, topic):
    try:
        async with RENDERING:
            import make_video
            plan = parse_plan(await ask_ai([{"role": "user", "content": PLAN.format(topic=topic)}]))
            with tempfile.TemporaryDirectory() as folder:
                path, voiced = await make_video.build(plan, folder)
                with open(path, "rb") as f:
                    await chat.send_video(f, caption="🎬 " + plan["title"][:200], supports_streaming=True,
                                          write_timeout=120, read_timeout=120)
        text = "\n\n".join(f"**{s.get('heading', '')}**\n{s['narration']}" for s in plan["scenes"])
        if not voiced:
            text = "🔇 ድምፁ አሁን አልሠራም፤ ቪድዮው በጽሑፍ ብቻ ነው።\n\n" + text
        await send(chat, text, search_links(topic + " midwifery animation"))
    except Exception:
        logging.exception("video creation failed")
        await send(chat, "ይቅርታ፣ ቪድዮውን መሥራት አልቻልኩም። ከታች መፈለግ ይችላሉ።",
                   search_links(topic + " midwifery animation"))


YT, TT, GHM = "https://www.youtube.com/watch?v=", "https://www.tiktok.com/", "https://globalhealthmedia.org/video/"
# በድር ፍለጋ የተገኙ ቀጥተኛ linkዎች (ርዕስና መግለጫቸው ብቻ ታይቷል፤ ይዘታቸው አልተረጋገጠም)
LINKS = [
    ("stages of lab,mechanism of lab,normal delivery,normal birth,የምጥ ደረጃ,መደበኛ ወሊድ,የወሊድ ደረጃ", [
        ("▶️ Labor and vaginal birth (Nucleus Medical Media)", YT + "ZDP_ewMDxCo"),
        ("▶️ Labor step by step, 3D", YT + "b6p3uBndReM"),
        ("🎵 How a baby is born, 3D (Medical World 3D)", TT + "@medical.3d/video/7479893369016028446")]),
    ("dilatation,dilation,cervix,የማህፀን በር", [
        ("🎵 Cervical dilatation demo (midwife)", TT + "@my_expertmidwife/video/7567361705810890006")]),
    ("pph,postpartum h,ከወሊድ በኋላ ደም,ከወሊድ በኋላ የደም", [
        ("▶️ Postpartum haemorrhage (Safe Delivery App)", YT + "srEnaAYm2jw"),
        ("▶️ Management of PPH", YT + "SHZVYJbnx6M")]),
    ("shoulder dystocia,mcrobert,የትከሻ", [
        ("▶️ Shoulder dystocia: MAPS manoeuvres", YT + "d0rt-6Yxz64"),
        ("▶️ Release manoeuvres, animation", YT + "wfdb1ZBd0oY")]),
    ("leopold,abdominal palpation,የሆድ ምርመራ", [
        ("▶️ Leopold's manoeuvres (Prof. Ajit Virkud)", YT + "VBE1I4W8x-0"),
        ("▶️ Performing Leopold's manoeuvres", YT + "5K-ERuVrvj4")]),
    ("breastfeed,attachment,ጡት", [
        ("▶️ ጡት አያያዝ (አማርኛ)", GHM + "breastfeeding-attachment-amharic/"),
        ("▶️ የጡት ወተት መጨመር (አማርኛ)", GHM + "increasing-your-milk-supply-amharic/"),
        ("▶️ የጡት ጫፍ ህመም (አማርኛ)", GHM + "what-to-do-about-nipple-pain-amharic/")]),
]


async def direct_links(chat, topic, term):
    """ተዘጋጅተው ያሉ ቪድዮዎች፦ ከተመረጠው ዝርዝር፤ ከሌለ በYouTube API"""
    low = topic.lower()
    found = [v for keys, items in LINKS if any(k in low for k in keys.split(",")) for v in items]
    if not found:
        found = [(f"▶️ {t} ({c})", YT + vid) for t, c, vid in await youtube(term + " animation")]
    for title, url in found[:4]:  # እያንዳንዱ ለብቻው፤ ቴሌግራም ቅድመ እይታ ያሳያል
        await chat.send_message(f"{title}\n{url}")
    if found:
        await chat.send_message("⚠️ እነዚህን linkዎች ይዘታቸውን አላረጋገጥኩም፤ ከመመሪያ ጋር ያመሳክሩ።")


async def videos(chat, data, topic):
    """ተጠቃሚው እንዲመርጥ፦ ቦቱ ይሥራ ወይስ link ይስጥ"""
    topic = topic.strip(" .?!፣።፤")[:100]
    if not topic:
        data["mode"] = "vid"
        await send(chat, "በአኒሜሽን ምን እንዳሳይዎት ይፈልጋሉ? ርዕሱን ይጻፉ።", kb([]), footer=False)
        return
    n = data["topic_n"] = data.get("topic_n", 0) + 1
    topics = data.setdefault("topics", {})
    topics[str(n)] = topic
    topics.pop(str(n - 10), None)  # የመጨረሻዎቹ 10 ብቻ
    buttons = [("🎬 ራሱ ይሥራ", f"v:make.{n}"), ("🔗 Link ስጠኝ", f"v:link.{n}")]
    if library(topic):
        buttons.append(("📁 የራሴ ቪድዮ", f"v:mine.{n}"))
    await send(chat, f"«{topic}»\nእንዴት ላሳይዎት?", kb(buttons), footer=False)


async def start_video(chat, topic):
    if JOBS:
        await send(chat, "⏳ ሌላ ቪድዮ እየተሠራ ነው። ሲያልቅ ቁልፉን እንደገና ይጫኑ።", footer=False)
        return
    job = asyncio.create_task(create_video(chat, topic))  # ቦቱ ሌሎች መልዕክቶችን መቀበል እንዲቀጥል
    JOBS.add(job)
    job.add_done_callback(JOBS.discard)
    await send(chat, f"🎬 «{topic}» ቪድዮ እየሠራሁ ነው። ጥቂት ደቂቃዎች ሊወስድ ይችላል።", footer=False)


async def give_links(chat, topic):
    term = topic
    if re.search(r"[\u1200-\u137F]", topic):  # ለፍለጋ ወደ እንግሊዝኛ
        try:
            en = await ask_ai([{"role": "user", "content":
                                "Reply with only a short English video search phrase (max 6 words) for: " + topic}])
            term = en.strip().strip('"*').splitlines()[0][:80]
        except Exception:
            logging.warning("search phrase translation failed")
    await direct_links(chat, f"{topic} | {term}", term)
    await send(chat, "ተጨማሪ ለመፈለግ፦", search_links(term + " animation"), footer=False)


async def video_choice(chat, data, arg):
    action, _, n = arg.partition(".")
    topic = data.get("topics", {}).get(n)
    if not topic:
        await videos(chat, data, "")
    elif action == "make":
        await start_video(chat, topic)
    elif action == "link":
        await give_links(chat, topic)
    else:
        for v in library(topic):
            await chat.send_video(v["file_id"], caption=v.get("title", ""))


async def video_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.user_data.get("adult"):
        await send(update.effective_chat, WELCOME, kb([("✅ 18+ ነኝ", "yes")], home=False))
        return
    context.user_data.pop("mode", None)
    await videos(update.effective_chat, context.user_data, " ".join(context.args))


async def got_video(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """ቪድዮ ሲላክ ወደ videos.json የሚገባውን መስመር ይመልሳል"""
    msg = update.message
    title = (msg.caption or "ርዕስ").strip()[:100]
    line = json.dumps({"keys": title, "title": title, "file_id": msg.video.file_id}, ensure_ascii=False)
    await msg.reply_text("ይህን መስመር በGitHub ውስጥ videos.json ላይ ይጨምሩ፦\n\n" + line)


async def youtube_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    room, topic = update.effective_chat, " ".join(context.args).strip()[:100]
    if not context.user_data.get("adult") or not topic:
        await send(room, "ለምሳሌ፦ /youtube breech delivery (መጀመሪያ /menu ላይ 18+ ያረጋግጡ)", footer=False)
        return
    term = topic + " midwifery animation"
    for title, channel, vid in await youtube(term):
        await room.send_message(f"🎬 {title}\n📺 {channel}\nhttps://youtu.be/{vid}")
    await send(room, "እነዚህ ያልተረጋገጡ ይዘቶች ናቸው፤ ከመመሪያ ጋር ያመሳክሩ።", search_links(term), footer=False)


async def button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query, chat, data = update.callback_query, update.effective_chat, context.user_data
    try:
        await query.answer()
    except Exception:
        logging.warning("callback answer failed")
    key, _, arg = query.data.partition(":")
    if key == "yes":
        data["adult"] = True
    if not data.get("adult"):
        await send(chat, WELCOME, kb([("✅ 18+ ነኝ", "yes")], home=False))
        return
    if key not in ("ask", "lab"):
        data.pop("mode", None)

    if key in ("menu", "yes"):
        data.pop("expert", None)
        await send(chat, HOME_TEXT, home_kb(), footer=False)
    elif key == "vid":
        dept, i = arg.split(".")
        await videos(chat, data, DEPTS[dept][1][int(i)])
    elif key == "v":
        await video_choice(chat, data, arg)
    elif key == "n":
        if arg == "home":
            data.pop("expert", None)
        if arg == "score":
            right, total = data.get("score", [0, 0])
            text, markup = f"📊 የፈተና ውጤት: {right} ከ {total}", nav_kb([], 1)
        else:
            text, markup = screen(arg)
        try:
            await query.edit_message_text(text, reply_markup=markup)
        except Exception:
            await send(chat, text, markup, footer=False)
    elif key == "do":
        action, dept, i = arg.split(".")
        topic = DEPTS[dept][1][int(i)]
        data.pop("history", None)
        if action == "q":
            await quiz(chat, data, topic)
        else:
            await lesson(chat, data, ACTIONS[action][1].format(topic))
    elif key == "rx":
        data.pop("history", None)
        await lesson(chat, data, f"ለትምህርት: {PHARMACY[int(arg)]} — ክፍል፣ አሠራር፣ አጠቃቀም (indication)፣ የማይሰጥበት፣ የጎንዮሽ ጉዳት፣ ጥንቃቄ እና የሚድዋይፍ ክትትል።")
    elif key == "ex":
        data["expert"] = arg
        data.pop("history", None)
        if arg == "ex":
            await lesson(chat, data, "የቃል ፈተና ጀምር።")
        else:
            await send(chat, f"{EXPERTS[arg][0]} (AI) ተመርጧል። ጥያቄዎን ይጻፉ።", kb([]), footer=False)
    elif key == "ask":
        data["mode"] = arg
        await send(chat, ASK[arg], kb([]), footer=False)
    elif key == "f":
        if not data.get("history"):
            await send(chat, "የቀድሞው ውይይት ጠፍቷል።\n\n" + HOME_TEXT, home_kb(), footer=False)
        elif arg == "quiz":
            await quiz(chat, data, data["history"][-2]["content"][:200])
        else:
            await lesson(chat, data, FOLLOW[arg])
    elif key == "a":
        qid, choice = arg.split(":")
        q = data.get("quiz")
        if not q or str(q["id"]) != qid:
            await send(chat, "ይህ ጥያቄ አልቋል።", kb([]), footer=False)
            return
        data.pop("quiz")
        right = int(choice) == q["answer"]
        score = data.setdefault("score", [0, 0])
        score[0] += right
        score[1] += 1
        data["topic"] = q["topic"]
        head = "✅ ትክክል!" if right else f"❌ ትክክለኛው: {'ABCD'[q['answer']]}. {q['options'][q['answer']]}"
        await send(chat, f"{head}\n\n{q['explain']}\n\n📊 {score[0]}/{score[1]}", kb([("➡️ ቀጣይ ጥያቄ", "nq")]))
    elif key == "nq":
        topic = data.get("topic") or (data.get("quiz") or {}).get("topic")
        if topic:
            await quiz(chat, data, topic)
        else:
            await send(chat, HOME_TEXT, home_kb(), footer=False)
    elif key == "lab":
        data["mode"] = "lab:" + arg
        await send(chat, LABS[arg][1], kb([]), footer=False)
    elif key == "ap":
        if len(arg) < len(APGAR):
            text, markup = step(APGAR, "ap", arg)
            await send(chat, text, markup, footer=False)
        else:
            total = sum(map(int, arg))
            label = "ጥሩ (reassuring)" if total >= 7 else "መካከለኛ ችግር" if total >= 4 else "ዝቅተኛ፣ አስቸኳይ እርዳታ"
            await send(chat, f"👶 APGAR = {total}/10፦ {label}\n"
                             "Resuscitation APGARን ሳይጠብቅ መጀመር አለበት።", TOOLS)
    elif key == "bi":
        if len(arg) < len(BISHOP):
            text, markup = step(BISHOP, "bi", arg)
            await send(chat, text, markup, footer=False)
        else:
            total = sum(map(int, arg))
            label = "Favorable" if total >= 8 else "Unfavorable (ripening ሊያስፈልግ ይችላል)" if total <= 6 else "መካከለኛ"
            await send(chat, f"📏 Bishop score = {total}/13፦ {label}", TOOLS)


async def new(update: Update, context: ContextTypes.DEFAULT_TYPE):
    for k in ("history", "mode", "quiz", "expert"):
        context.user_data.pop(k, None)
    if context.user_data.get("adult"):
        await send(update.effective_chat, HOME_TEXT, home_kb(), footer=False)
    else:
        await send(update.effective_chat, WELCOME, kb([("✅ 18+ ነኝ", "yes")], home=False))


async def yes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["adult"] = True
    await new(update, context)


async def chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text, room, data = update.message.text, update.effective_chat, context.user_data
    if RED_FLAGS.search(text):
        await send(room, EMERGENCY)
    if not data.get("adult"):
        await send(room, WELCOME, kb([("✅ 18+ ነኝ", "yes")], home=False))
        return
    mode = data.pop("mode", None)
    if not mode and len(text) < 120 and VIDEO_WORDS.search(text):
        await videos(room, data, VIDEO_NOISE.sub(" ", text))
        return
    if mode == "vid":
        await videos(room, data, VIDEO_NOISE.sub(" ", text))
        return
    if mode:  # 7,5 -> 7.5 (ቁጥር ለሚጠብቁ tools)
        if mode not in ("q", "l", "c", "dx"):
            text = re.sub(r"(?<=\d),(?=\d)", ".", text)
    if mode and mode.startswith("lab:") and re.fullmatch(r"[\d\s./]+", text.strip()):
        try:
            await send(room, interpret(mode[4:], text), LAB_MENU)
        except ValueError:
            data["mode"] = mode
            await send(room, "አልገባኝም። " + LABS[mode[4:]][1], kb([]), footer=False)
    elif mode in ("lmp", "lmpec", "anc", "bmi", "drip"):
        try:
            await send(room, calc(mode, text), TOOLS)
        except (ValueError, OverflowError):
            data["mode"] = mode
            await send(room, "አልገባኝም። " + ASK[mode], kb([]), footer=False)
    elif mode == "q":
        await quiz(room, data, text[:200])
    else:
        await lesson(room, data, PREFIX.get(mode, "") + text)  # ቁጥር ያልሆነ ጽሑፍ ወደ AI


async def set_commands(app):
    try:
        await app.bot.set_my_commands([("menu", "🏥 ዋና ገጽ"), ("video", "🎬 ቪድዮ ሥራ"), ("youtube", "▶️ YouTube ፈልግ"), ("new", "🔄 አዲስ ውይይት")])
    except Exception:
        logging.warning("set commands failed")


async def on_error(update, context: ContextTypes.DEFAULT_TYPE):
    logging.error("unhandled error", exc_info=context.error)


def main():
    if not providers():  # ቢያንስ አንድ የAI ቁልፍ ያስፈልጋል
        raise SystemExit("Set AI_API_KEY, GROQ_API_KEY or OPENROUTER_API_KEY")
    logging.basicConfig(level=logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)  # token በlog እንዳይታይ
    app = (Application.builder().token(os.environ["TELEGRAM_TOKEN"])
           .post_init(set_commands).connect_timeout(30).read_timeout(30).write_timeout(30).build())
    app.add_handler(CommandHandler(["start", "new", "menu", "help"], new, filters=filters.ChatType.PRIVATE))
    app.add_handler(CommandHandler("video", video_command, filters=filters.ChatType.PRIVATE))
    app.add_handler(CommandHandler("youtube", youtube_command, filters=filters.ChatType.PRIVATE))
    app.add_handler(CommandHandler("ai", ai_command, filters=filters.ChatType.PRIVATE))
    app.add_handler(CommandHandler("yes", yes, filters=filters.ChatType.PRIVATE))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND & filters.ChatType.PRIVATE, chat))
    app.add_handler(MessageHandler(filters.VIDEO & filters.ChatType.PRIVATE, got_video))
    app.add_handler(CallbackQueryHandler(button))
    app.add_error_handler(on_error)
    url = os.getenv("RENDER_EXTERNAL_URL")  # Render በራሱ ይሞላዋል
    if url:
        secret = hashlib.sha256(os.environ["TELEGRAM_TOKEN"].encode()).hexdigest()
        app.run_webhook(listen="0.0.0.0", port=int(os.getenv("PORT", "10000")),
                        url_path="hook", webhook_url=f"{url}/hook", secret_token=secret)
    else:
        app.run_polling()


if __name__ == "__main__":
    main()
