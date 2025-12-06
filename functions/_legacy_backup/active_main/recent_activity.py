# activity/recent_activity.py

from firebase_admin import firestore
from datetime import datetime

db = firestore.client()

SESSIONS_COLLECTION = "sessions"

def get_recent_activity(req):

    # 1) Query Params
    user_id = req.args.get("userId")
    limit = req.args.get("limit", 5)

    if not user_id:
        return ({"error": "Missing userId"}, 400)

    try:
        limit = int(limit)
    except:
        return ({"error": "Invalid limit value"}, 400)

    # 2) 최근 세션 조회 (startedAt 내림차순)
    query = (
        db.collection(SESSIONS_COLLECTION)
          .where("userId", "==", user_id)
          .order_by("startedAt", direction=firestore.Query.DESCENDING)
          .limit(limit)
          .stream()
    )

    recent_runs = []

    # 3) 데이터 변환
    for doc in query:
        data = doc.to_dict() or {}

        # 날짜 처리
        started_at = data.get("startedAt")
        if not started_at:
            continue

        try:
            dt = datetime.fromisoformat(started_at)
        except:
            continue

        # 페이스 처리
        pace_sec = data.get("avgPaceSecPerKm")
        if pace_sec:
            pace_min = pace_sec // 60
            pace_remain = pace_sec % 60
            pace_str = f"{pace_min}'{pace_remain:02d}\""
        else:
            pace_str = None

        # duration 처리 (총 시간 sec → 1:02:00)
        duration_sec = data.get("totalTimeSec")
        duration_str = (
            format_duration(duration_sec) if duration_sec is not None else None
        )

        recent_runs.append({
            "sessionId": doc.id,
            "date": dt.strftime("%Y-%m-%d"),
            "distance": data.get("totalDistanceKm", 0),
            "pace": pace_str,
            "duration": duration_str,
            "calories": data.get("calories"),
        })

    return ({"recentRuns": recent_runs}, 200)


# 🔹 duration 포맷팅 함수 (예: 3720초 → 1:02:00)
def format_duration(total_seconds):
    if total_seconds is None:
        return None

    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    seconds = total_seconds % 60

    if hours > 0:
        return f"{hours}:{minutes:02d}:{seconds:02d}"
    else:
        return f"{minutes}:{seconds:02d}"
