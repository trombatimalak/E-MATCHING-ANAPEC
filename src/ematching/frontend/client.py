"""Client HTTP injecté et testable pour l'interface Streamlit."""

from pathlib import Path
from typing import Any

import httpx

DEFAULT_API_URL = "http://127.0.0.1:8000"
DEFAULT_TIMEOUT = 30.0


class MatchingApiError(RuntimeError):
    """Erreur réseau ou réponse invalide de l'API de matching."""

    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


class MatchingApiClient:
    """Encapsule strictement le contrat HTTP utilisé par le frontend."""

    def __init__(
        self,
        base_url: str = DEFAULT_API_URL,
        *,
        transport: httpx.BaseTransport | None = None,
        timeout: float = DEFAULT_TIMEOUT,
    ):
        normalized_url = base_url.strip().rstrip("/")
        if not normalized_url:
            raise ValueError("L'URL de l'API ne peut pas être vide.")
        self._client = httpx.Client(
            base_url=normalized_url,
            transport=transport,
            timeout=timeout,
        )

    def close(self) -> None:
        self._client.close()

    def ready(self) -> bool:
        response = self._request("GET", "/ready")
        return response.get("status") == "ready"

    def predict_profile(self, profile: dict[str, Any], limit: int) -> dict:
        return self._request(
            "POST",
            "/api/v1/matching/predict",
            json={"profile": profile, "limit": limit},
        )

    def predict_text(self, profile_id: str, text: str, limit: int) -> dict:
        return self._request(
            "POST",
            "/api/v1/matching/predict-text",
            json={"profile_id": profile_id, "text": text, "limit": limit},
        )

    def predict_file(
        self,
        profile_id: str,
        filename: str,
        content: bytes,
        content_type: str,
        limit: int,
    ) -> dict:
        return self._request(
            "POST",
            "/api/v1/matching/predict-file",
            data={"profile_id": profile_id, "limit": str(limit)},
            files={"file": (Path(filename).name, content, content_type)},
        )

    def _request(self, method: str, path: str, **kwargs) -> dict:
        try:
            response = self._client.request(method, path, **kwargs)
        except httpx.RequestError as error:
            raise MatchingApiError(
                "Impossible de joindre l'API de matching. Vérifiez son URL et son "
                "démarrage."
            ) from error

        if response.is_error:
            try:
                detail = response.json().get("detail")
            except (ValueError, AttributeError):
                detail = None
            message = (
                detail or f"L'API a retourné l'erreur HTTP {response.status_code}."
            )
            raise MatchingApiError(message, status_code=response.status_code)

        try:
            payload = response.json()
        except ValueError as error:
            raise MatchingApiError(
                "La réponse de l'API n'est pas un JSON valide."
            ) from error
        if not isinstance(payload, dict):
            raise MatchingApiError("La réponse de l'API a un format inattendu.")
        return payload
