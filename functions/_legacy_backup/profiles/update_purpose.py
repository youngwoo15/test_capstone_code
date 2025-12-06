# functions/profiles/update_purpose.py

from firebase_admin import firestore
from firebase_functions import https_fn

db = firestore.client()

def update_purpose(req: https_fn.Request):

    if req.method != "PUT":
        return ({"error": "Only PUT allowed"}, 405)

    data = req.get_json()

    user_uuid = data.get("user_uuid")
    running_purpose = data.get("runningPurpose")

    if not user_uuid:
        return ({"error": "user_uuid is required"}, 400)

    if running_purpose is None:
        return ({"error": "runningPurpose is required"}, 400)

    db.collection("profiles").document(user_uuid).set({
    "runningPurpose": running_purpose,
    "updatedAt": firestore.SERVER_TIMESTAMP
    }, merge=True)


    return {
        "message": "Running purpose updated successfully",
        "runningPurpose": running_purpose
    }
