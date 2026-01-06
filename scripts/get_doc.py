import firebase_admin
from firebase_admin import credentials, firestore
import sys, json

cred = credentials.Certificate('service-account.json')
try:
    firebase_admin.initialize_app(cred)
except Exception:
    pass

db = firestore.client()
if len(sys.argv) < 2:
    print('Usage: get_doc.py <doc_id>')
    sys.exit(2)

doc_id = sys.argv[1]
try:
    doc = db.collection('doubts').document(doc_id).get()
except Exception as e:
    print('ERROR', str(e))
    sys.exit(3)

if not doc.exists:
    print('NOT_FOUND')
    sys.exit(1)

print(json.dumps(doc.to_dict(), indent=2, ensure_ascii=False))
