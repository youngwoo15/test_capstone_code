from firebase_admin import firestore

db = firestore.client()

def translate_part(part):
    mapping = {
        "knee": "무릎",
        "ankle": "발목",
        "thigh": "허벅지",
        "calf": "종아리",
        "heel": "발뒤꿈치",
        "hip": "엉덩이"
    }
    return mapping.get(part, part)


# 🔥 주요 부상 부위 통계 (아이콘 매핑 제거 버전)
def injury_stats(req, db):

    user_id = req.args.get("userId")

    if not user_id:
        return ({"error": "Missing userId"}, 400)

    # 저장된 분석 DB 읽기
    doc = db.collection("injuryStats").document(user_id).get()

    if not doc.exists:
        return ({
            "userId": user_id,
            "totalCount": 0,
            "injuryStats": []
        }, 200)

    data = doc.to_dict()
    total = data.get("totalCount", 0)
    top_parts = data.get("top4", [])

    result = []

    for item in top_parts:
        part_en = item.get("part")
        count = item.get("count")
        ratio = item.get("ratio")

        part_kr = translate_part(part_en)

        # level 계산 (UI 기준)
        level = "중간" if ratio >= 35 else "낮음"

        result.append({
            "part": part_kr,
            "count": count,
            "ratio": ratio,
            "level": level
        })

    return ({
        "userId": user_id,
        "totalCount": total,
        "injuryStats": result
    }, 200)
