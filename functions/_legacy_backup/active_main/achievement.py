# activity/achievement.py

from firebase_admin import firestore
from datetime import datetime

def get_achievement(req, db):
    # 1) Query Params
    user_id = req.args.get("userId")
    if not user_id:
        return {"error": "Missing userId"}, 400

    # 2) 오늘 기준 년/월 가져오기
    now = datetime.now()
    year = now.year
    month = now.month

    # 3) 이번 달 시작~끝 날짜 계산
    start_date = datetime(year, month, 1)
    if month == 12:
        end_date = datetime(year + 1, 1, 1)
    else:
        end_date = datetime(year, month + 1, 1)

    # 4) 사용자 목표 거리 읽기
    profile_ref = db.collection("profiles").document(user_id).get()

    if not profile_ref.exists:
        return {"error": "Profile not found"}, 404

    profile = profile_ref.to_dict()
    target_distance = profile.get("monthlyTargetDistance", None)

    if target_distance is None:
        return {"error": "monthlyTargetDistance not set for this user"}, 400

    # 5) 이번 달 러닝 세션 조회
    sessions_ref = db.collection("runningSessions")
    query = (
        sessions_ref
        .where("userId", "==", user_id)
        .where("startTime", ">=", start_date.isoformat())
        .where("startTime", "<", end_date.isoformat())
        .get()
    )

    achieved_distance = 0

    for doc in query:
        data = doc.to_dict()
        achieved_distance += data.get("distanceKm", 0)

    # 6) 달성률 계산
    rate = 0
    if target_distance > 0:
        rate = int((achieved_distance / target_distance) * 100)

    # 7) 결과 반환
    return {
        "target": target_distance,
        "achieved": round(achieved_distance, 1),
        "achievementRate": rate
    }, 200
