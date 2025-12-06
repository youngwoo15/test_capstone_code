import firebase_admin
from firebase_admin import credentials, firestore

# 1. 초기화 (관리자 키 필요)
# 'serviceAccountKey.json' 파일명을 본인의 키 파일명으로 수정하세요.
cred = credentials.Certificate("serviceAccountKey.json")
if not firebase_admin._apps:
    firebase_admin.initialize_app(cred)

db = firestore.client()

def seed_badges():
    """배지 데이터 채우기"""
    badges = [
        {
            "id": "FIRST_RUN",
            "name": "설레는 첫 발걸음",
            "description": "생애 첫 러닝을 완료했습니다. 위대한 시작!",
            "icon_url": "https://example.com/badge_first.png", # 실제 이미지 URL로 교체 필요
            "condition_type": "COUNT",
            "condition_value": 1
        },
        {
            "id": "10KM_RUNNER",
            "name": "10km 러너",
            "description": "누적 10km를 달성했습니다. 꾸준함의 증명!",
            "icon_url": "https://example.com/badge_10km.png",
            "condition_type": "DISTANCE",
            "condition_value": 10
        },
        {
            "id": "MARATHONER",
            "name": "마라토너",
            "description": "42.195km 거리 달성. 당신은 진정한 러너입니다.",
            "icon_url": "https://example.com/badge_marathon.png",
            "condition_type": "DISTANCE",
            "condition_value": 42.195
        },
        {
            "id": "NIGHT_RUNNER",
            "name": "밤의 지배자",
            "description": "모두가 잠든 밤, 당신의 열정은 깨어있습니다.",
            "icon_url": "https://example.com/badge_night.png",
            "condition_type": "TIME",
            "condition_value": "20:00-04:00"
        }
    ]

    batch = db.batch()
    for b in badges:
        doc_ref = db.collection("badges").document(b["id"])
        batch.set(doc_ref, b)
    
    batch.commit()
    print(f"✅ 배지 {len(badges)}개 생성 완료!")

# ==========================================
# 2. 테스트 유저 배지 지급 (Test Data) - ★ 추가된 부분
# ==========================================
def seed_user_badges(user_id):
    """
    테스트용 유저에게 배지 강제 지급
    (API 테스트 시 '획득한 배지'와 '잠긴 배지'가 섞여 나오도록 함)
    """
    # 지급할 배지 목록 (2개만 줌 -> 진행률 50% 확인용)
    earned_badges = ["FIRST_RUN", "NIGHT_RUNNER"]
    
    batch = db.batch()
    
    for badge_id in earned_badges:
        # 복합키: {userId}_{badgeId}
        doc_id = f"{user_id}_{badge_id}"
        doc_ref = db.collection("user_badges").document(doc_id)
        
        data = {
            "user_id": user_id,
            "badge_id": badge_id,
            "acquired_at": firestore.SERVER_TIMESTAMP # 획득일
        }
        batch.set(doc_ref, data)
        
    batch.commit()
    print(f"✅ 테스트 유저({user_id})에게 배지 {len(earned_badges)}개 지급 완료!")

def seed_curriculums():
    """트레이닝 커리큘럼 채우기 (마라톤 목표 예시)"""
    # 1주차 데이터 예시 (실제로는 8주차까지 꽉 채워야 함)
    plans = [
        {"id": "GOAL_MARATHON_1_1", "goal_type": "GOAL_MARATHON", "week": 1, "day": 1, "base_distance": 3.0, "base_type": "NORMAL", "description": "가벼운 조깅으로 몸을 풀어보세요.", "xp_reward": 100},
        {"id": "GOAL_MARATHON_1_2", "goal_type": "GOAL_MARATHON", "week": 1, "day": 2, "base_distance": 0.0, "base_type": "RECOVERY", "description": "휴식은 훈련의 일부입니다. 푹 쉬세요.", "xp_reward": 20},
        {"id": "GOAL_MARATHON_1_3", "goal_type": "GOAL_MARATHON", "week": 1, "day": 3, "base_distance": 5.0, "base_type": "NORMAL", "description": "조금 더 멀리, 호흡에 집중하며 달려보세요.", "xp_reward": 150},
        {"id": "GOAL_MARATHON_1_4", "goal_type": "GOAL_MARATHON", "week": 1, "day": 4, "base_distance": 0.0, "base_type": "RECOVERY", "description": "근육 회복을 위한 휴식일입니다.", "xp_reward": 20},
        {"id": "GOAL_MARATHON_1_5", "goal_type": "GOAL_MARATHON", "week": 1, "day": 5, "base_distance": 4.0, "base_type": "NORMAL", "description": "주말을 앞두고 컨디션을 점검하세요.", "xp_reward": 120},
        {"id": "GOAL_MARATHON_1_6", "goal_type": "GOAL_MARATHON", "week": 1, "day": 6, "base_distance": 0.0, "base_type": "RECOVERY", "description": "내일 장거리 훈련을 위해 에너지를 비축하세요.", "xp_reward": 20},
        {"id": "GOAL_MARATHON_1_7", "goal_type": "GOAL_MARATHON", "week": 1, "day": 7, "base_distance": 8.0, "base_type": "PERFORMANCE", "description": "[LSD] 천천히 오랫동안 달리는 장거리 훈련입니다.", "xp_reward": 300},
    ]

    batch = db.batch()
    for p in plans:
        doc_ref = db.collection("training_curriculums").document(p["id"])
        batch.set(doc_ref, p)
        
    batch.commit()
    print(f"✅ 커리큘럼 {len(plans)}개 생성 완료!")

if __name__ == "__main__":
    print("🚀 데이터 시딩 시작...")
    seed_badges()
    seed_curriculums()
    print("✨ 모든 데이터 준비 완료! 이제 앱을 실행해도 됩니다.")