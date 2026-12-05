"""最近の動画のコメントから有名な画家の名前を拾って、リクエストの候補の一覧(requests_candidates.md)を作る(2026-12-05〜)。

毎日 .github/workflows/requests.yml から動く(Secret YT_API_KEY がなければ何もしない)。出したい画家を requests.json に
書き足すと、artist_requests.ENABLED が True のとき、次の「何年に描かれた？」の回で出る。自動では足さない。
- コメントは YouTube Data API の commentThreads.list を API キー(Secret YT_API_KEY、YouTube Data API v3 だけに制限したもの)で読む
- その回の画家は数えない(「モネ大好き」のような感想をリクエストと取り違えないため)
- 公開のリポジトリなので、コメントの本文と書いた人の名前は書かない。画家の名前・件数・どの回か・requests.json に入っているかだけ
"""
import argparse
import json
import os
import urllib.error
import urllib.parse
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import artist_requests as AR
import stats

ROOT = Path(__file__).resolve().parent
HISTORY = ROOT / "upload_history.json"
OUT = ROOT / "requests_candidates.md"
THREADS_URL = "https://www.googleapis.com/youtube/v3/commentThreads"
TZ = ZoneInfo("Asia/Tokyo")


def comments(key, video_id, pages=2):
    out, page = [], None
    for _ in range(pages):
        q = {"part": "snippet", "videoId": video_id, "maxResults": 100, "textFormat": "plainText", "order": "time", "key": key}
        if page:
            q["pageToken"] = page
        try:
            res = stats.http(f"{THREADS_URL}?{urllib.parse.urlencode(q)}")
        except urllib.error.HTTPError as e:
            body = e.read().decode(errors="replace")
            if (e.code == 403 and "commentsDisabled" in body) or e.code == 404:
                return out
            raise SystemExit(f"コメントを読めません({video_id}、HTTP {e.code}): {body[:300]}")
        out += [it["snippet"]["topLevelComment"]["snippet"].get("textDisplay", "") for it in res.get("items", [])]
        page = res.get("nextPageToken")
        if not page:
            break
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--videos", type=int, default=30)
    args = ap.parse_args()
    key = os.environ.get("YT_API_KEY")
    if not key:
        print("Secret YT_API_KEY がないので、コメントは読みません")
        return
    history = json.loads(HISTORY.read_text()) if HISTORY.exists() else []
    recent = [h for h in history if h.get("video_id")][-args.videos:]
    found = defaultdict(lambda: {"count": 0, "numbers": set()})
    for h in recent:
        own = AR.find_in_text(h.get("artist") or "")
        for t in comments(key, h["video_id"]):
            for name in AR.find_in_text(t):
                if name not in own:
                    found[name]["count"] += 1
                    found[name]["numbers"].add(h["number"])
    asked = {r.get("artist") for r in AR.load()}
    now = datetime.now(timezone.utc).astimezone(TZ)
    lines = ["# 画家のリクエストの候補(コメントから)", "",
             f"`scan_requests.py` が毎日作り直す(最終更新 {now:%Y-%m-%d %H:%M} JST)。最近の動画のコメントに出てきた有名な画家の名前",
             "(その回の画家は除く)。出したい画家を `requests.json` に書き足すと、`artist_requests.ENABLED` が True のとき次の回から出る。",
             "パブリックドメインの作品がない画家は、作るときにふつうの回になる。コメントの本文と書いた人の名前は残さない。", "",
             "| 画家 | 件数 | どの回のコメント | requests.json |", "|---|---:|---|---|"]
    for name, v in sorted(found.items(), key=lambda kv: (-kv[1]["count"], kv[0])):
        nums = ", ".join(f"#{n}" for n in sorted(v["numbers"]))
        lines.append(f"| {name} | {v['count']} | {nums} | {'済み' if name in asked else ''} |")
    if not found:
        lines.append("| (まだなし) | | | |")
    OUT.write_text("\n".join(lines) + "\n")
    print(f"{len(recent)} 本の動画から候補 {len(found)} 件 → {OUT.name}")


if __name__ == "__main__":
    main()
