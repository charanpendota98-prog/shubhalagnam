"""The four fields the printed biodata carries must be storable on the profile.

They were printed and never fillable: no store key, no whitelist entry, no input.
This holds the store half - a member saves them and reads them back - and the
mapper test in frontend/scripts/biodata-profile-map.test.mjs holds the half that
puts them on the document.
"""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores('biodata-profile-fields')
os.environ.update(APP_ENV='test', TSAP_AUTH_MODE='enforce',
                  TSAP_AUTH_SECRET='isolated-biodata-fields-' + 'x' * 32)
from fastapi.testclient import TestClient  # noqa: E402

import hardening as H  # noqa: E402
import main as M  # noqa: E402

CLIENT = TestClient(M.app)

FIELDS = {
    'properties': '3 acres wet land at Rajahmundry',
    'contact_person': 'Uncle Rama Rao, 98480 00000',
    'address': 'Door 4-12, Gandhipuram, Rajahmundry',
    'house_name': 'Pendota',
    # The religion-specific four the document panel asked for and the store could not hold.
    'islamic_sect': 'Sunni',
    'islamic_jamath': 'Jamaat-e-Islami',
    'church_name': 'St. Pauls Lutheran Church',
    'christian_denomination': 'Lutheran',
    'namaz_status': 'Five times daily',
    'baptism_status': 'Baptised 2019, St. Pauls',
}


def _seed():
    M.DB_USERS[:] = [{'tsap_id': 'MV-BIO-ONE', 'full_name': 'Ravi Kumar', 'phone': '9876500900',
                      'credits': 0, 'plan': 'FREE', 'status': 'approved',
                      'is_approved': True, 'is_active': True}]
    M._reindex_users()
    return {'x-tsap-token': H.sign_token('MV-BIO-ONE')}


def test_the_four_biodata_fields_save_and_read_back():
    auth = _seed()
    r = CLIENT.post('/api/profile/update', headers=auth,
                    json={'tsap_id': 'MV-BIO-ONE', **FIELDS})
    assert r.status_code == 200, r.text
    user = M._find_user('MV-BIO-ONE')
    for key, value in FIELDS.items():
        assert str(user.get(key) or '') == value, f'{key} was not saved'


def test_an_over_long_value_is_refused_rather_than_stored():
    auth = _seed()
    r = CLIENT.post('/api/profile/update', headers=auth,
                    json={'tsap_id': 'MV-BIO-ONE', 'address': 'x' * 500})
    user = M._find_user('MV-BIO-ONE')
    assert r.status_code != 200 or len(str(user.get('address') or '')) < 500, (
        'a 500-character address was stored without a limit')
