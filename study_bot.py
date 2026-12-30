"""ለጤና ተማሪዎች ማስተማሪያ ቦት (Gemini)። የሚያስፈልጉ: TELEGRAM_TOKEN, AI_API_KEY (aistudio.google.com)"""
import asyncio
import hashlib
import logging
import os
import re

import httpx
from telegram import Update
from telegram.constants import ChatAction, ParseMode
from telegram.error import NetworkError
from telegram.ext import (Application, CommandHandler, ContextTypes,
                          MessageHandler, filters)

BASE_URL = os.getenv("AI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai")
MODEL = os.getenv("AI_MODEL", "gemini-3.5-flash-lite")
MAX_TURNS = 8
FALLBACKS = ["gemini-3.6-flash", "gemini-3.8-flash"]  # በማህደር የሚቀመጡ መልዕክቶች (ሰርቨሩ ሲጠፋ ይጠፋሉ)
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
- ተራ ጽሑፍ ብቻ ጻፍ፤ Markdown (** ወይም #) አትጠቀም።"""

RED_FLAGS = re.compile(
    r"መተንፈስ (አቃተ|አቃተኝ|አልቻል|ከበደ)|ትንፋሽ አጠረ|የደረት ህመም|ደረቴን|ደረቱን|ራሱን ሳተ|ራሷን ሳተች|ራሴን ሳትኩ"
    r"|ብዙ ደም|ደም ማስመለስ|መርዝ|እባብ ነደ|የሚጥል|አፉ ተጣመመ|ፊቱ ተጣመመ|ራሴን ማጥፋት|መሞት እፈልጋለሁ"
    r"|can'?t breathe|chest pain|unconscious|heavy bleeding|seizure|poison|snake ?bite|suicid",
    re.IGNORECASE)

EMERGENCY = ("🚨 ይህ አስቸኳይ ሊሆን ይችላል። ይህን ቦት ሳይጠብቁ ወዲያውኑ ወደ ቅርብ ጤና ተቋም ይሂዱ "
             "ወይም አምቡላንስ ይጥሩ። ብቻዎን አይሁኑ፤ አጠገብዎ ያለ ሰው ይጥሩ።")

WELCOME = ("ሰላም! ይህ ለ Midwifery ተማሪዎች ማስተማሪያ ነው።\n"
           "ለምሳሌ: 'ስለ partograph አስተምረኝ'፣ 'case: ከወሊድ በኋላ ብዙ የሚደማት እናት'፣ 'ልለማመድ'፣ 'በANC ፈትነኝ'።\n"
           "የእውነተኛ ታካሚ መረጃ አይጻፉ።\n"
           "ለመቀጠል ዕድሜዎ 18 ወይም ከዚያ በላይ መሆኑን በ /yes ያረጋግጡ።")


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


async def send(update: Update, text: str):
    parts = list(split(text))
    for i, part in enumerate(parts):
        safe = part.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        if i == len(parts) - 1:
            safe += FOOTER
        for attempt in range(4):  # ቴሌግራም ጋር ግንኙነት ከተቋረጠ መድገም
            try:
                await update.message.reply_text(safe, parse_mode=ParseMode.HTML)
                break
            except NetworkError:
                if attempt == 3:
                    raise
                logging.warning("Telegram send failed, retrying")
                await asyncio.sleep(3 * (attempt + 1))


async def new(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.pop("history", None)
    await send(update, WELCOME)


async def yes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["adult"] = True
    await send(update, "እናመሰግናለን። ምን መማር ይፈልጋሉ?")


async def chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    if RED_FLAGS.search(text):
        await send(update, EMERGENCY)
    if not context.user_data.get("adult"):
        await send(update, WELCOME)
        return
    history = context.user_data.get("history", []) + [{"role": "user", "content": text}]
    try:
        await update.message.chat.send_action(ChatAction.TYPING)
    except NetworkError:
        logging.warning("typing action failed")
    try:
        answer = await ask_ai(history)
        if not answer:
            raise ValueError("empty reply")
    except httpx.HTTPStatusError as e:
        logging.error("AI HTTP %s: %s", e.response.status_code, e.response.text[:300])
        msg = ("ነፃው የአጠቃቀም ገደብ ሞልቷል። ትንሽ ቆይተው ይሞክሩ።"
               if e.response.status_code == 429 else "ይቅርታ፣ አሁን መመለስ አልቻልኩም።")
        await send(update, msg + " ከባድ ከሆነ ወደ ጤና ተቋም ይሂዱ።")
        return
    except Exception:
        logging.exception("AI error")
        await send(update, "ይቅርታ፣ አሁን መመለስ አልቻልኩም። ከባድ ከሆነ ወደ ጤና ተቋም ይሂዱ።")
        return
    history.append({"role": "assistant", "content": answer})
    history = history[-MAX_TURNS:]
    if history[0]["role"] != "user":
        history = history[1:]
    context.user_data["history"] = history
    await send(update, answer)


def main():
    os.environ["AI_API_KEY"]  # ቁልፍ ከሌለ ወዲያው ያቁም
    logging.basicConfig(level=logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)  # token በlog እንዳይታይ
    app = (Application.builder().token(os.environ["TELEGRAM_TOKEN"])
           .connect_timeout(30).read_timeout(30).write_timeout(30).build())
    app.add_handler(CommandHandler(["start", "new"], new, filters=filters.ChatType.PRIVATE))
    app.add_handler(CommandHandler("yes", yes, filters=filters.ChatType.PRIVATE))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND & filters.ChatType.PRIVATE, chat))
    url = os.getenv("RENDER_EXTERNAL_URL")  # Render በራሱ ይሞላዋል
    if url:
        secret = hashlib.sha256(os.environ["TELEGRAM_TOKEN"].encode()).hexdigest()
        app.run_webhook(listen="0.0.0.0", port=int(os.getenv("PORT", "10000")),
                        url_path="hook", webhook_url=f"{url}/hook", secret_token=secret)
    else:
        app.run_polling()


if __name__ == "__main__":
    main()
