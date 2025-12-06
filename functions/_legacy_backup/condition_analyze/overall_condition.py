# functions/analysis/overall_condition.py

from firebase_admin import firestore
from firebase_functions import https_fn

db = firestore.client()

def overall_condition(req):

    user_id = req.args.get("userId")
    if not user_id:
        return ({"error": "Missing userId"}, 400)

    # 1) 최근 부상 위험도 (injuryStats DB)
    injury = get_injury_risk(user_id)

    # 2) 최근 페이스 하락 여부
    pace = get_pace_drop_risk(user_id)

    # 3) 체력 트렌드 (recent fitness)
    fitness = get_fitness_trend(user_id)

    # 4) 총 평가 점수
    score = calc_overall_score(injury, pace, fitness)

    # 5) 등급
    grade = grade_from_score(score)

    # 6) 설명 메시지 생성
    message = build_message(grade, injury, pace, fitness)

    return ({
        "grade": grade,
        "message": message
    }, 200)



# ---------------------------------------
# ① 부상 위험도 가져오기
# ---------------------------------------
def get_injury_risk(user_id):
    doc = db.collection("injuryStats").document(user_id).get()
    if not doc.exists:
        return {"level": "LOW", "part": None}

    data = doc.to_dict()

    ratio = data.get("ratio", 0)
    part = data.get("topPart", None)

    if ratio >= 40:
        level = "HIGH"
    elif ratio >= 25:
        level = "MID"
    else:
        level = "LOW"

    return {"level": level, "part": part}


# ---------------------------------------
# ② 페이스 하락 위험 분석
# ---------------------------------------
def get_pace_drop_risk(user_id):
    # 최근 세션 하나만 가져온다
    sessions = (
        db.collection("runningSessions")
          .where("userId", "==", user_id)
          .order_by("startTime", direction=firestore.Query.DESCENDING)
          .limit(1)
          .stream()
    )

    for s in sessions:
        data = s.to_dict()
        drop = data.get("paceDropAnalysis", [])
        if not drop:
            return {"risk": "LOW"}

        # 가장 느린 구간
        worst = max(drop, key=lambda x: x["avgPaceSec"])

        if worst["avgPaceSec"] > 420:
            return {"risk": "HIGH", "section": worst["section"]}
        else:
            return {"risk": "MID", "section": worst["section"]}

    return {"risk": "LOW"}

# ---------------------------------------
# ③ 체력 트렌드 분석
# ---------------------------------------
def get_fitness_trend(user_id):

    sessions = (
        db.collection("runningSessions")
          .where("userId", "==", user_id)
          .order_by("startTime", direction=firestore.Query.DESCENDING)
          .limit(5)
          .stream()
    )

    paces = []
    for s in sessions:
        data = s.to_dict()
        if "avgPaceSec" in data:
            paces.append(data["avgPaceSec"])

    if len(paces) < 3:
        return {"improving": False}

    improving = paces[0] < paces[-1]   # 최근이 더 빨라졌는가?

    return {
        "improving": improving
    }


# ---------------------------------------
# ④ 종합 점수 계산
# ---------------------------------------
def calc_overall_score(injury, pace, fitness):
    score = 80  # 기본 우수

    # 부상 위험도
    if injury["level"] == "HIGH": score -= 10
    if injury["level"] == "MID": score -= 5

    # 페이스
    if pace["risk"] == "HIGH": score -= 10
    if pace["risk"] == "MID": score -= 5

    # 체력 향상 여부
    if fitness["improving"]: score += 5
    else: score -= 5

    return max(50, min(score, 95))


def grade_from_score(score):
    if score >= 85: return "우수"
    if score >= 75: return "양호"
    if score >= 65: return "보통"
    return "미흡"


# ---------------------------------------
# ⑤ 메시지 생성
# ---------------------------------------
def build_message(grade, injury, pace, fitness):

    injury_text = ""
    pace_text = ""
    fitness_text = ""

    # 부상 부분
    if injury["level"] == "HIGH":
        injury_text = f"{translate_part(injury['part'])} 부상 위험이 높아 스트레칭과 보호가 필요합니다. "
    elif injury["level"] == "MID":
        injury_text = f"{translate_part(injury['part'])} 부상 위험이 있어 주의가 필요합니다. "
    else:
        injury_text = "부상 위험은 안정적입니다. "

    # 페이스 부분
    if pace["risk"] in ["HIGH", "MID"]:
        sec = pace.get("section", "")
        pace_text = f"{sec} 구간에서 후반 페이스 하락이 나타납니다. 체력 분배와 페이스 조절이 필요합니다. "
    else:
        pace_text = "페이스 분배가 안정적입니다. "

    # 체력 부분
    if fitness["improving"]:
        fitness_text = "최근 회복 능력과 체력이 향상되고 있습니다. "
    else:
        fitness_text = "최근 체력 저하 경향이 있어 휴식과 회복이 필요합니다. "

    # 전체 문장 조립
    return (
        f"전반적인 컨디션이 {grade}한 상태입니다. "
        + injury_text
        + pace_text
        + fitness_text
        + "현재 훈련 강도를 유지하며 개선사항을 실천하면 더 나은 성과를 기대할 수 있습니다!"
    )


def translate_part(part):
    return {
        "knee": "무릎",
        "ankle": "발목",
        "calf": "종아리",
        "thigh": "허벅지",
        "hip": "엉덩이"
    }.get(part, "해당 부위")
