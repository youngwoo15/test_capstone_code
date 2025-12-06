# functions/main.py

from firebase_functions import https_fn, options
import json

# ★ 중요: common.db를 import 하는 순간 DB 초기화가 자동으로 수행됩니다.
from common.db import db 

# ========================================
# 🌍 전역 설정 (Global Options)
# ========================================
# 모든 함수를 'asia-northeast3' (서울) 리전으로 배포하여 속도 향상
options.set_global_options(region=options.SupportedRegion.ASIA_NORTHEAST3)

# ========================================
# Business Logic Import
# ========================================
from business_logic import (
    auth_service,
    profile_service,
    running_service,
    stats_service,
    condition_service,
    workout_manager,
    goal_level_manager,
    achievement_checker
)
from data_access import (
    feedback_repository,
    user_repository 
)

# ========================================
# 🛠️ Helper Function: ID 추출기
# ========================================
def _extract_user_id(req: https_fn.Request):
    """
    요청(Request)의 Query String, JSON Body, Form Data를 모두 뒤져서
    사용자 식별자(userId, user_uuid 등)를 찾아냅니다.
    """
    # 1. URL Query String 확인 (?userId=...)
    user_id = (
        req.args.get('userId')
        or req.args.get('user_uuid')
        or req.args.get('userUuid')
    )
    if user_id: return user_id

    # 2. JSON Body 확인
    data = None
    try:
        data = req.get_json(silent=True)
    except Exception:
        pass

    # 3. Form Data 확인
    if data is None and req.form:
        data = req.form.to_dict()

    # 4. 그래도 없으면 Raw Data 파싱 시도
    if data is None and req.data:
        try:
            data = json.loads(req.data.decode('utf-8'))
        except Exception:
            data = None

    # 5. 딕셔너리에서 ID 찾기
    if isinstance(data, dict):
        return (
            data.get('userId')
            or data.get('user_uuid')
            or data.get('userUuid')
            or data.get('user_id')
        )

    return None


# ==========================================
# 📌 1. AUTH (인증)
# ==========================================

@https_fn.on_request()
def signup_api(req: https_fn.Request) -> https_fn.Response:
    """회원가입"""
    try:
        data = req.get_json()
        result = auth_service.signup(data) 
        return https_fn.Response(json.dumps(result), mimetype='application/json')
    except Exception as e:
        return https_fn.Response(json.dumps({"error": str(e)}), status=400)

@https_fn.on_request()
def login_api(req: https_fn.Request) -> https_fn.Response:
    """로그인"""
    try:
        data = req.get_json()
        result = auth_service.login_user(data)
        return https_fn.Response(json.dumps(result), mimetype='application/json')
    except Exception as e:
        return https_fn.Response(json.dumps({"error": str(e)}), status=401)

@https_fn.on_request()
def check_email_api(req: https_fn.Request) -> https_fn.Response:
    """이메일 중복 확인"""
    email = req.args.get('email')
    if not email: return https_fn.Response("Missing email", status=400)
    result = auth_service.check_email_exists(email)
    return https_fn.Response(json.dumps(result), mimetype='application/json')

@https_fn.on_request()
def check_username_api(req: https_fn.Request) -> https_fn.Response:
    """닉네임 중복 확인"""
    username = req.args.get('username')
    if not username: return https_fn.Response("Missing username", status=400)
    result = auth_service.check_username_exists(username)
    return https_fn.Response(json.dumps(result), mimetype='application/json')


# ==========================================
# 📌 2. PROFILE (프로필)
# ==========================================

@https_fn.on_request()
def get_profile_api(req: https_fn.Request) -> https_fn.Response:
    """프로필 상세 조회"""
    user_id = _extract_user_id(req)
    if not user_id: 
        return https_fn.Response("Missing userId or user_uuid", status=400)
    
    result = profile_service.get_profile(user_id)
    return https_fn.Response(json.dumps(result, default=str), mimetype='application/json')

@https_fn.on_request()
def update_body_api(req: https_fn.Request) -> https_fn.Response:
    """신체 정보 업데이트"""
    try:
        data = req.get_json()
        result = profile_service.update_body_info(data)
        return https_fn.Response(json.dumps(result), status=200, mimetype='application/json')
    except Exception as e:
        return https_fn.Response(json.dumps({"error": str(e)}), status=400)

@https_fn.on_request()
def update_purpose_api(req: https_fn.Request) -> https_fn.Response:
    """러닝 목적 업데이트"""
    try:
        data = req.get_json()
        result = profile_service.update_purpose(data)
        return https_fn.Response(json.dumps(result), status=200, mimetype='application/json')
    except Exception as e:
        return https_fn.Response(json.dumps({"error": str(e)}), status=400)

@https_fn.on_request()
def update_experience_api(req: https_fn.Request) -> https_fn.Response:
    """러닝 경험 업데이트"""
    try:
        data = req.get_json()
        result = profile_service.update_experience(data)
        return https_fn.Response(json.dumps(result), status=200, mimetype='application/json')
    except Exception as e:
        return https_fn.Response(json.dumps({"error": str(e)}), status=400)


# ==========================================
# 📌 3. MAIN HOME (홈 화면)
# ==========================================

@https_fn.on_request()
def get_home_dashboard(req: https_fn.Request) -> https_fn.Response:
    """
    [홈 화면] 컨디션 점수 + 추천 운동
    """
    user_id = _extract_user_id(req)
    if not user_id: 
        return https_fn.Response("Missing userId or user_uuid", status=400)

    try:
        condition = condition_service.analyze_condition(user_id)
        plan = workout_manager.generate_daily_workout(user_id, condition)
        
        # [수정됨] Firestore Timestamp 객체 직렬화 오류 해결을 위해 default=str 추가
        return https_fn.Response(json.dumps({
            "condition": condition,
            "today_plan": plan
        }, default=str), mimetype='application/json')
        
    except Exception as e:
        return https_fn.Response(json.dumps({"error": str(e)}), status=500)


# ==========================================
# 📌 4. RUNNING SESSION (러닝)
# ==========================================

@https_fn.on_request()
def start_running(req: https_fn.Request) -> https_fn.Response:
    """러닝 시작"""
    try:
        data = req.get_json()
        result = running_service.start_session(data)
        return https_fn.Response(json.dumps(result, default=str), status=201, mimetype='application/json')
    except Exception as e:
        return https_fn.Response(json.dumps({"error": str(e)}), status=400)

@https_fn.on_request()
def complete_running(req: https_fn.Request) -> https_fn.Response:
    """러닝 종료"""
    try:
        data = req.get_json()
        result = running_service.end_session(data)
        return https_fn.Response(json.dumps(result, default=str), mimetype='application/json')
    except Exception as e:
        return https_fn.Response(json.dumps({"error": str(e)}), status=500)

@https_fn.on_request()
def get_session_detail_api(req: https_fn.Request) -> https_fn.Response:
    """러닝 세션 상세 조회"""
    session_id = req.args.get('sessionId')
    if not session_id: return https_fn.Response("Missing sessionId", status=400)
    
    result = running_service.get_session_detail(session_id)
    return https_fn.Response(json.dumps(result, default=str), mimetype='application/json')

@https_fn.on_request()
def get_running_comparison_api(req: https_fn.Request) -> https_fn.Response:
    """실시간 러닝 비교"""
    session_id = req.args.get('sessionId')
    dist_m = req.args.get('distance')
    time_s = req.args.get('time')
    
    if not all([session_id, dist_m, time_s]):
        return https_fn.Response("Missing parameters", status=400)
        
    try:
        result = running_service.get_running_comparison(
            session_id, 
            float(dist_m), 
            int(time_s)
        )
        return https_fn.Response(json.dumps(result), mimetype='application/json')
    except Exception as e:
        return https_fn.Response(json.dumps({"error": str(e)}), status=500)


# ==========================================
# 📌 5. ACTIVE DASHBOARD (활동 기록)
# ==========================================

@https_fn.on_request()
def get_activity_stats(req: https_fn.Request) -> https_fn.Response:
    """활동 탭 메인"""
    user_id = _extract_user_id(req)
    
    # Query Params (year, month)는 GET 요청이므로 args에서 가져옴
    year = req.args.get('year', 2025)
    month = req.args.get('month', 10)

    if not user_id: 
        return https_fn.Response("Missing userId or user_uuid", status=400)

    try:
        result = stats_service.get_dashboard_stats(user_id, int(year), int(month))
        return https_fn.Response(json.dumps(result), mimetype='application/json')
    except Exception as e:
        return https_fn.Response(json.dumps({"error": str(e)}), status=500)


# ==========================================
# 📌 6. CONDITION DASHBOARD (컨디션 상세)
# ==========================================

@https_fn.on_request()
def get_condition_detail(req: https_fn.Request) -> https_fn.Response:
    """컨디션 탭 메인"""
    user_id = _extract_user_id(req)
    if not user_id: return https_fn.Response("Missing userId or user_uuid", status=400)

    try:
        result = condition_service.get_condition_dashboard(user_id)
        return https_fn.Response(json.dumps(result, default=str), mimetype='application/json')
    except Exception as e:
        return https_fn.Response(json.dumps({"error": str(e)}), status=500)


# ==========================================
# 📌 7. FEEDBACK (피드백)
# ==========================================

@https_fn.on_request()
def create_feedback_api(req: https_fn.Request) -> https_fn.Response:
    """피드백 생성"""
    try:
        data = req.get_json()
        
        # result는 {'feedbackId': '...', 'createdAt': datetime(...), ...} 형태의 딕셔너리입니다.
        result = feedback_repository.create_feedback(data)
        
        return https_fn.Response(
            # default=str: datetime 객체를 ISO 포맷 문자열로 자동 변환
            # result 자체가 딕셔너리이므로 그대로 덤프하면 {"feedbackId": "...", ...} 형태로 깔끔하게 나갑니다.
            json.dumps(result, default=str),
            status=201,
            mimetype='application/json'
        )
    except Exception as e:
        # 에러 발생 시 로그 확인을 위해 에러 메시지 반환
        return https_fn.Response(json.dumps({"error": str(e)}), status=400)

@https_fn.on_request()
def get_feedback_api(req: https_fn.Request) -> https_fn.Response:
    """특정 세션의 피드백 조회"""
    session_id = req.args.get('sessionId')
    if not session_id: return https_fn.Response("Missing sessionId", status=400)
    
    result = feedback_repository.get_feedback_by_session(session_id)
    
    # 조회 결과에도 날짜(createdAt)가 포함되므로 default=str 필수
    return https_fn.Response(json.dumps(result, default=str), mimetype='application/json')


# ==========================================
# 📌 8. LEVEL & BADGE (레벨, 배지)
# ==========================================

@https_fn.on_request()
def get_user_level_api(req: https_fn.Request) -> https_fn.Response:
    """레벨 정보 조회"""
    user_id = _extract_user_id(req)
    if not user_id: return https_fn.Response("Missing userId or user_uuid", status=400)
    
    result = goal_level_manager.get_user_level_info(user_id)
    return https_fn.Response(json.dumps(result, default=str), mimetype='application/json')

@https_fn.on_request()
def update_user_level_api(req: https_fn.Request) -> https_fn.Response:
    """레벨 수동 업데이트"""
    if req.method != 'POST': return https_fn.Response("Method not allowed", status=405)
    
    try:
        data = req.get_json()
        result = goal_level_manager.update_level(data.get('userId'), data.get('level'), data.get('exp'))
        return https_fn.Response(json.dumps(result), status=200, mimetype='application/json')
    except Exception as e:
        return https_fn.Response(json.dumps({"error": str(e)}), status=400)

@https_fn.on_request()
def get_upcoming_missions(req: https_fn.Request) -> https_fn.Response:
    """향후 3일간 미션 조회"""
    user_id = _extract_user_id(req)
    if not user_id: return https_fn.Response("Missing userId", status=400)

    try:
        condition = condition_service.analyze_condition(user_id)
        missions = workout_manager.get_three_day_missions(user_id, condition)
        return https_fn.Response(json.dumps(missions), mimetype='application/json')
    except Exception as e:
        return https_fn.Response(json.dumps({"error": str(e)}), status=500)

@https_fn.on_request()
def get_badge_list(req: https_fn.Request) -> https_fn.Response:
    """전체 배지 목록"""
    user_id = _extract_user_id(req)
    if not user_id: return https_fn.Response("Missing userId or user_uuid", status=400)

    result = achievement_checker.get_badge_list_with_status(user_id)
    return https_fn.Response(json.dumps(result), mimetype='application/json')

@https_fn.on_request()
def acquire_badge_api(req: https_fn.Request) -> https_fn.Response:
    """배지 강제 획득"""
    try:
        # silent=True 옵션을 줘서 Content-Type 헤더가 없어도 에러 안 나게 함
        data = req.get_json(silent=True) or {}
        
        # _extract_user_id를 재활용하거나 직접 찾기
        user_id = data.get('userId') or data.get('user_uuid') or req.args.get('userId')
        badge_id = data.get('badgeId') or req.args.get('badgeId')

        if not user_id or not badge_id:
             return https_fn.Response(json.dumps({"error": "Missing userId or badgeId"}), status=400)

        result = achievement_checker.acquire_badge(user_id, badge_id)
        return https_fn.Response(json.dumps(result), status=201, mimetype='application/json')
    except Exception as e:
        return https_fn.Response(json.dumps({"error": str(e)}), status=400)
    
# ==========================================
# 📌 9. HEALTH CONNECT (데이터 동기화)
# ==========================================

@https_fn.on_request()
def sync_health_data_api(req: https_fn.Request) -> https_fn.Response:
    """Health Connect 데이터 동기화"""
    try:
        data = req.get_json()
        user_id = _extract_user_id(req) # ID 추출기 활용
        
        if not user_id:
            return https_fn.Response(json.dumps({"error": "Missing userId or user_uuid"}), status=400)

        user_repository.user_repo.save_daily_health_metric(user_id, data) 
        
        return https_fn.Response(json.dumps({"success": True}), status=200, mimetype='application/json')
    except Exception as e:
        return https_fn.Response(json.dumps({"error": str(e)}), status=500)

# ==========================================
# 📌 10. COURSE (코스 크리에이터)
# ==========================================
# 이 코드를 functions/main.py의 맨 끝에 추가하세요

from business_logic import course_service

@https_fn.on_request()
def register_course_api(req: https_fn.Request) -> https_fn.Response:
    """
    [코스 등록 API]
    POST /register_course_api
    
    Request Body:
    {
        "userId": "user_uuid",
        "gpx_base64": "...base64 encoded GPX file...",
        "name": "한강 야경 코스",
        "description": "잠실대교부터 한남대교까지" (optional)
    }
    
    Response:
    {
        "course_id": "abc123",
        "distance": 8.5,
        "elevation_gain": 45.2,
        "point_count": 856,
        "message": "'한강 야경 코스' 코스가 성공적으로 등록되었습니다."
    }
    """
    if req.method != 'POST':
        return https_fn.Response("Method not allowed", status=405)
    
    try:
        user_id = _extract_user_id(req)
        if not user_id:
            return https_fn.Response(
                json.dumps({"error": "Missing userId"}), 
                status=400, 
                mimetype='application/json'
            )
        
        data = req.get_json()
        result = course_service.register_course(user_id, data)
        
        return https_fn.Response(
            json.dumps(result), 
            status=201, 
            mimetype='application/json'
        )
    except ValueError as e:
        # 유효성 검사 실패
        return https_fn.Response(
            json.dumps({"error": str(e)}), 
            status=400,
            mimetype='application/json'
        )
    except Exception as e:
        # 서버 내부 오류
        return https_fn.Response(
            json.dumps({"error": f"서버 오류: {str(e)}"}), 
            status=500,
            mimetype='application/json'
        )


@https_fn.on_request()
def get_course_list_api(req: https_fn.Request) -> https_fn.Response:
    """
    [코스 목록 조회 API]
    GET /get_course_list_api?filter=popular
    GET /get_course_list_api?filter=my&userId=abc123
    GET /get_course_list_api?filter=nearby&lat=37.5&lng=127.0
    
    Query Parameters:
    - filter: 'popular' (인기순) | 'my' (내 코스) | 'nearby' (내 주변)
    - userId: filter=my일 때 필수
    - lat, lng: filter=nearby일 때 필수
    
    Response:
    [
        {
            "course_id": "abc123",
            "name": "한강 야경 코스",
            "distance": 8.5,
            "elevation_gain": 45.2,
            "like_count": 123,
            "review_count": 45,
            "creator_id": "user_uuid"
        },
        ...
    ]
    """
    try:
        filter_type = req.args.get('filter', 'popular')
        user_id = _extract_user_id(req)
        lat = req.args.get('lat')
        lng = req.args.get('lng')
        
        result = course_service.get_course_list(
            filter_type=filter_type,
            user_id=user_id,
            lat=lat,
            lng=lng
        )
        
        return https_fn.Response(
            json.dumps(result), 
            mimetype='application/json'
        )
    except ValueError as e:
        return https_fn.Response(
            json.dumps({"error": str(e)}), 
            status=400,
            mimetype='application/json'
        )
    except Exception as e:
        return https_fn.Response(
            json.dumps({"error": f"서버 오류: {str(e)}"}), 
            status=500,
            mimetype='application/json'
        )


@https_fn.on_request()
def get_course_detail_api(req: https_fn.Request) -> https_fn.Response:
    """
    [코스 상세 조회 API]
    GET /get_course_detail_api?courseId=abc123
    
    Response:
    {
        "course_id": "abc123",
        "name": "한강 야경 코스",
        "description": "잠실대교부터 한남대교까지",
        "distance": 8.5,
        "elevation_gain": 45.2,
        "path_data": [
            {"lat": 37.5, "lng": 127.0},
            {"lat": 37.51, "lng": 127.01},
            ...
        ],
        "like_count": 123,
        "review_count": 45,
        "reviews": [
            {
                "review_id": "rev123",
                "user_id": "user_abc",
                "rating": 5,
                "comment": "야경이 정말 멋져요!",
                "created_at": "2025-12-01T..."
            },
            ...
        ]
    }
    """
    course_id = req.args.get('courseId')
    
    if not course_id:
        return https_fn.Response(
            json.dumps({"error": "Missing courseId"}), 
            status=400,
            mimetype='application/json'
        )
    
    try:
        result = course_service.get_course_detail(course_id)
        return https_fn.Response(
            json.dumps(result, default=str), 
            mimetype='application/json'
        )
    except ValueError as e:
        return https_fn.Response(
            json.dumps({"error": str(e)}), 
            status=404,
            mimetype='application/json'
        )
    except Exception as e:
        return https_fn.Response(
            json.dumps({"error": f"서버 오류: {str(e)}"}), 
            status=500,
            mimetype='application/json'
        )


@https_fn.on_request()
def add_course_review_api(req: https_fn.Request) -> https_fn.Response:
    """
    [코스 리뷰 추가 API]
    POST /add_course_review_api
    
    Request Body:
    {
        "userId": "user_uuid",
        "courseId": "course_abc",
        "rating": 5,
        "comment": "정말 좋은 코스입니다!"
    }
    
    Response:
    {
        "review_id": "rev123",
        "message": "리뷰가 등록되었습니다."
    }
    """
    if req.method != 'POST':
        return https_fn.Response("Method not allowed", status=405)
    
    try:
        data = req.get_json()
        user_id = _extract_user_id(req)
        course_id = data.get('courseId')
        
        if not user_id or not course_id:
            return https_fn.Response(
                json.dumps({"error": "Missing userId or courseId"}), 
                status=400,
                mimetype='application/json'
            )
        
        result = course_service.add_course_review(course_id, user_id, data)
        
        return https_fn.Response(
            json.dumps(result), 
            status=201, 
            mimetype='application/json'
        )
    except ValueError as e:
        return https_fn.Response(
            json.dumps({"error": str(e)}), 
            status=400,
            mimetype='application/json'
        )
    except Exception as e:
        return https_fn.Response(
            json.dumps({"error": f"서버 오류: {str(e)}"}), 
            status=500,
            mimetype='application/json'
        )


@https_fn.on_request()
def like_course_api(req: https_fn.Request) -> https_fn.Response:
    """
    [코스 좋아요 API]
    POST /like_course_api
    
    Request Body:
    {
        "userId": "user_uuid",
        "courseId": "course_abc",
        "isLike": true  // true: 좋아요, false: 좋아요 취소
    }
    
    Response:
    {
        "success": true,
        "message": "좋아요"
    }
    """
    if req.method != 'POST':
        return https_fn.Response("Method not allowed", status=405)
    
    try:
        data = req.get_json()
        user_id = _extract_user_id(req)
        course_id = data.get('courseId')
        is_like = data.get('isLike', True)
        
        if not user_id or not course_id:
            return https_fn.Response(
                json.dumps({"error": "Missing userId or courseId"}), 
                status=400,
                mimetype='application/json'
            )
        
        result = course_service.like_course(course_id, user_id, is_like)
        
        return https_fn.Response(
            json.dumps(result), 
            mimetype='application/json'
        )
    except Exception as e:
        return https_fn.Response(
            json.dumps({"error": f"서버 오류: {str(e)}"}), 
            status=500,
            mimetype='application/json'
        )