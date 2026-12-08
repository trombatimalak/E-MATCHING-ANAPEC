"""Critères (variables) calculés pour une paire profil-offre.

Chaque critère vaut entre 0 et 1 et se lit simplement, pour pouvoir expliquer le
score à l'utilisateur. Ne sont JAMAIS utilisés : le métier source
(source_occupation_uri, desired_job, target_job), qui sert à calculer les labels
provisoires (fuite de données), ni le nom, l'âge, le genre ou la photo.
"""

import math

SEP = "|"
EDUCATION_RANK = {"Bac": 1, "Bac+2": 2, "Bac+3": 3, "Bac+5": 5}
UNKNOWN = 0.5  # valeur neutre quand l'information manque (ni bonus, ni pénalité)
FORBIDDEN = ("source_occupation_uri", "desired_job", "target_job")


def split_skills(value) -> list[str]:
    """« a|b|c » -> ["a", "b", "c"] (liste vide si la valeur manque)."""
    if isinstance(value, (list, set, tuple)):
        return list(value)
    if not isinstance(value, str):
        return []
    return [item.strip() for item in value.split(SEP) if item.strip()]


def _missing(value) -> bool:
    return value is None or (isinstance(value, float) and math.isnan(value))


def coverage(owned: list[str], wanted: list[str]) -> float:
    """Part des compétences voulues que le profil possède (libellés identiques)."""
    if not wanted:
        return 1.0  # l'offre ne demande rien de particulier
    return len(set(owned) & set(wanted)) / len(set(wanted))


def experience_score(years, min_years) -> float:
    """1 si l'expérience suffit ; sinon la part atteinte (2 ans sur 4 -> 0,5)."""
    if _missing(years):
        return UNKNOWN
    if _missing(min_years) or min_years <= 0:
        return 1.0
    return min(float(years) / float(min_years), 1.0)


def education_score(profile_level, offer_level) -> float:
    """1 si le diplôme est suffisant, 0,5 s'il manque un niveau, 0 sinon."""
    have, need = EDUCATION_RANK.get(profile_level), EDUCATION_RANK.get(offer_level)
    if have is None or need is None:
        return UNKNOWN
    if have >= need:
        return 1.0
    return 0.5 if need - have <= 1 else 0.0


# Régions administratives du Maroc (villes connues du projet).
REGIONS = {
    "Tanger": "Tanger-Tétouan-Al Hoceïma",
    "Tétouan": "Tanger-Tétouan-Al Hoceïma",
    "Oujda": "Oriental",
    "Nador": "Oriental",
    "Fès": "Fès-Meknès",
    "Meknès": "Fès-Meknès",
    "Rabat": "Rabat-Salé-Kénitra",
    "Salé": "Rabat-Salé-Kénitra",
    "Kénitra": "Rabat-Salé-Kénitra",
    "Béni Mellal": "Béni Mellal-Khénifra",
    "Casablanca": "Casablanca-Settat",
    "Mohammedia": "Casablanca-Settat",
    "El Jadida": "Casablanca-Settat",
    "Settat": "Casablanca-Settat",
    "Marrakech": "Marrakech-Safi",
    "Safi": "Marrakech-Safi",
    "Agadir": "Souss-Massa",
    "Laâyoune": "Laâyoune-Sakia El Hamra",
}
SAME_REGION = 0.5

# Niveau d'un poste d'après son intitulé : 1 = junior, 2 = confirmé, 3 = senior.
JUNIOR_WORDS = ("assistant", "agent", "aide", "stagiaire", "apprenti", "junior")
SENIOR_WORDS = ("responsable", "chef", "expert", "directeur", "manager", "senior")
# Niveau d'un profil d'après son expérience : moins de 2 ans = junior, 2 à 4 ans =
# confirmé, 5 ans et plus = senior.
LEVEL_YEARS = (2, 5)


def location_score(profile_city, offer_city) -> float:
    """1 si même ville, 0,5 si même région (Fès et Meknès…), 0 sinon."""
    if _missing(profile_city) or _missing(offer_city):
        return UNKNOWN
    if profile_city == offer_city:
        return 1.0
    region = REGIONS.get(profile_city)
    return SAME_REGION if region and region == REGIONS.get(offer_city) else 0.0


def job_level(title, contract=None) -> int | None:
    """Niveau d'un poste : un stage est junior ; sinon d'après les mots du titre."""
    if contract == "Stage":
        return 1
    if _missing(title):
        return None
    words = str(title).lower().replace("-", " ").split()
    if any(word.startswith(JUNIOR_WORDS) for word in words):
        return 1
    if any(word.startswith(SENIOR_WORDS) for word in words):
        return 3
    return 2


def profile_level(years) -> int | None:
    if _missing(years):
        return None
    return 1 + sum(float(years) >= limit for limit in LEVEL_YEARS)


def level_score(years, title, contract=None) -> float:
    """1 si le niveau du poste correspond à l'expérience, 0,5 pour un niveau
    d'écart, 0 pour deux. Pénalise surtout la surqualification (un poste
    d'assistant ou un stage pour 5 ans d'expérience) : le manque d'expérience
    est déjà mesuré par experience_score."""
    have, need = profile_level(years), job_level(title, contract)
    if have is None or need is None:
        return UNKNOWN
    return {0: 1.0, 1: 0.5}.get(abs(have - need), 0.0)


def contract_score(preference, contract) -> float | None:
    """1 si le contrat fait partie des préférences du candidat (« CDI|CDD »),
    0 sinon ; None si le candidat n'a pas indiqué de préférence (critère ignoré)."""
    wanted = split_skills(preference)
    if not wanted or _missing(contract):
        return None
    return 1.0 if contract in wanted else 0.0


def pair_features(profile: dict, offer: dict) -> dict[str, float]:
    """Critères « règles » d'une paire (sans le sens : voir matching/semantic.py)."""
    owned = split_skills(profile.get("skills"))
    parts = {
        "skills_exact": coverage(owned, split_skills(offer.get("required_skills"))),
        "nice_to_have": coverage(owned, split_skills(offer.get("nice_to_have_skills"))),
        "experience": experience_score(
            profile.get("years_experience"), offer.get("min_experience_years")
        ),
        "education": education_score(
            profile.get("education_level"), offer.get("education_level")
        ),
        "location": location_score(profile.get("city"), offer.get("city")),
        "level": level_score(
            profile.get("years_experience"),
            offer.get("title"),
            offer.get("contract_type"),
        ),
    }
    contract = contract_score(
        profile.get("contract_preference"), offer.get("contract_type")
    )
    if contract is not None:  # seulement si le candidat a indiqué une préférence
        parts["contract"] = contract
    return parts
