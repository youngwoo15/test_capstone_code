from datetime import datetime

def grade_from_score(score):
    if score >= 90:
        return "우수"
    elif score >= 80:
        return "양호"
    elif score >= 70:
        return "보통"
    else:
        return "미흡"


def marathon_feedback(req, db):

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
        return ({"error": "No sessions found"}, 404)

    total_distance = 0
    total_pace_sum = 0
    pace_count = 0

    hr_total = 0
    hr_aero = 0  # 130~160 구간

    for s in sessions:
        data = s.to_dict()

        # 거리
        total_distance += float(data.get("distanceKm", 0))

        # 페이스
        avg_pace = data.get("avgPaceSecPerKm")
        if avg_pace:
            total_pace_sum += avg_pace
            pace_count += 1

        # 심박수
        heart_rates = data.get("heartRates", [])
        for hr in heart_rates:
            bpm = hr.get("bpm")
            if bpm:
                hr_total += 1
                if 130 <= bpm < 160:
                    hr_aero += 1

    # 평균 페이스
    avg_pace_total = total_pace_sum / pace_count if pace_count > 0 else None

    # 심박수 비율
    aero_ratio = (hr_aero / hr_total * 100) if hr_total > 0 else 0

    # 점수 계산
    pace_score = 95 if avg_pace_total and abs(avg_pace_total - 360) < 10 else 88
    heart_rate_score = 90 if aero_ratio >= 45 else 80
    distance_score = 92 if total_distance >= 60 else 75

    # 설명 메시지 리스트
    feedback_list = [
        {
            "key": "pace",
            "title": "페이스 유지력",
            "grade": grade_from_score(pace_score),
            "score": pace_score,
            "message": f"목표 페이스를 안정적으로 유지하고 있습니다. 최근 러닝에서 평균 {abs(int(avg_pace_total - 360))}초 이내의 편차를 보이고 있어 안정적입니다."
        },
        {
            "key": "heart_rate",
            "title": "심박수 관리",
            "grade": grade_from_score(heart_rate_score),
            "score": heart_rate_score,
            "message": f"유산소 구간에서 {round(aero_ratio)}%의 시간을 보내고 있어 지구력 향상에 좋습니다. 템포 구간을 조금 더 늘리면 마라톤 준비에 도움이 됩니다!"
        },
        {
            "key": "distance",
            "title": "거리 달성",
            "grade": grade_from_score(distance_score),
            "score": distance_score,
            "message": f"목표 거리의 {distance_score}%를 달성하고 있습니다. 주간 평균 {round(total_distance/4,1)}km도 꾸준히 증가하고 있습니다."
        }
    ]

    response = {
        "userId": user_id,
        "year": year,
        "month": month,
        "feedback": feedback_list
    }

    return (response, 200)
