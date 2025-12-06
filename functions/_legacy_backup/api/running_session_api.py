# functions/api/running_session_api.py

from flask import Blueprint, request, jsonify
from db import db
import uuid
from datetime import datetime, timezone

running_bp = Blueprint("running_session", __name__)

SESSIONS_COLLECTION = "sessions"
USERS_COLLECTION = "users"


# ---------------------------
# 내부 유틸
# ---------------------------
def _session_ref(session_id: str):
    return db.collection(SESSIONS_COLLECTION).document(session_id)

def _user_ref(user_id: str):
    return db.collection(USERS_COLLECTION).document(user_id)


# ---------------------------------------------------------
# 1) 러닝 세션 시작
# ---------------------------------------------------------
@running_bp.route("/sessions/start", methods=["POST"])
def start_session():
    body = request.get_json() or {}

    user_id = body.get("userId")
    if not user_id:
        return jsonify({"error": "userId is required"}), 400

    session_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()

    # runningSettings 스냅샷 저장
    user_doc = _user_ref(user_id).get()
    running_settings = None
    if user_doc.exists:
        running_settings = (user_doc.to_dict() or {}).get("runningSettings")

    session_data = {
        "userId": user_id,
        "status": "running",
        "startedAt": now,
        "endedAt": None,
        "runningSettingsSnapshot": running_settings,
        "totalDistanceKm": None,
        "totalTimeSec": None,
        "avgPaceSecPerKm": None,
        "avgHeartRate": None,
        "calories": None,
        "lastUpdatedAt": now,
    }

    _session_ref(session_id).set(session_data)

    return jsonify({"sessionId": session_id, "status": "running"}), 201


# ---------------------------------------------------------
# 2) GPS 기록 저장
# ---------------------------------------------------------
@running_bp.route("/sessions/<session_id>/gps", methods=["POST"])
def add_gps_log(session_id):
    body = request.get_json() or {}

    lat = body.get("lat")
    lng = body.get("lng")
    if lat is None or lng is None:
        return jsonify({"error": "lat and lng are required"}), 400

    session_ref = _session_ref(session_id)
    if not session_ref.get().exists:
        return jsonify({"error": "session not found"}), 404

    now = datetime.now(timezone.utc).isoformat()

    gps_data = {
        "lat": lat,
        "lng": lng,
        "recordedAt": now,
        "distanceKm": body.get("distanceKm"),
        "paceSecPerKm": body.get("paceSecPerKm"),
    }

    session_ref.collection("gpsLogs").add(gps_data)
    session_ref.update({"lastUpdatedAt": now})

    return jsonify({"ok": True}), 201


# ---------------------------------------------------------
# 3) 심박수 기록 저장
# ---------------------------------------------------------
@running_bp.route("/sessions/<session_id>/heart", methods=["POST"])
def add_heart_log(session_id):
    body = request.get_json() or {}

    bpm = body.get("bpm")
    if bpm is None:
        return jsonify({"error": "bpm is required"}), 400

    session_ref = _session_ref(session_id)
    if not session_ref.get().exists:
        return jsonify({"error": "session not found"}), 404

    now = datetime.now(timezone.utc).isoformat()

    heart_data = {
        "bpm": bpm,
        "recordedAt": now
    }

    session_ref.collection("heartLogs").add(heart_data)
    session_ref.update({"lastUpdatedAt": now})

    return jsonify({"ok": True}), 201


# ---------------------------------------------------------
# 4) 러닝 세션 종료 + 평균 심박수 자동 계산
# ---------------------------------------------------------
@running_bp.route("/sessions/<session_id>/finish", methods=["POST"])
def finish_session(session_id):
    body = request.get_json() or {}

    total_distance = body.get("totalDistanceKm")
    total_time = body.get("totalTimeSec")

    if total_distance is None or total_time is None:
        return jsonify({"error": "totalDistanceKm and totalTimeSec are required"}), 400

    session_ref = _session_ref(session_id)
    doc = session_ref.get()

    if not doc.exists:
        return jsonify({"error": "session not found"}), 404

    now = datetime.now(timezone.utc).isoformat()

    #  average heart rate 계산
    heart_logs = session_ref.collection("heartLogs").stream()
    bpm_values = [h.to_dict().get("bpm") for h in heart_logs if h.to_dict().get("bpm")]

    avg_heart_rate = None
    if bpm_values:
        avg_heart_rate = round(sum(bpm_values) / len(bpm_values))

    # 저장될 데이터
    updates = {
        "totalDistanceKm": float(total_distance),
        "totalTimeSec": int(total_time),
        "calories": body.get("calories"),
        "avgPaceSecPerKm": body.get("avgPaceSecPerKm"),
        "avgHeartRate": avg_heart_rate,  #  평균 심박수 저장
        "status": "finished",
        "endedAt": now,
        "lastUpdatedAt": now,
    }

    updates = {k: v for k, v in updates.items() if v is not None}
    session_ref.update(updates)

    return jsonify({
        "ok": True,
        "sessionId": session_id,
        "avgHeartRate": avg_heart_rate
    }), 200


# ---------------------------------------------------------
# 5) 러닝 결과 조회
# ---------------------------------------------------------
@running_bp.route("/sessions/<session_id>/result", methods=["GET"])
def get_session_result(session_id):
    doc = _session_ref(session_id).get()
    if not doc.exists:
        return jsonify({"error": "session not found"}), 404

    data = doc.to_dict() or {}
    data["sessionId"] = doc.id

    return jsonify(data), 200


# ---------------------------------------------------------
# 6) 목표 대비 비교
# ---------------------------------------------------------
@running_bp.route("/sessions/<session_id>/compare", methods=["GET"])
def compare_with_goal(session_id):
    session_doc = _session_ref(session_id).get()
    if not session_doc.exists:
        return jsonify({"error": "session not found"}), 404

    session = session_doc.to_dict() or {}
    user_id = session.get("userId")
    if not user_id:
        return jsonify({"error": "userId missing in session"}), 500

    user_doc = _user_ref(user_id).get()
    if not user_doc.exists:
        return jsonify({"error": "user not found"}), 404

    running_settings = (user_doc.to_dict() or {}).get("runningSettings") or {}

    goal_dist = running_settings.get("goalDistanceKm")
    goal_time = running_settings.get("goalTimeSec")

    actual_dist = session.get("totalDistanceKm")
    actual_time = session.get("totalTimeSec")

    distance_diff = actual_dist - goal_dist if goal_dist and actual_dist else None
    time_diff = actual_time - goal_time if goal_time and actual_time else None

    return jsonify({
        "goalDistanceKm": goal_dist,
        "goalTimeSec": goal_time,
        "totalDistanceKm": actual_dist,
        "totalTimeSec": actual_time,
        "distanceDiffKm": distance_diff,
        "timeDiffSec": time_diff,
    }), 200


# ---------------------------------------------------------
# 7) 유저별 최신 러닝 기록 리스트 조회
# ---------------------------------------------------------
@running_bp.route("/users/<user_id>/sessions", methods=["GET"])
def list_user_sessions(user_id):
    limit = request.args.get("limit", default=20, type=int)

    docs = (
        db.collection(SESSIONS_COLLECTION)
          .where("userId", "==", user_id)
          .stream()
    )

    sessions = []
    for doc in docs:
        data = doc.to_dict() or {}
        data["sessionId"] = doc.id
        sessions.append(data)

    sessions.sort(key=lambda s: s.get("startedAt", ""), reverse=True)

    if limit and len(sessions) > limit:
        sessions = sessions[:limit]

    return jsonify({"sessions": sessions}), 200
