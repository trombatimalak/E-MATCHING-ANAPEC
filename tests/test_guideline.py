from ematching.guideline import guideline_label

PROFILE = {"desired_job": "comptable", "skills": "a|b|c|d", "years_experience": 3}


def offer(required, job="comptable", minimum=2):
    return {
        "target_job": job,
        "required_skills": required,
        "min_experience_years": minimum,
    }


def test_same_domain_with_half_of_skills_is_relevant():
    assert guideline_label(PROFILE, offer("a|b|c|x|y|z")) == 2


def test_same_domain_with_few_skills_is_partial():
    assert guideline_label(PROFILE, offer("a|x|y|z|u|v")) == 1


def test_other_domain_without_shared_skills_is_not_relevant():
    assert guideline_label(PROFILE, offer("x|y|z|u|v|w", job="rh")) == 0


def test_large_experience_gap_blocks_relevant_label():
    assert guideline_label(PROFILE, offer("a|b|c|x|y|z", minimum=6)) == 1
