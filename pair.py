"""「どっちが先に描かれた？」の回(2026-11-29〜)。有名な画家の絵を2枚、上下に並べ、先に描かれた方を当てる。

- PAIR_EVERY 本に1本(番号を PAIR_EVERY で割った余りが PAIR_AT の回)。予告編・服装・浮世絵の回が先
- 2枚は別の画家で、制作年の差が MIN_GAP〜MAX_GAP 年。年は美術館のデータ(quiz.quiz_year)そのまま。
  裸体の作品は除く(art_shorts.is_nude)。顔のない絵を優先する
- 2択なので、見た瞬間に何のクイズか伝わる(Wait, That Big? の「どっちが大きい？」と同じ形)
- 投稿記録には上の絵を key/id、下の絵を key2 に残す(どちらも二度と選ばない)
"""
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

import art_shorts as A
import narration as N
import quiz as Q

PAIR_EVERY, PAIR_AT = 7, 4
MIN_GAP, MAX_GAP = 25, 250
W, H = 1080, 1920
BAND_H = 250
BOXES = [(70, 290, 1010, 860), (70, 900, 1010, 1470)]   # 上・下の絵の置き場所(下 430px は YouTube の表示が重なる)
GOLD, WHITE, GREY = (236, 200, 120), (250, 246, 236), (150, 146, 140)
THINK = 3.0
TITLES = [
    ("pair_first", "Which was painted first? 🎨 Art Quiz"),
    ("pair_older", "Which painting is older? Guess before the reveal 🎨"),
    ("pair_timeline", "Top or bottom: which came first? 🎨"),
]


def is_due(number):
    import fashion as F
    import ukiyoe as U
    return number % PAIR_EVERY == PAIR_AT and not F.is_due(number) and not U.is_due(number)


def choose(src, rng, used, recent_artists=()):
    """(上の絵, 下の絵)。見つからなければ None。"""
    arts = []
    for art in A._famous_candidates(src, rng, used, Q.accept, recent_artists):
        arts.append(art)
        if len(arts) >= 10:
            break
    rng.shuffle(arts)
    faces = {}

    def face(a):
        if a["id"] not in faces:
            faces[a["id"]] = A.has_face(a)
        return faces[a["id"]]
    pairs = []
    for i, a in enumerate(arts):
        for b in arts[i + 1:]:
            gap = abs(Q.quiz_year(a) - Q.quiz_year(b))
            if a.get("famous_artist") != b.get("famous_artist") and MIN_GAP <= gap <= MAX_GAP:
                pairs.append((a, b))
    for a, b in pairs[:6]:                     # 顔のない絵の組を優先
        if face(a) is False and face(b) is False:
            return a, b
    return pairs[0] if pairs else None


def _fit(img, box):
    x0, y0, x1, y1 = box
    k = min((x1 - x0) / img.width, (y1 - y0) / img.height)
    return img.resize((max(1, int(img.width * k)), max(1, int(img.height * k))), Image.LANCZOS)


def year_text(y):
    return f"{-y} BC" if y < 0 else str(y)


def render(arts, imgs, tts, out, number):
    """動画を書き、(mp4 のパス, 長さ, サムネイル, 読み上げの台本, 正解 0/1) を返す。"""
    ys = [Q.quiz_year(a) for a in arts]
    first = 0 if ys[0] < ys[1] else 1
    gap = abs(ys[0] - ys[1])
    pos = ["top", "bottom"]
    lines = {
        "q": ["Which of these was painted first?", "Which painting is older?",
              "One of these is older. Which one?"][number % 3],
        "c": "The top one, or the bottom one?",
        "lock": "Lock it in!",
        "ans": f"The {pos[first]} one! Painted in {year_text(ys[first])}.",
        "outro": f"That's {gap} years earlier. Did you get it?",
    }
    clips = {k: tts(v) for k, v in lines.items()}
    dur = {k: len(v) / N.SR for k, v in clips.items()}
    at = {"q": 0.15}
    at["c"] = at["q"] + dur["q"] + 0.15
    at["lock"] = at["c"] + dur["c"] + 0.15
    reveal = at["lock"] + dur["lock"] + THINK
    at["ans"] = reveal + 0.1
    at["outro"] = at["ans"] + dur["ans"] + 0.3
    end = at["outro"] + dur["outro"] + 0.6
    n = int(math.ceil(end * N.SR))
    voice, fx = np.zeros(n, np.float32), np.zeros(n, np.float32)

    def put(buf, x, t):
        i = int(t * N.SR)
        x = x[: max(0, n - i)]
        buf[i:i + len(x)] += x
    for k, x in clips.items():
        put(voice, x, at[k])
    put(fx, N.sfx_whoosh(), 0.0)
    t = reveal - THINK
    while t < reveal - 0.05:
        put(fx, N.sfx_tick(), t)
        t += 0.5
    put(fx, N.sfx_ding(), reveal)
    mix = voice / max(1e-6, float(np.abs(voice).max())) * 0.8 + fx * 0.35
    mix /= max(1.0, float(np.abs(mix).max()) / 0.95)
    wav = out / "pair_voice.wav"
    N.write_wav(wav, np.stack([mix, mix], 1))

    bg = Image.new("RGBA", (W, H), (18, 15, 12, 255))
    fitted = [_fit(im, box) for im, box in zip(imgs, BOXES)]
    band = Image.new("RGBA", (W, BAND_H + 30), (0, 0, 0, 0))
    bd = ImageDraw.Draw(band)
    bd.rectangle([0, 0, W, BAND_H], fill=(12, 10, 8, 240))
    for k in range(30):
        bd.line([0, BAND_H + k, W, BAND_H + k], fill=(12, 10, 8, int(240 * (1 - k / 30) ** 2)))
    kicker = Q.text_layer(["WHICH CAME FIRST?"], A.font(A.SANS_BOLD, 34), GOLD, W)
    qmain = Q.text_layer(["Which was painted first?"], A.font(A.SANS_BOLD, 64), WHITE, W)
    qans = Q.text_layer([f"The {pos[first]} one, by {gap} years!"], A.font(A.SANS_BOLD, 60), GOLD, W)
    f_badge = A.font(A.SANS_BOLD, 40)
    f_year = A.font(A.SANS_BOLD, 54)
    f_small = A.font(A.SANS, 26)
    credit = Q.text_layer([" · ".join(dict.fromkeys(f"{a['museum']}" for a in arts)) + " · Public Domain (CC0)"],
                          f_small, (200, 195, 185, 230), W)

    def frame(t):
        im = bg.copy()
        rr = A.ease((t - reveal) / 0.4)
        for k, (pic, box) in enumerate(zip(fitted, BOXES)):
            x0, y0, x1, y1 = box
            z = 1 + 0.03 * min(1.0, t / end)                       # わずかに寄せる
            p = pic.resize((int(pic.width * z), int(pic.height * z)), Image.BILINEAR)
            cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
            px, py = cx - p.width // 2, cy - p.height // 2
            win = k == first
            # 答え: 先に描かれた方は金の縁、もう一方は少し暗く
            d = ImageDraw.Draw(im)
            edge = GOLD if (win and rr > 0) else (70, 60, 50)
            d.rectangle([px - 10, py - 10, px + p.width + 10, py + p.height + 10], fill=edge + (255,))
            im.paste(p, (px, py))
            if not win and rr > 0:
                im.alpha_composite(Image.new("RGBA", p.size, (0, 0, 0, int(120 * rr))), (px, py))
            # 上・下の札
            d = ImageDraw.Draw(im)
            label = ["TOP", "BOTTOM"][k]
            bw = int(f_badge.getlength(label)) + 44
            d.rounded_rectangle([px + 16, py + 16, px + 16 + bw, py + 76], radius=30, fill=(14, 12, 10, 220),
                                outline=(255, 255, 255, 160), width=3)
            d.text((px + 16 + bw / 2, py + 46), label, font=f_badge, fill=WHITE, anchor="mm")
            if rr > 0:                                             # 制作年
                yt = year_text(Q.quiz_year(arts[k])) + ("  · FIRST" if win else "")
                tw = int(f_year.getlength(yt)) + 60
                bx, by = cx - tw // 2, py + p.height - 96
                layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                ld = ImageDraw.Draw(layer)
                ld.rounded_rectangle([bx, by, bx + tw, by + 80], radius=40,
                                     fill=(GOLD if win else (40, 36, 32)) + (int(240 * rr),))
                ld.text((cx, by + 40), yt, font=f_year, fill=((25, 20, 10) if win else WHITE) + (int(255 * rr),),
                        anchor="mm")
                im.alpha_composite(layer)
        im.alpha_composite(band, (0, 0))
        im.alpha_composite(kicker, (0, 40))
        im.alpha_composite(Q.with_alpha(qmain, 1 - rr), (0, 100))
        if rr > 0:
            im.alpha_composite(Q.with_alpha(qans, rr), (0, 104))
        if t < reveal:                                             # 残り時間のバー
            left = 1 - min(1.0, max(0.0, t / reveal))
            d = ImageDraw.Draw(im)
            d.rounded_rectangle([140, 210, 940, 218], radius=4, fill=(255, 255, 255, 60))
            col = GOLD if left > 0.3 else (235, 110, 90)
            d.rounded_rectangle([140, 210, 140 + max(8, int(800 * left)), 218], radius=4, fill=col + (255,))
        if 0 < reveal - t <= THINK:                                # 3・2・1
            nn = math.ceil(reveal - t)
            ph = (reveal - t) - (nn - 1)
            a = A.ease(ph / 0.25) * A.ease((1 - ph + 0.6) / 0.6)
            ImageDraw.Draw(im).text((W / 2, 880), str(nn), font=A.font(A.SANS_BOLD, 150),
                                    fill=(255, 255, 255, int(255 * a)), anchor="mm",
                                    stroke_width=8, stroke_fill=(10, 8, 6, int(255 * a)))
        im.alpha_composite(credit, (0, 1486))          # 絵の題名と作者は説明欄に書く(画面では重なるので)
        return im.convert("RGB")

    mp4 = out / "pair.mp4"
    A.render_video((W, H), frame, end, mp4, wav)
    thumb = frame(reveal - 1.5)
    return mp4, end, thumb, lines, first


def make(args, history, out, today, rng, tts_name, used):
    """「どっちが先に描かれた？」の回を作って meta.json を書く。作れなければ False(ふつうの回にする)。"""
    import locales
    src = A.SOURCES[args.source]()
    recent = [h.get("artist") for h in history[-10:] if h.get("artist")]
    try:
        found = choose(src, rng, used, recent)
    except Exception as e:
        print(f"警告: 2枚を選べませんでした({e})")
        return False
    if not found:
        print("「どっちが先？」の2枚が見つからないので、ふつうの回にします")
        return False
    arts = list(found)
    imgs = [A.download_image(a) for a in arts]
    for a in arts:
        print(f"  {a['title']} / {a['artist']} / {a['date']}  {a['url']}")
    number = len(history) + 1
    mp4, end, thumb, lines, first = render(arts, imgs, N.make_tts(tts_name if tts_name != "none" else "dummy"),
                                           out, number)
    thumb.save(out / "pair_thumb.png")
    style, title = TITLES[number // PAIR_EVERY % len(TITLES)]
    ys = [Q.quiz_year(a) for a in arts]
    pos = ["Top", "Bottom"]

    def work(a):
        return f"\"{a['title']}\" by {a['artist']}"
    desc = "\n".join([
        "Two famous paintings: which one was painted first? Comment your guess before the reveal! 🎨",
        "",
        f"Top: {work(arts[0])}",
        f"Bottom: {work(arts[1])}",
        "",
        "⬇️ Answer below ⬇️", ".", ".", ".",
        f"Answer: {pos[first]} ({year_text(ys[first])}), {abs(ys[0] - ys[1])} years earlier.",
        *[f"{pos[k]}: {a.get('date')} · {a['museum']} · {a['url']}" for k, a in enumerate(arts)],
        "",
        "Images: " + " / ".join(dict.fromkeys(a["museum"] for a in arts))
        + ", Public Domain (CC0). This channel is not affiliated with the museums.",
        "",
        "More quizzes from the same creator:",
        *[f"{t}: {u}" for t, u in A.SISTERS],
        "",
        "#arthistory #artquiz #painting #shorts",
    ])
    desc = A._yt_text(desc)[:4900]
    meta = {
        "number": number, "key": f"{arts[0]['source']}:{arts[0]['id']}", "source": arts[0]["source"],
        "id": arts[0]["id"], "key2": f"{arts[1]['source']}:{arts[1]['id']}",
        "artist": arts[0].get("famous_artist") or arts[0].get("artist"),
        "title": A._yt_text(f"[{number}] {title}")[:100], "title_style": style,
        "description": desc,
        "localizations": locales.build(style, number, {}, desc[:4800], pair=True),
        "tags": ["art quiz", "art history", "painting", "which came first", "guess the year", "museum", "quiz",
                 *[a["artist"] for a in arts]],
        "answer": pos[first], "variant": "base", "ending": "pair", "format": "pair",
        "date": today, "video": mp4.name, "thumbnail": "pair_thumb.png", "seconds": round(end, 1),
    }
    import json
    (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2))
    print(f"投稿用: {meta['title']}")
    return True
