from fastapi import HTTPException, Header
from typing import Optional, Dict

import os

# Try to import firebase_admin auth if available
try:
    import firebase_admin.auth as firebase_auth
except Exception:
    firebase_auth = None


async def get_current_user(authorization: Optional[str] = Header(None)) -> Dict[str, str]:
    """
    Verify Firebase ID token and return user info.
    For local development, if no `Authorization` header is present, return a debug user.
    """
    if authorization is None:
        # Debug fallback: allow unauthenticated local testing
        return {"uid": os.environ.get("DEBUG_UID", "debug_user"), "email": "debug@example.com", "name": "Debug User"}

    token = authorization.split(" ", 1)[1] if authorization.lower().startswith("bearer ") else authorization

    if firebase_auth is None:
        # If firebase-admin not installed, reject
        raise HTTPException(status_code=500, detail="Firebase admin not configured on server")

    try:
        decoded = firebase_auth.verify_id_token(token)
        return {"uid": decoded.get("uid"), "email": decoded.get("email"), "name": decoded.get("name")}
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired token")


async def get_current_admin_user(authorization: Optional[str] = Header(None)) -> Dict[str, str]:
    user = await get_current_user(authorization)
    # Very small admin check: presence of `ADMIN_UIDS` env var or `admin` claim
    admin_uids = os.environ.get("ADMIN_UIDS", "").split(",") if os.environ.get("ADMIN_UIDS") else []
    if user.get("uid") in admin_uids:
        return user

    # If firebase_admin available, check custom claims
    if firebase_auth is not None and authorization is not None:
        token = authorization.split(" ", 1)[1] if authorization.lower().startswith("bearer ") else authorization
        try:
            decoded = firebase_auth.verify_id_token(token)
            if decoded.get("admin") or decoded.get("role") == "admin":
                return user
        except Exception:
            pass

    raise HTTPException(status_code=403, detail="Admin privileges required")
