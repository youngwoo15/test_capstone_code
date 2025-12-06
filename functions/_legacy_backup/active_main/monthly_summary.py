# functions/analysis/monthly_summary.py

from datetime import datetime
from firebase_admin import firestore

db = firestore.client()

SESSIONS_COLLECTION = "sessions"

def get_monthly_activity_summary(req):

    # 1) 파라미터 가져오기
    user_id = req.args.get("userId")
    year = req.args.get("year")
    month = req.args.get("month")

    if not user_id or not year or not month:
        return ({"error": "Missing required parameters"}, 400)

    try:
        year = int(year)
        month = int(month)
    except:
        return ({"error": "Invalid year or month"}, 400)

    # 2) 날짜 범위 계산
    start_date = datetime(year, month, 1)
    end_date = datetime(year + (1 if month == 12 else 0),
                        (month % 12) + 1, 1)

    start_iso = start_date.isoformat()
    end_iso = end_date.isoformat()

    # 3) Firestore sessions 컬렉션 조회
    query = (
        db.collection(SESSIONS_COLLECTION)
          .where("userId", "==", user_id)
          .where("startedAt", ">=", start_iso)
          .where("startedAt", "<", end_iso)
          .stream()
    )

    sessions = list(query)

    if not sessions:
        return ({
            "userId": user_id,
            "year": year,
            "month": month,
            "totalDistance": 0,
            "runningCount": 0,
            "averagePace": None
        }, 200)

    # --- 집계 ---
    total_distance = 0.0
    total_pace_sec = 0
    count = len(sessions)

    for doc in sessions:
        data = doc.to_dict() or {}

        # 거리
        distance = float(data.get("totalDistanceKm", 0) or 0)
        total_distance += distance

        # 페이스
        pace = data.get("avgPaceSecPerKm")
        if pace:
            total_pace_sec += pace

    # 평군 계산
    average_pace_sec = total_pace_sec / count if count else None

    # 문자열 변환
    if average_pace_sec:
        minutes = int(average_pace_sec // 60)
        seconds = int(average_pace_sec % 60)
        average_pace_str = f"{minutes}'{seconds:02d}\""
    else:
        average_pace_str = None

    return ({
        "userId": user_id,
        "year": year,
        "month": month,
        "totalDistance": round(total_distance, 1),
        "runningCount": count,
        "averagePace": average_pace_str,
    }, 200)
