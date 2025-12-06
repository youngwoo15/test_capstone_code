# functions/condition_analyze/get_condition_history.py

from firebase_admin import firestore
from firebase_functions import https_fn

db = firestore.client()

def get_condition_history(req: https_fn.Request):

    user_id = req.args.get("userId")
    if not user_id:
        return ({"error": "Missing userId"}, 400)

    # Firestore: conditionHistory/{userId}/dailyScores
    docs = (
        db.collection("conditionHistory")
          .document(user_id)
          .collection("dailyScores")
          .order_by("date")
          .stream()
    )

    history = []
    for d in docs:
        data = d.to_dict()

        #  날짜 변환 처리
        date_value = data.get("date")

        # Firestore Timestamp → Python datetime → 문자열
        if hasattr(date_value, "strftime"):
            date_str = date_value.strftime("%Y-%m-%d")

        # 혹시 문자열로 저장되어 있다면 그대로 사용
        elif isinstance(date_value, str):
            date_str = date_value

        # 혹시 예외 상황일 경우 그냥 string 처리
        else:
            date_str = str(date_value)

        history.append({
            "date": date_str,
            "score": data.get("score")
        })

    return ({
        "userId": user_id,
        "history": history
    }, 200)
