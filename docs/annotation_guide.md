# Guide d'annotation des paires profil-offre

## Objectif
Juger si une offre est une recommandation raisonnable pour un profil.
Fichier à remplir : `data/processed/annotation_sample.csv`
(colonnes `label_annotator_a` et `label_annotator_b`).

## Grille
| Label | Signification | Critères |
|---|---|---|
| 2 | Pertinent | Métier correspondant, au moins la moitié des compétences requises couvertes, expérience suffisante |
| 1 | Partiellement pertinent | Métier proche, compétences partielles ou expérience insuffisante |
| 0 | Non pertinent | Domaine différent ou compétences essentielles absentes |

## Critères
- **Obligatoires** : domaine du poste et compétences requises.
- **Souhaitables** : niveau d'études, ville, langues.

## Règles
- Ne pas utiliser le nom, la photo, l'âge, le genre ni d'autres attributs sensibles.
- Annoter sans regarder `silver_label` ni `pair_type` (volontairement absents du fichier).
- En cas de doute, choisir le label inférieur.

## Procédure
1. Deux annotateurs remplissent au moins 100 paires communes.
2. Calculer l'accord (kappa de Cohen) et lister les désaccords.
3. Trancher ensemble, puis répartir le reste de l'échantillon.
4. Comparer les labels humains aux labels provisoires pour mesurer leur fiabilité.
## Règles de décision (v2, après arbitrage à deux annotateurs)
- **2 (pertinent)** : même domaine, au moins la moitié des compétences requises
  couvertes (3 sur 6) et écart d'expérience d'au plus 1 an.
- **1 (partiel)** : même domaine mais moins de la moitié des compétences couvertes
  ou écart d'expérience supérieur à 1 an ; ou domaine différent avec au moins
  2 compétences requises en commun.
- **0 (non pertinent)** : domaine différent avec moins de 2 compétences en commun.
- Diplôme et ville sont des critères souhaitables : ils ne changent pas le label.
- Un profil surqualifié face à une offre plus junior est noté 1 s'il n'a aucune
  compétence en commun.