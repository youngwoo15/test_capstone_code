from datetime import datetime
from data_access.user_repository import user_repo
from data_access.workout_repository import workout_repo

# ==========================================
# 📊 Level System Configuration
# ==========================================
# 레벨별 필요 경험치 (누적 기준)
LEVEL_TABLE = {
    1: 0,
    2: 100,
    3: 300,
    4: 600,
    5: 1000,
    6: 1500,
    7: 2100,
    8: 2800,
    9: 3600,
    10: 4500
}

# 기본 경험치 지급량 (플랜이 없을 경우)
DEFAULT_XP_MAP = {
    'MAINTENANCE': 50,
    'IMPROVEMENT': 100,
    'RECOVERY': 30
}

def get_user_level_info(user_id):
    # (기존 코드 유지)
    user_data = user_repo.get_user_profile(user_id)
    if not user_data:
        # 프로필이 없으면 기본값 반환
        return {
            "level": 1,
            "current_xp": 0,
            "next_level_xp": LEVEL_TABLE[2],
            "progress": 0.0
        }
        
    current_level = user_data.get('level', 1)
    current_xp = user_data.get('current_xp', 0)
    
    next_xp_threshold = LEVEL_TABLE.get(current_level + 1)
    
    if next_xp_threshold:
        progress = min(100, (current_xp / next_xp_threshold) * 100)
    else:
        progress = 100
        next_xp_threshold = current_xp 
    
    return {
        "level": current_level,
        "current_xp": current_xp,
        "next_level_xp": next_xp_threshold,
        "progress": round(progress, 1)
    }

# ==========================================
# 🎁 경험치 지급 및 레벨업 로직 (핵심)
# ==========================================

def _extract_session_date(run_data):
    """세션 시작 시간을 기반으로 yyyy-mm-dd 문자열을 추출합니다."""
    start_time = run_data.get('startTime')
    if isinstance(start_time, str) and len(start_time) >= 10:
        return start_time[:10]
    if hasattr(start_time, 'strftime'):
        return start_time.strftime('%Y-%m-%d')
    return datetime.now().strftime('%Y-%m-%d')

def _safe_float(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default

def add_exp_after_run(user_id, run_data):
    """
    [기능] 러닝 종료 후 호출되어 경험치를 정산하고 레벨업 및 통계를 처리합니다.
    [수정] total_runs(러닝 횟수) 증가 로직 추가됨
    """
    session_date = _extract_session_date(run_data)
    daily_plan = workout_repo.get_daily_plan(user_id, session_date)

    if not daily_plan:
        return {"gained_xp": 0, "message": "트레이닝 계획이 없어 경험치를 획득하지 못했습니다."}

    if daily_plan.get('is_completed', False):
        return {"gained_xp": 0, "message": "이미 완료한 트레이닝입니다."}

    # 2. 계획 달성 여부 확인
    target_distance = _safe_float(daily_plan.get('target_distance') or daily_plan.get('distance'))
    actual_distance = _safe_float(run_data.get('totalDistanceKm'))

    if actual_distance < (target_distance * 0.9):
        return {
            "gained_xp": 0, 
            "message": f"목표 거리({target_distance}km) 미달성으로 경험치를 획득하지 못했습니다."
        }

    # 3. 획득 경험치 결정
    gained_xp = daily_plan.get('xp_reward')
    if not gained_xp:
        plan_type = daily_plan.get('recommendation_type', 'MAINTENANCE')
        gained_xp = DEFAULT_XP_MAP.get(plan_type, 50)
    
    # 4. 현재 유저 정보 가져오기
    user_data = user_repo.get_user_profile(user_id)
    if not user_data:
        current_xp = 0
        current_level = 1
        total_distance = 0
        total_runs = 0
    else:
        current_xp = user_data.get('current_xp', 0)
        current_level = user_data.get('level', 1)
        total_distance = user_data.get('total_distance', 0)
        total_runs = user_data.get('total_runs', 0)
    
    # 5. 경험치 누적
    new_total_xp = current_xp + gained_xp
    
    # 6. 레벨업 체크
    new_level = current_level
    while True:
        next_threshold = LEVEL_TABLE.get(new_level + 1)
        if next_threshold and new_total_xp >= next_threshold:
            new_level += 1
        else:
            break
            
    is_levelup = new_level > current_level
    
    # 7. 유저 DB 업데이트 (레벨, 경험치, 누적거리 + 러닝횟수)
    # [수정] 여기서 total_runs를 1 증가시킵니다.
    update_data = {
        "level": new_level,
        "current_xp": new_total_xp,
        "total_distance": total_distance + actual_distance,
        "total_runs": total_runs + 1 
    }
    user_repo.update_user_profile(user_id, update_data)
    
    # 8. 트레이닝 계획 완료 처리
    workout_repo.complete_daily_plan(user_id, session_date)
    
    return {
        "gained_xp": gained_xp,
        "current_level": new_level,
        "is_levelup": is_levelup,
        "message": f"트레이닝 목표 달성! {gained_xp} XP 획득" + (" (레벨업!)" if is_levelup else "")
    }

def update_level(user_id, level, exp):
    """
    [관리자용] 레벨 강제 수정
    """
    update_data = {}
    if level is not None: update_data["level"] = level
    if exp is not None: update_data["current_xp"] = exp
    
    if update_data:
        user_repo.update_user_profile(user_id, update_data)
        
    return {"success": True, "updated": update_data}