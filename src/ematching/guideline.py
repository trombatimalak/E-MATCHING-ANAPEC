"""Règle de décision écrite du guide d'annotation (aide à l'arbitrage)."""

SEP = "|"
MAX_EXPERIENCE_GAP = 1
MIN_SHARED_OTHER_DOMAIN = 2


def guideline_label(profile: dict, offer: dict) -> int:
    """Label 0, 1 ou 2 selon la règle écrite : domaine, couverture, expérience."""
    required = [s.strip() for s in offer["required_skills"].split(SEP) if s.strip()]
    have = {s.strip() for s in profile["skills"].split(SEP)}
    shared = sum(skill in have for skill in required)
    gap = max(0, int(offer["min_experience_years"]) - int(profile["years_experience"]))
    if profile["desired_job"] == offer["target_job"]:
        half = shared * 2 >= len(required)
        return 2 if half and gap <= MAX_EXPERIENCE_GAP else 1
    return 1 if shared >= MIN_SHARED_OTHER_DOMAIN else 0
