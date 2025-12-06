# activity/daily_activity.py

from datetime import datetime
from firebase_admin import firestore

def get_daily_activity(req, db):

    # 1) 요청 파라미터
    user_id = req.args.get("userId")
    year = req.args.get("year")
    month = req.args.get("month")

    if not user_id or not year or not month:
        return {"error": "Missing required parameters"}, 400

    try:
        year = int(year)
        month = int(month)
    except:
        return {"error": "Invalid year or month"}, 400

    # 2) 날짜 범위 설정
    start_date = datetime(year, month, 1)
    end_date = datetime(year + (1 if month == 12 else 0), (month % 12) + 1, 1)

    # 3) Firestore 쿼리
    sessions_ref = db.collection("runningSessions")
    query = (
        sessions_ref
        .where("userId", "==", user_id)
        .where("startTime", ">=", start_date.isoformat())
        .where("startTime", "<", end_date.isoformat())
        .get()
    )

    daily_map = {}  # { day: total_distance }

    for doc in query:
        data = doc.to_dict()

        # 🔥 distanceKm 처리
        raw_distance = data.get("distanceKm", 0)
        try:
            distance = float(raw_distance)
        except:
            distance = 0.0

        # 🔥 startTime 처리 (string 또는 Timestamp 둘 다 지원)
        start_time = data.get("startTime")

        if isinstance(start_time, str):
            try:
                dt = datetime.fromisoformat(start_time)
            except:
                return {"error": f"Invalid startTime format: {start_time}"}, 500
        else:
            # Firestore Timestamp 타입 처리
            try:
                dt = start_time.to_datetime()
            except:
                return {"error": "startTime must be ISO string or Firestore Timestamp"}, 500

        day = dt.day

        if day not in daily_map:
            daily_map[day] = 0.0

        daily_map[day] += distance

    # 4) 결과 리스트 정렬 및 변환
    daily_list = [
        {"day": day, "distance": round(dist, 2)}
        for day, dist in sorted(daily_map.items())
    ]

    # 5) 최종 반환
    return {
        "userId": user_id,
        "year": year,
        "month": month,
        "dailyData": daily_list
    }, 200
