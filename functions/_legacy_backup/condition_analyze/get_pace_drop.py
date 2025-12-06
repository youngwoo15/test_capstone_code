# functions/analysis/pace_drop.py

from firebase_admin import firestore
from firebase_functions import https_fn

db = firestore.client()

def get_pace_drop(req: https_fn.Request):

    session_id = req.args.get("sessionId")
    if not session_id:
        return ({"error": "Missing sessionId"}, 400)

    # 1) 세션 로드
    doc = db.collection("runningSessions").document(session_id).get()
    if not doc.exists:
        return ({"error": "Session not found"}, 404)

    data = doc.to_dict()
    km_pace = data.get("kmPace", {})

    # 2) 구간 정의
    sections = {
        "0-2km": [1, 2],
        "2-4km": [3, 4],
        "4-6km": [5, 6],
        "6km+": list(range(7, len(km_pace) + 1))
    }

    results = []

    for label, kms in sections.items():
        paces = [km_pace.get(str(k)) for k in kms if str(k) in km_pace]

        if not paces:
            avg_pace = None
        else:
            avg_pace = sum(paces) / len(paces)

        status = classify_pace_drop(label, avg_pace)

        results.append({
            "section": label,
            "avgPaceSec": avg_pace,
            "avgPace": convert_to_pace(avg_pace) if avg_pace else None,
            "status": status["title"],
            "description": status["desc"]
        })

    return ({"sessionId": session_id, "paceDropAnalysis": results}, 200)


# 🔥 구간별 상태 판단 로직
def classify_pace_drop(section, pace):

    if pace is None:
        return {"title": "데이터 없음", "desc": "해당 구간 러닝 데이터가 없습니다."}

    if section == "0-2km":
        return {"title": "정상", "desc": "초반 페이스가 안정적입니다"}

    if section == "2-4km":
        return {"title": "주의", "desc": "중반부터 페이스가 느려집니다. 조절하세요"}

    if section == "4-6km":
        return {"title": "개선 필요", "desc": "후반 페이스 하락이 심합니다. 지구력 훈련이 필요합니다"}

    if section == "6km+":
        return {"title": "주의", "desc": "장거리에서 체력 저하가 보입니다"}

    return {"title": "정보 없음", "desc": ""}


# 초 → 페이스 텍스트 변환 (예: 385 → 6'25")
def convert_to_pace(sec):
    if sec is None:
        return None
    m = int(sec // 60)
    s = int(sec % 60)
    return f"{m}'{s:02d}\""

