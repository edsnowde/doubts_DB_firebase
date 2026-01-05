import firebase_admin
from firebase_admin import credentials, firestore
import sys

cred = credentials.Certificate('service-account.json')
try:
    firebase_admin.initialize_app(cred)
except Exception:
    # if already initialized in same process
    pass

db = firestore.client()
ref = db.collection('doubts').document()
ref.set({'question_title':'cli cloud test','question_content':'test','related_item_id':'cli','related_item_type':'test'})
print('WROTE', ref.id)
