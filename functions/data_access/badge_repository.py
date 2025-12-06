from common.db import db
from firebase_admin import firestore
from google.cloud.firestore_v1.base_query import FieldFilter

class BadgeRepository:
    """
    [배지 데이터 저장소]
    배지 도감(Badges) 정보와 사용자별 획득 배지(User Badges) 정보를 관리합니다.
    
    - Collection 구조:
      1. 'badges': 배지 메타데이터 (이름, 설명, 이미지 등) - 정적 데이터
      2. 'user_badges': 사용자가 획득한 배지 기록 (누가, 언제, 어떤 배지를) - 동적 데이터
    """

    def __init__(self):
        # SDS 2.3.12 BADGE, 2.3.13 USER_BADGE 매핑
        self.badge_col = db.collection("badges")
        self.user_badge_col = db.collection("user_badges")

    # ==========================================
    # 🏅 Badge Metadata (배지 정보 조회)
    # ==========================================
    
    def get_all_badges(self):
        """
        [도감 조회] 전체 배지 목록을 조회합니다.
        
        Returns:
            list: 배지 메타데이터 리스트 (문서 ID를 'badge_id' 필드로 포함)
        """
        docs = self.badge_col.stream()
        return [{**doc.to_dict(), "badge_id": doc.id} for doc in docs]

    def get_badge_detail(self, badge_id):
        """
        [상세 조회] 특정 배지의 상세 정보를 조회합니다.
        """
        doc = self.badge_col.document(str(badge_id)).get()
        return doc.to_dict() if doc.exists else None

    # ==========================================
    # 👤 User Badges (사용자 획득 배지)
    # ==========================================

    def get_user_earned_badge_map(self, user_id):
        """
        [목록 조회용] 사용자가 획득한 배지 정보를 {badge_id: acquired_at} 형태의 딕셔너리로 반환합니다.
        
        용도:
            프론트엔드 배지 목록 화면에서 '획득 여부'와 '획득 날짜'를 표시하기 위해 사용됩니다.
            
        Returns:
            dict: { "FIRST_RUN": "2025-10-01", "10KM_RUNNER": "2025-10-15", ... }
        """
        docs = (self.user_badge_col
                .where(filter=FieldFilter("user_id", "==", user_id))
                .stream())
        
        earned_map = {}
        for doc in docs:
            data = doc.to_dict()
            
            # Timestamp를 문자열(YYYY-MM-DD)로 변환해서 저장
            acquired_at = data.get("acquired_at")
            if acquired_at:
                # datetime 객체인지 확인 후 변환
                if hasattr(acquired_at, 'strftime'):
                    date_str = acquired_at.strftime("%Y-%m-%d")
                else:
                    date_str = str(acquired_at)[:10] # 문자열일 경우 앞 10자리만
            else:
                date_str = ""
            
            earned_map[data.get("badge_id")] = date_str
            
        return earned_map

    def get_user_earned_badge_ids(self, user_id):
        """
        [중복 체크용] 사용자가 획득한 배지의 ID 목록만 리스트로 반환합니다.
        
        용도:
            러닝 종료 후 배지 지급 로직(check_achievements)에서
            이미 획득한 배지를 중복 지급하지 않도록 검사할 때 사용됩니다.
            
        Returns:
            list: ["FIRST_RUN", "10KM_RUNNER", ...]
        """
        docs = (self.user_badge_col
                .where(filter=FieldFilter("user_id", "==", user_id))
                .stream())
        
        # badge_id 필드만 추출하여 리스트 생성
        return [doc.to_dict().get("badge_id") for doc in docs if doc.to_dict().get("badge_id")]

    def add_user_badge(self, user_id, badge_id):
        """
        [배지 지급] 사용자에게 새로운 배지를 지급하고 저장합니다.
        
        특징:
            문서 ID를 '{user_id}_{badge_id}' 형태의 복합키로 설정하여,
            동일한 배지가 중복으로 저장되는 것을 DB 레벨에서 방지합니다.
        """
        doc_id = f"{user_id}_{badge_id}"
        
        data = {
            "user_id": user_id,
            "badge_id": badge_id,
            "acquired_at": firestore.SERVER_TIMESTAMP
        }
        
        # set()을 사용하여 기존 데이터가 있으면 덮어쓰고(업데이트), 없으면 생성합니다.
        self.user_badge_col.document(doc_id).set(data)

# 전역 인스턴스 생성
badge_repo = BadgeRepository()