# activity/total_activity.py

from datetime import datetime
from firebase_admin import firestore

db = firestore.client()

SESSIONS_COLLECTION = "sessions"

def get_total_activity(req):

    # 1) 파라미터
    user_id = req.args.get("userId")
    if not user_id:
        return ({"error": "Missing userId"}, 400)

    # 2) 모든 세션 오래된 순으로 조회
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
            "timeline": []
        }, 200)

    # 월별 거리 저장
    monthly_map = {}  # {(year, month): distance}

    # 3) 세션 반복 처리
    for doc in sessions:
        data = doc.to_dict() or {}

        # 거리
        distance = float(data.get("totalDistanceKm", 0) or 0)

        # 날짜
        started_at = data.get("startedAt")
        if not started_at:
            continue

        try:
            dt = datetime.fromisoformat(started_at)
        except:
            continue

        key = (dt.year, dt.month)

        if key not in monthly_map:
            monthly_map[key] = 0.0

        monthly_map[key] += distance

    # 4) 응답용 리스트 변환 + 정렬
    timeline = [
        {
            "year": y,
            "month": m,
            "distance": round(dist, 2)
        }
        for (y, m), dist in sorted(monthly_map.items(), key=lambda x: (x[0][0], x[0][1]))
    ]

    # 5) 반환
    return ({
        "userId": user_id,
        "timeline": timeline
    }, 200)
