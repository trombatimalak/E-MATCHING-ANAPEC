"""Frontend Streamlit de l'application E-Matching ANAPEC."""

import os
import re
from collections.abc import Callable
from io import BytesIO
from pathlib import Path
from zipfile import BadZipFile, ZipFile

import streamlit as st

from ematching.frontend.client import (
    DEFAULT_API_URL,
    MatchingApiClient,
    MatchingApiError,
)
from ematching.frontend.components import (
    SCORE_NOTICE,
    render_api_error,
    render_home,
    render_page_header,
    render_privacy_notice,
    render_results,
    render_sidebar,
)

API_URL_ENV = "EMATCHING_API_URL"
MAX_CV_FILE_SIZE = 5 * 1024 * 1024
MAX_CV_TEXT_LENGTH = 50_000
SKILLS = [
    "Python",
    "Java",
    "JavaScript",
    "SQL",
    "Excel",
    "Power BI",
    "Analyse de données",
    "Intelligence artificielle",
    "Gestion de projet",
    "Comptabilité",
    "Communication",
    "Marketing digital",
    "Travail en équipe",
    "Gestion administrative",
]
LANGUAGES = [
    "Arabe",
    "Français",
    "Anglais",
    "Espagnol",
    "Allemand",
    "Amazigh",
    "Italien",
]
EDUCATION_LEVELS = [
    "Sans diplôme",
    "Baccalauréat",
    "Bac+2",
    "Bac+3",
    "Bac+4",
    "Bac+5",
    "Doctorat",
]
CITIES = [
    "Casablanca",
    "Rabat",
    "Marrakech",
    "Fès",
    "Tanger",
    "Agadir",
    "Meknès",
    "Oujda",
    "Tétouan",
    "Kénitra",
    "Safi",
    "Béni Mellal",
    "El Jadida",
]
CV_CONTENT_TYPES = {
    ".pdf": "application/pdf",
    ".docx": (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    ),
}


@st.cache_resource(show_spinner=False)
def _get_client(api_url: str) -> MatchingApiClient:
    """Réutilise le pool HTTP tant que l'URL configurée ne change pas."""
    return MatchingApiClient(api_url)


def initialize_state() -> None:
    defaults = {
        "page": "Accueil",
        "matching_results": None,
        "matching_source": None,
        "api_available": False,
        "success_message": None,
        "file_widget_version": 0,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def navigate(page: str) -> None:
    st.session_state.page = page
    st.rerun()


def clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def clean_list(values: list[str]) -> list[str]:
    result = []
    seen = set()
    for value in values:
        cleaned = clean_text(value)
        normalized = cleaned.casefold()
        if cleaned and normalized not in seen:
            result.append(cleaned)
            seen.add(normalized)
    return result


def validate_profile_id(profile_id: str) -> bool:
    if not profile_id or len(profile_id) > 100:
        st.error("Renseignez un identifiant de 1 à 100 caractères.")
        return False
    return True


def recommendation_limit(key: str) -> int:
    return int(
        st.number_input(
            "Nombre de recommandations",
            min_value=1,
            max_value=50,
            value=5,
            step=1,
            key=key,
        )
    )


def execute_matching(request_function: Callable[[], dict], source: str) -> None:
    if not st.session_state.api_available:
        st.error("Le service est actuellement indisponible.")
        return
    st.session_state.matching_results = None
    st.session_state.matching_source = None
    st.session_state.success_message = None
    try:
        with st.spinner("Analyse du profil et recherche des offres correspondantes…"):
            response = request_function()
    except MatchingApiError as error:
        render_api_error(error)
        return
    st.session_state.matching_results = response
    st.session_state.matching_source = source
    st.session_state.success_message = "L’analyse a été effectuée avec succès."
    if source == "Fichier CV":
        st.session_state.file_widget_version += 1
    navigate("Résultats")


def profile_page(api: MatchingApiClient) -> None:
    render_page_header(
        "Saisir mon profil",
        "Renseignez vos compétences et votre parcours professionnel fictif.",
        ":material/person:",
    )
    with st.container(border=True, key="profile_card"):
        st.subheader("Informations professionnelles")
        with st.form("profile_form"):
            profile_id = st.text_input("Identifiant du profil", "P-DEMO", max_chars=100)
            skills = st.multiselect(
                "Compétences",
                SKILLS,
                accept_new_options=True,
                placeholder="Ajouter une compétence…",
            )
            first, second = st.columns(2)
            with first:
                experience = st.number_input(
                    "Années d’expérience", 0.0, 60.0, 0.0, step=0.5
                )
                city = st.selectbox(
                    "Ville",
                    CITIES,
                    index=None,
                    accept_new_options=True,
                    placeholder="Sélectionner une ville",
                )
            with second:
                education = st.selectbox(
                    "Niveau d’études", EDUCATION_LEVELS, index=None
                )
                languages = st.multiselect(
                    "Langues", LANGUAGES, accept_new_options=True
                )
            limit = recommendation_limit("profile_limit")
            submitted = st.form_submit_button(
                "Analyser mon profil",
                type="primary",
                use_container_width=True,
                disabled=not st.session_state.api_available,
            )
    render_privacy_notice()
    if not submitted:
        return
    profile_id = clean_text(profile_id)
    if not validate_profile_id(profile_id):
        return
    profile = {
        "profile_id": profile_id,
        "skills": clean_list(skills),
        "years_experience": float(experience),
        "education_level": education,
        "city": clean_text(city or "") or None,
        "languages": clean_list(languages),
    }
    execute_matching(lambda: api.predict_profile(profile, limit), "Profil structuré")


def cv_text_page(api: MatchingApiClient) -> None:
    render_page_header(
        "Analyser le texte de mon CV",
        "Saisissez le contenu d’un CV fictif.",
        ":material/description:",
    )
    with st.container(border=True, key="text_card"):
        profile_id = st.text_input("Identifiant du profil", "P-TEXT-001", max_chars=100)
        text = st.text_area(
            "Contenu du CV",
            height=320,
            max_chars=MAX_CV_TEXT_LENGTH,
            placeholder=(
                "Exemple fictif : Master informatique, Python, SQL, 2 années "
                "d’expérience, Fès, Français et Arabe."
            ),
        )
        st.caption(
            f"{len(text):,} / {MAX_CV_TEXT_LENGTH:,} caractères".replace(",", " ")
        )
        limit = recommendation_limit("text_limit")
        submitted = st.button(
            "Analyser le texte du CV",
            type="primary",
            use_container_width=True,
            disabled=not st.session_state.api_available,
        )
    render_privacy_notice()
    if not submitted:
        return
    profile_id = clean_text(profile_id)
    if not validate_profile_id(profile_id):
        return
    if not text.strip():
        st.error("Saisissez un texte non vide.")
        return
    execute_matching(
        lambda: api.predict_text(profile_id, text.strip(), limit), "Texte du CV"
    )


def valid_signature(extension: str, content: bytes) -> bool:
    """Prévalidation alignée avec le backend, qui reste l'autorité finale."""
    if extension == ".pdf":
        return content.startswith(b"%PDF-")
    if extension == ".docx":
        try:
            with ZipFile(BytesIO(content)) as archive:
                required = {"[Content_Types].xml", "word/document.xml"}
                return required.issubset(archive.namelist())
        except (BadZipFile, OSError, ValueError):
            return False
    return False


def cv_upload_page(api: MatchingApiClient) -> None:
    render_page_header(
        "Importer mon CV",
        "Importez un document fictif PDF ou DOCX.",
        ":material/upload_file:",
    )
    valid = False
    content = b""
    extension = ""
    with st.container(border=True, key="upload_card"):
        profile_id = st.text_input("Identifiant du profil", "P-FILE-001", max_chars=100)
        uploaded_file = st.file_uploader(
            "Déposez votre CV ici",
            type=["pdf", "docx"],
            key=f"cv_{st.session_state.file_widget_version}",
            help="PDF ou DOCX, 5 Mio maximum.",
        )
        if uploaded_file is not None:
            extension = Path(uploaded_file.name).suffix.lower()
            if uploaded_file.size == 0:
                st.error("Le document est vide.")
            elif uploaded_file.size > MAX_CV_FILE_SIZE:
                st.error("Le fichier dépasse 5 Mio.")
            else:
                content = uploaded_file.getvalue()
                valid = valid_signature(extension, content)
                if valid:
                    st.success(
                        f"Document sélectionné — "
                        f"{uploaded_file.size / 1024**2:.2f} Mio"
                    )
                else:
                    st.error("Le contenu ne correspond pas au format annoncé.")
        limit = recommendation_limit("file_limit")
        st.info(
            "Le frontend ne conserve pas le fichier. L’API le supprime après "
            "l’analyse."
        )
        st.caption(
            "Les PDF scannés sans texte extractible doivent être remplacés par "
            "une version textuelle."
        )
        submitted = st.button(
            "Analyser mon CV",
            type="primary",
            use_container_width=True,
            disabled=not (valid and st.session_state.api_available),
        )
    render_privacy_notice()
    if not submitted:
        return
    profile_id = clean_text(profile_id)
    if not validate_profile_id(profile_id) or not valid:
        return
    content_type = CV_CONTENT_TYPES[extension]
    execute_matching(
        lambda: api.predict_file(
            profile_id,
            Path(uploaded_file.name).name,
            content,
            content_type,
            limit,
        ),
        "Fichier CV",
    )


def results_page() -> None:
    render_page_header(
        "Mes recommandations",
        "Découvrez les offres et les critères de correspondance.",
        ":material/analytics:",
    )
    response = st.session_state.matching_results
    if response is None:
        st.info(SCORE_NOTICE)
        st.info("Aucune analyse n’a encore été réalisée.")
        first, second = st.columns(2)
        if first.button("Saisir mon profil", type="primary", use_container_width=True):
            navigate("Profil structuré")
        if second.button("Importer mon CV", use_container_width=True):
            navigate("Importer un CV")
        return
    if st.session_state.success_message:
        st.success(st.session_state.success_message)
        st.session_state.success_message = None
    render_results(response, st.session_state.matching_source)
    first, second = st.columns(2)
    if first.button("Nouvelle analyse", type="primary", use_container_width=True):
        st.session_state.matching_results = None
        st.session_state.matching_source = None
        navigate("Accueil")
    if second.button("Effacer les résultats", use_container_width=True):
        st.session_state.matching_results = None
        st.session_state.matching_source = None
        st.rerun()


def load_styles() -> None:
    css_path = Path(__file__).with_name("styles.css")
    if css_path.is_file():
        st.markdown(
            f"<style>{css_path.read_text(encoding='utf-8')}</style>",
            unsafe_allow_html=True,
        )


def main() -> None:
    st.set_page_config(
        page_title="E-Matching ANAPEC",
        page_icon="💼",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    load_styles()
    initialize_state()

    api_url = os.getenv(API_URL_ENV, DEFAULT_API_URL)
    try:
        api = _get_client(api_url)
        st.session_state.api_available = api.ready()
    except (MatchingApiError, ValueError):
        api = None
        st.session_state.api_available = False

    render_sidebar(st.session_state.page, st.session_state.api_available, navigate)
    if not st.session_state.api_available:
        st.warning(
            "Le service de recommandation est indisponible. La navigation reste "
            "accessible."
        )

    pages = {
        "Accueil": lambda: render_home(navigate),
        "Profil structuré": lambda: profile_page(api),
        "Texte du CV": lambda: cv_text_page(api),
        "Importer un CV": lambda: cv_upload_page(api),
        "Résultats": results_page,
    }
    pages.get(st.session_state.page, pages["Accueil"])()
    st.divider()
    st.caption(
        "E-Matching ANAPEC · Prototype académique indépendant · Aide à la "
        "recherche d’emploi"
    )


if __name__ == "__main__":
    main()
