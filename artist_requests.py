"""視聴者の「この画家を見たい」リクエスト(12/5 の議題9、2026-12-05〜。今はオフ)。

Wait, That Big? の国のリクエスト(viewer_requests.py)と同じ作り:
- scan_requests.py が毎日、最近の動画のコメントから有名な画家(artists.FAMOUS)の名前を拾い、requests_candidates.md に一覧を作る
- 出したいものをユーザーが requests.json に書き足す(自動では足さない)。例:
    [{"id": 1, "artist": "Claude Monet", "note": "#60 のコメント", "added": "2026-12-20"}]
- ENABLED が True のとき、「何年に描かれた？」の回で、まだ出していないリクエストの画家を先に出す(priority: true を先に、あとは古い順)。
  題名の頭に「Viewer request:」、説明欄の最初に「Requested in the comments」。投稿すると youtube_upload.py が done と video_id を書く
- コメントの本文と書いた人の名前は残さない
"""
import json
import re
import unicodedata
from pathlib import Path

import artists

ENABLED = False           # PW の「人気の画家」の実験が終わってから True にする
ROOT = Path(__file__).resolve().parent
FILE = ROOT / "requests.json"
# 名字だけで呼ばれることの多い画家(5文字以上で、ほかの言葉と取り違えにくいもの)
MIN_ALIAS = 5


def _fold(s):
    return unicodedata.normalize("NFKD", unicodedata.normalize("NFKC", s)).encode("ascii", "ignore").decode().lower()


def aliases():
    """{小文字の言い方: artists.FAMOUS の名前}。フルネームと、名字(最後の語、van Gogh のような2語も)。"""
    out = {}
    for name, keys in artists.FAMOUS:
        out[_fold(name)] = name
        parts = name.split()
        for k in ([parts[-1], " ".join(parts[-2:])] if len(parts) > 1 else [name]) + list(keys):
            k = _fold(k)
            if len(k) >= MIN_ALIAS and k not in ("david", "lorrain", "stuart"):
                out.setdefault(k, name)
    return out


ALIASES = aliases()


def find_in_text(text):
    low = " " + re.sub(r"[^\w' .-]", " ", _fold(text)) + " "
    found = []
    for a in sorted(ALIASES, key=len, reverse=True):
        pat = rf"(?<![\w]){re.escape(a)}(?![\w])"
        if re.search(pat, low):
            if ALIASES[a] not in found:
                found.append(ALIASES[a])
            low = re.sub(pat, " ", low)
    return found


def load():
    try:
        return json.loads(FILE.read_text() or "[]")
    except (OSError, ValueError):
        return []


def pick(history):
    """まだ出していないリクエスト(priority を先に、あとは古い順)か None。ENABLED でなければ None。"""
    if not ENABLED:
        return None
    for r in sorted(load(), key=lambda r: (not r.get("priority"), r.get("id", 0))):
        if not r.get("done") and r.get("artist") in dict(artists.FAMOUS):
            return r
    return None
