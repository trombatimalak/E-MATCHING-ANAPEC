from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
from ematching.frontend.client import MatchingApiClient, MatchingApiError

import pytest

pytest.importorskip("streamlit")

from streamlit.testing.v1 import AppTest

from ematching.frontend.app import clean_list, valid_signature


def test_streamlit_app_renders_navigation_and_home_without_available_api(
    monkeypatch,
):
    def unavailable_api(self):
        raise MatchingApiError("API indisponible")

    monkeypatch.setattr(MatchingApiClient, "ready", unavailable_api)

    app_path = Path(__file__).parents[1] / "src/ematching/frontend/app.py"
    app = AppTest.from_file(app_path).run(timeout=10)

    assert not app.exception
    assert [item.value for item in app.title] == [
        "Trouvez les offres qui correspondent à votre profil"
    ]
    labels = [item.label for item in app.button]
    for label in [
        "Profil structuré",
        "Texte du CV",
        "Importer un CV",
        "Résultats",
    ]:
        assert label in labels
    assert [item.value for item in app.error] == ["API indisponible"]


def test_frontend_cleaning_preserves_order_and_removes_duplicates():
    assert clean_list([" Python ", "python", " SQL  avancé ", ""]) == [
        "Python",
        "SQL avancé",
    ]


def test_frontend_file_signature_validation_matches_supported_formats():
    assert valid_signature(".pdf", b"%PDF-1.7\n")
    assert not valid_signature(".pdf", b"prefix%PDF-1.7")

    content = BytesIO()
    with ZipFile(content, "w") as archive:
        archive.writestr("[Content_Types].xml", "types")
        archive.writestr("word/document.xml", "document")
    assert valid_signature(".docx", content.getvalue())
    assert not valid_signature(".docx", b"PK\x03\x04invalid")
