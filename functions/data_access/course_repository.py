from common.db import db
from firebase_admin import firestore, storage
from google.cloud.firestore_v1.base_query import FieldFilter
import base64
import xml.etree.ElementTree as ET
from datetime import datetime
from math import radians, cos

class CourseRepository:
    """
    [러닝 코스 데이터 접근 레이어]
    GPX 파일 처리 및 코스 CRUD 담당
    """
    
    def __init__(self):
        self.course_col = db.collection("running_courses")
        self.review_col = db.collection("course_reviews")
    
    # ==========================================
    # 📁 GPX 파일 처리
    # ==========================================
    
    def _get_bucket(self):
        """Storage 버킷 핸들 반환"""
        return storage.bucket()
    
    def parse_gpx_from_base64(self, base64_string: str):
        """
        Base64 인코딩된 GPX 파일을 파싱하여 경로 데이터 추출
        
        Returns:
            dict: {
                'points': [{'lat': float, 'lng': float}, ...],
                'total_distance': float,
                'elevation_gain': float
            }
        """
        try:
            # Base64 디코딩
            gpx_bytes = base64.b64decode(base64_string)
            gpx_string = gpx_bytes.decode('utf-8')
            
            # XML 파싱
            root = ET.fromstring(gpx_string)
            namespace = {'gpx': 'http://www.topografix.com/GPX/1/1'}
            
            points = []
            elevations = []
            
            # 트랙 포인트 추출
            for trkpt in root.findall('.//gpx:trkpt', namespace):
                lat = float(trkpt.get('lat'))
                lon = float(trkpt.get('lon'))
                points.append({'lat': lat, 'lng': lon})
                
                # 고도 정보 (선택적)
                ele = trkpt.find('gpx:ele', namespace)
                if ele is not None:
                    elevations.append(float(ele.text))
            
            # 거리 계산 (Haversine 공식)
            total_distance = self._calculate_total_distance(points)
            
            # 고도 상승 계산
            elevation_gain = self._calculate_elevation_gain(elevations)
            
            return {
                'points': points,
                'total_distance': round(total_distance, 2),
                'elevation_gain': round(elevation_gain, 1)
            }
            
        except Exception as e:
            raise ValueError(f"GPX 파싱 실패: {str(e)}")
    
    def _calculate_total_distance(self, points):
        """Haversine 공식으로 총 거리 계산 (km)"""
        from math import radians, sin, cos, sqrt, atan2
        
        if len(points) < 2:
            return 0.0
        
        total = 0.0
        R = 6371  # 지구 반지름 (km)
        
        for i in range(len(points) - 1):
            lat1, lon1 = radians(points[i]['lat']), radians(points[i]['lng'])
            lat2, lon2 = radians(points[i+1]['lat']), radians(points[i+1]['lng'])
            
            dlat = lat2 - lat1
            dlon = lon2 - lon1
            
            a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
            c = 2 * atan2(sqrt(a), sqrt(1-a))
            total += R * c
        
        return total
    
    def _calculate_elevation_gain(self, elevations):
        """고도 상승 계산 (m)"""
        if len(elevations) < 2:
            return 0.0
        
        gain = 0.0
        for i in range(len(elevations) - 1):
            diff = elevations[i+1] - elevations[i]
            if diff > 0:
                gain += diff
        
        return gain
    
    def upload_gpx_to_storage(self, user_id, gpx_bytes: bytes, course_name: str):
        """
        GPX 파일을 Cloud Storage에 업로드
        
        Returns:
            str: Storage 경로
        """
        bucket = self._get_bucket()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_name = f"{course_name}_{timestamp}.gpx"
        blob_path = f"running_courses/{user_id}/{safe_name}"
        
        blob = bucket.blob(blob_path)
        blob.upload_from_string(gpx_bytes, content_type="application/gpx+xml")
        
        return blob_path
    
    # ==========================================
    # 📝 코스 CRUD
    # ==========================================
    
    def create_course(self, user_id, course_data):
        """
        코스 생성 (SDS 3.5.2 참조)
        
        Args:
            course_data: {
                'name': str,
                'description': str,
                'distance': float,
                'path_data': list,  # [{'lat': float, 'lng': float}, ...]
                'gpx_storage_path': str,
                'elevation_gain': float,
                'avg_pace': float (optional)
            }
        """
        data = {
            "user_id": user_id,
            "name": course_data.get('name'),
            "description": course_data.get('description', ''),
            "distance": course_data.get('distance'),
            "path_data": course_data.get('path_data'),
            "gpx_storage_path": course_data.get('gpx_storage_path'),
            "elevation_gain": course_data.get('elevation_gain', 0),
            "avg_pace": course_data.get('avg_pace'),
            "like_count": 0,
            "review_count": 0,
            "created_at": firestore.SERVER_TIMESTAMP,
            "updated_at": firestore.SERVER_TIMESTAMP
        }
        
        # None 값 제거
        data = {k: v for k, v in data.items() if v is not None}
        
        update_time, doc_ref = self.course_col.add(data)
        return doc_ref.id
    
    def get_course_detail(self, course_id):
        """코스 상세 조회"""
        doc = self.course_col.document(course_id).get()
        if doc.exists:
            data = doc.to_dict()
            data['course_id'] = doc.id
            return data
        return None
    
    def get_all_courses(self, limit=50):
        """전체 코스 목록 (인기순)"""
        docs = (self.course_col
                .order_by("like_count", direction=firestore.Query.DESCENDING)
                .limit(limit)
                .stream())
        
        return [{**doc.to_dict(), "course_id": doc.id} for doc in docs]
    
    def get_courses_by_user(self, user_id):
        """사용자별 코스 목록"""
        docs = (self.course_col
                .where(filter=FieldFilter("user_id", "==", user_id))
                .order_by("created_at", direction=firestore.Query.DESCENDING)
                .stream())
        
        return [{**doc.to_dict(), "course_id": doc.id} for doc in docs]
    
    def get_nearby_courses(self, lat, lng, radius_km=5):
        """
        위치 기반 코스 검색 (간이 버전)
        실제 구현 시 Geohash 인덱싱 권장
        """
        # 간단한 bounding box 계산 (위도/경도 1도 ≈ 111km)
        lat_delta = radius_km / 111.0
        lng_delta = radius_km / (111.0 * cos(radians(lat)))
        
        docs = self.course_col.stream()
        nearby = []
        
        for doc in docs:
            data = doc.to_dict()
            path = data.get('path_data', [])
            
            if not path:
                continue
            
            # 코스 시작점 기준 거리 체크
            start = path[0]
            if (abs(start['lat'] - lat) < lat_delta and 
                abs(start['lng'] - lng) < lng_delta):
                nearby.append({**data, "course_id": doc.id})
        
        return nearby
    
    # ==========================================
    # 💬 리뷰 관리
    # ==========================================
    
    def add_review(self, course_id, user_id, review_data):
        """
        코스 리뷰 추가
        
        Args:
            review_data: {
                'rating': int (1-5),
                'comment': str
            }
        """
        data = {
            "course_id": course_id,
            "user_id": user_id,
            "rating": review_data.get('rating'),
            "comment": review_data.get('comment', ''),
            "created_at": firestore.SERVER_TIMESTAMP
        }
        
        update_time, doc_ref = self.review_col.add(data)
        
        # 코스의 리뷰 카운트 증가
        self.course_col.document(course_id).update({
            "review_count": firestore.Increment(1)
        })
        
        return doc_ref.id
    
    def get_course_reviews(self, course_id, limit=20):
        """코스 리뷰 목록 조회"""
        docs = (self.review_col
                .where(filter=FieldFilter("course_id", "==", course_id))
                .order_by("created_at", direction=firestore.Query.DESCENDING)
                .limit(limit)
                .stream())
        
        return [{**doc.to_dict(), "review_id": doc.id} for doc in docs]
    
    def toggle_like(self, course_id, user_id, is_like: bool):
        """좋아요 토글 (간이 구현)"""
        increment = 1 if is_like else -1
        self.course_col.document(course_id).update({
            "like_count": firestore.Increment(increment)
        })

# 전역 인스턴스
course_repo = CourseRepository()