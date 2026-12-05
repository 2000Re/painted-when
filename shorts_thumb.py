"""Shorts のサムネイル(2026-12-05〜、12/5 の議題8。4つのリポジトリで同じファイル)。

YouTube Data API の thumbnails.set は、2026-11-03 から処理の終わった Shorts にも使えるようになった。
答えが出る前の場面(動画の長さの AT の位置)を 1080x1920 の JPEG にして、投稿のあと処理が終わるのを待ってから設定する。
Shorts のサムネイルが出るのは、チャンネルページ・検索・再生リストなどだけ(Shorts のフィードには出ない)。

- 作る: python shorts_thumb.py out      (post.yml の generate。ffmpeg で out/video.mp4 から out/short_thumb.jpg を書く)
- 設定する: youtube_upload.py の SHORTS_THUMBNAIL が True のときだけ、set_after_upload() を呼ぶ。
  処理の終わりを WAIT_SEC 秒まで待つ(videos.list 1回 = 1単位、thumbnails.set = 50単位)。失敗しても投稿は止めない
- チャンネルの電話番号確認が済んでいないと、thumbnails.set は 403 になる
"""
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

AT = 0.3                   # 動画の長さのこの位置のコマ(答えより前)
NAME = "short_thumb.jpg"
WAIT_SEC = 480
POLL_SEC = 30
VIDEOS_URL = "https://www.googleapis.com/youtube/v3/videos?part=processingDetails,status&id={}"
THUMB_URL = "https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={}"


def make(out, video=None):
    out = Path(out)
    if video is None:                      # 動画のファイル名は meta.json の video(GFS・PW は回ごとに名前が違う)
        try:
            video = json.loads((out / "meta.json").read_text()).get("video") or "video.mp4"
        except (OSError, ValueError):
            video = "video.mp4"
    src = out / video
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(src)],
                               capture_output=True, text=True, check=True).stdout.strip())
    dst = out / NAME
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{dur * AT:.2f}", "-i", str(src), "-frames:v", "1",
                    "-q:v", "3", str(dst)], check=True)
    print(f"Shorts のサムネイル: {dst}({dur * AT:.1f} 秒のコマ)")
    return dst


def _call(url, token, data=None, method=None, ctype=None):
    h = {"Authorization": f"Bearer {token}"}
    if ctype:
        h["Content-Type"] = ctype
    with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=h, method=method), timeout=60) as r:
        return json.loads(r.read() or b"{}")


def set_after_upload(token, video_id, out):
    """処理が終わるのを待ってから、サムネイルを設定する。True / False。"""
    img = Path(out) / NAME
    if not img.exists():
        print(f"Shorts のサムネイル: {img} がないので設定しません")
        return False
    deadline = time.time() + WAIT_SEC
    while True:
        try:
            items = _call(VIDEOS_URL.format(video_id), token).get("items") or []
            st = ((items[0].get("processingDetails") or {}).get("processingStatus")) if items else None
        except Exception as e:  # noqa: BLE001
            st = f"error: {e}"
        if st == "succeeded":
            break
        if st in ("failed", "terminated") or time.time() > deadline:
            print(f"Shorts のサムネイル: 処理が終わらないので設定しません(状態 {st})。YouTube Studio で設定できます")
            return False
        time.sleep(POLL_SEC)
    try:
        _call(THUMB_URL.format(video_id), token, data=img.read_bytes(), method="POST", ctype="image/jpeg")
        print("Shorts のサムネイル: 設定しました")
        return True
    except Exception as e:  # noqa: BLE001
        detail = e.read().decode(errors="replace")[:300] if hasattr(e, "read") else str(e)
        print(f"警告: Shorts のサムネイルを設定できませんでした: {detail}", file=sys.stderr)
        return False


if __name__ == "__main__":
    make(sys.argv[1] if len(sys.argv) > 1 else "out")
