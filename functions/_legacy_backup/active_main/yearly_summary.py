# activity/yearly_summary.py

from datetime import datetime
from firebase_admin import firestore

db = firestore.client()

SESSIONS_COLLECTION = "sessions"

def get_yearly_summary(req):

    # 1) 요청 파라미터
    user_id = req.args.get("userId")
    year = req.args.get("year")

    if not user_id or not year:
        return ({"error": "Missing required parameters"}, 400)

    try:
        year = int(year)
    except:
        return ({"error": "Invalid year format"}, 400)

    # 2) 날짜 범위
    start_date = datetime(year, 1, 1)
    end_date = datetime(year + 1, 1, 1)

    start_iso = start_date.isoformat()
    end_iso = end_date.isoformat()

    # 3) Firestore 조회 (sessions 기준)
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
            "totalDistance": 0,
            "runningCount": 0,
            "averagePace": None,
            "mostActiveMonth": None
        }, 200)

    # =============================
    #  연간 합산 변수
    # =============================
    total_distance = 0.0
    total_pace_sec = 0
    count = len(sessions)

    # 월별 거리
    monthly_distances = {m: 0.0 for m in range(1, 13)}

    # =============================
    #  세션 누적
    # =============================
    for doc in sessions:
        data = doc.to_dict() or {}

        # 거리
        distance = float(data.get("totalDistanceKm", 0) or 0)
        total_distance += distance

        # 페이스
        pace = data.get("avgPaceSecPerKm")
        if pace:
            total_pace_sec += int(pace)

        # 날짜 파싱
        started_at = data.get("startedAt")
        if not started_at:
            continue

        try:
            dt = datetime.fromisoformat(started_at)
        except:
            continue

        month = dt.month
        monthly_distances[month] += distance

    # =============================
    #  평균 계산
    # =============================
    avg_pace_sec = total_pace_sec / count if count else None

    if avg_pace_sec:
        minutes = int(avg_pace_sec // 60)
        seconds = int(avg_pace_sec % 60)
        avg_pace_str = f"{minutes}'{seconds:02d}\""
    else:
        avg_pace_str = None

    #  가장 많이 달린 달
    most_active_month = max(monthly_distances, key=monthly_distances.get)

    # =============================
    #  결과 반환
    # =============================
    return ({
        "userId": user_id,
        "year": year,
        "totalDistance": round(total_distance, 1),
        "runningCount": count,
        "averagePace": avg_pace_str,
        "mostActiveMonth": most_active_month
    }, 200)
