# activity/monthly_graph.py

from datetime import datetime
from firebase_admin import firestore

db = firestore.client()

SESSIONS_COLLECTION = "sessions"

def get_monthly_activity(req):

    # 1) 파라미터
    user_id = req.args.get("userId")
    year = req.args.get("year")

    if not user_id or not year:
        return ({"error": "Missing required parameters"}, 400)

    try:
        year = int(year)
    except:
        return ({"error": "Invalid year"}, 400)

    # 2) 연도 범위
    start_date = datetime(year, 1, 1)
    end_date = datetime(year + 1, 1, 1)

    start_iso = start_date.isoformat()
    end_iso = end_date.isoformat()

    # 3) 세션 조회
    query = (
        db.collection(SESSIONS_COLLECTION)
          .where("userId", "==", user_id)
          .where("startedAt", ">=", start_iso)
          .where("startedAt", "<", end_iso)
          .stream()
    )

    # 4) 월별 거리 초기화
    monthly_distance = {m: 0.0 for m in range(1, 13)}

    for doc in query:
        data = doc.to_dict() or {}

        # 거리
        distance = float(data.get("totalDistanceKm", 0) or 0)

        # 날짜 파싱
        started_at = data.get("startedAt")
        if not started_at:
            continue

        try:
            dt = datetime.fromisoformat(started_at)
        except:
            continue

        month = dt.month
        monthly_distance[month] += distance

    # 5) 리스트 변환
    monthly_list = [
        {
            "month": m,
            "distance": round(monthly_distance[m], 2)
        }
        for m in range(1, 13)
    ]

    # 6) 응답 반환
    return ({
        "userId": user_id,
        "year": year,
        "monthlyData": monthly_list
    }, 200)
