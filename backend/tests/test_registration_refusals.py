"""Registration must refuse a missing photo consent and a religion off the list.

Every test that registers supplies photo_consent_confirmed=true and an allowed
religion, so both refusals could be deleted with the suite green.
"""
import os
import random
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores('registration-refusals')
os.environ.update(APP_ENV='test', TSAP_AUTH_MODE='enforce',
                  TSAP_AUTH_SECRET='isolated-registration-secret-' + 'x' * 32,
                  DEMO_SEED_ENABLED='0', AUTO_POST_ON_REGISTER='false')
from fastapi.testclient import TestClient  # noqa: E402

sys.path.insert(0, str(HERE / 'scripts'))
import calibrate_photo_dup as corpus  # noqa: E402
import main as M  # noqa: E402

CLIENT = TestClient(M.app)


def _photo(seed: int) -> bytes:
    image, _ = corpus.portrait(seed)
    rnd = random.Random(seed)
    pixels = image.load()
    width, height = image.size
    for y in range(height):
        for x in range(width):
            r, g, b = pixels[x, y]
            n = rnd.randint(-45, 45)
            pixels[x, y] = (max(0, min(255, r + n)), max(0, min(255, g + n)),
                            max(0, min(255, b + n)))
    return corpus._encode(image, 90)


@pytest.fixture
def photo_checks(monkeypatch):
    """The face and text checks are not what these tests are about."""
    monkeypatch.setattr(M, 'check_photo_face', lambda data: {
        'ok': True, 'reason': 'FACE_ELIGIBLE', 'en': '', 'te': '',
        'checks': {'face_eligibility': 'one_face_detected', 'face_count': 1}})
    monkeypatch.setattr(M, 'check_photo_text', lambda data: {
        'ok': True, 'reason': 'OK', 'en': '', 'te': '', 'checks': {}})


def _form(phone: str, **over) -> dict:
    data = {'password': 'isolated-test-only', 'religion': 'Hindu', 'caste': 'Reddy',
            'state': 'TS', 'district': 'Hyderabad', 'photo_private': 'false',
            'consent_confirmed': 'true', 'photo_consent_confirmed': 'true',
            'dob': '1990-03-11', 'phone': phone, 'full_name': 'Refusal Member',
            'gender': 'Bride',
            'about_myself': 'Family oriented, working in Hyderabad, likes music.'}
    data.update(over)
    return data


def _register(phone: str, seed: int, **over):
    return CLIENT.post('/api/register', data=_form(phone, **over),
                       files={'photo_file': ('fixture.jpg', _photo(seed), 'image/jpeg')})


def test_registration_without_photo_consent_is_refused():
    response = CLIENT.post('/api/register',
                           data=_form('9876500090', photo_consent_confirmed='false'))
    assert response.status_code == 400, response.text
    assert response.json()['detail']['reason'] == 'PHOTO_CONSENT_REQUIRED', response.text


def test_registration_with_a_religion_off_the_list_is_refused(photo_checks):
    response = _register('9876500091', 601, religion='Jain')
    assert response.status_code == 400, response.text
    assert 'religion' in response.text and 'Jain' in response.text, response.text
