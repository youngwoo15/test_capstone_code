from datetime import datetime, timezone, timedelta
from data_access.workout_repository import workout_repo
from data_access.user_repository import user_repo  # (필요시 import)
from business_logic import goal_level_manager, achievement_checker

# ==========================================
# 🛠️ Helper Functions (포맷팅)
# ==========================================

def _format_time(seconds: int) -> str:
    """초 단위 숫자를 00:00 혹은 00:00:00 형태로 변환합니다."""
    if not seconds or seconds < 0:
        return "00:00"
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    if h > 0:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"

def _format_pace(seconds: int) -> str:
    """페이스(초/㎞)를 0'00" 포맷으로 변환합니다."""
    if not seconds or seconds <= 0:
        return "0'00\""
    m = seconds // 60
    s = seconds % 60
    return f"{m}'{s:02d}\""

def _extract_date(value) -> str:
    """시작 시간을 YYYY-MM-DD 문자열로 안전하게 변환합니다."""
    if isinstance(value, str):
        return value[:10]
    if hasattr(value, "astimezone"):
        return value.astimezone(timezone.utc).strftime("%Y-%m-%d")
    return ""

# ==========================================
# ▶️ 러닝 세션 시작 (Start)
# ==========================================

def start_session(data):
    """
    [기능] 새로운 러닝 세션을 시작하고 DB에 기록합니다.
    프론트엔드(StartSessionRequest)는 'user_uuid'만 보냅니다.
    """
    user_id = data.get('user_uuid') or data.get('userId')
    if not user_id:
        raise ValueError("User ID is missing")

    # '오늘의 플랜' 조회하여 목표 가져오기
    today_str = datetime.now().strftime('%Y-%m-%d')
    daily_plan = workout_repo.get_daily_plan(user_id, today_str)
    
    target_distance = 5.0 
    target_pace = 360     

    if daily_plan:
        target_distance = daily_plan.get('target_distance', 5.0)
        target_pace = daily_plan.get('target_pace', 360) 

    session_data = {
        "userId": user_id,
        "status": "running",
        "startTime": datetime.now(timezone.utc).isoformat(),
        "targetPaceSec": target_pace, 
        "targetDistanceKm": target_distance,
        "gpsLogs": [],
        "heartLogs": []
    }
    
    session_id = workout_repo.create_running_session(session_data)
    
    return {
        "sessionId": session_id, 
        "status": "started",
        "message": f"목표 {target_distance}km 러닝을 시작합니다."
    }

# ==========================================
# 📊 러닝 비교 분석 (Real-time Compare)
# ==========================================

def get_running_comparison(session_id, current_dist_m, current_time_sec):
    """실시간 러닝 비교 데이터를 반환합니다."""
    session = workout_repo.get_session(session_id)
    if not session:
        raise ValueError("Session not found")

    target_pace_sec = session.get('targetPaceSec', 360)
    target_dist_km = session.get('targetDistanceKm', 5.0)
    current_dist_km = current_dist_m / 1000.0
    
    if current_dist_km > 0.05:
        current_pace_sec = int(current_time_sec / current_dist_km)
    else:
        current_pace_sec = 0

    remaining_dist_km = max(0.0, target_dist_km - current_dist_km)
    
    if current_pace_sec > 0:
        estimated_total_sec = current_time_sec + (remaining_dist_km * current_pace_sec)
    else:
        estimated_total_sec = target_dist_km * target_pace_sec

    remaining_sec = estimated_total_sec - current_time_sec
    finish_datetime = datetime.now() + timedelta(seconds=remaining_sec)
    finish_time_str = finish_datetime.strftime("%H:%M")

    pace_diff = current_pace_sec - target_pace_sec
    if abs(pace_diff) <= 10:
        status_msg = "페이스 적절"
    elif pace_diff > 0:
        status_msg = f"목표보다 {pace_diff}초 느림"
    else:
        status_msg = f"목표보다 {abs(pace_diff)}초 빠름"

    return {
        "currentPace": _format_pace(current_pace_sec),
        "targetPace": _format_pace(target_pace_sec),
        "paceDifferenceSec": int(pace_diff),
        "completedDistance": round(current_dist_km, 2),
        "remainingDistance": round(remaining_dist_km, 2),
        "estimatedFinishTime": _format_time(int(estimated_total_sec)),
        "currentFinishTime": finish_time_str,
        "status": status_msg
    }

# ==========================================
# ⏹️ 러닝 세션 종료 (Finish)
# ==========================================

def end_session(data):
    """
    [기능] 러닝을 종료하고 결과를 저장하며, 보상(경험치, 배지)을 처리합니다.
    [수정] 프론트엔드 DTO(FinishSessionResponse) 구조에 맞춰 응답을 반환합니다.
    """
    session_id = data.get('sessionId')
    user_id = data.get('userId')
    
    # 1. 종료 데이터 구성
    session_data = workout_repo.get_session(session_id) or {}

    update_data = {
        "status": "finished",
        "endTime": datetime.now(timezone.utc).isoformat(),
        "totalDistanceKm": data.get('totalDistanceKm'),
        "totalTimeSec": data.get('totalTimeSec'),
        "avgPaceSecPerKm": data.get('avgPaceSecPerKm'),
        "calories": data.get('calories'),
        "avgHeartRate": data.get('avgHeartRate', 0),
        "gpsLogs": data.get('gpsLogs', []), 
        "heartLogs": data.get('heartLogs', [])
    }
    
    # DB 업데이트 (기존 로직)
    workout_repo.update_running_session(session_id, update_data)
    
    # 보상 처리 (기존 로직)
    # goal_level_manager 내부에서 통계(거리/횟수)까지 모두 업데이트하도록 수정됨
    reward_input = {**update_data, "startTime": session_data.get("startTime")}
    level_result = goal_level_manager.add_exp_after_run(user_id, reward_input)
    
    # 배지 획득 검사 (end_time이 문자열이 아닐 수도 있으므로 여기서 처리해서 넘김)
    badge_input = {**update_data, "end_time": update_data.get("endTime")}
    new_badges = achievement_checker.check_achievements(user_id, badge_input)
    
    # [핵심] 프론트엔드 맞춤 응답 (ok, avgHeartRate 등)
    return {
        "ok": True,
        "sessionId": session_id,
        # 프론트엔드가 Int? 타입을 원하므로 형변환
        "avgHeartRate": int(update_data["avgHeartRate"]) if update_data["avgHeartRate"] else 0,
        "kmPace": {}, # 프론트엔드가 Map을 원하므로 빈 맵이라도 줘야 에러가 안 남
        
        # (중요) 프론트엔드 DTO엔 없지만, 혹시 몰라 같이 내려주는 보상 데이터
        # 프론트엔드 코드가 수정되면 바로 쓸 수 있게 살려둡니다.
        "levelInfo": level_result,
        "newBadges": new_badges
    }

# ==========================================
# 🔍 세션 상세 조회 (Result Screen)
# ==========================================

def get_session_detail(session_id):
    """
    [기능] 완료된 세션의 상세 정보를 '프론트엔드 SessionResultResponse DTO'에 맞춰 가공해 반환합니다.
    """
    session = workout_repo.get_session(session_id)
    if not session:
        raise ValueError("Session not found")

    # 데이터 추출 (없으면 0 처리)
    distance_km = float(session.get("totalDistanceKm") or 0)
    duration_sec = int(session.get("totalTimeSec") or 0)
    avg_pace_sec = int(session.get("avgPaceSecPerKm") or 0)
    calories = int(session.get("calories") or 0)
    elevation_gain = int(session.get("elevationGain") or 0)
    cadence = int(session.get("cadence") or 0)

    # 목표 비교 데이터
    target_distance_km = float(session.get("targetDistanceKm") or 0)
    target_pace_sec = int(session.get("targetPaceSec") or 0)

    # 달성률 계산
    completion = 0
    if target_distance_km > 0:
        completion = min(100, int(round(distance_km / target_distance_km * 100)))

    # 목표 시간 비교
    target_finish_sec = int(target_distance_km * target_pace_sec) if target_pace_sec and target_distance_km else 0
    finish_comparison = ""
    
    if duration_sec and target_finish_sec:
        diff = duration_sec - target_finish_sec
        if abs(diff) < 5:
            finish_comparison = "목표와 거의 같았어요"
        elif diff > 0:
            finish_comparison = f"목표보다 {diff // 60}분 늦었어요"
        else:
            finish_comparison = f"목표보다 {(abs(diff)) // 60}분 빨랐어요"

    # 최종 포맷팅된 데이터 반환 (SessionResultResponse DTO 매핑)
    return {
        "date": _extract_date(session.get("startTime")),
        "distance": round(distance_km, 2),
        "averagePace": _format_pace(avg_pace_sec),
        "duration": _format_time(duration_sec),
        "calories": calories,
        "elevationGain": elevation_gain,
        "cadence": cadence,
        "completion": completion,
        "targetPace": _format_pace(target_pace_sec),
        "targetFinishTime": _format_time(target_finish_sec),
        "finishTimeComparison": finish_comparison,
        "courseName": session.get("courseName", "나의 러닝")
    }