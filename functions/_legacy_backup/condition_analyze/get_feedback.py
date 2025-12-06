# functions/analysis/feedback.py

from firebase_admin import firestore
from firebase_functions import https_fn

db = firestore.client()

def get_feedback(req: https_fn.Request):

    user_id = req.args.get("userId")
    session_id = req.args.get("sessionId")

    if not user_id or not session_id:
        return ({"error": "Missing parameters"}, 400)

    # 1) 최근 부상 부위 통계 → DB 기반으로 변경됨
    injury_stats = calc_injury_stats(user_id)

    # 2) 세션의 페이스 하락 분석
    pace_result = calc_pace_drop(session_id)

    # 3) 체력 향상 분석
    fitness = calc_fitness_trend(user_id)

    # 4) 종합 피드백
    result = {
        "injuryFeedback": build_injury_feedback(injury_stats),
        "paceFeedback": build_pace_feedback(pace_result),
        "fitnessFeedback": build_fitness_feedback(fitness)
    }

    return (result, 200)



# ---------------------------------------------------
# ① 부상 분석 (DB 기반으로 변경됨!)
# ---------------------------------------------------
def calc_injury_stats(user_id):

    # 피드백 DB에서 최근 통계를 가져옴
    doc = db.collection("injuryStats").document(user_id).get()

    if not doc.exists:
        return None

    data = doc.to_dict()

    top_part = data.get("topPart")
    ratio = data.get("ratio")

    if not top_part or ratio is None:
        return None

    return {
        "part": top_part,
        "ratio": ratio
    }



def build_injury_feedback(stats):
    if not stats:
        return None

    part = stats["part"]

    tips = {
        "knee": [
            "워밍업 10분 이상",
            "런지 및 스쿼트 강화",
            "충격 흡수 좋은 러닝화 착용"
        ],
        "ankle": [
            "발목 가동성 스트레칭",
            "적절한 지면 착지 연습",
            "발목 보호대 착용"
        ],
        "hip": [
            "둔근 활성화 운동",
            "코어 근력 강화",
            "보폭 조절"
        ]
    }

    return {
        "title": f"{translate_part(part)} 부상 주의",
        "description": f"{translate_part(part)} 부상 호소가 최근 가장 많습니다. 해당 부위 스트레칭과 보호를 강화하세요.",
        "recommendations": tips.get(part, [])
    }
# functions/analysis/feedback.py

from firebase_admin import firestore
from firebase_functions import https_fn

db = firestore.client()

def get_feedback(req: https_fn.Request):

    user_id = req.args.get("userId")
    session_id = req.args.get("sessionId")

    if not user_id or not session_id:
        return ({"error": "Missing parameters"}, 400)

    # 1) 최근 부상 부위 통계 → DB 기반으로 변경됨
    injury_stats = calc_injury_stats(user_id)

    # 2) 세션의 페이스 하락 분석
    pace_result = calc_pace_drop(session_id)

    # 3) 체력 향상 분석
    fitness = calc_fitness_trend(user_id)

    # 4) 종합 피드백
    result = {
        "injuryFeedback": build_injury_feedback(injury_stats),
        "paceFeedback": build_pace_feedback(pace_result),
        "fitnessFeedback": build_fitness_feedback(fitness)
    }

    return (result, 200)



# ---------------------------------------------------
# ① 부상 분석 (DB 기반으로 변경됨!)
# ---------------------------------------------------
def calc_injury_stats(user_id):

    # 피드백 DB에서 최근 통계를 가져옴
    doc = db.collection("injuryStats").document(user_id).get()

    if not doc.exists:
        return None

    data = doc.to_dict()

    top_part = data.get("topPart")
    ratio = data.get("ratio")

    if not top_part or ratio is None:
        return None

    return {
        "part": top_part,
        "ratio": ratio
    }



def build_injury_feedback(stats):
    if not stats:
        return None

    part = stats["part"]

    tips = {
        "knee": [
            "워밍업 10분 이상",
            "런지 및 스쿼트 강화",
            "충격 흡수 좋은 러닝화 착용"
        ],
        "ankle": [
            "발목 가동성 스트레칭",
            "적절한 지면 착지 연습",
            "발목 보호대 착용"
        ],
        "hip": [
            "둔근 활성화 운동",
            "코어 근력 강화",
            "보폭 조절"
        ]
    }

    return {
        "title": f"{translate_part(part)} 부상 주의",
        "description": f"{translate_part(part)} 부상 호소가 최근 가장 많습니다. 해당 부위 스트레칭과 보호를 강화하세요.",
        "recommendations": tips.get(part, [])
    }
