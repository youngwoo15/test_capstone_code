from datetime import datetime, timedelta
from common.db import db  # 커리큘럼(정적 데이터) 조회용
from data_access.workout_repository import workout_repo
from data_access.user_repository import user_repo

# ==========================================
# 📅 오늘의 운동 계획 생성 (Adaptive Training)
# ==========================================

def generate_daily_workout(user_id, condition_result):
    """
    [핵심 기능] 사용자 맞춤형 '오늘의 플랜'을 생성합니다.
    
    알고리즘 순서:
    1. 중복 체크: 이미 오늘 생성된 플랜이 있다면 그걸 그대로 반환 (Idempotency)
    2. 진도 계산: 사용자가 목표를 시작한 지 며칠째인지(주차/일차) 계산
    3. 커리큘럼 조회: 해당 주차/일차에 맞는 표준 훈련 템플릿(DB) 가져오기
    4. 컨디션 반영: 오늘의 컨디션 점수에 따라 거리/강도 조절 (Modifier 적용)
    5. 저장 및 반환: 최종 계획을 DB에 저장하고 사용자에게 반환
    
    Args:
        user_id (str): 사용자 ID
        condition_result (dict): condition_service에서 분석한 컨디션 결과 (modifier 포함)
    
    Returns:
        dict: 생성된 오늘의 운동 계획 데이터
    """
    date_str = datetime.now().strftime("%Y-%m-%d")
    
    # ---------------------------------------------------------
    # 1. 이미 오늘 생성된 계획이 있는지 확인 (중복 생성 방지)
    # ---------------------------------------------------------
    existing = workout_repo.get_daily_plan(user_id, date_str)
    if existing: 
        return existing

    # ---------------------------------------------------------
    # 2. 사용자 정보 조회 (목표 및 시작일)
    # ---------------------------------------------------------
    user_profile = user_repo.get_user_profile(user_id)
    if not user_profile:
        # 프로필이 없는 경우 기본값으로 처리 (방어 로직)
        user_profile = {}

    # 목표 설정 (없으면 기본값: 10km 완주)
    goal_type = user_profile.get("goal_type", "GOAL_MARATHON")
    start_date = user_profile.get("start_date")
    
    # 현재 주차(Week)와 회차(Day) 계산
    if start_date:
        # 시작일로부터 며칠 지났는지 계산 (Timestamp -> datetime 변환)
        if hasattr(start_date, 'replace'):
            start_dt = start_date.replace(tzinfo=None)
        else:
            # 문자열이거나 다른 포맷일 경우 현재 시간으로 대체 (에러 방지)
            start_dt = datetime.now()
            
        days_passed = (datetime.now() - start_dt).days
        # days_passed가 음수(미래 시작)면 1일차로 처리
        days_passed = max(0, days_passed)
        
        current_week = (days_passed // 7) + 1
        current_day = (days_passed % 7) + 1
    else:
        # 시작일 설정이 안 되어있으면 1주차 1일차로 간주
        current_week = 1
        current_day = 1

    # ---------------------------------------------------------
    # 3. 커리큘럼(Template) 조회 (DB: training_curriculums)
    # ---------------------------------------------------------
    # 문서 ID 예시: "GOAL_MARATHON_1_3" (마이그레이션된 정적 데이터)
    template_id = f"{goal_type}_{current_week}_{current_day}"
    template_doc = db.collection("training_curriculums").document(template_id).get()
    
    if template_doc.exists:
        template = template_doc.to_dict()
    else:
        # 커리큘럼이 끝나거나 데이터가 없을 때의 기본값 (자유 러닝)
        template = {
            "base_distance": 5.0, 
            "base_type": "NORMAL", 
            "description": "자유롭게 달리는 날입니다.",
            "xp_reward": 50
        }

    # ---------------------------------------------------------
    # 4. 컨디션 기반 조정 (핵심: Load Modifier 적용)
    # ---------------------------------------------------------
    # 기본 거리가 0인 날(휴식일)은 컨디션이 좋아도 쉬어야 함
    if template.get("base_distance", 0) == 0:
        modifier = 0.0
        final_text = "오늘은 계획된 휴식일입니다. 푹 쉬세요!"
        final_type = "RECOVERY"
    else:
        # 컨디션 서비스에서 계산된 modifier 가져오기 (ex: 0.8, 1.0, 1.1)
        modifier = condition_result.get('load_modifier', 1.0)
        
        # 멘트 조합 (커리큘럼 설명 + 컨디션 코멘트)
        condition_comment = condition_result.get('recommendation_text', '')
        final_text = f"{template.get('description', '')}\n(컨디션 반영: {condition_comment})"
        final_type = template.get('base_type', 'NORMAL')

        # 컨디션이 매우 나쁨(0.0)이면 강제 휴식 전환
        if modifier == 0.0:
            final_text = "컨디션 난조로 휴식을 강력히 권장합니다."
            final_type = "RECOVERY"

    # 최종 거리 계산 (기본 거리 * 컨디션 계수)
    adjusted_distance = template.get("base_distance", 0) * modifier

    # ---------------------------------------------------------
    # 5. 최종 데이터 구성 및 저장
    # ---------------------------------------------------------
    final_plan_data = {
        "condition_score": condition_result.get('condition_score', 0),
        "type": final_type,
        "text": final_text,
        "distance": round(adjusted_distance, 2),        # 이번에 뛰어야 할 거리
        "target_distance": round(adjusted_distance, 2), # 목표 거리 (달성 체크용)
        "xp_reward": template.get("xp_reward", 50),     # 완료 시 보상 경험치
        "is_completed": False                           # 초기 상태: 미완료
    }
    
    # DB 저장 (Workout Repository 위임)
    workout_repo.save_daily_plan(user_id, date_str, final_plan_data)
    
    return final_plan_data


# ==========================================
# 🔍 커리큘럼 조회 헬퍼 (Helper Functions) - ★ 신규 추가됨
# ==========================================

def _get_template_for_day(goal_type: str, start_date, offset_days: int):
    """
    [Helper] 특정 날짜(오늘+offset)의 훈련 템플릿을 DB에서 조회합니다.
    """
    if start_date and hasattr(start_date, "replace"):
        start_dt = start_date.replace(tzinfo=None)
    else:
        start_dt = datetime.now()

    # 목표일 계산 (오늘 + N일)
    target_date = datetime.now() + timedelta(days=offset_days)
    
    # 시작일로부터 며칠 지났는지 계산 (주차/일차 산출)
    days_passed = (target_date - start_dt).days
    days_passed = max(0, days_passed)
    
    current_week = (days_passed // 7) + 1
    current_day = (days_passed % 7) + 1

    template_id = f"{goal_type}_{current_week}_{current_day}"
    template_doc = db.collection("training_curriculums").document(template_id).get()

    if template_doc.exists:
        return template_doc.to_dict()

    # 템플릿이 없거나 종료된 경우 기본값 반환
    return {
        "base_distance": 5.0,
        "base_type": "NORMAL",
        "description": "자유롭게 달리는 날입니다.",
        "xp_reward": 50,
        "title": "자유 러닝"
    }


def get_three_day_missions(user_id: str, condition_result: dict):
    """
    [API] 향후 3일간의 미션 리스트를 반환합니다.
    - 오늘: 컨디션이 반영된 확정 플랜 (Modifier 적용)
    - 내일/모레: 컨디션을 모르므로 템플릿 원본 거리 사용 (Modifier 미적용)
    
    Args:
        user_id (str): 사용자 ID
        condition_result (dict): 오늘의 컨디션 분석 결과
        
    Returns:
        list[dict]: 미션 객체 리스트 (프론트엔드 Mission DTO 구조)
    """
    user_profile = user_repo.get_user_profile(user_id) or {}
    goal_type = user_profile.get("goal_type", "GOAL_MARATHON")
    start_date = user_profile.get("start_date")

    today_modifier = condition_result.get("load_modifier", 1.0)
    missions = []

    for offset in range(3):
        # 템플릿 조회
        template = _get_template_for_day(goal_type, start_date, offset)
        
        # [로직] 오늘은 컨디션 반영, 내일/모레는 기본값(1.0) 적용
        # (미래의 컨디션은 알 수 없으므로 표준 훈련량을 보여줌)
        modifier = today_modifier if offset == 0 else 1.0
        
        distance = round(template.get("base_distance", 0) * modifier, 2)
        
        # 날짜 라벨 & 상태 설정
        if offset == 0:
            day_label = "Today"
            status = "Ready" # 오늘은 바로 시작 가능
        else:
            day_label = f"Day +{offset}"
            status = "Locked" # 미래 미션은 잠금 처리 (선택 사항)

        # 리스트에 추가 (Mission DTO 필드명 준수)
        missions.append({
            "mission_name": template.get("title", f"Day {offset + 1}"),
            "mission_description": template.get("description", ""),
            # 상세 정보에 거리와 날짜를 표시해줌
            "mission_detail": f"목표 거리: {distance}km ({day_label})", 
            "progress_status": status,
            "exp_points": template.get("xp_reward", 50),
            "gauge_ratio": 0
        })

    return missions