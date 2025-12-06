from datetime import datetime, timedelta
from firebase_admin import firestore  # ★ 필수 추가: SERVER_TIMESTAMP 사용을 위해 필요
from common.db import db
from google.cloud.firestore_v1.base_query import FieldFilter

class UserRepository:
    def __init__(self):
        """
        User Repository 초기화
        기본적으로 'users' 컬렉션을 바라보지만, 메서드에 따라 profiles, levelSystems 등에도 접근합니다.
        """
        self.db = db
        self.collection = db.collection('users')

    # ==========================================
    # 🔐 Auth & Account Initialization (인증 및 계정 생성)
    # ==========================================

    def create_new_user(self, user_id, user_data, profile_data, level_data):
        """
        [회원가입] 유저 초기 데이터를 3개의 컬렉션에 원자적(Atomic)으로 생성합니다.
        
        Args:
            user_id (str): 생성할 유저의 UUID
            user_data (dict): 'users' 컬렉션에 들어갈 기본 계정 정보
            profile_data (dict): 'profiles' 컬렉션에 들어갈 신체/목적 정보
            level_data (dict): 'levelSystems' 컬렉션에 들어갈 초기 레벨 정보
            
        Note:
            Batch Write를 사용하여 셋 중 하나라도 실패하면 모두 롤백됩니다.
        """
        batch = self.db.batch()
        
        # 1. 문서 참조 생성
        user_ref = self.collection.document(user_id)
        profile_ref = self.db.collection("profiles").document(user_id)
        level_ref = self.db.collection("levelSystems").document(user_id)
        
        # 2. 데이터 세팅 (서버 시간 추가)
        batch.set(user_ref, {**user_data, "createdAt": firestore.SERVER_TIMESTAMP})
        batch.set(profile_ref, {**profile_data, "updatedAt": firestore.SERVER_TIMESTAMP})
        batch.set(level_ref, {**level_data, "createdAt": firestore.SERVER_TIMESTAMP})
        
        # 3. 일괄 저장 실행
        batch.commit()

    def find_user_by_email(self, email):
        """
        [로그인] 이메일로 유저 문서를 검색합니다.
        
        Returns:
            dict: 유저 데이터 (user_uuid 포함) 또는 None
        """
        # FieldFilter를 사용하여 명시적으로 필터링
        docs = self.collection.where(filter=FieldFilter("email", "==", email)).limit(1).stream()
        
        for doc in docs:
            data = doc.to_dict()
            data["user_uuid"] = doc.id  # 문서 ID를 user_uuid로 주입
            return data
        return None

    def check_email_exists(self, email):
        """[중복체크] 이메일이 이미 존재하는지 확인 (True/False)"""
        docs = self.collection.where(filter=FieldFilter("email", "==", email)).limit(1).get()
        return len(docs) > 0

    def check_username_exists(self, username):
        """[중복체크] 닉네임이 이미 존재하는지 확인 (True/False)"""
        docs = self.collection.where(filter=FieldFilter("username", "==", username)).limit(1).get()
        return len(docs) > 0

    # ==========================================
    # 👤 Profile & User Info (프로필 관리)
    # ==========================================

    def get_detailed_profile(self, user_id):
        """
        'profiles' 컬렉션 조회 (신체 정보, 러닝 목적 등)
        """
        doc = self.db.collection("profiles").document(user_id).get()
        return doc.to_dict() if doc.exists else None

    def update_detailed_profile(self, user_id, data):
        """
        'profiles' 컬렉션 업데이트
        Args:
            data (dict): 업데이트할 필드 (예: {'height': 180, 'weight': 75})
        """
        # [수정] 원본 data를 오염시키지 않기 위해 복사본(.copy()) 사용
        update_payload = data.copy()
        update_payload["updatedAt"] = firestore.SERVER_TIMESTAMP
        
        self.db.collection("profiles").document(user_id).set(update_payload, merge=True)

    def get_user_profile(self, user_id):
        """
        'users' 컬렉션 조회 (기본 계정 정보)
        주의: 레벨 정보는 'levelSystems' 컬렉션에 있을 수 있으니 확인 필요
        """
        doc = self.collection.document(user_id).get()
        if doc.exists:
            return doc.to_dict()
        return None

    def update_user_profile(self, user_id, update_data):
        """
        'users' 컬렉션 정보 업데이트 (부분 수정)
        """
        self.collection.document(user_id).set(update_data, merge=True)

    # ==========================================
    # 🏥 Health & Condition (건강 데이터)
    # ==========================================

    def save_daily_health_metric(self, user_id, metric_data):
        """
        [Health Connect 동기화] 프론트엔드에서 보낸 건강 데이터를 저장합니다.
        문서 ID는 'YYYY-MM-DD' 날짜 형식을 사용합니다.
        """
        # 데이터에 날짜가 없으면 오늘 날짜 사용 (방어 로직)
        date_str = metric_data.get('date')
        if not date_str:
            date_str = datetime.now().strftime('%Y-%m-%d')
            metric_data['date'] = date_str
            
        self.collection.document(user_id)\
            .collection('health_metrics').document(date_str)\
            .set(metric_data, merge=True)
        
    def get_latest_health_metric(self, user_id):
        """
        오늘 날짜(YYYY-MM-DD)의 'health_metrics' 하위 컬렉션 데이터 조회
        """
        today_str = datetime.now().strftime('%Y-%m-%d')
        doc = self.collection.document(user_id)\
            .collection('health_metrics').document(today_str).get()
        return doc.to_dict() if doc.exists else None

    def get_recent_metrics(self, user_id, days=30):
        """
        [대시보드용] 최근 N일간의 컨디션 분석 기록('condition_history') 조회
        그래프를 그리기 위해 날짜순으로 정렬하여 반환
        """
        today_str = datetime.now().strftime('%Y-%m-%d')
        start_date_str = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')

        docs = self.collection.document(user_id)\
            .collection('condition_history')\
            .where(filter=FieldFilter('date', '>=', start_date_str))\
            .where(filter=FieldFilter('date', '<=', today_str))\
            .order_by('date')\
            .stream()

        return [doc.to_dict() for doc in docs]

    def save_condition_log(self, log_data):
        """
        [분석 결과 저장] 컨디션 분석 결과를 'condition_history' 하위 컬렉션에 저장
        문서 ID는 날짜(YYYY-MM-DD)를 사용하여 하루에 하나의 기록만 유지
        """
        # 날짜 객체를 문자열로 변환 (이미 문자열이면 그대로 사용)
        date_str = log_data['date'].strftime('%Y-%m-%d') if hasattr(log_data['date'], 'strftime') else log_data['date']
        
        self.collection.document(log_data['user_id'])\
            .collection('condition_history').document(date_str)\
            .set(log_data, merge=True)

# 전역 인스턴스 생성
user_repo = UserRepository()