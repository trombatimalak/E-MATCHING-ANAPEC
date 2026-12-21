import pytest
from fastapi.testclient import TestClient

from ematching.api.app import app
from ematching.api.metrics import record_cv, record_matching

client = TestClient(app)


def test_metrics_endpoint_is_exposed():
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "ematching_process_memory_bytes" in response.text


def test_http_metrics_are_collected():
    response = client.get("/health")
    assert response.status_code == 200
    assert 'handler="/health"' in client.get("/metrics").text


def test_unknown_paths_do_not_create_labels():
    client.get("/chemin-inconnu-12345")
    text = client.get("/metrics").text
    assert "chemin-inconnu-12345" not in text
    assert 'handler="unmatched"' in text


def test_business_metrics_are_aggregated():
    record_matching("rule-semantic-v2", 0.8)
    record_cv("ok")
    text = client.get("/metrics").text
    assert 'ematching_matchings_total{engine="rule-semantic-v2"}' in text
    assert 'ematching_cv_parsed_total{outcome="ok"}' in text


def test_personal_data_cannot_become_a_label():
    with pytest.raises(ValueError):
        record_cv("Jean Dupont")
    with pytest.raises(ValueError):
        record_matching("candidat@exemple.ma")
