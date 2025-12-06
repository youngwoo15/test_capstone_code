import uuid
from firebase_admin import auth
from data_access.user_repository import user_repo

# ==========================================
# 🚀 회원가입 로직
# ==========================================

def signup(data):
    """
    [회원가입 처리]
    사용자의 입력 정보를 받아 유효성을 검사하고,
    Firebase Authentication 계정 생성 및 Firestore DB 초기 세팅을 수행합니다.

    Args:
        data (dict): { "email": "...", "password": "...", "username": "..." }

    Returns:
        dict: 가입된 사용자의 기본 정보 및 성공 메시지
    
    Raises:
        ValueError: 입력값이 없거나 중복된 정보일 경우
        Exception: Firebase Auth 생성 중 에러 발생 시
    """
    email = data.get("email")
    password = data.get("password")
    username = data.get("username")

    # 1. 필수 입력값 검증
    if not all([email, password, username]):
        raise ValueError("이메일, 비밀번호, 닉네임은 필수 입력 항목입니다.")

    # 2. 중복 체크 (DB 조회)
    # 이미 가입된 이메일이나 닉네임인지 Repository를 통해 확인합니다.
    if user_repo.check_email_exists(email):
        raise ValueError("이미 존재하는 이메일입니다.")
    
    if user_repo.check_username_exists(username):
        raise ValueError("이미 사용 중인 닉네임입니다.")

    # 3. Firebase Auth 계정 생성 (클라우드 인증)
    # 실제 로그인을 담당하는 Firebase Authentication 시스템에 계정을 만듭니다.
    try:
        auth_user = auth.create_user(
            email=email,
            password=password,
            display_name=username
        )
    except Exception as e:
        # Auth 생성 실패 시(비밀번호가 너무 짧거나 형식이 안 맞을 때 등) 에러 반환
        raise Exception(f"Firebase Auth Error: {str(e)}")

    # 4. Firestore DB 초기 데이터 준비
    # DB에 저장할 고유 ID(UUID) 생성
    user_uuid = str(uuid.uuid4())
    
    # (A) Users 컬렉션: 기본 계정 정보
    user_data = {
        "user_uuid": user_uuid,
        "email": email,
        "username": username,
        "password": password, # [주의] 실제 서비스에서는 비밀번호를 암호화(Hash)하거나 저장하지 말아야 합니다.
        "auth_uid": auth_user.uid # Firebase Auth와 매핑하기 위한 UID
    }
    
    # (B) Profiles 컬렉션: 신체 정보 및 러닝 성향 (초기값 비워둠)
    profile_data = {
        "height": None,
        "weight": None,
        "runningPurpose": [],     # 예: ['DIET', 'MARATHON']
        "runningExperience": None # 예: 'BEGINNER'
    }
    
    # (C) LevelSystems 컬렉션: 게임요소 데이터 (1레벨 시작)
    level_data = {
        "level": 1,
        "exp": 0,
        "currentPlanId": None # 현재 진행 중인 트레이닝 계획 없음
    }

    # 5. DB 저장 실행 (Atomic Transaction)
    # Repository의 create_new_user 함수는 Batch Write를 사용하여
    # 위 3가지 데이터가 모두 성공적으로 저장되거나, 실패 시 모두 취소됨을 보장합니다.
    user_repo.create_new_user(user_uuid, user_data, profile_data, level_data)

    return {
        "user_uuid": user_uuid,
        "email": email,
        "username": username,
        "message": "회원가입이 성공적으로 완료되었습니다."
    }

# ==========================================
# 🔑 로그인 로직
# ==========================================

def login_user(data):
    """
    [로그인 처리 - 백엔드 검증 방식]
    이메일과 비밀번호를 받아 DB 정보와 대조합니다.
    
    Note:
        일반적인 Firebase 앱은 프론트엔드(Client SDK)에서 로그인을 수행하고,
        백엔드는 ID Token만 검증하는 것이 보안상 권장됩니다.
        현재 방식은 학습/테스트 목적의 백엔드 직접 구현 방식입니다.
    """
    email = data.get("email")
    password = data.get("password")

    if not email or not password:
        raise ValueError("이메일과 비밀번호를 입력해주세요.")

    # 1. 이메일로 사용자 정보 조회
    user = user_repo.find_user_by_email(email)
    
    if not user:
        raise ValueError("가입되지 않은 이메일입니다.")
    
    # 2. 비밀번호 검증 (단순 문자열 비교)
    if user.get("password") != password:
        raise ValueError("비밀번호가 일치하지 않습니다.")

    return {
        "user_uuid": user.get("user_uuid"),
        "username": user.get("username"),
        "message": "로그인 성공"
    }

# ==========================================
# 🔍 중복 확인 유틸리티
# ==========================================

def check_email_exists(email):
    """[API] 이메일 중복 확인 (회원가입 화면에서 실시간 체크용)"""
    exists = user_repo.check_email_exists(email)
    return {"exists": exists, "available": not exists}

def check_username_exists(username):
    """[API] 닉네임 중복 확인 (회원가입 화면에서 실시간 체크용)"""
    exists = user_repo.check_username_exists(username)
    return {"exists": exists, "available": not exists}