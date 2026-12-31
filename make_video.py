"""ከጽሑፍ እቅድ (scenes) ባለድምፅ አጭር አኒሜሽን ቪድዮ ይሠራል። Pillow + ffmpeg + edge-tts"""
import asyncio
import logging
import math
import os
import re
import subprocess

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

W, H = 480, 854
VOICE = os.getenv("TTS_VOICE", "am-ET-MekdesNeural")
FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "font.ttf")
SKIN, HAIR, PINK, NAVY = "#c68a62", "#2b1a12", "#e0668c", "#0f2f57"


def font(size):
    return ImageFont.truetype(FONT, size)


def wrap(draw, text, f, width):
    lines, line = [], ""
    for word in str(text).split():
        test = (line + " " + word).strip()
        if line and draw.textlength(test, font=f) > width:
            lines.append(line)
            line = word
        else:
            line = test
    return lines + [line] if line else lines


def midwife(d, x, y, frame):
    d.rounded_rectangle((x - 45, y + 60, x + 45, y + 190), 28, fill=PINK)
    d.rectangle((x - 32, y + 185, x - 8, y + 255), fill="#c94f75")
    d.rectangle((x + 8, y + 185, x + 32, y + 255), fill="#c94f75")
    d.ellipse((x - 48, y - 45, x + 48, y + 55), fill=HAIR)
    d.ellipse((x - 20, y - 68, x + 20, y - 30), fill=HAIR)
    d.ellipse((x - 38, y - 30, x + 38, y + 62), fill=SKIN)
    d.pieslice((x - 40, y - 34, x + 40, y + 30), 180, 360, fill=HAIR)
    for ex in (-16, 16):
        d.ellipse((x + ex - 7, y + 9, x + ex + 7, y + 23), fill="white")
        d.ellipse((x + ex - 3, y + 13, x + ex + 4, y + 21), fill=HAIR)
    mouth = (2, 9, 4, 12)[frame]
    d.ellipse((x - 11, y + 38, x + 11, y + 38 + mouth), fill="#8d2f3f")
    hand = (0, -12, -20, -8)[frame]
    d.line((x + 38, y + 85, x + 85, y + 135 + hand), fill=PINK, width=22)
    d.ellipse((x + 74, y + 124 + hand, x + 98, y + 148 + hand), fill=SKIN)
    d.rectangle((x - 30, y + 90, x - 8, y + 116), fill="white")


def fetus(d, x, y, s):
    d.ellipse((x - 34 * s, y - 62 * s, x + 34 * s, y + 22 * s), fill="#eab18d", outline="#a9704f", width=3)
    d.ellipse((x - 28 * s, y + 8 * s, x + 28 * s, y + 64 * s), fill="#f1bd99", outline="#a9704f", width=3)
    d.arc((x - 20 * s, y + 28 * s, x - 6 * s, y + 40 * s), 0, 180, fill=HAIR, width=3)


def art(d, scene, frame):
    kind, pulse = scene.get("art"), (0, 3, 6, 3)[frame]
    cx, cy = 315, 300
    if kind == "uterus":
        try:
            cm = max(0, min(10, float(scene.get("cm") or 0)))
        except (TypeError, ValueError):
            cm = 0
        gap = 4 + cm * 4
        d.ellipse((cx - 115 - pulse, cy - 160 - pulse, cx + 115 + pulse, cy + 105 + pulse),
                  fill="#f2c4c0", outline="#b5474f", width=10)
        fetus(d, cx, cy - 25 + pulse + cm * 3, 1.15)
        d.line((cx - 80, cy + 115, cx - gap, cy + 115), fill="#a83b52", width=18)
        d.line((cx + gap, cy + 115, cx + 80, cy + 115), fill="#a83b52", width=18)
        d.text((cx, cy + 148), f"cervix {cm:g} cm", font=font(22), fill=NAVY, anchor="mm")
    elif kind == "baby":
        d.ellipse((cx - 85, cy - 60, cx + 85, cy + 100), fill="#d8eefc", outline="#7aa7c7", width=4)
        d.ellipse((cx - 48, cy - 95 + pulse, cx + 48, cy + pulse), fill="#f1bd99", outline="#a9704f", width=3)
        for ex in (-18, 18):
            d.arc((cx + ex - 9, cy - 58 + pulse, cx + ex + 9, cy - 42 + pulse), 0, 180, fill=HAIR, width=3)
        d.arc((cx - 14, cy - 36 + pulse, cx + 14, cy - 16 + pulse), 0, 180, fill="#8d2f3f", width=4)
    elif kind == "placenta":
        d.ellipse((cx - 90 - pulse, cy - 80 - pulse, cx + 90 + pulse, cy + 80 + pulse), fill="#8e2f3c")
        for a in range(0, 360, 45):
            d.line((cx, cy, cx + 65 * math.cos(math.radians(a)), cy + 55 * math.sin(math.radians(a))),
                   fill="#c96b78", width=5)
        d.line((cx, cy, cx - 20, cy + 90, cx + 25, cy + 140 + pulse), fill="#8d6fb5", width=10, joint="curve")
    else:  # እናት በአልጋ ላይ
        d.rounded_rectangle((200, 345, 455, 375), 10, fill="#7a8ea3")
        d.line((218, 375, 218, 420), fill="#7a8ea3", width=9)
        d.line((438, 375, 438, 420), fill="#7a8ea3", width=9)
        d.ellipse((212, 270, 278, 336), fill=SKIN)
        d.pieslice((208, 262, 280, 336), 160, 330, fill=HAIR)
        d.rounded_rectangle((268, 305, 430, 350), 20, fill="#f4b9c8")
        d.ellipse((310, 272 - pulse, 390, 345), fill="#f4b9c8")


def draw_frame(title, scene, index, total, frame, path):
    img = Image.new("RGB", (W, H), "#e6f1ee")
    d = ImageDraw.Draw(img)
    d.rectangle((0, 120, W, 500), fill="#d3e6e1")
    d.rectangle((0, 500, W, H), fill="#c2ccd3")
    d.rectangle((0, 0, W, 112), fill=NAVY)
    for i, line in enumerate(wrap(d, title, font(30), W - 30)[:2]):
        d.text((W / 2, 36 + i * 38), line, font=font(30), fill="white", anchor="mm")
    art(d, scene, frame)
    midwife(d, 95, 230, frame)
    d.rounded_rectangle((14, 508, W - 14, 832), 22, fill="white")
    y = 524
    for line in wrap(d, scene.get("heading", ""), font(30), W - 60)[:2]:
        d.text((30, y), line, font=font(30), fill="#0b7a75")
        y += 38
    for point in scene.get("points", [])[:3]:
        for j, line in enumerate(wrap(d, point, font(24), W - 80)[:3]):
            if y > 778:
                break
            d.text((30 if j == 0 else 48, y), ("• " if j == 0 else "") + line, font=font(24), fill="#14233b")
            y += 32
    d.text((30, 808), f"{index}/{total}", font=font(17), fill="#66758c")
    d.text((W - 30, 808), "AI የሠራው፤ ከመመሪያ ጋር ያመሳክሩ", font=font(17), fill="#d33", anchor="ra")
    img.save(path)


async def speak(text, path):
    try:
        import edge_tts
        await asyncio.wait_for(edge_tts.Communicate(text, VOICE).save(path), 60)
        return os.path.getsize(path) > 0
    except Exception:
        logging.exception("TTS failed")
        return False


def run(args):
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-y", *args], check=True, timeout=600)


def duration(path):
    out = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-i", path], capture_output=True, text=True).stderr
    h, m, s = re.search(r"Duration: (\d+):(\d+):([\d.]+)", out).groups()
    return int(h) * 3600 + int(m) * 60 + float(s)


def segment(folder, i, audio, seconds):
    out = os.path.join(folder, f"s{i}.mp4")
    sound = ["-i", audio] if audio else ["-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono"]
    run(["-stream_loop", "-1", "-framerate", "4", "-i", os.path.join(folder, f"{i}_%d.png"), *sound,
         "-t", f"{seconds:.2f}", "-r", "8", "-c:v", "libx264", "-preset", "ultrafast", "-tune", "stillimage",
         "-pix_fmt", "yuv420p", "-threads", "1", "-c:a", "aac", "-ar", "24000", "-ac", "1", out])
    return out


async def build(plan, folder):
    """(የቪድዮ ፋይል, ድምፅ አለው?) ይመልሳል"""
    title, scenes = plan["title"], plan["scenes"][:6]
    parts, voiced = [], True
    for i, scene in enumerate(scenes):
        for f in range(4):
            await asyncio.to_thread(draw_frame, title, scene, i + 1, len(scenes), f,
                                    os.path.join(folder, f"{i}_{f}.png"))
        audio = os.path.join(folder, f"{i}.mp3")
        if await speak(scene["narration"], audio):
            seconds = await asyncio.to_thread(duration, audio) + 0.4
        else:
            audio, voiced, seconds = None, False, 7
        parts.append(await asyncio.to_thread(segment, folder, i, audio, seconds))
    listing = os.path.join(folder, "list.txt")
    with open(listing, "w") as f:
        f.writelines(f"file '{p}'\n" for p in parts)
    out = os.path.join(folder, "lesson.mp4")
    await asyncio.to_thread(run, ["-f", "concat", "-safe", "0", "-i", listing, "-c", "copy",
                                  "-movflags", "+faststart", out])
    return out, voiced
