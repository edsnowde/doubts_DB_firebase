import os
from typing import Optional
from google.cloud import firestore as gc_firestore
import json
import firebase_admin
from firebase_admin import credentials
from app.core.logging import get_logger

# Expose a module-level `db` variable after initialization
db: Optional[gc_firestore.Client] = None
logger = get_logger("firebase")


def init_firebase() -> None:
    """
    Initialize Firebase Admin SDK (if service account provided) and Firestore client.
    Relies on `GOOGLE_APPLICATION_CREDENTIALS` env var or ADC.
    """
    global db
    if db is not None:
        logger.info("Firestore already initialized")
        return

    cred_path = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
    # Fallback: look for service-account.json in repo root
    if not cred_path:
        candidate = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'service-account.json'))
        if os.path.exists(candidate):
            cred_path = candidate
            logger.info(f"Falling back to repo service-account.json at {candidate}")
    if cred_path and os.path.exists(cred_path):
        logger.info(f"Using credentials from {cred_path}")
        try:
            cred = credentials.Certificate(cred_path)
            # try to read project_id from the service account JSON
            project_id = None
            try:
                with open(cred_path, "r", encoding="utf-8") as _f:
                    sa = json.load(_f)
                    project_id = sa.get("project_id")
                    if project_id:
                        logger.info(f"Detected project_id in service account: {project_id}")
            except Exception:
                logger.debug("Could not read project id from service account JSON")
            try:
                firebase_admin.initialize_app(cred)
                logger.info("firebase_admin initialized with certificate")
            except Exception:
                # already initialized
                logger.debug("firebase_admin already initialized")
        except Exception as e:
            logger.warning(f"Failed to initialize firebase_admin from certificate: {e}")
            # fall through to ADC
            pass

    # Determine project id (service account, env var, or None)
    project_env = os.environ.get("GOOGLE_CLOUD_PROJECT") or os.environ.get("GCLOUD_PROJECT")
    project_to_use = None
    if 'project_id' in locals() and project_id:
        project_to_use = project_id
    elif project_env:
        project_to_use = project_env

    # Initialize Firestore client (uses ADC if available). Force project when known.
    try:
        if project_to_use:
            logger.info(f"Initializing Firestore client for project: {project_to_use}")
            db = gc_firestore.Client(project=project_to_use)
        else:
            logger.info("Initializing Firestore client with default project detection")
            db = gc_firestore.Client()
        logger.info("Firestore client initialized")
    except Exception as e:
        logger.error(f"Failed to initialize Firestore client: {e}")
        raise


def get_db() -> gc_firestore.Client:
    if db is None:
        init_firebase()
    return db
