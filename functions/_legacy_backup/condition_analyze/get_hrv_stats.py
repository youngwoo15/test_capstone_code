# functions/runner_functions/condition_analyze/get_hrv_stats.py

from firebase_admin import firestore
from firebase_functions import https_fn

db = firestore.client()

def get_hrv_stats(req: https_fn.Request):
    session_id = req.args.get("sessionId")

    if not session_id:
        return ({"error": "Missing sessionId"}, 400)

    # 1) 세션 불러오기
    doc = db.collection("runningSessions").document(session_id).get()

    if not doc.exists:
        return ({"error": "Session not found"}, 404)

    data = doc.to_dict()

    # 2) HRV 데이터 가져오기
    hrv_history = data.get("hrv")
    current_hrv = data.get("currentHRV")

    if not hrv_history:
        return ({"sessionId": session_id, "hrvTrend": [], "currentHRV": None}, 200)

    # 날짜순 정렬
    trend = [
        {"date": date, "hrv": hrv_value}
        for date, hrv_value in sorted(hrv_history.items())
    ]

    # 상태 분석
    status = classify_hrv(current_hrv)

    return ({
        "sessionId": session_id,
        "hrvTrend": trend,          # 날짜별 HRV 그래프 데이터
        "currentHRV": current_hrv,  # 현재 HRV
        "status": status["title"],
        "description": status["desc"]
    }, 200)


# 🔥 HRV 평가 기준 (예시 기준)
def classify_hrv(hrv):

    if hrv is None:
        return {
            "title": "데이터 없음",
            "desc": "HRV 데이터가 부족합니다."
        }

    if hrv >= 75:
        return {
            "title": "우수",
            "desc": "높을수록 회복력이 좋습니다."
        }

    if hrv >= 50:
        return {
            "title": "보통",
            "desc": "평균적인 회복 상태입니다."
        }

    return {
        "title": "주의",
        "desc": "HRV가 낮아 피로가 누적되어 있습니다."
    }
