# Open DAMIR 2024 : où vont les remboursements de l'Assurance maladie ?

Tableau de bord Power BI sur les remboursements de soins de l'Assurance maladie en France (tous régimes), construit à partir des données ouvertes **Open DAMIR**.

> En 2024 : **157 Md€ remboursés** pour 168 Md€ de dépenses présentées, soit un taux de remboursement de **93,8 %** et un reste à charge de **10,5 Md€**.

![Vue temporelle](docs/captures/1_vue_temporelle.png)

## Questions traitées

- Comment évoluent les montants remboursés et le reste à charge au fil de l'année ?
- Quelles prestations pèsent le plus ?
- Comment les remboursements se répartissent-ils selon l'âge, le sexe, la région et le statut C2S ?
- Quelles différences entre les caisses régionales ?
- Les données sont-elles fiables ?

## Ce que montrent les données

- La **pharmacie remboursée à 65 %** est le premier poste : 16,4 Md€.
- Les **femmes** concentrent 52 % des montants remboursés (82,2 Md€ contre 73,2 Md€).
- Les **40-49 ans** et les **80 ans et plus** sont les tranches d'âge les plus remboursées (23,7 et 23,0 Md€).
- Les bénéficiaires de la **C2S** représentent 24 % des remboursements (37,8 Md€).
- **Août** est le mois le plus bas (11,2 Md€), **juillet** le plus haut (14,3 Md€).

## Le rapport

| Organismes sociaux | Prestations |
| --- | --- |
| ![Organismes sociaux](docs/captures/2_organismes_sociaux.png) | ![Prestations](docs/captures/3_prestations.png) |
| **Bénéficiaires** | **Qualité des données** |
| ![Bénéficiaires](docs/captures/4_beneficiaires.png) | ![Qualité des données](docs/captures/5_qualite_des_donnees.png) |

Points clés de la conception :

- **Taux de remboursement pondéré** (montant remboursé ÷ dépense totale). La moyenne simple des taux par ligne donnait un résultat faussé par les valeurs aberrantes.
- **Page Qualité des données** : lignes à taux négatif, supérieur à 100 % ou manquant, avec leurs explications.
- Mesures nommées en français, thème aux couleurs de l'Assurance Maladie.

## Démarche

```
Open DAMIR (fichiers mensuels, ameli.fr)
        │  téléchargement automatique
        ▼
DuckDB : décodage des variables, agrégation
        │  schéma en étoile
        ▼
Parquet : F_REMBOURSEMENTS + 4 dimensions
        │
        ▼
Power BI : modèle, mesures DAX, rapport
```

1. **Extraction** des fichiers mensuels Open DAMIR (environ 1 Go chacun).
2. **Transformation** avec DuckDB : libellés issus du descriptif officiel, agrégation, calcul du reste à charge et du taux.
3. **Modélisation en étoile** : une table de faits de 9,4 millions de lignes et quatre dimensions.
4. **Restitution** dans Power BI avec des mesures DAX documentées.

| Table | Rôle | Lignes |
| --- | --- | --- |
| F_REMBOURSEMENTS | Dépense, montant remboursé, reste à charge, actes, taux | 9 442 957 |
| D_BENEFICIAIRE | Tranche d'âge, sexe, région, statut C2S | 1 034 |
| D_PRESTATION | Nature de prestation, type de remboursement | 3 595 |
| D_ORGANISME | Caisse régionale | 14 |
| D_TEMPS | Mois et trimestre de soins | 12 |

Pour aller plus loin : [dictionnaire des données](docs/dictionnaire_donnees.md) · [mesures DAX](docs/mesures_dax.md).

## Reproduire le projet

1. Lancer `pipeline/run_pipeline.bat` (Python 3.11+ requis) : il télécharge les mois publiés et produit les fichiers Parquet dans `data/model/`.
2. Ouvrir `powerbi/OpenDamir_v3.pbip` dans Power BI Desktop.
3. Dans *Transformer les données > Gérer les paramètres*, faire pointer **DossierDonnees** vers le dossier `data` du projet (par défaut `C:\OpenDamir\data\`), puis **Actualiser**.

Les données ne sont pas versionnées (trop volumineuses) : le pipeline les reconstruit.

## Limites

- Open DAMIR est agrégé : un « bénéficiaire » est un profil (âge × sexe × région × C2S), pas une personne.
- 1 011 prestations ont un type de remboursement inconnu.
- Environ 0,5 % des lignes ont un taux négatif ou supérieur à 100 % (régularisations), signalées dans le rapport.

## Outils

Python · DuckDB · SQL · Parquet · Power BI · DAX · Power Query

## Source

Open DAMIR, Caisse nationale de l'Assurance maladie, données ouvertes sous Licence Ouverte. Projet réalisé dans le cadre du Master 1 MIAGE.

Auteur : Boubacar Dembélé
