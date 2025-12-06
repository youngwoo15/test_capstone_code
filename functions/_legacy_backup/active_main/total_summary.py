# activity/total_summary.py

from datetime import datetime
from firebase_admin import firestore

db = firestore.client()

SESSIONS_COLLECTION = "sessions"

def get_total_summary(req):

    # 1) 요청 파라미터
    user_id = req.args.get("userId")
    if not user_id:
        return ({"error": "Missing userId"}, 400)

    # 2) 모든 세션 오래된 순으로 가져오기
    query = (
        db.collection(SESSIONS_COLLECTION)
          .where("userId", "==", user_id)
          .order_by("startedAt", direction=firestore.Query.ASCENDING)
          .stream()
    )

    sessions = list(query)

    if not sessions:
        return ({
            "userId": user_id,
            "totalDistance": 0,
            "runningCount": 0,
            "averagePace": None,
            "firstRunDate": None
        }, 200)

    # ================================
    #  총합 변수들
    # ================================
    total_distance = 0.0
    total_pace_sec = 0
    count = len(sessions)

    first_run_date = None

    # ================================
    #  세션 누적
    # ================================
    for i, doc in enumerate(sessions):
        data = doc.to_dict() or {}

        # 거리
        distance = float(data.get("totalDistanceKm", 0) or 0)
        total_distance += distance

        # 페이스
        pace = data.get("avgPaceSecPerKm")
        if pace:
            total_pace_sec += int(pace)

        # 첫 러닝 날짜
        if i == 0:
            started_at = data.get("startedAt")
            try:
                dt = datetime.fromisoformat(started_at)
                first_run_date = dt.strftime("%Y-%m-%d")
            except:
                first_run_date = None

    # ================================
    #  평균 계산
    # ================================
    avg_pace_sec = total_pace_sec / count if count else None

    if avg_pace_sec:
        minutes = int(avg_pace_sec // 60)
        seconds = int(avg_pace_sec % 60)
        avg_pace_str = f"{minutes}'{seconds:02d}\""
    else:
        avg_pace_str = None

    # ================================
    #  결과 반환
    # ================================
    return ({
        "userId": user_id,
        "totalDistance": round(total_distance, 1),
        "runningCount": count,
        "averagePace": avg_pace_str,
        "firstRunDate": first_run_date
    }, 200)
