import json
from app.models.doubt import DoubtModel

model = DoubtModel()
# create a doubt as a normal user
doc_id = model.create_doubt(
    user_uid='test_user_1',
    user_name='Test User',
    user_email='test@example.com',
    question_title='Moderation flow test',
    question_content='This doubt will be hidden and unhidden by admin tests',
    related_item_id='mod_flow',
    related_item_type='test',
    is_urgent=False
)
print('CREATED', doc_id)
print('DOC:', json.dumps(model.get_doubt(doc_id), indent=2))
# hide the doubt as admin
ok = model.hide_doubt(doc_id, admin_uid='admin_user', reason='automated test hide')
print('HIDE_OK', ok)
print('DOC_AFTER_HIDE:', json.dumps(model.get_doubt(doc_id), indent=2))
# unhide
ok2 = model.unhide_doubt(doc_id, admin_uid='admin_user')
print('UNHIDE_OK', ok2)
print('DOC_AFTER_UNHIDE:', json.dumps(model.get_doubt(doc_id), indent=2))
