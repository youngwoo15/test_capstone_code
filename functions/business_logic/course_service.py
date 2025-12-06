from data_access.course_repository import course_repo
import base64

# ==========================================
# 📍 코스 등록 (SDS 3.5.2 참조)
# ==========================================

def register_course(user_id, request_data):
    """
    [코스 등록] GPX 파일을 파싱하고 코스 정보를 저장합니다.
    
    Args:
        request_data: {
            'gpx_base64': str,  # Base64 인코딩된 GPX 파일
            'name': str,
            'description': str (optional)
        }
    
    Returns:
        dict: {
            'course_id': str,
            'distance': float,
            'elevation_gain': float,
            'message': str
        }
    """
    gpx_base64 = request_data.get('gpx_base64')
    course_name = request_data.get('name')
    description = request_data.get('description', '')
    
    # 1. 필수 입력 검증
    if not gpx_base64:
        raise ValueError("GPX 파일 데이터가 누락되었습니다.")
    
    if not course_name:
        raise ValueError("코스 이름을 입력해주세요.")
    
    # 2. GPX 파일 파싱 (경로 데이터 추출)
    try:
        parsed_data = course_repo.parse_gpx_from_base64(gpx_base64)
    except Exception as e:
        raise ValueError(f"GPX 파일 처리 실패: {str(e)}")
    
    # 3. 원본 GPX 파일을 Storage에 업로드 (백업용)
    gpx_bytes = base64.b64decode(gpx_base64)
    storage_path = course_repo.upload_gpx_to_storage(user_id, gpx_bytes, course_name)
    
    # 4. 코스 데이터 구성
    course_data = {
        'name': course_name,
        'description': description,
        'distance': parsed_data['total_distance'],
        'path_data': parsed_data['points'],
        'gpx_storage_path': storage_path,
        'elevation_gain': parsed_data['elevation_gain']
    }
    
    # 5. DB 저장
    course_id = course_repo.create_course(user_id, course_data)
    
    return {
        'course_id': course_id,
        'distance': parsed_data['total_distance'],
        'elevation_gain': parsed_data['elevation_gain'],
        'point_count': len(parsed_data['points']),
        'message': f"'{course_name}' 코스가 성공적으로 등록되었습니다."
    }

# ==========================================
# 🔍 코스 조회 (SDS 3.5.2 참조)
# ==========================================

def get_course_list(filter_type='popular', user_id=None, lat=None, lng=None):
    """
    [코스 목록 조회]
    
    Args:
        filter_type: 'popular' | 'my' | 'nearby'
        user_id: 내 코스 조회 시 필요
        lat, lng: 위치 기반 조회 시 필요
    """
    if filter_type == 'my':
        if not user_id:
            raise ValueError("사용자 ID가 필요합니다.")
        courses = course_repo.get_courses_by_user(user_id)
        
    elif filter_type == 'nearby':
        if not lat or not lng:
            raise ValueError("위치 정보가 필요합니다.")
        courses = course_repo.get_nearby_courses(float(lat), float(lng))
        
    else:  # popular
        courses = course_repo.get_all_courses()
    
    # 응답 포맷팅
    return [{
        'course_id': c['course_id'],
        'name': c.get('name'),
        'distance': c.get('distance'),
        'elevation_gain': c.get('elevation_gain', 0),
        'like_count': c.get('like_count', 0),
        'review_count': c.get('review_count', 0),
        'creator_id': c.get('user_id')
    } for c in courses]

def get_course_detail(course_id):
    """
    [코스 상세 조회]
    경로 데이터와 리뷰까지 포함하여 반환
    """
    course = course_repo.get_course_detail(course_id)
    
    if not course:
        raise ValueError("코스를 찾을 수 없습니다.")
    
    # 리뷰 조회
    reviews = course_repo.get_course_reviews(course_id, limit=10)
    
    return {
        'course_id': course_id,
        'name': course.get('name'),
        'description': course.get('description'),
        'distance': course.get('distance'),
        'elevation_gain': course.get('elevation_gain'),
        'path_data': course.get('path_data'),  # 지도에 그릴 좌표 배열
        'like_count': course.get('like_count', 0),
        'review_count': course.get('review_count', 0),
        'reviews': reviews
    }

# ==========================================
# 💬 리뷰 관리
# ==========================================

def add_course_review(course_id, user_id, review_data):
    """
    [리뷰 추가]
    
    Args:
        review_data: {
            'rating': int (1-5),
            'comment': str
        }
    """
    rating = review_data.get('rating')
    
    if not rating or rating < 1 or rating > 5:
        raise ValueError("평점은 1~5 사이여야 합니다.")
    
    review_id = course_repo.add_review(course_id, user_id, review_data)
    
    return {
        'review_id': review_id,
        'message': '리뷰가 등록되었습니다.'
    }

def like_course(course_id, user_id, is_like=True):
    """[좋아요/취소]"""
    course_repo.toggle_like(course_id, user_id, is_like)
    
    return {
        'success': True,
        'message': '좋아요' if is_like else '좋아요 취소'
    }
    