# functions/api/profile_api.py

from flask import Blueprint, request, jsonify
from db import db  # db.py 안에서 firestore client를 db 이름으로 노출했다고 가정

# Blueprint 생성
profile_bp = Blueprint("profile", __name__)

USERS_COLLECTION = "users"


def _user_ref(user_id):
    """users 컬렉션의 특정 user 문서 ref 반환"""
    return db.collection(USERS_COLLECTION).document(user_id)


# 1) 프로필 정보 조회
#    GET /users/{userId}/profile
@profile_bp.route("/users/<user_id>/profile", methods=["GET"])
def get_profile(user_id):
    doc = _user_ref(user_id).get()
    if not doc.exists:
        return jsonify({"error": "User not found"}), 404

    data = doc.to_dict() or {}
    # 비밀번호 같은 민감 정보는 내려주지 않는 게 좋음
    data.pop("password", None)
    return jsonify(data), 200


# 2) 이메일 수정
#    PATCH /users/{userId}/email
@profile_bp.route("/users/<user_id>/email", methods=["PATCH"])
def update_email(user_id):
    body = request.get_json() or {}
    email = body.get("email")
    if not email:
        return jsonify({"error": "email is required"}), 400

    user_ref = _user_ref(user_id)
    # 유저 문서가 없으면 생성하면서 email 필드 추가
    user_ref.set({"email": email}, merge=True)

    return jsonify({"ok": True}), 200


# 3) 비밀번호 변경
#    PATCH /users/{userId}/password
@profile_bp.route("/users/<user_id>/password", methods=["PATCH"])
def update_password(user_id):
    body = request.get_json() or {}
    new_pw = body.get("password")
    if not new_pw:
        return jsonify({"error": "password is required"}), 400

    # 실제 서비스라면 hash 해서 저장해야 함(여기는 예제)
    user_ref = _user_ref(user_id)
    user_ref.set({"password": new_pw}, merge=True)

    return jsonify({"ok": True}), 200


# 4-1) 목표 및 레벨 조회
#      GET /users/{userId}/running-settings
@profile_bp.route("/users/<user_id>/running-settings", methods=["GET"])
def get_running_settings(user_id):
    doc = _user_ref(user_id).get()
    if not doc.exists:
        return jsonify({"error": "User not found"}), 404

    running_settings = (doc.to_dict() or {}).get("runningSettings")
    if not running_settings:
        # 유저는 있는데 runningSettings 필드가 아직 없는 경우
        return jsonify({"runningSettings": None}), 404

    return jsonify(running_settings), 200


# 4-2) 목표 및 레벨 저장/수정
#      POST  /users/{userId}/running-settings  → 새로 저장 또는 전체 덮어쓰기
#      PATCH /users/{userId}/running-settings  → 일부 필드만 수정
@profile_bp.route("/users/<user_id>/running-settings", methods=["POST", "PATCH"])
def update_running_settings(user_id):
    body = request.get_json() or {}

    # 클라이언트에서 보낸 값만 추출
    running_settings_update = {
        "goalDistanceKm": body.get("goalDistanceKm"),
        "goalTimeSec": body.get("goalTimeSec"),
        "level": body.get("level"),
    }

    # None 값 제거
    running_settings_update = {
        k: v for k, v in running_settings_update.items() if v is not None
    }

    if not running_settings_update:
        return jsonify({"error": "no fields to update"}), 400

    user_ref = _user_ref(user_id)
    doc = user_ref.get()

    # 기존 runningSettings 가져오기 (없으면 빈 dict)
    current = {}
    if doc.exists:
        current = (doc.to_dict() or {}).get("runningSettings") or {}

    # 기존 값 위에 새 값 덮어쓰기
    current.update(running_settings_update)

    # users 컬렉션의 user 문서에 runningSettings 필드 저장
    user_ref.set({"runningSettings": current}, merge=True)

    return jsonify({"ok": True}), 200
