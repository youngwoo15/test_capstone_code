from datetime import datetime
from firebase_admin import firestore

def get_monthly_average(req, db):
    # ====== 1) 파라미터 체크 ======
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

    # ====== 2) 날짜 범위 ======
    start_date = datetime(year, month, 1)
    end_date = datetime(
        year + (1 if month == 12 else 0),
        (month % 12) + 1,
        1
    )

    # ====== 3) Firestore 조회 ======
    sessions_ref = db.collection("sessions")
    query = (
        sessions_ref
        .where("userId", "==", user_id)
        .where("startedAt", ">=", start_date.isoformat())
        .where("startedAt", "<", end_date.isoformat())
        .where("status", "==", "finished")     # ✔ 완료된 세션만 집계
        .stream()
    )

    sessions = [doc.to_dict() for doc in query]

    if not sessions:
        return ({
            "userId": user_id,
            "year": year,
            "month": month,
            "averageDistance": 0,
            "runningCount": 0,
            "averagePace": None,
            "averageHeartRate": None
        }, 200)

    # ====== 4) 값 계산 ======
    total_distance = 0
    total_pace = 0
    total_heart = 0
    count = 0

    for s in sessions:
        dist = s.get("totalDistanceKm")
        pace = s.get("avgPaceSecPerKm")
        heart = s.get("avgHeartRate")

        # None → 0 처리
        if dist is None: dist = 0
        if pace is None: pace = 0
        if heart is None: heart = 0

        total_distance += dist
        total_pace += pace
        total_heart += heart
        count += 1

    # ====== 5) 평균 계산 ======
    average_distance = round(total_distance / count, 2)
    average_pace_sec = int(total_pace / count)

    pace_min = average_pace_sec // 60
    pace_sec = average_pace_sec % 60
    average_pace_str = f"{pace_min}'{pace_sec:02d}\""

    average_heart = round(total_heart / count) if total_heart > 0 else None

    # ====== 6) 응답 ======
    return ({
        "userId": user_id,
        "year": year,
        "month": month,
        "averageDistance": average_distance,
        "runningCount": count,
        "averagePace": average_pace_str,
        "averageHeartRate": average_heart
    }, 200)
