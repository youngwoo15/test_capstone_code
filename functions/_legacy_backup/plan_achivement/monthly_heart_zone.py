# activity/monthly_heart_zone.py

from datetime import datetime
from firebase_admin import firestore

def activity_monthly_heart_zone(req, db):

    user_id = req.args.get("userId")
    year = req.args.get("year")
    month = req.args.get("month")

    if not user_id or not year or not month:
        return ({"error": "Missing parameters"}, 400)

    try:
        year = int(year)
        month = int(month)
    except:
        return ({"error": "Invalid year or month"}, 400)

    # 1. 날짜 범위
    start_date = datetime(year, month, 1)
    end_date = datetime(
        year + (1 if month == 12 else 0),
        (month % 12) + 1,
        1
    )

    # 2. Firestore 조회
    sessions_ref = db.collection("runningSessions")
    query = (
        sessions_ref
        .where("userId", "==", user_id)
        .where("startTime", ">=", start_date.isoformat())
        .where("startTime", "<", end_date.isoformat())
        .stream()
    )

    zone_count = {
        "recovery": 0,  # 120~129
        "aerobic": 0,   # 130~144
        "tempo": 0,     # 145~159
        "high": 0       # 160+
    }

    found_data = False

    for session in query:
        data = session.to_dict()
        heart_rates = data.get("heartRates", [])
        if heart_rates:
            found_data = True

        for item in heart_rates:
            bpm = item.get("bpm")
            if bpm is None:
                continue

            if 120 <= bpm < 130:
                zone_count["recovery"] += 1
            elif 130 <= bpm < 145:
                zone_count["aerobic"] += 1
            elif 145 <= bpm < 160:
                zone_count["tempo"] += 1
            elif bpm >= 160:
                zone_count["high"] += 1

    if not found_data:
        return ({"error": "No heart rate data"}, 400)

    total = sum(zone_count.values())
    if total == 0:
        return ({"error": "No heart rate data"}, 400)

    # 4. 퍼센트
    result = {
        "recovery": round(zone_count["recovery"] / total * 100),
        "aerobic": round(zone_count["aerobic"] / total * 100),
        "tempo": round(zone_count["tempo"] / total * 100),
        "high": round(zone_count["high"] / total * 100)
    }

    return (result, 200)
