from common.db import db
from firebase_admin import firestore
from google.cloud.firestore_v1.base_query import FieldFilter

class WorkoutRepository:
    """
    [운동 데이터 저장소]
    러닝 기록(Session), 일일 트레이닝 계획(Plan), 러닝 코스(Course)에 대한
    CRUD(생성/조회/수정) 작업을 전담합니다.
    """

    def __init__(self):
        # 1. daily_workouts: 매일 생성되는 개인별 트레이닝 미션
        self.daily_workout_col = db.collection("daily_workouts")
        # 2. running_sessions: 실제 수행한 러닝 기록 (GPS, 심박수 등 포함)
        self.running_session_col = db.collection("running_sessions")
        # 3. running_courses: 추천 러닝 코스 데이터
        self.course_col = db.collection("running_courses")

    # ==========================================
    # 🏃 Running Session (러닝 기록 관리)
    # ==========================================
    
    def create_running_session(self, session_data):
        """
        [러닝 시작] 새로운 러닝 세션 문서를 생성합니다.
        
        Args:
            session_data (dict): 초기 세션 정보 (userId, status='running' 등)
        Returns:
            str: 생성된 세션의 Document ID
        """
        # 자동 ID 생성 (충돌 방지)
        new_ref = self.running_session_col.document()
        
        # 서버 시간 기록
        session_data['created_at'] = firestore.SERVER_TIMESTAMP
        new_ref.set(session_data)
        
        return new_ref.id

    def update_running_session(self, session_id, update_data):
        """
        [러닝 종료/갱신] 진행 중인 세션 정보를 업데이트합니다.
        
        Args:
            session_id (str): 대상 세션 ID
            update_data (dict): 업데이트할 필드 (거리, 시간, 상태='finished' 등)
        """
        update_data['updated_at'] = firestore.SERVER_TIMESTAMP
        self.running_session_col.document(session_id).update(update_data)

    def get_session(self, session_id):
        """
        [상세 조회] 특정 세션의 상세 정보를 가져옵니다.
        """
        doc = self.running_session_col.document(session_id).get()
        return doc.to_dict() if doc.exists else None

    def get_recent_sessions(self, user_id, limit=5):
        """
        [홈/활동 탭] 사용자의 최근 '완료된' 러닝 기록을 조회합니다.
        
        Args:
            limit (int): 가져올 개수 (기본 5개)
        Returns:
            list: 최신순으로 정렬된 세션 리스트 (ID 포함)
        """
        docs = (self.running_session_col
                .where(filter=FieldFilter("userId", "==", user_id))
                .where(filter=FieldFilter("status", "==", "finished")) # 완료된 것만 조회
                .order_by("startTime", direction=firestore.Query.DESCENDING)
                .limit(limit)
                .stream())
        
        # 문서 ID를 데이터에 포함시켜 반환
        return [{**doc.to_dict(), "sessionId": doc.id} for doc in docs]

    def get_sessions_by_date_range(self, user_id, start_date, end_date):
        """
        [통계 분석용] 특정 기간(월간/연간) 내의 모든 완료된 러닝을 조회합니다.
        
        Args:
            start_date (str): 조회 시작일 (ISO format string, ex: '2025-10-01')
            end_date (str): 조회 종료일 (ISO format string)
        """
        docs = (self.running_session_col
                .where(filter=FieldFilter("userId", "==", user_id))
                .where(filter=FieldFilter("startTime", ">=", start_date))
                .where(filter=FieldFilter("startTime", "<", end_date))
                .where(filter=FieldFilter("status", "==", "finished"))
                .order_by("startTime", direction=firestore.Query.ASCENDING)
                .stream())
        
        return [doc.to_dict() for doc in docs]

    # ==========================================
    # 📅 Daily Workout (트레이닝 계획 관리)
    # ==========================================

    def save_daily_plan(self, user_id, date_str, plan_data):
        """
        [오늘의 플랜 생성]
        문서 ID를 '{날짜}_{유저ID}' 형식으로 지정하여,
        같은 날 중복 플랜이 생성되는 것을 방지합니다. (Idempotency)
        """
        doc_id = f"{date_str}_{user_id}"
        # Firestore에 저장할 때는 서버 타임스탬프를 추가하되,
        # 호출자가 전달한 원본 plan_data 객체는 변형하지 않는다.
        # (plan_data는 API 응답으로 바로 사용되므로 Sentinel이 섞이면 직렬화 오류 발생)
        data_to_save = {**plan_data, "created_at": firestore.SERVER_TIMESTAMP}

        # merge=True: 이미 존재하면 덮어쓰고, 없으면 생성
        self.daily_workout_col.document(doc_id).set(data_to_save, merge=True)

    def get_daily_plan(self, user_id, date_str):
        """특정 날짜의 트레이닝 계획을 조회합니다."""
        doc_id = f"{date_str}_{user_id}"
        doc = self.daily_workout_col.document(doc_id).get()
        return doc.to_dict() if doc.exists else None

    def complete_daily_plan(self, user_id, date_str):
        """
        [미션 달성] 해당 날짜의 계획을 '완료(is_completed=True)' 상태로 변경합니다.
        러닝이 종료되고 목표를 달성했을 때 호출됩니다.
        """
        doc_id = f"{date_str}_{user_id}"
        self.daily_workout_col.document(doc_id).update({
            "is_completed": True,
            "completed_at": firestore.SERVER_TIMESTAMP
        })

    # ==========================================
    # 🗺️ Running Course (코스 관리 - 추가됨)
    # ==========================================

    def create_course(self, user_id, course_data):
        """[코스 생성] 사용자가 나만의 코스를 등록합니다."""
        data = {
            "user_id": user_id,
            "name": course_data.get('name'),
            "description": course_data.get('description'),
            "distance": course_data.get('distance'),
            "path_data": course_data.get('path_data'), # 지도 경로 (JSON 등)
            "created_at": firestore.SERVER_TIMESTAMP
        }
        ref = self.course_col.add(data) # add()는 (time, doc_ref) 튜플 반환
        return ref[1].id

    def get_all_courses(self):
        """등록된 전체 코스 목록을 조회합니다."""
        docs = self.course_col.stream()
        return [{**doc.to_dict(), "course_id": doc.id} for doc in docs]

workout_repo = WorkoutRepository()