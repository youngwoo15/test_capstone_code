from datetime import datetime, timedelta
from data_access.workout_repository import workout_repo

# ==========================================
# 🛠️ Helper Functions (포맷팅)
# ==========================================

def _format_duration(seconds):
    """초 단위를 'MM:SS' 또는 'HH:MM:SS' 형태로 변환"""
    if not seconds: return "00:00"
    m, s = divmod(seconds, 60)
    h, m = divmod(m, 60)
    if h > 0:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"

def _format_pace(seconds):
    """페이스(초/km)를 'M'SS"' 형태로 변환"""
    if not seconds: return "0'00\""
    m, s = divmod(seconds, 60)
    return f"{m}'{s:02d}\""

# ==========================================
# 📈 통합 대시보드 (Active Dashboard)
# ==========================================

def get_dashboard_stats(user_id, year, month):
    """
    [기능] 활동 탭 메인 화면에 필요한 모든 통계 데이터를 한 번에 계산하여 반환합니다.
    
    설명:
        프론트엔드 로딩 속도를 최적화하기 위해, 
        월간 통계, 그래프 데이터, 심박수 분석, 최근 활동 등을 하나의 API로 통합했습니다.
    
    Args:
        user_id (str): 사용자 ID
        year (int): 조회할 연도 (ex: 2025)
        month (int): 조회할 월 (ex: 10)
        
    Returns:
        dict: {
            "monthly_summary": { total_distance, ... },
            "daily_graph": [ { day: 1, distance: 5.2 }, ... ],
            "heart_rate_analysis": { recovery: 20, aerobic: 50, ... },
            "pace_analysis": [ ... ],
            "recent_activities": [ ... ]
        }
    """
    # 1. 날짜 범위 계산 (해당 월의 1일 00:00 ~ 다음 달 1일 00:00 전까지)
    start_date = datetime(year, month, 1).isoformat()
    if month == 12:
        end_date = datetime(year + 1, 1, 1).isoformat()
    else:
        end_date = datetime(year, month + 1, 1).isoformat()

    # 2. DB 조회: 해당 월의 모든 '완료된' 러닝 기록 가져오기
    # (통계는 완료된 데이터만 가지고 계산해야 정확함)
    sessions = workout_repo.get_sessions_by_date_range(user_id, start_date, end_date)
    
    # 3. DB 조회: 최근 활동 5개 별도 조회 (날짜 상관없이 최신순)
    recent_sessions = workout_repo.get_recent_sessions(user_id, limit=5)

    # 4. 각 분석 모듈 호출 및 결과 조합
    return {
        "monthly_summary": _calc_monthly_summary(sessions),       # 요약 카드 (총 거리 등)
        "daily_graph": _calc_daily_graph(sessions),               # 일자별 막대 그래프
        "heart_rate_analysis": _calc_heart_rate_zones(sessions),  # 심박수 도넛 차트
        "pace_analysis": _calc_pace_consistency(sessions),        # 페이스 추이 선 그래프
        "recent_activities": _format_recent_sessions(recent_sessions) # 하단 리스트
    }

# ==========================================
# 📊 개별 조회 API (활동 탭 리스트용)
# ==========================================

def get_recent_activities(user_id):
    """[최근 활동] 최근 5개의 완료된 러닝 세션을 조회합니다."""
    sessions = workout_repo.get_recent_finished_sessions(user_id, limit=5)
    return _format_recent_sessions(sessions)

def get_all_activities(user_id):
    """[전체 보기] 모든 완료된 러닝 세션을 조회합니다."""
    sessions = workout_repo.get_recent_finished_sessions(user_id, limit=50)
    return _format_recent_sessions(sessions)

# ==========================================
# 🧮 내부 계산 로직 (Private Helper Functions)
# ==========================================

def _calc_monthly_summary(sessions):
    """
    [요약 통계] 이번 달 총 거리, 총 횟수, 평균 페이스 등을 계산합니다.
    """
    if not sessions:
        return {"total_distance": 0, "total_count": 0, "avg_pace": 0, "avg_heart_rate": 0}
    
    total_dist = sum(s.get('totalDistanceKm', 0) for s in sessions)
    
    # 평균 페이스 계산 (전체 합 / 개수)
    avg_pace = sum(s.get('avgPaceSecPerKm', 0) for s in sessions) / len(sessions)
    
    # 평균 심박수 계산
    avg_hr = sum(s.get('avgHeartRate', 0) for s in sessions) / len(sessions)
    
    return {
        "total_distance": round(total_dist, 2), # 소수점 2자리
        "total_count": len(sessions),
        "avg_pace": int(avg_pace),      # 초 단위 (ex: 365초 -> 6분 5초)
        "avg_heart_rate": int(avg_hr)   # BPM (정수)
    }

def _calc_daily_graph(sessions):
    """
    [일별 그래프] 날짜별 총 뛴 거리를 집계합니다. (누적 막대 그래프용)
    Returns: [{'day': 1, 'distance': 5.0}, {'day': 15, 'distance': 10.0}, ...]
    """
    graph = {}
    for s in sessions:
        # startTime 예시: "2025-10-28T10:00:00+09:00"
        date_str = s.get('startTime', '')[:10] 
        if not date_str: continue
        
        day = int(date_str.split('-')[2]) # 일(Day)만 추출
        graph[day] = graph.get(day, 0) + s.get('totalDistanceKm', 0)
    
    # 날짜 순으로 정렬하여 리스트 반환
    return [{"day": d, "distance": round(dist, 2)} for d, dist in sorted(graph.items())]

def _calc_heart_rate_zones(sessions):
    """
    [심박수 분석] 전체 러닝 시간 중 각 심박수 구간(Zone)에 머문 비율을 계산합니다.
    - 회복(Recovery): < 130 BPM
    - 유산소(Aerobic): 130 ~ 144 BPM
    - 템포(Tempo): 145 ~ 159 BPM
    - 고강도(High): >= 160 BPM
    """
    zones = {"recovery": 0, "aerobic": 0, "tempo": 0, "high": 0}
    total_counts = 0
    
    for s in sessions:
        # heartLogs: 초 단위 심박수 기록 배열 (앱에서 저장해줌)
        hr_logs = s.get('heartLogs', [])
        
        for log in hr_logs:
            bpm = log.get('bpm', 0)
            if bpm == 0: continue # 0인 데이터 제외
            
            if bpm < 130: zones['recovery'] += 1
            elif bpm < 145: zones['aerobic'] += 1
            elif bpm < 160: zones['tempo'] += 1
            else: zones['high'] += 1
            
            total_counts += 1
            
    # 퍼센트(%)로 변환
    if total_counts == 0: return zones
    return {k: round((v / total_counts) * 100) for k, v in zones.items()}

def _calc_pace_consistency(sessions):
    """
    [페이스 분석] 목표 페이스와 실제 페이스의 차이를 분석합니다.
    Returns: [{'date': '2025-10-01', 'status': '적정', 'diff': -5}, ...]
    """
    analyzed = []
    for s in sessions:
        target = s.get('targetPaceSec')
        actual = s.get('avgPaceSecPerKm')
        
        # 목표가 설정된 러닝만 분석 대상
        if target and actual:
            diff = actual - target # 양수면 느림, 음수면 빠름
            
            # 오차 범위 ±10초 이내면 적정으로 판단
            if abs(diff) <= 10:
                status = "적정"
            else:
                status = "느림" if diff > 0 else "빠름"
                
            analyzed.append({
                "date": s.get('startTime', '')[:10],
                "status": status,
                "diff": int(diff),
                "actual_pace": int(actual)
            })
            
    return analyzed

def _format_recent_sessions(sessions):
    """
    [최근 활동] UI에 보여주기 편한 형태로 데이터 포매팅
    """
    formatted = []
    for s in sessions:
        formatted.append({
            "sessionId": s.get('sessionId'),
            "date": s.get('startTime', '')[:10],
            "distance": round(s.get('totalDistanceKm', 0), 2),
            "time": s.get('totalTimeSec', 0), # 초 단위
            "pace": int(s.get('avgPaceSecPerKm', 0)), # 초 단위
            "heartRate": int(s.get('avgHeartRate', 0))
        })
    return formatted