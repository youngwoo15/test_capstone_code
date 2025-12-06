# functions/auth/check_email.py

from firebase_admin import auth
from firebase_functions import https_fn

def check_email(req: https_fn.Request):

    email = req.args.get("email")

    if not email:
        return ({"error": "email is required"}, 400)

    try:
        auth.get_user_by_email(email)
        exists = True
    except auth.UserNotFoundError:
        exists = False

    return {
        "exists": exists,
        "available": not exists
    }
