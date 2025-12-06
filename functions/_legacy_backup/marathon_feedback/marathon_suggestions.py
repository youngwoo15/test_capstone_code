# analysis/monthly_suggestions.py

from datetime import datetime

def marathon_suggestions(req, db):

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

    # 날짜 범위
    start_date = datetime(year, month, 1)
    end_date = datetime(
        year + (1 if month == 12 else 0),
        (month % 12) + 1,
        1
    )

    # 러닝 세션 조회
    sessions = (
        db.collection("runningSessions")
        .where("userId", "==", user_id)
        .where("startTime", ">=", start_date.isoformat())
        .where("startTime", "<", end_date.isoformat())
        .get()
    )

    if not sessions:
        return ({
            "userId": user_id,
            "year": year,
            "month": month,
            "suggestions": []
        }, 200)

    # 분석 변수
    total_distance = 0
    hr_total, hr_high, hr_tempo, hr_aero = 0, 0, 0, 0
    session_count = len(sessions)

    for s in sessions:
        data = s.to_dict()

        # 거리
        total_distance += float(data.get("distanceKm", 0))

        # 심박수
        heart_rates = data.get("heartRates", [])
        for hr in heart_rates:
            bpm = hr.get("bpm")
            if bpm is None:
                continue
            hr_total += 1

            if 120 <= bpm < 145:
                hr_aero += 1
            elif 145 <= bpm < 160:
                hr_tempo += 1
            elif bpm >= 160:
                hr_high += 1

    # 비율 계산
    distance_per_week = total_distance / 4
    high_ratio = (hr_high / hr_total * 100) if hr_total > 0 else 0

    suggestions = []

    # 1) 장거리 러닝
    if total_distance < 70:
        suggestions.append({
            "title": "주말 장거리 러닝 추가",
            "importance": "높음",
            "message": "주말에 12~15km 장거리 러닝을 추가하면 마라톤 준비에 효과적입니다."
        })

    # 2) 인터벌 트레이닝
    if hr_tempo < hr_aero:
        suggestions.append({
            "title": "인터벌 트레이닝",
            "importance": "중간",
            "message": "주중 1회 인터벌 트레이닝으로 페이스 성능 향상을 노려보세요!"
        })

    # 3) 회복 러닝
    if high_ratio > 25:
        suggestions.append({
            "title": "회복 러닝 추가",
            "importance": "중간",
            "message": "고강도 러닝 후 회복 러닝을 추가하면 부상 위험을 줄일 수 있습니다."
        })

    # 추천 메시지 없을 때
    if not suggestions:
        suggestions.append({
            "title": "현재 패턴 유지",
            "importance": "낮음",
            "message": "러닝 패턴이 안정적이며 부상 위험도 낮습니다."
        })

    res = {
        "userId": user_id,
        "year": year,
        "month": month,
        "suggestions": suggestions
    }

    return (res, 200)
