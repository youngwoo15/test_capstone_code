# functions/analysis/weekly_condition.py

from firebase_admin import firestore
from firebase_functions import https_fn
from datetime import datetime

db = firestore.client()

def get_weekly_condition(req):
    user_id = req.args.get("userId")
    year = req.args.get("year")
    month = req.args.get("month")

    if not user_id or not year or not month:
        return ({"error": "Missing parameters"}, 400)

    year = int(year)
    month = int(month)

    # 날짜 범위
    start_date = datetime(year, month, 1)
    end_date = datetime(year + (1 if month == 12 else 0), (month % 12) + 1, 1)

    # 일일 컨디션 데이터 가져오기
    docs = (
        db.collection("levelSystems")
          .document(user_id)
          .collection("dailyCondition")
          .where("date", ">=", start_date.isoformat())
          .where("date", "<", end_date.isoformat())
          .stream()
    )

    weekly = {}

    for doc in docs:
        data = doc.to_dict()

        date = datetime.fromisoformat(data["date"])
        score = data.get("score", 0)

        weekIndex = ((date.day - 1) // 7) + 1

        if weekIndex not in weekly:
            weekly[weekIndex] = {
                "scores": [],
                "dates": []
            }

        weekly[weekIndex]["scores"].append(score)
        weekly[weekIndex]["dates"].append(date)

    # 주간 점수 계산
    results = []

    for w in sorted(weekly.keys()):
        info = weekly[w]
        scores = info["scores"]

        avg_score = sum(scores) / len(scores)
        run_freq = len(scores)

        stability = calc_stability(scores)

        weekly_score = round(avg_score * 0.8 + run_freq * 1.5 + stability)

        min_d = min(info["dates"])
        max_d = max(info["dates"])
        date_range = f"{min_d.strftime('%m/%d')}-{max_d.strftime('%m/%d')}"

        results.append({
            "weekIndex": w,
            "dateRange": date_range,
            "score": weekly_score
        })

    return ({
        "userId": user_id,
        "weeks": results
    }, 200)


def calc_stability(scores):
    if len(scores) <= 1:
        return 5
    
    avg = sum(scores) / len(scores)
    variance = sum((s - avg) ** 2 for s in scores) / len(scores)
    std = variance ** 0.5

    if std < 5: return 10
    if std < 10: return 7
    if std < 20: return 4
    return 2
