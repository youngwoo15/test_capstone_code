from data_access.user_repository import user_repo

# ==========================================
# 📋 프로필 조회 로직 (Aggregation)
# ==========================================

def get_profile(user_id):
    """
    [기능] 사용자의 전체 프로필 정보를 조회합니다.
    
    설명:
        Firestore의 'users' 컬렉션(기본 계정 정보)과 
        'profiles' 컬렉션(신체 정보, 러닝 성향)을 각각 조회하여
        하나의 딕셔너리로 합쳐서 반환합니다.
        
    Args:
        user_id (str): 사용자 UUID
        
    Returns:
        dict: 합쳐진 사용자 정보 (비밀번호 제외)
        
    Raises:
        ValueError: 해당 user_id가 DB에 존재하지 않을 경우
    """
    # 1. 기본 계정 정보 조회 (이메일, 닉네임, 가입일 등)
    user_doc = user_repo.get_user_profile(user_id)
    
    # 2. 상세 프로필 정보 조회 (키, 몸무게, 러닝 목적 등)
    # (프로필 데이터가 없을 수도 있으므로 None 체크 필요)
    profile_doc = user_repo.get_detailed_profile(user_id)
    
    # 3. 유효성 검사: 계정이 없으면 에러
    if not user_doc:
        raise ValueError("사용자를 찾을 수 없습니다. (Invalid User ID)")

    # 4. 데이터 병합 (Merge)
    # 두 딕셔너리를 합칩니다. (profile_doc이 None이면 빈 딕셔너리 {} 사용)
    result = {**user_doc, **(profile_doc or {})}
    
    # 5. 보안 처리: 민감한 정보(비밀번호)는 클라이언트에 내려주지 않음
    result.pop("password", None)
    
    return result

# ==========================================
# ✏️ 프로필 수정 로직 (Update)
# ==========================================

def update_body_info(data):
    """
    [기능] 신체 정보(키, 몸무게)를 수정합니다.
    이 정보는 칼로리 계산이나 BMI 측정 등에 사용될 수 있습니다.
    """
    user_id = data.get("user_uuid") or data.get("userId")
    height = data.get("height")
    weight = data.get("weight")

    # 유효성 검사
    if not user_id: 
        raise ValueError("User ID가 누락되었습니다.")
    if height is None or weight is None: 
        raise ValueError("키(height)와 몸무게(weight)를 모두 입력해주세요.")

    # 업데이트할 데이터 구성
    update_data = {"height": height, "weight": weight}
    
    # DB 업데이트 실행
    user_repo.update_detailed_profile(user_id, update_data)
    
    return {
        "message": "신체 정보가 성공적으로 업데이트되었습니다.", 
        "data": update_data
    }

def update_purpose(data):
    """
    [기능] 러닝 목적(다이어트, 마라톤 등)을 수정합니다.
    이 정보는 맞춤형 트레이닝 코스 추천에 활용됩니다.
    """
    user_id = data.get("user_uuid") or data.get("userId")
    purpose = data.get("runningPurpose")

    # 유효성 검사
    if not user_id: 
        raise ValueError("User ID가 누락되었습니다.")
    if purpose is None: 
        raise ValueError("러닝 목적(runningPurpose)을 선택해주세요.")

    # 업데이트 실행
    update_data = {"runningPurpose": purpose}
    user_repo.update_detailed_profile(user_id, update_data)
    
    return {
        "message": "러닝 목적이 수정되었습니다.", 
        "data": update_data
    }

def update_experience(data):
    """
    [기능] 러닝 경험 수준(입문, 중급, 고수)을 수정합니다.
    초기 트레이닝 난이도 설정에 영향을 줍니다.
    """
    user_id = data.get("user_uuid") or data.get("userId")
    exp = data.get("runningExperience")

    # 유효성 검사
    if not user_id: 
        raise ValueError("User ID가 누락되었습니다.")
    if exp is None: 
        raise ValueError("러닝 경험(runningExperience)을 선택해주세요.")

    # 업데이트 실행
    update_data = {"runningExperience": exp}
    user_repo.update_detailed_profile(user_id, update_data)
    
    return {
        "message": "러닝 경험 정보가 수정되었습니다.", 
        "data": update_data
    }