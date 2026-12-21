# Dictionnaire des données

Source : Open DAMIR, base des remboursements de l'Assurance maladie tous régimes confondus, publiée par la Cnam. Période couverte : soins de janvier à décembre 2024. Le descriptif officiel des variables est dans `data/raw/2024_descriptif-variables_open-damir-base-complete.xlsx`.

Open DAMIR est une base **agrégée** : chaque ligne est un croisement (profil de bénéficiaire × prestation × caisse × mois) et non un soin individuel. Un « bénéficiaire » est donc un profil (tranche d'âge × sexe × région × statut C2S), pas une personne.

## Modèle en étoile

```
                 D_TEMPS (12 mois)
                        |
D_BENEFICIAIRE ---- F_REMBOURSEMENTS ---- D_PRESTATION
 (1 034 profils)   (9,4 M lignes)         (3 595 prestations)
                        |
                 D_ORGANISME (14 caisses régionales)
```

Toutes les relations sont de type plusieurs-à-un, filtrage simple, de la table de faits vers les dimensions.

## F_REMBOURSEMENTS (faits)

| Colonne | Type | Description | Variable Open DAMIR |
| --- | --- | --- | --- |
| id_beneficiaire | entier | Clé vers D_BENEFICIAIRE | — |
| id_organisme | entier | Clé vers D_ORGANISME | — |
| id_prestation | entier | Clé vers D_PRESTATION | — |
| id_temps | entier | Clé vers D_TEMPS | — |
| nb_actes | décimal | Nombre d'actes (dénombrement) | PRS_ACT_QTE |
| depense_totale | décimal (€) | Montant de la dépense présentée | PRS_PAI_MNT |
| montant_rembourse | décimal (€) | Montant versé par l'Assurance maladie | PRS_REM_MNT |
| reste_a_charge | décimal (€) | depense_totale − montant_rembourse | calculé |
| taux_remboursement | décimal | montant_rembourse / depense_totale, par ligne | calculé |

## D_BENEFICIAIRE

| Colonne | Description | Variable Open DAMIR |
| --- | --- | --- |
| id_beneficiaire | Clé du profil | — |
| tranche_age, libelle_age | Tranche d'âge au moment des soins (0-19 ans … 80 ans et +) | AGE_BEN_SNDS |
| sexe, libelle_sexe | Sexe du bénéficiaire | BEN_SEX_COD |
| region, libelle_region | Région de résidence | BEN_RES_REG |
| statut_cmu, libelle_statut_cmu | Bénéficiaire ou non de la Complémentaire santé solidaire (C2S) | BEN_CMU_TOP |

## D_PRESTATION

| Colonne | Description | Variable Open DAMIR |
| --- | --- | --- |
| id_prestation | Clé | — |
| nature_prestation, libelle_nature_prestation | Nature de la prestation (consultation, pharmacie, acte technique…, 1 004 libellés) | PRS_NAT |
| type_remboursement, libelle_remboursement | Part légale, ticket modérateur C2S, Alsace-Moselle… | PRS_REM_TYP |

## D_ORGANISME

| Colonne | Description | Variable Open DAMIR |
| --- | --- | --- |
| id_organisme | Clé | — |
| code_organisme, libelle_organisme | Région de l'organisme qui liquide le remboursement | ORG_CLE_REG |

## D_TEMPS

| Colonne | Description | Variable Open DAMIR |
| --- | --- | --- |
| id_temps | Clé | — |
| mois_soin | Premier jour du mois de soins | SOI_ANN, SOI_MOI |
| annee_soin, mois, trimestre | Année, numéro de mois, trimestre (T1 à T4) | — |

## Table de contrôle : distribution_cles_dim

Nombre de lignes de la base brute par valeur de chaque variable codée (32 variables). Sert à la page « Qualité des données ».

## Limites connues

- 1 011 prestations ont un type de remboursement « VALEUR INCONNUE » (56 Md€ remboursés). On ne peut donc pas isoler proprement la part légale (types 0 et 1).
- 51 855 lignes ont un taux négatif et 51 885 un taux supérieur à 100 % (régularisations, tickets modérateurs C2S). Elles sont gardées et comptées sur la page « Qualité des données ».
- 2 040 546 lignes n'ont pas de taux (dépense nulle).
