# functions/api/feedback_api.py

from flask import Blueprint, request, jsonify
from db import db
import uuid
from datetime import datetime, timezone

feedback_bp = Blueprint("feedback", __name__)

FEEDBACK_COLLECTION = "feedback"
SESSIONS_COLLECTION = "sessions"


def _session_ref(session_id: str):
    """sessions 컬렉션의 특정 세션 문서 참조"""
    return db.collection(SESSIONS_COLLECTION).document(session_id)


def _feedback_ref(feedback_id: str):
    """feedback 컬렉션의 특정 피드백 문서 참조"""
    return db.collection(FEEDBACK_COLLECTION).document(feedback_id)


# 1) 러닝 종료 후 피드백 제출
#    POST /sessions/{sessionId}/feedback
@feedback_bp.route("/sessions/<session_id>/feedback", methods=["POST"])
def create_feedback(session_id):
    body = request.get_json() or {}

    # 세션 존재 여부 확인
    session_doc = _session_ref(session_id).get()
    if not session_doc.exists:
        return jsonify({"error": "session not found"}), 404

    session = session_doc.to_dict() or {}
    user_id = body.get("userId") or session.get("userId")

    if not user_id:
        return jsonify({"error": "userId is required"}), 400

    # 피드백 ID 생성
    feedback_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()

    feedback_data = {
        "feedbackId": feedback_id,
        "sessionId": session_id,
        "userId": user_id,
        # 앱에서 보낼 수 있는 필드들(선택)
        "rating": body.get("rating"),          # 1~5 점수 등
        "mood": body.get("mood"),              # "GOOD", "BAD" 등
        "comment": body.get("comment"),        # 자유 텍스트
        "tags": body.get("tags"),              # ["무릎통증", "컨디션좋음"] 등
        "createdAt": now,
    }

    # None 값 제거
    feedback_data = {k: v for k, v in feedback_data.items() if v is not None}

    # feedback 컬렉션에 저장
    _feedback_ref(feedback_id).set(feedback_data)

    # 세션 문서에 feedbackId 연결(선택이지만 있으면 편리)
    _session_ref(session_id).update({"feedbackId": feedback_id})

    return jsonify({"ok": True, "feedbackId": feedback_id}), 201


# 2) 특정 피드백 조회
#    GET /api/feedback/{feedbackId}
@feedback_bp.route("/api/feedback/<feedback_id>", methods=["GET"])
def get_feedback(feedback_id):
    doc = _feedback_ref(feedback_id).get()
    if not doc.exists:
        return jsonify({"error": "feedback not found"}), 404

    data = doc.to_dict() or {}
    # 혹시 firestore에 feedbackId 필드를 안 넣었을 경우 대비
    data.setdefault("feedbackId", doc.id)

    return jsonify(data), 200
