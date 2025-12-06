# functions/profiles/update_body.py

from firebase_admin import firestore
from firebase_functions import https_fn

db = firestore.client()

def update_body(req: https_fn.Request):

    if req.method != "PUT":
        return ({"error": "Only PUT allowed"}, 405)

    data = req.get_json()

    user_uuid = data.get("user_uuid")
    height = data.get("height")
    weight = data.get("weight")

    if not user_uuid:
        return ({"error": "user_uuid is required"}, 400)

    if height is None or weight is None:
        return ({"error": "height and weight are required"}, 400)

    db.collection("profiles").document(user_uuid).set({
    "height": height,
    "weight": weight,
    "updatedAt": firestore.SERVER_TIMESTAMP
    }, merge=True)


    return {
        "message": "Body information updated successfully",
        "height": height,
        "weight": weight
    }
