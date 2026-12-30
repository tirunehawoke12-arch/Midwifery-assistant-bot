"""ለጤና ተማሪዎች ማስተማሪያ ቦት (Gemini)። የሚያስፈልጉ: TELEGRAM_TOKEN, AI_API_KEY (aistudio.google.com)"""
import asyncio
import hashlib
import json
import logging
import os
import re
from datetime import date, datetime, timedelta, timezone

import httpx
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ChatAction, ParseMode
from telegram.error import NetworkError
from telegram.ext import (Application, CallbackQueryHandler, CommandHandler, ContextTypes,
                          MessageHandler, filters)

BASE_URL = os.getenv("AI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai")
MODEL = os.getenv("AI_MODEL", "gemini-3.5-flash-lite")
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

የምታደርገው:
- ትምህርት ማብራራት: ፍቺ፣ መንስኤ፣ pathophysiology፣ ምልክቶች፣ ምርመራ፣ አያያዝ፣ የመጀመሪያ እርዳታ።
- ተማሪው ርዕስ ወይም case ሲሰጥ መጀመሪያ አስተምረው፣ በዚህ ቅደም ተከተል:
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
- ተራ ጽሑፍ ብቻ ጻፍ፤ Markdown (** ወይም #) አትጠቀም።"""

# ለትምህርት case ሳይሆን ተጠቃሚው ስለ ራሱ ሲናገር ብቻ
RED_FLAGS = re.compile(
    r"ራሴን ማጥፋት|ራሴን መግደል|መሞት እፈልጋለሁ|መተንፈስ አቃተኝ|ራሴን ሳትኩ|kill myself|suicidal",
    re.IGNORECASE)

EMERGENCY = ("🚨 ይህ አስቸኳይ ሊሆን ይችላል። ይህን ቦት ሳይጠብቁ ወዲያውኑ ወደ ቅርብ ጤና ተቋም ይሂዱ "
             "ወይም አምቡላንስ ይጥሩ። ብቻዎን አይሁኑ፤ አጠገብዎ ያለ ሰው ይጥሩ።")

WELCOME = ("ሰላም! ይህ ለ Midwifery ተማሪዎች ማስተማሪያ ነው።\n"
           "የእውነተኛ ታካሚ መረጃ አይጻፉ።\n"
           "ለመቀጠል ዕድሜዎ 18 ወይም ከዚያ በላይ መሆኑን ያረጋግጡ።")

TOPICS = {"anc": "ANC (ቅድመ ወሊድ ክትትል)", "lab": "Labour እና delivery", "pnc": "PNC (ድህረ ወሊድ)",
          "nb": "Newborn care", "fp": "Family planning", "an": "Anatomy እና physiology",
          "gyn": "Gynaecology", "eth": "ስነ-ምግባር እና RMC"}
EMERGENCIES = {"pph": "PPH", "aph": "APH", "ecl": "Preeclampsia / Eclampsia", "sd": "Shoulder dystocia",
               "cp": "Cord prolapse", "nr": "Neonatal resuscitation", "sep": "Maternal sepsis",
               "ob": "Obstructed labour"}
SKILLS = {"leo": "Leopold's maneuvers", "par": "Partograph መሙላት", "am": "AMTSL", "ve": "Vaginal examination",
          "enc": "Essential newborn care", "fpc": "Family planning counselling", "bp": "Blood pressure እና vital signs",
          "iud": "IUCD እና implant"}
DRUGS = {"ut": "Uterotonics", "mg": "Magnesium sulfate", "ah": "በእርግዝና የደም ግፊት መድሃኒቶች",
         "ab": "በእርግዝና antibiotics", "con": "Contraceptives", "sup": "Iron, folic acid እና ክትባቶች"}

# ምድብ: (ዝርዝር, ለAI የሚላከው ጥያቄ)
SECTIONS = {
    "l": (TOPICS, "ስለ {} አስተምረኝ። የመጀመሪያውን ክፍል ብቻ አስተምረኝ።"),
    "c": (TOPICS, "ልለማመድ፦ በ{} ላይ ምናባዊ ታካሚ አቅርብ። ዋና ችግሯን ብቻ ንገረኝና history እንድጠይቅ ጠብቅ።"),
    "e": (EMERGENCIES, "{}: መለያ ምልክቶች፣ አስቸኳይ እርምጃዎችን በቅደም ተከተል፣ ሪፈር መቼ እንደሚደረግ አስተምረኝ።"),
    "o": (SKILLS, "ለ {} የ OSCE checklist በደረጃ አቅርብ፤ ወሳኝ ደረጃዎችን ለይ።"),
    "d": (DRUGS, "ለትምህርት: {} — ክፍሎች፣ አሠራር፣ መቼ እንደሚሰጥ፣ ለማን እንደማይሰጥ፣ የጎንዮሽ ጉዳትና ክትትል።"),
}
ASK = {
    "l": "የሚፈልጉትን ርዕስ ይጻፉ።", "c": "case ይጻፉ (ምናባዊ)።",
    "dx": "የምናባዊ ታካሚውን ምልክቶች፣ ዕድሜ፣ የእርግዝና ሁኔታና vital signs ይጻፉ።",
    "q": "ፈተናው በምን ርዕስ ይሁን? ይጻፉ።",
    "lmp": "የLMP ቀን በፈረንጅ አቆጣጠር ይጻፉ፦ ቀን/ወር/ዓ.ም (ለምሳሌ 15/06/2026)",
    "lmpec": "የLMP ቀን በኢትዮጵያ አቆጣጠር ይጻፉ፦ ቀን/ወር/ዓ.ም (ለምሳሌ 8/10/2018)",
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


def kb(buttons, per_row=2, home=True):
    btns = [InlineKeyboardButton(t, callback_data=d) for t, d in buttons]
    rows = [btns[i:i + per_row] for i in range(0, len(btns), per_row)]
    if home:
        rows.append([InlineKeyboardButton("🏠 Menu", callback_data="menu")])
    return InlineKeyboardMarkup(rows)


MENU = kb([("📚 ትምህርት", "s:l"), ("🩺 Case ልምምድ", "s:c"), ("🔎 Diagnosis", "ask:dx"), ("❓ Quiz", "s:q"),
           ("🚨 Emergency", "s:e"), ("📋 OSCE", "s:o"), ("💊 መድሃኒት", "s:d"), ("🧰 Tools", "tools"),
           ("📊 ውጤቴ", "score"), ("🔄 አዲስ ውይይት", "reset")], home=False)
TOOLS = kb([("📅 EDD (ፈረንጅ)", "ask:lmp"), ("📅 EDD (ኢትዮጵያ)", "ask:lmpec"), ("👶 APGAR", "ap"),
            ("📏 Bishop score", "bi"), ("⚖️ BMI", "ask:bmi"), ("💧 IV drip rate", "ask:drip")])
AFTER = kb([("➡️ ቀጥል", "f:next"), ("🔁 ቀለል አድርገው", "f:easy"), ("🗒 ማጠቃለያ", "f:sum"), ("❓ ከዚህ ፈትነኝ", "f:quiz")])
FOLLOW = {"next": "ቀጥል።", "easy": "ይህን በቀላል አማርኛና በምሳሌ አስረዳኝ።", "sum": "ዋና ዋና ነጥቦቹን በአጭሩ አጠቃልልኝ።"}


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
    if kind == "bmi":
        w, h = nums
        if not (20 <= w <= 300 and 100 <= h <= 230):
            raise ValueError("out of range")
        v = w / (h / 100) ** 2
        label = "ዝቅተኛ" if v < 18.5 else "መደበኛ" if v < 25 else "ከመጠን በላይ" if v < 30 else "ውፍረት (obesity)"
        return f"⚖️ BMI = {v:.1f} ({label})"
    volume, hours, factor = nums
    if not (volume > 0 and hours > 0 and factor > 0):
        raise ValueError("out of range")
    return (f"💧 {volume * factor / (hours * 60):.0f} drops/min ({volume / hours:.0f} ml/ሰዓት)\n"
            "ለልምምድ ነው፤ በተግባር ትዕዛዙንና set ላይ ያለውን drop factor ያረጋግጡ።")


async def ask_ai(history):
    """አንዱ ሞዴል ከተጨናነቀ ወይም ከዘገየ ቀጣዩን መሞከር"""
    error = None
    for model in dict.fromkeys([MODEL] + FALLBACKS):
        body = {"model": model, "max_tokens": 8000, "reasoning_effort": "low",
                "messages": [{"role": "system", "content": SYSTEM}] + history}
        try:
            async with httpx.AsyncClient(timeout=45) as http:
                r = await http.post(f"{BASE_URL}/chat/completions", json=body,
                                    headers={"Authorization": f"Bearer {os.environ['AI_API_KEY']}"})
            r.raise_for_status()
            return (r.json()["choices"][0]["message"].get("content") or "").strip()
        except httpx.TimeoutException as e:
            logging.warning("%s timeout", model)
            error = e
        except httpx.HTTPStatusError as e:
            logging.warning("%s HTTP %s", model, e.response.status_code)
            if e.response.status_code not in (404, 429, 500, 502, 503, 504):
                raise
            error = e
    raise error


def split(text: str, size: int = 1800):
    """ቴሌግራም 4096 ገደብ ስላለው ረጅም መልስ መከፋፈል"""
    while len(text) > size:
        cut = text.rfind("\n", 0, size)
        cut = cut if cut > 0 else size
        yield text[:cut]
        text = text[cut:].lstrip("\n")
    yield text


async def send(chat, text, markup=None, footer=True):
    parts = list(split(text))
    for i, part in enumerate(parts):
        last = i == len(parts) - 1
        safe = part.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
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


async def call_ai(chat, history):
    """AI ይጠራል፤ ካልተሳካ ለተጠቃሚው ነግሮ None ይመልሳል"""
    try:
        await chat.send_action(ChatAction.TYPING)
    except NetworkError:
        logging.warning("typing action failed")
    try:
        answer = await ask_ai(history)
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
    await send(chat, msg, MENU)


async def lesson(chat, data, text):
    history = data.get("history", []) + [{"role": "user", "content": text}]
    answer = await call_ai(chat, history)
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
    if key != "ask":
        data.pop("mode", None)

    if key in ("menu", "yes"):
        await send(chat, "ምን ማድረግ ይፈልጋሉ?", MENU, footer=False)
    elif key == "s":
        items = TOPICS if arg == "q" else SECTIONS[arg][0]
        buttons = [(name, f"t:{arg}.{k}") for k, name in items.items()]
        if arg in ("l", "c", "q"):
            buttons.append(("✍️ የራሴን ልጻፍ", f"ask:{arg}"))
        await send(chat, "ይምረጡ:", kb(buttons), footer=False)
    elif key == "t":
        section, item = arg.split(".")
        data.pop("history", None)
        if section == "q":
            await quiz(chat, data, TOPICS[item])
        else:
            items, prompt = SECTIONS[section]
            await lesson(chat, data, prompt.format(items[item]))
    elif key == "ask":
        data["mode"] = arg
        await send(chat, ASK[arg], kb([]), footer=False)
    elif key == "f":
        if not data.get("history"):
            await send(chat, "የቀድሞው ውይይት ጠፍቷል። እንደገና ርዕስ ይምረጡ።", MENU, footer=False)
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
            await send(chat, "ርዕስ ይምረጡ።", MENU, footer=False)
    elif key == "score":
        right, total = data.get("score", [0, 0])
        await send(chat, f"📊 ትክክል: {right} ከ {total}", MENU, footer=False)
    elif key == "reset":
        for k in ("history", "quiz", "topic", "asked"):
            data.pop(k, None)
        await send(chat, "አዲስ ውይይት ተጀምሯል።", MENU, footer=False)
    elif key == "tools":
        await send(chat, "🧰 Tools", TOOLS, footer=False)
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
    for k in ("history", "mode", "quiz"):
        context.user_data.pop(k, None)
    if context.user_data.get("adult"):
        await send(update.effective_chat, "ምን ማድረግ ይፈልጋሉ?", MENU, footer=False)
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
    if mode in ("lmp", "lmpec", "bmi", "drip"):
        try:
            await send(room, calc(mode, text), TOOLS)
        except (ValueError, OverflowError):
            data["mode"] = mode
            await send(room, "አልገባኝም። " + ASK[mode], kb([]), footer=False)
    elif mode == "q":
        await quiz(room, data, text[:200])
    else:
        await lesson(room, data, PREFIX.get(mode, "") + text)


async def on_error(update, context: ContextTypes.DEFAULT_TYPE):
    logging.error("unhandled error", exc_info=context.error)


def main():
    os.environ["AI_API_KEY"]  # ቁልፍ ከሌለ ወዲያው ያቁም
    logging.basicConfig(level=logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)  # token በlog እንዳይታይ
    app = (Application.builder().token(os.environ["TELEGRAM_TOKEN"])
           .connect_timeout(30).read_timeout(30).write_timeout(30).build())
    app.add_handler(CommandHandler(["start", "new", "menu", "help"], new, filters=filters.ChatType.PRIVATE))
    app.add_handler(CommandHandler("yes", yes, filters=filters.ChatType.PRIVATE))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND & filters.ChatType.PRIVATE, chat))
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
