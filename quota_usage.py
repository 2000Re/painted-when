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
import json
import os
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
