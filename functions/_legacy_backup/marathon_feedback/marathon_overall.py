# analysis/marathon_overall.py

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


def marathon_overall(req, db):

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
            "overall": {
                "grade": "미흡",
                "message": "데이터가 부족해 평가할 수 없습니다."
            }
        }, 200)

    # 분석 변수
    total_distance = 0
    total_pace = 0
    pace_count = 0

    hr_total = 0
    hr_high = 0
    hr_aero_tempo = 0

    for s in sessions:
        data = s.to_dict()

        total_distance += float(data.get("distanceKm", 0))

        avg_pace = data.get("avgPaceSecPerKm")
        if avg_pace:
            total_pace += avg_pace
            pace_count += 1

        heart_rates = data.get("heartRates", [])
        for hr in heart_rates:
            bpm = hr.get("bpm")
            if bpm:
                hr_total += 1
                if 130 <= bpm < 160:
                    hr_aero_tempo += 1
                if bpm >= 160:
                    hr_high += 1

    avg_pace_total = total_pace / pace_count if pace_count else None
    aero_ratio = (hr_aero_tempo / hr_total * 100) if hr_total else 0

    # 점수 계산
    pace_score = 95 if avg_pace_total and abs(avg_pace_total - 360) < 10 else 85
    distance_score = 90 if total_distance >= 60 else 75
    hr_score = 88 if aero_ratio >= 45 else 75

    avg_score = (pace_score + distance_score + hr_score) / 3
    overall_grade = grade_from_score(avg_score)

    score_summary = (
        f"페이스 유지력과 거리 달성률이 {grade_from_score(distance_score)}하며, "
        f"심박수 관리도 {grade_from_score(hr_score)}합니다."
    )

    improvement = ""
    if total_distance < 70:
        improvement += " 주말 장거리 러닝을 추가하면 좋습니다."
    if aero_ratio < 30:
        improvement += " 인터벌 트레이닝을 병행하면 효과적입니다."
    if improvement == "":
        improvement = " 현재 훈련 패턴을 그대로 유지하면 좋습니다."

    final_message = (
        f"현재 마라톤 준비가 잘 진행되고 있습니다! "
        f"{score_summary}{improvement} 꾸준함을 유지하세요!"
    )

    response = {
        "userId": user_id,
        "year": year,
        "month": month,
        "overall": {
            "grade": overall_grade,
            "message": final_message
        }
    }

    return (response, 200)
