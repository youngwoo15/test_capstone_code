# functions/auth/signup.py

import uuid
import firebase_admin
from firebase_admin import firestore, auth
from firebase_functions import https_fn

db = firestore.client()


# ===================================================
# 1. 회원가입
# ===================================================
def signup(req: https_fn.Request):

    if req.method != "POST":
        return ({"error": "Only POST allowed"}, 405)

    data = req.get_json()

    # 이메일,비밀번호,닉네임 받아옴
    email = data.get("email")
    password = data.get("password")
    username = data.get("username")

    # 다 받아오지 못할경우 에러 400 리턴
    if not all([email, password, username]):
        return ({"error": "Missing required fields"}, 400)

    # 이메일 중복 체크
    email_query = db.collection("users").where("email", "==", email).limit(1).get()
    if email_query:
        return ({"error": "Email already exists"}, 409)

    # username 중복 체크
    username_query = db.collection("users").where("username", "==", username).limit(1).get()
    if username_query:
        return ({"error": "Username already exists"}, 409)

    # Firebase Auth 계정 생성
    try:
        auth_user = auth.create_user(
            email=email,
            password=password,
            display_name=username
        )
    except Exception as e:
        return ({"error": f"Auth error: {str(e)}"}, 500)

    # UUID 생성
    user_uuid = str(uuid.uuid4())

    # Firestore users 문서 생성
    db.collection("users").document(user_uuid).set({
        "user_uuid": user_uuid,
        "email": email,
        "username": username,
        "password": password,
        "auth_uid": auth_user.uid,
        "createdAt": firestore.SERVER_TIMESTAMP
    })

    # Firestore profiles 문서 생성
    db.collection("profiles").document(user_uuid).set({
        "height": None,
        "weight": None,
        "runningPurpose": [],
        "runningExperience": None,
        "updatedAt": firestore.SERVER_TIMESTAMP
    })

    # levelSystems 문서 생성
    db.collection("levelSystems").document(user_uuid).set({
        "level": 1,
        "exp": 0,
        "currentPlanId": None,
        "createdAt": firestore.SERVER_TIMESTAMP
    })

    return {
        "user_uuid": user_uuid,
        "email": email,
        "username": username,
        "message": "User created successfully"
    }