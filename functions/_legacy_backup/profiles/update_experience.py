# functions/profiles/update_experience.py

from firebase_admin import firestore
from firebase_functions import https_fn

db = firestore.client()

def update_experience(req: https_fn.Request):

    if req.method != "PUT":
        return ({"error": "Only PUT allowed"}, 405)

    data = req.get_json()

    user_uuid = data.get("user_uuid")
    running_experience = data.get("runningExperience")

    if not user_uuid:
        return ({"error": "user_uuid is required"}, 400)

    if running_experience is None:
        return ({"error": "runningExperience is required"}, 400)

    db.collection("profiles").document(user_uuid).set({
    "runningExperience": running_experience,
    "updatedAt": firestore.SERVER_TIMESTAMP}, merge=True)


    return {
        "message": "Running experience updated successfully",
        "runningExperience": running_experience
    }
