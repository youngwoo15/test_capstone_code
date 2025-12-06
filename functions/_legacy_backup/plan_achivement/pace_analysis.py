# functions/analysis/pace_analysis.py

from firebase_functions import https_fn
from firebase_admin import firestore
from datetime import datetime, timedelta

db = firestore.client()

@https_fn.on_request()
def pace_analysis_api(req):

    user_id = req.args.get("userId")
    days = int(req.args.get("days", 7))

    if not user_id:
        return ({"error": "Missing userId"}, 400)

    today = datetime.utcnow()
    start_date = today - timedelta(days=days)

    # 1) 러닝 세션 조회
    sessions = (
        db.collection("runningSessions")
        .where("userId", "==", user_id)
        .where("startTime", ">=", start_date.isoformat())
        .order_by("startTime")
        .get()
    )

    pace_list = []

    for doc in sessions:
        session = doc.to_dict()

        session_date = session["startTime"][:10]

        # 2) 해당 날짜의 트레이닝 미션(targetPace) 조회
        mission_query = (
            db.collection("trainingMissions")
            .where("userId", "==", user_id)
            .where("date", "==", session_date)  # 미션이 날짜별 저장된 경우
            .limit(1)
            .get()
        )

        if mission_query:
            mission = mission_query[0].to_dict()
            targetPace = mission.get("targetPace")
        else:
            # 미션이 없는 경우 기본값 처리
            targetPace = None

        pace_list.append({
            "date": session_date,
            "targetPace": targetPace,
            "actualPace": session.get("actualPace")
        })

    return ({"paceData": pace_list}, 200)
