# functions/auth/check_username.py

from firebase_admin import firestore
from firebase_functions import https_fn

db = firestore.client()

def check_username(req: https_fn.Request):

    username = req.args.get("username")

    if not username:
        return ({"error": "username is required"}, 400)

    docs = db.collection("users").where("username", "==", username).limit(1).get()
    exists = len(docs) > 0

    return {
        "exists": exists,
        "available": not exists
    }
