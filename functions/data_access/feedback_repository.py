import firebase_admin
from firebase_admin import firestore
from datetime import datetime

# 앱이 초기화되지 않았을 경우 초기화 (방어 코드)
if not firebase_admin._apps:
    firebase_admin.initialize_app()

class FeedbackRepository:
    def __init__(self):
        self.db = firestore.client()
        self.collection = self.db.collection('feedback')
        self.injury_stats_col = self.db.collection('injuryStats')

    def _serialize(self, value):
        """Firestore에서 사용하는 datetime 등을 JSON 직렬화 가능한 값으로 변환한다."""
        if isinstance(value, datetime):
            return value.isoformat()
        if isinstance(value, dict):
            return {k: self._serialize(v) for k, v in value.items()}
        if isinstance(value, list):
            return [self._serialize(v) for v in value]
        return value

    def create_feedback(self, feedback_data):
        """
        피드백 데이터를 생성하고 저장합니다.
        """
        # 타임스탬프가 없으면 추가
        if 'createdAt' not in feedback_data:
            feedback_data['createdAt'] = datetime.utcnow()
        
        # Firestore에 저장
        # add()는 (update_time, document_reference) 튜플을 반환합니다.
        update_time, doc_ref = self.collection.add(feedback_data)
        
        return self._serialize({**feedback_data, "feedbackId": doc_ref.id})        

    def get_feedback_by_session(self, session_id):
        """
        세션 ID(sessionId)를 기준으로 피드백을 조회합니다.
        """
        # sessionId 필드가 일치하는 문서 검색
        docs = self.collection.where('sessionId', '==', session_id).limit(1).stream()
        
        for doc in docs:
            return self._serialize({**doc.to_dict(), "feedbackId": doc.id})
        return None

    def get_feedback_detail(self, feedback_id):
        """
        피드백 ID(Document ID)로 상세 정보를 조회합니다.
        """
        doc = self.collection.document(feedback_id).get()
        if doc.exists:
            return self._serialize({**doc.to_dict(), "feedbackId": doc.id})
        return None
 
     # ==========================================
     # 🚑 Injury Stats (부상 통계 데이터)
     # ==========================================
 
    def get_user_injury_stats(self, user_id):
        """
        [컨디션 분석용] 사용자의 부상 통계 데이터를 조회합니다.
        
        Note:
            이 함수는 'feedback' 컬렉션을 일일이 뒤져서 계산하지 않고,
            미리 계산되어 'injuryStats' 컬렉션에 저장된 결과값만 빠르게 가져옵니다.
            (CQRS 패턴: 명령과 조회의 분리 - 읽기 성능 최적화)
            
        Returns:
            dict: { 'knee': 5, 'ankle': 2, ... } 형태의 통계 데이터
        """
        doc = self.injury_stats_col.document(user_id).get()
        return self._serialize(doc.to_dict()) if doc.exists else None
 
# 전역 인스턴스 생성 (싱글톤처럼 사용)
feedback_repo = FeedbackRepository()

# --------------------------------------------------
# 모듈 레벨 헬퍼 함수
# (다른 모듈에서 feedback_repository.create_feedback 형태로 사용 가능하도록 래핑)
# --------------------------------------------------

def create_feedback(feedback_data):
    """모듈에서 직접 호출 시 내부 전역 인스턴스를 통해 피드백 생성"""
    return feedback_repo.create_feedback(feedback_data)


def get_feedback_by_session(session_id):
    """모듈에서 직접 호출 시 내부 전역 인스턴스를 통해 세션별 피드백 조회"""
    return feedback_repo.get_feedback_by_session(session_id)


def get_feedback_detail(feedback_id):
    """모듈에서 직접 호출 시 내부 전역 인스턴스를 통해 피드백 상세 조회"""
    return feedback_repo.get_feedback_detail(feedback_id)


def get_user_injury_stats(user_id):
    """모듈에서 직접 호출 시 내부 전역 인스턴스를 통해 부상 통계 조회"""
    return feedback_repo.get_user_injury_stats(user_id)