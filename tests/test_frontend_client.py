import json

import httpx
import pytest

from ematching.frontend.client import MatchingApiClient, MatchingApiError

RESPONSE = {
    "engine_version": "rule-semantic-v1",
    "profile_id": "P-1",
    "recommendations": [],
    "warnings": [],
}


def json_response(payload=RESPONSE, status_code=200):
    return httpx.Response(status_code, json=payload)


def test_ready_uses_configured_base_url():
    def handler(request):
        assert str(request.url) == "http://api.test/ready"
        return json_response({"status": "ready"})

    client = MatchingApiClient(
        " http://api.test/ ", transport=httpx.MockTransport(handler)
    )
    assert client.ready()
    client.close()


def test_predict_profile_sends_expected_json_contract():
    profile = {"profile_id": "P-1", "skills": ["Python"]}

    def handler(request):
        assert request.method == "POST"
        assert request.url.path == "/api/v1/matching/predict"
        assert json.loads(request.content) == {"profile": profile, "limit": 3}
        return json_response()

    client = MatchingApiClient(
        "http://api.test", transport=httpx.MockTransport(handler)
    )
    assert client.predict_profile(profile, 3) == RESPONSE


def test_predict_text_sends_expected_json_contract():
    def handler(request):
        assert request.url.path == "/api/v1/matching/predict-text"
        assert json.loads(request.content) == {
            "profile_id": "P-TEXT",
            "text": "CV test",
            "limit": 4,
        }
        return json_response()

    client = MatchingApiClient(
        "http://api.test", transport=httpx.MockTransport(handler)
    )
    assert client.predict_text("P-TEXT", "CV test", 4) == RESPONSE


def test_predict_file_sends_safe_filename_and_multipart_contract():
    def handler(request):
        body = request.content
        assert request.url.path == "/api/v1/matching/predict-file"
        assert b'name="profile_id"' in body
        assert b"P-FILE" in body
        assert b'name="limit"' in body
        assert b'filename="cv.pdf"' in body
        assert b"%PDF-1.7" in body
        return json_response()

    client = MatchingApiClient(
        "http://api.test", transport=httpx.MockTransport(handler)
    )
    result = client.predict_file(
        "P-FILE", "../cv.pdf", b"%PDF-1.7", "application/pdf", 2
    )
    assert result == RESPONSE


def test_api_error_exposes_detail_without_internal_response_body():
    transport = httpx.MockTransport(
        lambda request: json_response({"detail": "CV invalide"}, status_code=422)
    )
    client = MatchingApiClient("http://api.test", transport=transport)

    with pytest.raises(MatchingApiError, match="CV invalide") as captured:
        client.predict_text("P-1", "CV", 5)

    assert captured.value.status_code == 422


def test_network_and_invalid_response_errors_are_understandable():
    def network_failure(request):
        raise httpx.ConnectError("refused", request=request)

    client = MatchingApiClient(
        "http://api.test", transport=httpx.MockTransport(network_failure)
    )
    with pytest.raises(MatchingApiError, match="Impossible de joindre"):
        client.ready()

    client = MatchingApiClient(
        "http://api.test",
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, text="not-json")
        ),
    )
    with pytest.raises(MatchingApiError, match="JSON valide"):
        client.ready()


def test_empty_api_url_is_rejected():
    with pytest.raises(ValueError, match="ne peut pas être vide"):
        MatchingApiClient("   ")
