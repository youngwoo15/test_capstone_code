# test/test_set_level.py

from firebase_admin import firestore

def test_set_level(req):
    data = req.get_json(silent=True)
    user_id = data.get("userId")

    if not user_id:
        return {"error": "Missing userId"}, 400

    db = firestore.client()

    db.collection("levelSystems").document(user_id).set({
        "missions": [
            {
                "missionId": 1,
                "title": "3km 조깅하기",
                "description": "부담 없이 천천히 3km 달리기",
                "targetPace": "7'00\"",
                "targetDistance": 3,
                "rewardExp": 100,
                "progress": "0/1"
            }
        ]
    })

    return {"message": "Level system initialized"}, 200
