# sessions/test_create_session.py

import uuid
from firebase_admin import firestore

def create_test_session(req, db):

    data = req.get_json(silent=True)
    if not data:
        return {"error": "Invalid JSON body"}, 400

    required_fields = [
        "userId", "distanceKm", "averagePaceSec", "durationSec",
        "calories", "elevationGain", "cadence",
        "targetPaceSec", "targetTimeSec", "targetDistanceKm",
        "achievementRate", "startTime", "endTime"
    ]

    for f in required_fields:
        if f not in data:
            return {"error": f"Missing field: {f}"}, 400

    session_id = str(uuid.uuid4())

    session_ref = db.collection("runningSessions").document(session_id)
    session_ref.set({
        "sessionId": session_id,
        "userId": data["userId"],
        "distanceKm": data["distanceKm"],
        "averagePaceSec": data["averagePaceSec"],
        "durationSec": data["durationSec"],
        "calories": data["calories"],
        "elevationGain": data["elevationGain"],
        "averageHeartRate": data.get("averageHeartRate"),
        "cadence": data["cadence"],
        "targetPaceSec": data["targetPaceSec"],
        "targetTimeSec": data["targetTimeSec"],
        "targetDistanceKm": data["targetDistanceKm"],
        "achievementRate": data["achievementRate"],
        "startTime": data["startTime"],
        "endTime": data["endTime"],
        "createdAt": firestore.SERVER_TIMESTAMP
    })

    return {
        "message": "Test session created",
        "sessionId": session_id
    }, 200
