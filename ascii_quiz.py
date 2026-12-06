"""アスキーアート(AA)で画家当て(2026-12-06〜、浮世絵の回の代わり)。

有名な画家(artists.FAMOUS)のパブリックドメインの絵を、文字だけで描いて「Who painted this?」と3択で当てる。
粗い緑の文字を約1秒で打ち出す → すぐ細かい文字 → 選択肢のあと色付きの細かい文字 → 3・2・1 → 本物の絵と答え(題名・画家・年)。

- 浮世絵の回と同じ枠(ASCII_EVERY 本に1本。服装の回と重なったら次の番号へ)。浮世絵の回は 12/6 にやめた
  (ukiyoe.ENABLED = False。再生が中央値並みかそれ以下だったため)
- 作品は art_shorts.choose_famous と同じ選び方(顔のない絵を優先、直近の画家は後回し)。シカゴ美術館とメトロポリタン美術館
- 外れの選択肢は、ほかの有名な画家から2人(正解と同じ人は入れない)
- 題名・画家・年は美術館のデータだけ(手で書いた説明はない)
- 文字の太さは LiberationMono(SIL OFL、fonts/ に同梱)
"""
import json
import math
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

import art_shorts as A
import artists
import narration as N
import quiz as Q

ASCII_EVERY = 6
W, H, FPS = 1080, 1920, 30
MONO = str(A.HERE / "fonts" / "LiberationMono-Bold.ttf")
SANS = str(A.HERE / "fonts" / "LiberationSans-Bold.ttf")
SANSR = str(A.HERE / "fonts" / "LiberationSans-Regular.ttf")
GREEN, GOLD, WHITE = (80, 255, 120), Q.GOLD, (245, 245, 245)
RAMP = " .:-=+*#%@"
BOX = (40, 560, W - 40, 1460)          # 絵を置く範囲
SINGLE = {"Raphael", "Titian", "Rembrandt", "Caravaggio", "Canaletto", "Tintoretto", "Giorgione"}
TITLES = [
    ("ascii_who", "Who painted this? It's drawn only with text 🎨"),
    ("ascii_quiz", "ASCII art quiz: can you name the painter? 🖥️"),
    ("ascii_guess", "Guess the painter from text art 🎨"),
    ("ascii_famous", "A famous painting in pure text. Who painted it? 🖼️"),
]


def is_due(number):
    import fashion as F
    if number % ASCII_EVERY == 0:
        return not F.is_due(number)
    return number > 1 and (number - 1) % ASCII_EVERY == 0 and F.is_due(number - 1)


def surname(name):
    return name if name in SINGLE else name.split()[-1]


def ascii_layer(img, cols, color=False):
    bw, bh = BOX[2] - BOX[0], BOX[3] - BOX[1]
    fs = bw / cols / 0.6
    font = ImageFont.truetype(MONO, max(6, int(fs)))
    cw, ch = font.getlength("@"), fs
    rows = int(cols * img.height / img.width * cw / ch)
    if rows * ch > bh:
        rows = int(bh / ch)
    small = img.resize((cols, rows), Image.LANCZOS)
    g = np.asarray(ImageOps.autocontrast(small.convert("L"))) / 255.0
    rgb = np.asarray(ImageOps.autocontrast(small))           # 暗い絵でも文字が見えるように明るさをそろえる
    lay = Image.new("RGBA", (int(cols * cw) + 2, int(rows * ch) + 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for y in range(rows):
        for x in range(cols):
            c = RAMP[min(len(RAMP) - 1, int(g[y, x] * len(RAMP)))]
            if c == " ":
                continue
            col = tuple(min(255, int(v * 1.15 + 40)) for v in rgb[y, x]) if color else GREEN
            d.text((x * cw, y * ch), c, font=font, fill=col + (255,))
    return lay, rows


def render(art, img, choices, correct, tts, out, number):
    real = img.copy()
    real.thumbnail((BOX[2] - BOX[0], BOX[3] - BOX[1]), Image.LANCZOS)
    stages = [ascii_layer(img, 34), ascii_layer(img, 70), ascii_layer(img, 130, color=True)]
    name = art["famous_artist"]
    year = Q.quiz_year(art)
    say = [surname(c) for c in choices]
    title_ok = len(art["title"]) <= 60
    lines = {
        "q": "This famous painting is drawn only with text. Who painted it?",
        "c": f"{say[0]}? {say[1]}? Or {say[2]}?",
        "more": "Let's add more detail.",
        "lock": "Final answer?",
        "ans": (f"It's {art['title']}, by {name}, painted in {year}!" if title_ok
                else f"It's a painting by {name}, from {year}!"),
        "outro": "Which painting should we draw in text next?",
    }
    clips = {k: tts(v) for k, v in lines.items()}
    dur = {k: len(v) / N.SR for k, v in clips.items()}
    at = {"q": 0.3}
    at["c"] = at["q"] + dur["q"] + 0.3
    # 2026-12-06〜 粗い文字(1段階目)は約1秒で打ち出し、すぐ細かい文字(2段階目)へ。選択肢のあと「Let's add more detail.」で色付きへ
    t_s1, t_s2 = 0.2, 1.6
    at["more"] = at["c"] + dur["c"] + 0.5
    t_s3 = at["more"] + dur["more"] + 0.2
    at["lock"] = t_s3 + 1.2
    reveal = at["lock"] + dur["lock"] + 2.0
    at["ans"] = reveal + 0.3
    at["outro"] = at["ans"] + dur["ans"] + 0.5
    end = at["outro"] + dur["outro"] + 0.6
    n = int(math.ceil(end * N.SR))
    v = np.zeros(n, np.float32)
    for k, x in clips.items():
        i = int(at[k] * N.SR)
        v[i:i + len(x)] += x[: max(0, n - i)]
    v = v / max(1e-6, float(np.abs(v).max())) * 0.85
    wav = out / "ascii_voice.wav"
    pcm = (np.clip(np.stack([v, v], 1), -1, 1) * 32767).astype(np.int16)
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(N.SR)
        w.writeframes(pcm.tobytes())

    fk, fq, fc = ImageFont.truetype(SANS, 34), ImageFont.truetype(SANS, 60), ImageFont.truetype(SANS, 36)
    fs, fm, fn = ImageFont.truetype(SANSR, 34), ImageFont.truetype(MONO, 26), ImageFont.truetype(SANS, 150)

    def ease(x):
        x = min(1.0, max(0.0, x))
        return x * x * (3 - 2 * x)

    def frame(t):
        im = Image.new("RGBA", (W, H), (6, 10, 8, 255))
        d = ImageDraw.Draw(im)
        d.text((W / 2, 110), "ART IN ASCII · GUESS THE PAINTER", font=fk, fill=GOLD + (255,), anchor="mm")
        d.text((W / 2, 200), "Who painted this?", font=fq, fill=WHITE + (255,), anchor="mm")
        d.text((70, 300), "$ ascii --painting ???" + ("_" if int(t * 2) % 2 else " "), font=fm, fill=GREEN + (255,))
        k = 0 if t < t_s2 else (1 if t < t_s3 else 2)
        lay, rows = stages[k]
        if k == 0:                                   # 1行ずつ打ち出す
            shown = int(rows * min(1.0, (t - t_s1) / 1.0))
            lay = lay.crop((0, 0, lay.width, max(1, int(lay.height * shown / rows)))) if shown > 0 else None
        ra = ease((t - reveal) / 0.8)
        x0 = BOX[0] + (BOX[2] - BOX[0] - stages[k][0].width) // 2
        y0 = BOX[1] + (BOX[3] - BOX[1] - stages[k][0].height) // 2
        if lay is not None and ra < 1:
            im.alpha_composite(lay if ra == 0 else Image.blend(Image.new("RGBA", lay.size, (0, 0, 0, 0)), lay, 1 - ra),
                               (x0, y0))
        if ra > 0:
            r = real.convert("RGBA")
            r.putalpha(int(255 * ra))
            im.alpha_composite(r, (BOX[0] + (BOX[2] - BOX[0] - r.width) // 2, BOX[1] + (BOX[3] - BOX[1] - r.height) // 2))
        for i, c in enumerate(choices):
            a = ease((t - at["c"] - 0.4 * i) / 0.3)
            if a <= 0:
                continue
            y = 1520 + i * 80
            good = ra > 0 and i == correct
            fill = GOLD if good else ((60, 60, 60) if ra > 0 else (20, 40, 26))
            d.rounded_rectangle([140, y, W - 140, y + 64], radius=30, fill=fill + (int(240 * a),),
                                outline=None if good else GREEN + (int(200 * a),), width=2)
            d.text((W / 2, y + 32), c, font=fc, fill=((20, 20, 20) if good else WHITE) + (int(255 * a),), anchor="mm")
        if 0 < reveal - t <= 3:
            d.text((W / 2, 1010), str(math.ceil(reveal - t)), font=fn, fill=WHITE + (230,), anchor="mm",
                   stroke_width=8, stroke_fill=(0, 0, 0, 230))
        if ra > 0:
            ttl = art["title"] if len(art["title"]) <= 40 else art["title"][:38].rstrip() + "…"
            d.text((W / 2, 400), ttl, font=ImageFont.truetype(SANS, 52), fill=GOLD + (int(255 * ra),), anchor="mm")
            d.text((W / 2, 465), f"{name} · {art.get('date') or year}", font=fs, fill=WHITE + (int(255 * ra),),
                   anchor="mm")
        d.text((W / 2, 1880), f"{art['museum']} · Public Domain (CC0)", font=ImageFont.truetype(SANSR, 22),
               fill=(150, 160, 150, 255), anchor="mm")
        return im.convert("RGB")

    mp4 = out / f"{number:04d}_ascii.mp4"
    A.render_video((W, H), frame, end, mp4, wav)
    thumb = frame(t_s3 + 0.8).convert("RGB")
    return mp4, end, thumb, lines


def make(args, history, out, today, rng, tts_name, used):
    """AA の回を作って meta.json を書く。作れなければ False(ふつうの回にする)。"""
    src = A.SOURCES["aic"]()
    recent = [h.get("artist") for h in history[-10:] if h.get("artist")]
    try:
        art = A.choose_famous(src, rng, used, Q.accept, avoid_artists=recent)
    except Exception as e:  # noqa: BLE001
        print(f"警告: AA の回の作品を選べませんでした({e})。ふつうの回にします")
        return False
    img = A.download_image(art)
    name = art["famous_artist"]
    others = [n for n, _ in artists.FAMOUS if n != name]
    choices = rng.sample(others, 2) + [name]
    rng.shuffle(choices)
    correct = choices.index(name)
    print(f"  AA: {art['title']} / {name} / {art.get('date')}  {art['url']}  選択肢 {choices}")
    number = len(history) + 1
    mp4, end, thumb, lines = render(art, img, choices, correct, N.make_tts(tts_name if tts_name != "none" else "dummy"),
                                    out, number)
    thumb.save(out / "ascii_thumb.png")
    same = [h for h in history if h.get("format") == "ascii"]
    style, title = TITLES[len(same) % len(TITLES)]
    desc = "\n".join([
        "A famous painting, drawn only with text characters. Who painted it? Comment your guess before the reveal! 🎨",
        "",
        "Choices: " + " / ".join(choices),
        "",
        "⬇️ Answer below ⬇️", ".", ".", ".",
        f"Answer: {name} — \"{art['title']}\" ({art.get('date') or Q.quiz_year(art)})",
        f"{art['museum']} · {art['url']}",
        "",
        f"Image: {art['museum']}, Public Domain (CC0). This channel is not affiliated with the museum.",
        "",
        "More quizzes from the same creator:",
        *[f"{t}: {u}" for t, u in A.SISTERS],
        "",
        "#arthistory #artquiz #asciiart #painting #shorts",
    ])
    meta = {
        "number": number, "key": f"{art['source']}:{art['id']}", "source": art["source"], "id": art["id"],
        "artist": name,
        "title": A._yt_text(f"[{number}] {title}")[:100], "title_style": style,
        "description": A._yt_text(desc)[:4900],
        "tags": ["art quiz", "ascii art", "text art", "guess the painter", "art history", "painting", "quiz", name],
        "answer": name, "variant": "base", "ending": "ascii", "format": "ascii",
        "has_face": art.get("has_face"),
        "date": today, "video": mp4.name, "thumbnail": "ascii_thumb.png", "seconds": round(end, 1),
    }
    (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2))
    print(f"投稿用: {meta['title']}")
    return True
