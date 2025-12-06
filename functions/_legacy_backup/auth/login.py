from firebase_admin import firestore

db = firestore.client()

def login_user(req):

    data = req.get_json(silent=True)  # 수정됨

    if not data:
        return {"error": "Invalid JSON"}, 400
    
    email = data.get("email")
    password = data.get("password")

    if not all([email, password]):
        return {"error": "Missing fields"}, 400

    # Firestore users 컬렉션에서 email 검색
    query = db.collection("users").where("email", "==", email).limit(1).get()

    if not query:
        return {"error": "Email not found"}, 404

    user_doc = query[0]
    user_data = user_doc.to_dict()

    # password가 Firestore에 없는 가능성 체크
    if "password" not in user_data:
        return {"error": "Password not stored in DB"}, 500

    if user_data["password"] != password:
        return {"error": "Incorrect password"}, 401

    return {
        "user_uuid": user_data["user_uuid"],
        "username": user_data["username"],
        "message": "Login successful"
    }
