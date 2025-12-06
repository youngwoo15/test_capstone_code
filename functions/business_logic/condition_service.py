from datetime import datetime
from data_access.user_repository import user_repo
from data_access.feedback_repository import feedback_repo

# ==========================================
# ⚙️ 알고리즘 상수 (튜닝 포인트)
# ==========================================
TARGET_SLEEP_HOURS = 7.5  # 기준 수면 시간 (시간)
WEIGHT_SLEEP = 40         # 수면 점수 만점
WEIGHT_HEART = 40         # 심장 점수 만점 (RHR 20 + HRV 20)
WEIGHT_FEELING = 20       # 기분 점수 만점

# ==========================================
# 1. 핵심 분석 로직 (Analyze Condition)
# ==========================================

def analyze_condition(user_id: str) -> dict:
    """
    [수정됨] 프론트엔드(HealthConnect) 데이터 필드명에 맞춰 데이터 추출
    """
    
    # 1. 데이터 수집
    today_metric = user_repo.get_latest_health_metric(user_id)
    history_metrics = user_repo.get_recent_metrics(user_id, days=7)

    if not today_metric:
        return _get_default_response("오늘의 건강 데이터가 동기화되지 않았습니다.")

    # 2. 기준점(Baseline) 계산
    baseline = _calculate_baseline(history_metrics)

    # 3. 상세 점수 계산 (데이터 매핑 적용)
    
    # (A) 수면 점수 (분 단위 -> 시간 단위 변환)
    # 프론트: sleepDurationMinutes (int)
    sleep_minutes = today_metric.get('sleepDurationMinutes', 0)
    # 혹시 기존 total_sleep으로 들어올 수도 있으니 fallback 처리
    if sleep_minutes == 0:
        sleep_hours = today_metric.get('total_sleep', 0) or 0
    else:
        sleep_hours = sleep_minutes / 60.0
        
    sleep_score = min(WEIGHT_SLEEP, (sleep_hours / TARGET_SLEEP_HOURS) * WEIGHT_SLEEP)

    # (B) 심장 회복 점수
    # 프론트: avgRestingHeartRate, avgHRV
    current_rhr = today_metric.get('avgRestingHeartRate') or today_metric.get('resting_heart_rate')
    current_hrv = today_metric.get('avgHRV') or today_metric.get('hrv')
    
    # B-1. RHR 점수
    rhr_score = 10 
    if current_rhr and baseline['avg_rhr']:
        rhr_diff = current_rhr - baseline['avg_rhr']
        if rhr_diff <= 0: rhr_score = 20
        elif rhr_diff <= 5: rhr_score = 15
        elif rhr_diff <= 10: rhr_score = 10
        else: rhr_score = 5

    # B-2. HRV 점수
    hrv_score = 10 
    if current_hrv and baseline['avg_hrv']:
        hrv_diff = current_hrv - baseline['avg_hrv']
        if hrv_diff >= 0: hrv_score = 20
        elif hrv_diff >= -5: hrv_score = 15
        elif hrv_diff >= -15: hrv_score = 10
        else: hrv_score = 5

    heart_score = rhr_score + hrv_score

    # (C) 주관적 기분 점수
    # 프론트엔드 자동 동기화에는 이 값이 없을 수 있음 -> 기본값 처리
    user_feeling = today_metric.get('satisfaction', 3)
    feeling_score = (user_feeling - 1) * 5

    # 4. 종합 점수 산출
    total_score = int(sleep_score + heart_score + feeling_score)

    # 5. 훈련 조정 가이드 생성
    adjustment = _get_training_adjustment(total_score)
    smart_feedback = _generate_smart_feedback(
        sleep_score, rhr_score, hrv_score, feeling_score, adjustment['text']
    )

    # 6. 결과 저장
    _save_analysis_log(user_id, total_score, adjustment)

    return {
        "condition_score": total_score,
        "status": adjustment['status'],
        "recommendation_type": adjustment['type'],
        "load_modifier": adjustment['load_modifier'],
        "recommendation_text": smart_feedback,
        "breakdown": {
            "sleep": round(sleep_score, 1),
            "heart_rhr": rhr_score,
            "heart_hrv": hrv_score,
            "feeling": feeling_score
        }
    }

# ==========================================
# 2. 대시보드 조회 로직 (Dashboard Data)
# ==========================================

def get_condition_dashboard(user_id: str) -> dict:
    """
    [기능] 컨디션 탭 메인 화면에 필요한 데이터를 조회합니다.
    
    Returns:
        dict: {
            "today_score": 오늘 점수,
            "today_status": 오늘 상태 텍스트,
            "trend_graph": 30일간 점수 변화 데이터,
            "injury_stats": 주요 부상 부위 통계
        }
    """
    # 1. 30일치 컨디션 기록 조회
    history = user_repo.get_recent_metrics(user_id, days=30)
    
    # 2. 그래프용 데이터 변환
    trend_graph = []
    for h in history:
        trend_graph.append({
            "date": h.get('date', ''), # YYYY-MM-DD
            "score": h.get('score', 0),
            "hrv": h.get('hrv', 0)
        })
    
    # 3. 오늘 점수 (가장 최근 데이터)
    today_score = history[-1]['score'] if history else 0
    today_status = _get_training_adjustment(today_score)['status']

    # 4. 부상 통계 조회 (Feedback Repository 활용)
    injury_data = feedback_repo.get_user_injury_stats(user_id)
    injury_stats = _process_injury_stats(injury_data)

    return {
        "today_score": today_score,
        "today_status": today_status,
        "trend_graph": trend_graph,
        "injury_stats": injury_stats
    }

# ==========================================
# 3. 헬퍼 함수들 (Private Helpers)
# ==========================================

def _calculate_baseline(history_list):
    """최근 7일 데이터의 평균을 계산하여 기준점(Baseline)을 잡습니다."""
    if not history_list:
        return {"avg_rhr": 65, "avg_hrv": 40} # 신규 유저 기본값

    rhr_values = [h['resting_heart_rate'] for h in history_list if h.get('resting_heart_rate')]
    hrv_values = [h['hrv'] for h in history_list if h.get('hrv')]

    avg_rhr = sum(rhr_values) / len(rhr_values) if rhr_values else 65
    avg_hrv = sum(hrv_values) / len(hrv_values) if hrv_values else 40

    return {"avg_rhr": avg_rhr, "avg_hrv": avg_hrv}

def _get_training_adjustment(score):
    """점수 구간에 따른 훈련 가이드 및 부하 조절 계수(Modifier) 반환"""
    if score >= 80:
        return {"status": "최상", "type": "PERFORMANCE", "load_modifier": 1.1, "text": "컨디션이 완벽합니다."}
    elif score >= 50:
        return {"status": "좋음", "type": "MAINTENANCE", "load_modifier": 1.0, "text": "훈련하기 좋은 상태입니다."}
    elif score >= 30:
        return {"status": "주의", "type": "EASY", "load_modifier": 0.8, "text": "몸이 무겁습니다."}
    else:
        return {"status": "휴식", "type": "RECOVERY", "load_modifier": 0.0, "text": "회복이 필요합니다."}

def _generate_smart_feedback(sleep, rhr, hrv, feeling, base_text):
    """점수가 깎인 원인을 분석하여 구체적인 피드백 멘트를 생성합니다."""
    warnings = []
    if sleep < 20: warnings.append("수면 부족")
    if rhr <= 10: warnings.append("심박 회복 저조")
    if hrv <= 10: warnings.append("스트레스 높음")
    if feeling <= 5: warnings.append("기분 저하")

    if not warnings:
        return f"{base_text} 기록 경신에 도전하세요!"
    return f"{base_text} ({', '.join(warnings)}). 무리하지 마세요."

def _save_analysis_log(user_id, score, adj):
    """분석 결과를 DB에 저장합니다. (히스토리 추적용)"""
    log_entry = {
        "user_id": user_id,
        "date": datetime.now().date(),
        "score": score,
        "status": adj['status'],
        "modifier": adj['load_modifier']
    }
    user_repo.save_condition_log(log_entry)

def _process_injury_stats(data):
    """DB에 저장된 부상 통계 데이터를 UI에 맞게 가공합니다."""
    if not data or not data.get('top4'):
        return []
    return data['top4'] # [{'part': 'knee', 'count': 5, 'ratio': 40}, ...]

def _get_default_response(msg):
    """데이터 부족 시 반환할 기본값"""
    return {
        "condition_score": 50,
        "status": "정보 없음",
        "recommendation_type": "MAINTENANCE",
        "load_modifier": 1.0,
        "recommendation_text": msg,
        "breakdown": {"sleep": 0, "heart_rhr": 0, "heart_hrv": 0, "feeling": 0}
    }