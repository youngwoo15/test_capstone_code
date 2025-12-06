import uuid
from datetime import datetime
from firebase_admin import firestore

def get_today_plan_and_start_session(data, db):
    user_id = data.get("userId")

    if not user_id:
        return {"error": "Missing userId"}, 400

    # --------------------------
    # 1) levelSystems에서 미션 1 찾기
    # --------------------------
    level_ref = db.collection("levelSystems").document(user_id).get()

    if not level_ref.exists:
        return {"error": "User level system not found"}, 404

    level_data = level_ref.to_dict()
    missions = level_data.get("missions", [])

    mission1 = next((m for m in missions if m.get("missionId") == 1), None)
    
    if not mission1:
        return {"error": "Mission 1 not found in levelSystems"}, 404

    # --------------------------
    # 2) 세션 자동 생성
    # --------------------------
    session_id = str(uuid.uuid4())
    session_ref = db.collection("sessions").document(session_id)

    session_ref.set({
    "sessionId": session_id,
    "userId": user_id,

    # 미션 정보
    "missionId": mission1["missionId"],
    "title": mission1["title"],
    "targetPace": mission1["targetPace"],
    "targetDistance": mission1["targetDistance"],
    "targetTime": mission1["targetPace"] * mission1["targetDistance"],

    # 상태
    "status": "running",
    "startTime": firestore.SERVER_TIMESTAMP,

    # 러닝 진행값 (0으로 초기화)
    "elapsedTime": 0,
    "totalDistance": 0.0,
    "currentPace": 0,
    "averagePace": 0,
    "calories": 0,
    "elevationGain": 0,
    "cadence": 0,

    # GPS 경로
    "gpsPoints": []
})


    # --------------------------
    # 3) 응답: 미션 + 신규 세션 ID
    # --------------------------
    return {
        "sessionId": session_id,
        "missionId": mission1["missionId"],
        "title": mission1["title"],
        "description": mission1["description"],
        "targetPace": mission1["targetPace"],
        "targetDistance": mission1["targetDistance"],
        "rewardExp": mission1["rewardExp"],
        "progress": mission1.get("progress", "0/1"),
        "startTime": "auto_started"
    }, 200
