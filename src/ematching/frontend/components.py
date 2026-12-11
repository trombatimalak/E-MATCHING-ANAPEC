"""Composants visuels réutilisables du frontend Streamlit."""

import math
import re
from collections.abc import Callable

import streamlit as st

SCORE_NOTICE = (
    "L’indice de correspondance mesure la proximité entre votre profil et "
    "l’offre. Il ne représente pas une probabilité d’embauche."
)
PART_LABELS = {
    "skills": "Compétences",
    "experience": "Expérience professionnelle",
    "education": "Niveau d’études",
    "education_level": "Niveau d’études",
    "city": "Localisation",
    "location": "Localisation",
    "languages": "Langues",
    "semantic": "Proximité sémantique",
    "semantic_similarity": "Proximité sémantique",
}


def escape_markdown(value) -> str:
    """Neutralise les caractères Markdown provenant de l'API."""
    return re.sub(r"([\\`*_{}\[\]()#+.!|>~$<>])", r"\\\1", str(value))


def safe_score(value) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if not math.isfinite(value) or not 0 <= value <= 1:
        return None
    return float(value)


def format_score(value) -> str:
    score = safe_score(value)
    return "N/D" if score is None else f"{score * 100:.0f}/100"


def render_sidebar(
    current_page: str,
    api_available: bool,
    navigate: Callable[[str], None],
) -> None:
    pages = [
        ("Accueil", "home"),
        ("Profil structuré", "person"),
        ("Texte du CV", "description"),
        ("Importer un CV", "upload_file"),
        ("Résultats", "analytics"),
    ]
    with st.sidebar:
        st.markdown("## E-Matching ANAPEC")
        st.caption("Plateforme intelligente d’accompagnement à l’emploi")
        st.divider()
        st.caption("ESPACE CANDIDAT")
        for page, icon in pages:
            if (
                st.button(
                    page,
                    key=f"nav_{page}",
                    icon=f":material/{icon}:",
                    type="primary" if current_page == page else "secondary",
                    use_container_width=True,
                )
                and current_page != page
            ):
                navigate(page)
        st.divider()
        st.caption("ÉTAT DU SERVICE")
        if api_available:
            st.success("API disponible")
        else:
            st.error("API indisponible")
        if st.button(
            "Vérifier la connexion",
            use_container_width=True,
            icon=":material/refresh:",
        ):
            st.rerun()
        st.divider()
        st.caption("Prototype académique — données fictives uniquement.")


def render_page_header(title: str, description: str, icon: str | None = None) -> None:
    st.caption(f'{icon or ":material/person:"} Espace candidat')
    st.title(title)
    st.markdown(description)


def render_privacy_notice() -> None:
    with st.container(border=True):
        st.markdown("**:material/shield: Protection des données**")
        st.caption(
            "Dans ce prototype académique, utilisez uniquement des profils et "
            "CV fictifs. Ne saisissez aucune information personnelle réelle."
        )


def render_home(navigate: Callable[[str], None]) -> None:
    with st.container(key="home_hero"):
        st.caption("VOTRE PARCOURS PROFESSIONNEL")
        st.title("Trouvez les offres qui correspondent à votre profil")
        st.markdown(
            "Identifiez les opportunités adaptées à vos compétences, votre "
            "expérience et votre formation grâce à un moteur explicable."
        )
        first, second = st.columns(2)
        with first:
            if st.button(
                "Importer mon CV",
                type="primary",
                use_container_width=True,
                icon=":material/upload_file:",
            ):
                navigate("Importer un CV")
        with second:
            if st.button(
                "Saisir mon profil",
                use_container_width=True,
                icon=":material/person:",
            ):
                navigate("Profil structuré")

    st.subheader("Comment ça marche ?")
    steps = [
        (
            "assignment_ind",
            "Complétez votre profil",
            "Importez un CV, collez son contenu ou renseignez votre profil.",
        ),
        (
            "manage_search",
            "Analyse de correspondance",
            "Le service compare votre profil aux offres disponibles.",
        ),
        (
            "fact_check",
            "Découvrez vos résultats",
            "Consultez les offres et les compétences à compléter.",
        ),
    ]
    for index, (column, (icon, title, description)) in enumerate(
        zip(st.columns(3), steps), start=1
    ):
        with column, st.container(border=True, key=f"step_card_{index}"):
            st.markdown(f":green[:material/{icon}:] **ÉTAPE {index:02d}**")
            st.subheader(title)
            st.markdown(description)

    with st.container(border=True, key="trust_card"):
        st.subheader("Un matching explicable")
        st.markdown(
            "Comprenez les critères de rapprochement entre votre profil et les "
            "offres disponibles."
        )
        st.info(SCORE_NOTICE)
    render_privacy_notice()


def render_skills(skills, common: bool = True) -> None:
    if not isinstance(skills, list) or not skills:
        st.caption("Aucune compétence renseignée.")
        return
    color = "green" if common else "orange"
    for skill in skills:
        if isinstance(skill, str) and skill.strip():
            st.markdown(f":{color}-background[{escape_markdown(skill.strip())}]")


def render_recommendation(offer: dict, index: int) -> None:
    score = safe_score(offer.get("score"))
    with st.container(border=True, key=f"result_card_{index}"):
        main, metric = st.columns([3, 1.4])
        with main:
            st.caption(
                f"RECOMMANDATION N° {escape_markdown(offer.get('rank', 'N/D'))} "
                f"· {escape_markdown(offer.get('offer_id', 'N/D'))}"
            )
            st.subheader(
                escape_markdown(offer.get("title") or "Intitulé non renseigné")
            )
            st.markdown(
                f":material/location_on: "
                f"{escape_markdown(offer.get('city') or 'Ville non renseignée')} · "
                f":material/work_outline: "
                f"{escape_markdown(offer.get('contract_type') or 'Contrat non renseigné')}"
            )
        with metric:
            st.metric("Indice de correspondance", format_score(score))
        if score is not None:
            st.progress(score)
        else:
            st.caption("Indice absent ou invalide dans la réponse de l’API.")
        st.divider()
        common_column, missing_column = st.columns(2)
        with common_column:
            st.markdown("**Compétences communes**")
            render_skills(offer.get("common_skills"))
        with missing_column:
            st.markdown("**Compétences à compléter**")
            render_skills(offer.get("missing_skills"), False)
        with st.expander(
            "Comprendre mon indice de correspondance",
            icon=":material/analytics:",
        ):
            parts = offer.get("parts")
            if not isinstance(parts, dict) or not parts:
                st.info("Le détail des composantes n’est pas disponible.")
            else:
                for key, value in parts.items():
                    label = PART_LABELS.get(
                        key, str(key).replace("_", " ").capitalize()
                    )
                    st.markdown(f"**{escape_markdown(label)}** — {format_score(value)}")
                    part = safe_score(value)
                    if part is not None:
                        st.progress(part)
                st.caption(
                    "Composantes retournées par le moteur. Aucun recalcul ni "
                    "pondération côté frontend."
                )
            st.caption(SCORE_NOTICE)


def render_warnings(warnings) -> None:
    """Affiche fidèlement les avertissements contrôlés du moteur."""
    if not isinstance(warnings, list):
        return
    for warning in warnings:
        if isinstance(warning, str) and warning.strip():
            st.warning(warning.strip())


def render_results(response: dict, source: str | None = None) -> None:
    st.info(SCORE_NOTICE)
    recommendations = response.get("recommendations", [])
    if not isinstance(recommendations, list):
        st.error("Le format des recommandations est invalide.")
        return
    render_warnings(response.get("warnings"))
    if source:
        st.caption(f"Source de l’analyse : {escape_markdown(source)}")
    if not recommendations:
        st.warning("Aucune recommandation n’a été trouvée pour ce profil.")
        return

    scores = [safe_score(offer.get("score")) for offer in recommendations]
    valid_scores = [score for score in scores if score is not None]
    with st.container(border=True, key="result_summary"):
        first, second, third = st.columns(3)
        first.metric("Offres recommandées", len(recommendations))
        second.metric(
            "Meilleur indice de correspondance",
            format_score(max(valid_scores) if valid_scores else None),
        )
        third.metric("Profil analysé", str(response.get("profile_id") or "N/D"))
    if response.get("engine_version"):
        st.caption(f"Version du moteur : {escape_markdown(response['engine_version'])}")
    st.subheader("Offres correspondantes")
    for index, offer in enumerate(recommendations):
        if isinstance(offer, dict):
            render_recommendation(offer, index)


def render_api_error(error) -> None:
    st.error(str(error))
    if getattr(error, "status_code", None) in {500, 502, 503, 504}:
        st.caption("Vérifiez le démarrage de FastAPI et EMATCHING_API_URL.")
