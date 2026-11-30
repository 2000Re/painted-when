"""YouTube Data API の利用枠の実際の使用量を、Google Cloud Monitoring から取る(4チャンネルで同じファイル)。

stats.py が毎日呼び、stats.json の _quota と stats.md の「API の利用枠」に残す。
利用枠は太平洋時間の0時に戻るので、1時間ごとの使用量を太平洋時間の日ごとに足し合わせる。
quota_metric(枠の種類)ごとに分けて出すので、投稿が別枠かどうかも分かる。

必要なもの(なければ何もしない):
- 環境変数 GCP_PROJECT_ID: YouTube Data API を使っている Google Cloud のプロジェクトの ID
- 環境変数 GCP_SA_KEY: そのプロジェクトの「モニタリング閲覧者」(roles/monitoring.viewer)のサービスアカウントの鍵(JSON の中身)
- プロジェクトで Cloud Monitoring API が有効になっていること
- ライブラリ google-auth と requests(daily-check.yml で入れる)
"""
import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")
DAYS = 7
SERVICE = "youtube.googleapis.com"
URL = "https://monitoring.googleapis.com/v3/projects/{project}/timeSeries"


def available():
    return bool(os.environ.get("GCP_PROJECT_ID") and os.environ.get("GCP_SA_KEY"))


def fetch(now=None):
    """{"project", "days": {"YYYY-MM-DD"(太平洋時間): {枠の種類: 使用量}}}。"""
    from google.auth.transport.requests import AuthorizedSession
    from google.oauth2 import service_account
    info = json.loads(os.environ["GCP_SA_KEY"])
    creds = service_account.Credentials.from_service_account_info(
        info, scopes=["https://www.googleapis.com/auth/monitoring.read"])
    session = AuthorizedSession(creds)
    project = os.environ["GCP_PROJECT_ID"]
    now = now or datetime.now(timezone.utc)
    start = now - timedelta(days=DAYS + 1)
    params = {
        "filter": ('metric.type="serviceruntime.googleapis.com/quota/rate/net_usage" '
                   f'AND resource.type="consumer_quota" AND resource.labels.service="{SERVICE}"'),
        "interval.startTime": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "interval.endTime": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "aggregation.alignmentPeriod": "3600s",
        "aggregation.perSeriesAligner": "ALIGN_SUM",
        "aggregation.crossSeriesReducer": "REDUCE_SUM",
        "aggregation.groupByFields": "metric.labels.quota_metric",
    }
    days = {}
    page = None
    while True:
        if page:
            params["pageToken"] = page
        r = session.get(URL.format(project=project), params=params, timeout=60)
        if r.status_code != 200:
            raise RuntimeError(f"HTTP {r.status_code}: {r.text[:300]}")
        data = r.json()
        for ts in data.get("timeSeries", []):
            metric = ts.get("metric", {}).get("labels", {}).get("quota_metric", "?").split("/")[-1]
            for p in ts.get("points", []):
                end = datetime.fromisoformat(p["interval"]["endTime"].replace("Z", "+00:00"))
                day = (end - timedelta(seconds=1)).astimezone(PT).date().isoformat()
                v = p["value"]
                n = float(v.get("int64Value") or v.get("doubleValue") or 0)
                days.setdefault(day, {})
                days[day][metric] = days[day].get(metric, 0) + n
        page = data.get("nextPageToken")
        if not page:
            break
    days = {d: {k: round(v) for k, v in m.items()} for d, m in sorted(days.items())[-DAYS:]}
    return {"project": project, "days": days, "at": now.isoformat(timespec="seconds")}


# 投稿のあとにログへ出す枠: (表示名, quota_metric の末尾, 期間 "day" / "minute", 上限が取れないときの既定値)
TODAY_ROWS = [
    ("Search Queries per day", "search_list", "day", 100),
    ("Video Uploads per day", "video_insert", "day", 100),
    ("Queries per day", "default", "day", 10000),
    ("Queries per minute", "default", "minute", 1800000),
]


def _session():
    from google.auth.transport.requests import AuthorizedSession
    from google.oauth2 import service_account
    creds = service_account.Credentials.from_service_account_info(
        json.loads(os.environ["GCP_SA_KEY"]), scopes=["https://www.googleapis.com/auth/monitoring.read"])
    return AuthorizedSession(creds)


def _series(session, metric_filter, start, end, **agg):
    params = {"filter": f'{metric_filter} AND resource.type="consumer_quota" AND resource.labels.service="{SERVICE}"',
              "interval.startTime": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
              "interval.endTime": end.strftime("%Y-%m-%dT%H:%M:%SZ"), **agg}
    out, page = [], None
    while True:
        if page:
            params["pageToken"] = page
        r = session.get(URL.format(project=os.environ["GCP_PROJECT_ID"]), params=params, timeout=60)
        if r.status_code != 200:
            raise RuntimeError(f"HTTP {r.status_code}: {r.text[:300]}")
        data = r.json()
        out += data.get("timeSeries", [])
        page = data.get("nextPageToken")
        if not page:
            return out


def _num(p):
    v = p["value"]
    return float(v.get("int64Value") or v.get("doubleValue") or 0)


def today(now=None):
    """[(表示名, 使用量, 上限)]。日ごとの枠は太平洋時間の今日0時から今まで、分ごとの枠は直近の1分。"""
    s = _session()
    now = now or datetime.now(timezone.utc)
    midnight = datetime.now(PT).replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
    # 上限(Google Cloud の設定値)。limit_name の PerDay / PerMinute で日ごと・分ごとを見分ける
    limits = {}
    for ts in _series(s, 'metric.type="serviceruntime.googleapis.com/quota/limit"', now - timedelta(days=1), now):
        lab = ts.get("metric", {}).get("labels", {})
        metric = lab.get("quota_metric", "").split("/")[-1]
        name = lab.get("limit_name", "")
        kind = "minute" if "PerMinute" in name else "day" if "PerDay" in name else None
        if kind and ts.get("points"):
            # 「1人あたり」(PerUser)の上限もあるので、プロジェクト全体(PerProject)の上限を優先する
            rank = 2 if "PerProject" in name else 0 if "PerUser" in name else 1
            if rank >= limits.get((metric, kind), (-1, 0))[0]:
                limits[(metric, kind)] = (rank, _num(ts["points"][0]))   # points は新しい順
    by = {"aggregation.perSeriesAligner": "ALIGN_SUM", "aggregation.crossSeriesReducer": "REDUCE_SUM",
          "aggregation.groupByFields": "metric.labels.quota_metric"}
    usage = 'metric.type="serviceruntime.googleapis.com/quota/rate/net_usage"'
    day = {}
    for ts in _series(s, usage, midnight, now, **{"aggregation.alignmentPeriod": "3600s", **by}):
        metric = ts.get("metric", {}).get("labels", {}).get("quota_metric", "?").split("/")[-1]
        day[metric] = day.get(metric, 0) + sum(_num(p) for p in ts.get("points", []))
    minute = {}
    for ts in _series(s, usage, now - timedelta(minutes=10), now, **{"aggregation.alignmentPeriod": "60s", **by}):
        metric = ts.get("metric", {}).get("labels", {}).get("quota_metric", "?").split("/")[-1]
        pts = ts.get("points", [])
        minute[metric] = _num(pts[0]) if pts else 0                   # 直近の1分
    rows = []
    for label, metric, kind, default in TODAY_ROWS:
        used = (day if kind == "day" else minute).get(metric, 0)
        rows.append((label, round(used), round(limits.get((metric, kind), (0, default))[1])))
    return rows


def print_today():
    """投稿のあとにログへ出す(.github/workflows/post.yml・longform.yml)。失敗しても投稿は止めない。"""
    if not available():
        print("利用枠: GCP_PROJECT_ID / GCP_SA_KEY がないので表示しません")
        return
    try:
        rows = today()
    except Exception as e:  # noqa: BLE001
        print(f"利用枠を取れませんでした: {e}")
        return
    now_pt = datetime.now(PT)
    lines = [f"利用枠(プロジェクト {os.environ['GCP_PROJECT_ID']}、太平洋時間 {now_pt:%Y-%m-%d %H:%M} 時点。"
             "Cloud Monitoring の数字は数分遅れる)",
             "| 枠 | 使用量 | 上限 | 残り |", "|---|---:|---:|---:|"]
    for label, used, limit in rows:
        lines.append(f"| {label} | {used:,} | {limit:,} | {limit - used:,} |")
    text = "\n".join(lines)
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
            f.write("\n" + text + "\n")


def report_lines(quota):
    """stats.md に足す行。"""
    if not quota or not quota.get("days"):
        return []
    metrics = sorted({k for m in quota["days"].values() for k in m})
    lines = [f"## API の利用枠(Google Cloud の実際の使用量。プロジェクト {quota['project']}、太平洋時間の日ごと)", "",
             "YouTube Data API の1日の枠は、太平洋時間の0時(日本時間の17時、夏時間は16時)に戻る。"
             "同じプロジェクトを複数のチャンネルで使っていれば、その合計。", "",
             "| 日付 | " + " | ".join(metrics) + " | 合計 |", "|---|" + "---:|" * (len(metrics) + 1)]
    for d, m in sorted(quota["days"].items(), reverse=True):
        lines.append(f"| {d} | " + " | ".join(f"{m.get(k, 0):,}" for k in metrics) + f" | {sum(m.values()):,} |")
    return lines + [""]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--today", action="store_true", help="今日(太平洋時間)のここまでの使用量と残りを表示する")
    if ap.parse_args().today:
        print_today()
    sys.exit(0)
