# activity/yearly_activity.py

from datetime import datetime
from firebase_admin import firestore

db = firestore.client()

SESSIONS_COLLECTION = "sessions"

def get_yearly_activity(req):

    # 1) 요청 파라미터
    user_id = req.args.get("userId")
    year = req.args.get("year")

    if not user_id or not year:
        return ({"error": "Missing required parameters"}, 400)

    try:
        year = int(year)
    except:
        return ({"error": "Invalid year"}, 400)

    # 2) 연도 전체 범위
    start_date = datetime(year, 1, 1)
    end_date = datetime(year + 1, 1, 1)

    start_iso = start_date.isoformat()
    end_iso = end_date.isoformat()

    # 3) sessions 조회
    query = (
        db.collection(SESSIONS_COLLECTION)
          .where("userId", "==", user_id)
          .where("startedAt", ">=", start_iso)
          .where("startedAt", "<", end_iso)
          .stream()
    )

    # 4) 월별 거리 & 세션 수 초기화
    monthly_distance = {m: 0.0 for m in range(1, 13)}
    monthly_count = {m: 0 for m in range(1, 13)}

    # 5) 데이터 누적
    for doc in query:
        data = doc.to_dict() or {}

        # 거리
        distance = float(data.get("totalDistanceKm", 0) or 0)

        # 시작 날짜
        started_at = data.get("startedAt")
        if not started_at:
            continue

        try:
            dt = datetime.fromisoformat(started_at)
        except:
            continue

        month = dt.month

        monthly_distance[month] += distance
        monthly_count[month] += 1

    # 6) 응답 리스트로 변환
    yearly_list = [
        {
            "month": m,
            "distance": round(monthly_distance[m], 2),
            "count": monthly_count[m]
        }
        for m in range(1, 13)
    ]

    # 7) 반환
    return ({
        "userId": user_id,
        "year": year,
        "yearlyData": yearly_list
    }, 200)
