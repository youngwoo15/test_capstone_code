from datetime import datetime
from data_access.badge_repository import badge_repo
from data_access.user_repository import user_repo

# ==========================================
# 🏆 배지 획득 조건 정의 (Rule Engine)
# ==========================================
# 새로운 배지가 추가되면 이 딕셔너리에 조건만 추가하면 됩니다.
# - stats: 사용자의 누적 기록 (DB: users 컬렉션)
# - run: 방금 마친 러닝 기록 (DB: running_sessions 컬렉션)

def _is_night_run(end_time):
    """야간 러닝(20시 ~ 04시) 판단"""
    if not end_time:
        return False

    if isinstance(end_time, str):
        try:
            end_time = datetime.fromisoformat(end_time.replace("Z", "+00:00"))
        except ValueError:
            return False

    if not hasattr(end_time, "hour"):
        return False

    return 20 <= end_time.hour or end_time.hour <= 4


BADGE_RULES = {
    # 1. 첫 러닝 달성 (== 1 보다 >= 1 이 안전)
    "FIRST_RUN": lambda stats, run: stats.get('total_runs', 0) >= 1,
    
    # 2. 누적 거리 달성 (10km)
    "10KM_RUNNER": lambda stats, run: stats.get('total_distance', 0) >= 10.0,
    
    # 3. 마라톤 풀코스 거리 달성 (42.195km)
    "MARATHONER": lambda stats, run: stats.get('total_distance', 0) >= 42.195,
    
    # 4. 야간 러닝 (저녁 8시 이후 ~ 새벽 4시 이전)
    "NIGHT_RUNNER": lambda stats, run: _is_night_run(run.get('end_time'))
}

def check_achievements(user_id, current_run_data):
    """
    [핵심 로직] 러닝 종료 후, 획득 조건을 만족하는 배지가 있는지 검사하고 지급합니다.
    """
    
    # 1. 데이터 전처리 (문자열 타임스탬프 -> datetime 객체 변환)
    end_time = current_run_data.get('end_time') or current_run_data.get('endTime')
    
    if end_time:
        if isinstance(end_time, str):
            try:
                end_time = datetime.fromisoformat(end_time.replace("Z", "+00:00"))
            except ValueError:
                end_time = datetime.now()
        current_run_data['end_time'] = end_time
    else:
        current_run_data['end_time'] = datetime.now()
    
    # 2. 사용자 누적 통계 가져오기
    # (주의: user_profile에 total_distance, total_runs가 최신 상태로 업데이트되어 있어야 함)
    user_stats = user_repo.get_user_profile(user_id) or {}
    
    # 3. 이미 보유한 배지 목록 조회 (중복 지급 방지)
    earned_badges = badge_repo.get_user_earned_badge_ids(user_id)
    
    newly_acquired_ids = []
    
    # 4. 규칙 검사 루프 (Rule Engine 실행)
    for badge_id, rule_func in BADGE_RULES.items():
        # 이미 가지고 있는 배지는 건너뜀
        if badge_id in earned_badges:
            continue
            
        # 조건을 만족하는지 체크 (True면 획득)
        try:
            if rule_func(user_stats, current_run_data):
                badge_repo.add_user_badge(user_id, badge_id)
                newly_acquired_ids.append(badge_id)
        except Exception as e:
            print(f"Error checking badge {badge_id}: {e}")
            continue
                
    # 5. 새로 얻은 배지의 상세 정보 반환 (프론트엔드 축하 팝업용)
    if newly_acquired_ids:
        all_badges = badge_repo.get_all_badges()
        return [b for b in all_badges if b['badge_id'] in newly_acquired_ids]
    
    return []

def get_badge_list_with_status(user_id):
    """
    [수정됨] 프론트엔드 Badge DTO (@SerializedName)에 맞춰 키 값을 변경하여 반환
    """
    all_badges = badge_repo.get_all_badges()
    earned_map = badge_repo.get_user_earned_badge_map(user_id)
    
    response_list = []
    
    for badge in all_badges:
        b_id = badge['badge_id']
        is_acquired = b_id in earned_map
        
        badge_data = {
            "mission_name": badge.get('name', ''),
            "mission_description": badge.get('description', ''),
            "mission_detail": badge.get('condition', ''), 
            "progress_status": "Completed" if is_acquired else "Incomplete",
            "gauge_ratio": 100 if is_acquired else 0,
        }
        response_list.append(badge_data)
            
    return response_list

def acquire_badge(user_id, badge_id):
    """
    [테스트/운영용] 관리자나 개발자가 강제로 배지를 지급할 때 사용합니다.
    """
    badge_repo.add_user_badge(user_id, badge_id)
    return {"success": True, "message": f"배지 {badge_id} 획득 처리가 완료되었습니다."}