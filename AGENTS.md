# Consignes permanentes du projet

## Périmètre

- Préserver les fonctionnalités existantes et travailler par petites phases vérifiables.
- Lire le `README.md`, `pyproject.toml`, les tests et les modules concernés avant toute modification.
- Appliquer KISS, DRY, SOLID, PEP 8 et l'injection de dépendances.
- Ne pas ajouter de technologie sans besoin validé.

## Matching et données

- Utiliser le `Recommender` de `src/ematching/prediction.py` ; ne pas créer un second moteur de matching.
- Garder le domaine de matching indépendant de FastAPI et de PostgreSQL.
- Ne pas utiliser de données sensibles dans le classement.
- Présenter le score comme un indice de correspondance, jamais comme une probabilité d'embauche.
- Ne jamais fabriquer de métriques ni de résultats.

## Tests et dépendances

- Les tests API doivent injecter un faux `Recommender` et ne doivent télécharger ni Qwen ni PyTorch.
- Signaler clairement tout composant simulé ou temporaire.
- Valider chaque phase avec les tests, Ruff, Black et les contrôles de données applicables.

## Livraison

- Séparer les travaux API, base de données, MLflow, Docker et Kubernetes en phases distinctes.
- Mettre à jour `HANDOVER.md` dans le même changement pour toute modification du projet.
- Ne pas pousser, fusionner ou ouvrir de pull request sans présenter auparavant les changements et les résultats.
