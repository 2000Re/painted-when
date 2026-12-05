"""通常動画(横長)「〇〇を描いた順に」(2026-12-05〜。それまでは10問のクイズ Art History Timeline)。

1人の画家の作品を、描いた順に6点たどる。11/30 のサンプル(モネ)が好評だったので、クイズをやめてこの形にした。
毎週、まだ出していない画家(ORDER の順。そのあと artists.FAMOUS の残り)にする。

作品・制作年・生没年は、シカゴ美術館のデータ(パブリックドメインの作品だけ)から。手で書いた説明はない。
使う作品: 本人の作品(artists.find)・絵画・裸体でない(art_shorts.is_nude)・制作年が読める(quiz.accept)。
年代が散らばるように6点選ぶ(最初と最後を含めて等間隔)。生没年は作者の表示(「French, 1840–1926」など)から読み、
読めなければ年齢と一生の帯は出さない。
"""
import json
import random
import re
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw

import art_shorts as A
import artists
import narration as N
import quiz as Q

N_WORKS = 6
SEG = 11.0                    # 1点の長さ(YouTube のチャプターは10秒以上)
MAX_PAGES = 3                 # シカゴ美術館の検索で見るページ数(1ページ100件)
# 作品の多い画家から(12/5 の時点で Shorts の再生が多かったゴーギャンも早めに)
ORDER = ["Claude Monet", "Paul Gauguin", "Vincent van Gogh", "Pierre-Auguste Renoir", "Edgar Degas",
         "Camille Pissarro", "Paul Cézanne", "Henri de Toulouse-Lautrec", "Mary Cassatt", "Winslow Homer",
         "Gustave Caillebotte", "Alfred Sisley", "Édouard Manet", "John Singer Sargent", "James McNeill Whistler",
         "Berthe Morisot", "Childe Hassam", "Jean-François Millet", "Camille Corot", "Rembrandt"]


def life(arts):
    for a in arts:
        for k in ("artist_display", "artist_bio", "artist"):
            m = re.search(r"(1[3-9]\d\d)\s*[–-]\s*(1[3-9]\d\d|20\d\d)", a.get(k) or "")
            if m:
                return int(m.group(1)), int(m.group(2))
    return None, None


def find_works(name, log=print):
    src = A.AIC()
    recs = []
    for page in range(1, MAX_PAGES + 1):
        rs, pages = src.search_artist(name, page)
        recs += rs
        if page >= pages:
            break
    arts, seen, years = [], set(), set()
    for r in recs:
        if artists.find(r.get("artist_display") or r.get("artist_title") or "", "") != name:
            continue
        a = src.from_record(r)
        if not a or not Q.accept(a) or A.is_nude(a) or a["id"] in seen:
            continue
        seen.add(a["id"])
        arts.append(a)
    arts.sort(key=Q.quiz_year)
    if len(arts) < N_WORKS:
        log(f"  {name}: 使える作品が {len(arts)} 点しかない")
        return []
    picked = []
    for i in range(N_WORKS):
        j0 = round(i * (len(arts) - 1) / (N_WORKS - 1))
        for j in sorted(range(len(arts)), key=lambda j: abs(j - j0)):
            if arts[j] not in picked and Q.quiz_year(arts[j]) not in years:
                picked.append(arts[j])
                years.add(Q.quiz_year(arts[j]))
                break
    picked.sort(key=Q.quiz_year)
    log(f"  {name}: {len(arts)} 点 → {[Q.quiz_year(a) for a in picked]}")
    return picked if len(picked) == N_WORKS and Q.quiz_year(picked[-1]) > Q.quiz_year(picked[0]) else []


def build(args, L):
    """L は longform(画面の部品・mix・render・投稿)。meta.json まで書く。"""
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    hp = Path(args.history) if args.history else None
    long_history = json.loads(hp.read_text().strip() or "[]") if hp and hp.exists() else []
    number = max([h["number"] for h in long_history], default=0) + 1
    done = {h.get("artist") for h in long_history}
    famous = [n for n, _ in artists.FAMOUS]
    order = [n for n in ORDER if n in famous and n not in done] + [n for n in famous if n not in ORDER and n not in done]
    name, picked = None, []
    for n in order[:6]:
        picked = find_works(n)
        if picked:
            name = n
            break
    if not picked:
        raise SystemExit("6点そろう画家が見つかりませんでした")
    born, died = life(picked)
    surname = name.split()[-1] if name not in ("Raphael", "Titian", "Rembrandt", "Caravaggio", "Canaletto") else name
    tts = N.make_tts(args.tts)
    W, H = L.W, L.H
    span = Q.quiz_year(picked[-1]) - Q.quiz_year(picked[0])

    def panel(img, a, k, alpha=1.0):
        d = ImageDraw.Draw(img)
        d.rectangle([0, 0, L.PANEL_W, H], fill=L.NAVY + (255,))
        d.text((L.PANEL_W / 2, 64), f"{name.upper()}, IN ORDER", font=L.font(30 if len(name) < 22 else 24),
               fill=L.GOLD + (255,), anchor="mm")
        d.text((L.PANEL_W / 2, 118), f"WORK {k} / {N_WORKS}", font=L.font(36), fill=L.WHITE + (255,), anchor="mm")
        y = Q.quiz_year(a)
        d.text((L.PANEL_W / 2, 300), str(y), font=L.font(130), fill=L.GOLD + (int(255 * alpha),), anchor="mm")
        if born:
            d.text((L.PANEL_W / 2, 400), f"age about {y - born}", font=L.font(40, bold=False),
                   fill=L.WHITE + (int(255 * alpha),), anchor="mm")
        ft = L.font(40, italic=True)
        t = L.text(L.wrap(a["title"], ft, L.PANEL_W - 100, 3), ft, L.WHITE + (255,))
        img.alpha_composite(Q.with_alpha(t, alpha), (0, 470))
        meta = " · ".join(x for x in (a.get("date"), a.get("medium")) if x)
        fm = L.font(26, serif=True)
        mt = L.text(L.wrap(meta, fm, L.PANEL_W - 100, 2), fm, (220, 214, 204, 255))
        img.alpha_composite(Q.with_alpha(mt, alpha), (0, 470 + t.height + 10))
        if born and died:                               # 一生の帯(生まれた年〜亡くなった年)に、今の作品の位置
            x0, x1, yb = 80, L.PANEL_W - 80, 940
            d.line([x0, yb, x1, yb], fill=(90, 90, 104, 255), width=6)
            for b in picked:
                xb = x0 + (x1 - x0) * (Q.quiz_year(b) - born) / max(1, died - born)
                d.ellipse([xb - 7, yb - 7, xb + 7, yb + 7], fill=(150, 140, 120, 255))
            xa = x0 + (x1 - x0) * (y - born) / max(1, died - born)
            d.ellipse([xa - 13, yb - 13, xa + 13, yb + 13], fill=L.GOLD + (255,))
            d.text((x0, yb + 26), str(born), font=L.font(24, bold=False), fill=(180, 175, 165, 255), anchor="lt")
            d.text((x1, yb + 26), str(died), font=L.font(24, bold=False), fill=(180, 175, 165, 255), anchor="rt")
        d.text((L.PANEL_W / 2, H - 40), f"{a['museum']} · Public Domain (CC0)", font=L.font(20, bold=False),
               fill=(170, 165, 160, 255), anchor="mm")

    def segment(a, k):
        img = A.download_image(a)
        cv = L.Canvas(img, random.Random(a["id"]))
        y = Q.quiz_year(a)
        age = f" {surname} was about {y - born}." if born else ""
        say = f"{y}. {a['title']}.{age}" if len(a["title"]) <= 70 else f"{y}.{age}"
        clips, dur = L.say_all(tts, {"say": say})
        end = max(SEG, 0.4 + dur["say"] + 3.2)
        zoom = (0.2, 3.0)

        def frame(t):
            im = cv.bg.copy()
            cv.draw(im, A.ease((t - zoom[0]) / (zoom[1] - zoom[0])))
            panel(im, a, k, alpha=A.ease((t - 0.2) / 0.6))
            return im
        return dict(clips=clips, at={"say": 0.4}, effects=[(N.sfx_whoosh(), 0.0)], end=end, frame=frame, thumb_t=end - 1,
                    key=f"{a['source']}:{a['id']}", chapter=f"{y} · {a['title'][:60]}",
                    answer=f"{a.get('date') or y} · {a['title']} — {a.get('url') or ''}".rstrip(" —"))

    def card(lines_text, say, bgimg, chapter):
        clips, dur = L.say_all(tts, {"say": say})
        bg = A.make_background(bgimg, (W, H)).convert("RGBA")
        ft = L.font(64)
        t = L.text(lines_text, ft, L.WHITE + (255,), width=W)
        end = max(SEG, 0.4 + dur["say"] + 1.2)

        def frame(tt):
            im = bg.copy()
            im.alpha_composite(Q.with_alpha(t, A.ease(tt / 0.5)), (0, (H - t.height) // 2))
            return im
        return dict(clips=clips, at={"say": 0.4}, effects=[], end=end, frame=frame, chapter=chapter)

    first_img = A.download_image(picked[0])
    segs = [card([name, f"{span} years in {N_WORKS} paintings"],
                 f"Watch how {name}'s painting changed over {span} years, in the order the paintings were made.",
                 first_img, "Intro")]
    segs += [segment(a, k + 1) for k, a in enumerate(picked)]
    segs += [card(["Which period do you like best?"], "Which period do you like best? Tell me in the comments!",
                  first_img, "Which period do you like best?")]
    m, total = L.mix(segs)
    starts = L.starts_of(segs)
    L.check_chapters(starts, total)
    wav = out / "audio.wav"
    L.write_wav(wav, m)
    print(f"動画を書き出しています({total:.0f} 秒)", flush=True)
    L.render(out / "video.mp4", wav, segs, total)
    wav.unlink()
    thumb(segs, name, span, out / "thumbnail.jpg", L)
    title = f"{name}, in Order: How the Paintings Changed Over {span} Years 🎨"
    desc = [f"{N_WORKS} paintings by {name}, in the order they were made — {span} years from "
            f"{Q.quiz_year(picked[0])} to {Q.quiz_year(picked[-1])}. Titles and dates come from the museum's records. 🎨",
            "", "Chapters:"]
    desc += [f"{L.stamp(st)} {sg['chapter']}" for sg, st in zip(segs, starts)]
    desc += ["", "The paintings:"] + [sg["answer"] for sg in segs[1:-1]]
    desc += ["", "Images: The Art Institute of Chicago, public domain (CC0). This channel is not affiliated with the museum.",
             "", f"Daily art quiz Shorts: {L.CHANNEL}", f"Website: {L.SITE}/", "", "#arthistory #painting #art"]
    meta = {
        "number": number,
        "artist": name,
        "keys": [sg["key"] for sg in segs[1:-1]],
        "date": datetime.now(L.TZ).date().isoformat(),
        "video": "video.mp4",
        "thumbnail": "thumbnail.jpg",
        "seconds": round(total, 1),
        "title": title[:100],
        "description": "\n".join(desc).replace("<", "‹").replace(">", "›")[:4900],
        "tags": ["art history", "painting", name.lower(), "art", "museum", "famous paintings", "timeline"],
    }
    (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n")
    print(f"完了: {out / 'video.mp4'}({total:.0f} 秒)")
    print(meta["description"])


def thumb(segs, name, span, path, L):
    """サムネイル(1280x720): 最初と最後の作品を並べ、画家の名前と年数。"""
    W, H = L.W, L.H
    img = Image.new("RGBA", (W, H), L.NAVY + (255,))
    a = segs[1]["frame"](segs[1]["end"] - 1).crop((L.PANEL_W, 0, W, H))
    b = segs[-2]["frame"](segs[-2]["end"] - 1).crop((L.PANEL_W, 0, W, H))
    half = (W - 40) // 2
    for k, im in enumerate((a, b)):
        im = im.resize((half, int(im.height * half / im.width)))
        img.alpha_composite(im, (k * (half + 40), 200))
    d = ImageDraw.Draw(img)
    d.text((W / 2, 70), name.upper(), font=L.font(84), fill=L.GOLD + (255,), anchor="mm")
    d.text((W / 2, 150), f"{span} YEARS, IN ORDER", font=L.font(56), fill=L.WHITE + (255,), anchor="mm")
    img.convert("RGB").resize((1280, 720), Image.LANCZOS).save(path, quality=90)
