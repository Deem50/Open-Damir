# Open DAMIR 2024 : analyse des remboursements de l'Assurance maladie

Tableau de bord Power BI sur les remboursements de soins de l'Assurance maladie en France (tous régimes), de janvier à décembre 2024, construit à partir des données ouvertes Open DAMIR.

> 157 Md€ remboursés pour 168 Md€ de dépenses présentées en 2024, soit un taux de remboursement de 93,8 % et un reste à charge de 10,5 Md€.

## Questions traitées

- Comment évoluent les montants remboursés et le reste à charge au fil de l'année ?
- Quelles prestations pèsent le plus dans les remboursements ?
- Comment les remboursements se répartissent-ils selon l'âge, le sexe, la région et le statut C2S des bénéficiaires ?
- Quelles différences entre les caisses régionales ?
- Quelle est la qualité des données (taux aberrants, valeurs inconnues) ?

## Quelques constats

- La pharmacie remboursée à 65 % est le premier poste : 16,4 Md€.
- Les femmes concentrent 52 % des montants remboursés (82,2 Md€ contre 73,2 Md€ pour les hommes).
- Les 40-49 ans et les 80 ans et plus sont les deux tranches d'âge les plus remboursées (23,7 et 23,0 Md€).
- Les bénéficiaires de la C2S représentent 37,8 Md€, soit 24 % des remboursements.
- Août est le mois le plus bas (11,2 Md€ remboursés), juillet le plus haut (14,3 Md€).

## Démarche

```
Open DAMIR (fichiers mensuels depuis 2024, ameli.fr)
        │  téléchargement automatique (pipeline/)
        ▼
DuckDB (script Python) : décodage des variables, agrégation
        │  construction du schéma en étoile
        ▼
Fichiers Parquet : F_REMBOURSEMENTS + D_BENEFICIAIRE, D_PRESTATION, D_ORGANISME, D_TEMPS
        │  import (paramètre DossierDonnees)
        ▼
Power BI : modèle, mesures DAX, rapport de 6 pages
```

1. **Extraction** : téléchargement des 12 fichiers mensuels Open DAMIR 2024.
2. **Transformation** dans DuckDB avec DBeaver : jointure des libellés à partir du descriptif officiel des variables, filtrage, agrégation, calcul du reste à charge et du taux.
3. **Modélisation** en étoile : une table de faits (9,4 millions de lignes) et quatre dimensions, exportées en Parquet.
4. **Restitution** dans Power BI : mesures DAX documentées, thème graphique, pages thématiques.

## Le modèle

| Table | Rôle | Lignes |
| --- | --- | --- |
| F_REMBOURSEMENTS | Faits : dépense, montant remboursé, reste à charge, nombre d'actes, taux | 9 442 957 |
| D_BENEFICIAIRE | Profil : tranche d'âge, sexe, région, statut C2S | 1 034 |
| D_PRESTATION | Nature de prestation et type de remboursement | 3 595 |
| D_ORGANISME | Caisse régionale qui rembourse | 14 |
| D_TEMPS | Mois de soins, trimestre | 12 |

Détail des colonnes : [docs/dictionnaire_donnees.md](docs/dictionnaire_donnees.md). Détail des mesures : [docs/mesures_dax.md](docs/mesures_dax.md).

## Le rapport (version 3)

La version 3 repart du rapport d'origine (V1) et en garde la structure, le logo et les couleurs de l'Assurance Maladie.

| Page | Contenu |
| --- | --- |
| Vue temporelle | Indicateurs clés (montant remboursé, reste à charge, taux pondéré, actes), évolution par trimestre et par mois, détail mensuel |
| Organismes sociaux | Comparaison des caisses régionales, indicateur au choix |
| Prestations | Top 5 des postes de remboursement, top 4 des prestations par trimestre |
| Bénéficiaires | Âge, sexe, région, statut C2S |
| Qualité des données | Contrôles sur les taux, anomalies par mois, distribution des codes |

Ce qui change par rapport à la V1 :

- **Taux de remboursement pondéré** (montant remboursé ÷ dépense totale = 93,8 %). La moyenne simple des taux par ligne donnait un résultat absurde à cause des valeurs aberrantes.
- **Mesures nommées en français** (Montant remboursé, Reste à charge, Part C2S…), titres et en-têtes lisibles, trimestres notés T1 à T4.
- **Thème aux couleurs de l'Assurance Maladie** (bleu #214294), cartes et graphiques harmonisés.
- **Nouvelle page Qualité des données** : lignes à taux négatif, supérieur à 100 % ou manquant, et explications.

Captures d'écran : dossier [docs/captures](docs/captures).

## Ouvrir le projet

1. Installer Power BI Desktop (gratuit, Windows).
2. Ouvrir `powerbi/OpenDamir_v3.pbip`. Les données sont déjà chargées dans le projet.
3. Les requêtes lisent les fichiers via le paramètre **DossierDonnees** (par défaut `C:\Projets\OpenDamir\data\`). Si le projet est déplacé, changer ce paramètre dans Transformer les données > Gérer les paramètres, puis Actualiser.

Les données (environ 130 Mo) ne sont pas versionnées dans Git.

## Mettre à jour les données (2024 à aujourd'hui)

Le script `pipeline/opendamir_pipeline.py` remplace l'étape DBeaver manuelle. Il couvre tous les mois de soins depuis janvier 2024 (réglable dans `pipeline/config.json`, clé `mois_debut`) jusqu'au dernier mois publié.

1. Installer Python 3.11 ou plus (python.org, cocher « Add to PATH »).
2. Double-cliquer sur `pipeline/run_pipeline.bat`. La première fois il crée un environnement Python et installe DuckDB, requests et openpyxl.
3. Le script, pour chaque mois publié pas encore traité :
   - télécharge le fichier `A{AAAAMM}.csv.gz` sur open-data-assurance-maladie.ameli.fr (environ 1 Go, réessaie si le site est saturé) ;
   - l'agrège avec DuckDB par mois de soins, profil bénéficiaire, caisse et prestation, puis supprime le fichier brut ;
   - garde l'agrégat dans `data/staging/` et note le mois dans `data/staging/etat.json`.
4. Il reconstruit ensuite les 5 fichiers Parquet de `data/model/` (mêmes colonnes qu'avant, libellés tirés du descriptif officiel dans `data/ref/`) et `data/quality/distribution_cles_dim.csv`.
5. Dans Power BI, cliquer sur **Actualiser**.

Pour automatiser : lancer une fois `pipeline/install_tache_planifiee.bat`, qui crée une tâche Windows le 20 de chaque mois à 3 h (Open DAMIR publie un mois environ 2 mois après). Power BI Desktop ne s'actualise pas seul : il faut cliquer sur Actualiser à l'ouverture, ou publier sur Power BI Service avec une passerelle pour une actualisation planifiée.

Options : `run_pipeline.bat --reconstruire` reconstruit le modèle à partir de `data/staging/` sans rien télécharger. Le journal est dans `logs/pipeline.log`.

Premier lancement : une trentaine de fichiers d'environ 1 Go, compter plusieurs heures et 6 Go d'espace libre (un seul fichier brut à la fois).

## Arborescence

```
OpenDamir/
├── README.md
├── data/
│   ├── ref/        descriptif officiel des variables Open DAMIR
│   ├── raw/        fichiers mensuels en cours de traitement (hors Git)
│   ├── staging/    agrégats mensuels et état du pipeline (hors Git)
│   ├── model/      tables du schéma en étoile (.parquet, hors Git)
│   └── quality/    volumétrie des variables codées
├── pipeline/
│   ├── opendamir_pipeline.py   téléchargement + agrégation DuckDB + schéma en étoile
│   ├── config.json             mois de début, dossier, mémoire DuckDB
│   ├── run_pipeline.bat        lancement (installe les dépendances la 1re fois)
│   └── install_tache_planifiee.bat  tâche Windows mensuelle
├── powerbi/
│   ├── OpenDamir_v3.pbip       projet Power BI, version actuelle (format texte, versionné)
│   ├── OpenDamir_v2.pbip       essai précédent, non retenu
│   ├── theme_opendamir.json    thème graphique
│   └── scripts/                scripts TMDL des mesures et du paramètre
├── docs/
│   ├── dictionnaire_donnees.md
│   ├── mesures_dax.md
│   └── captures/
└── _archive/       versions précédentes du rapport
```

## Limites

- Open DAMIR est agrégé : un « bénéficiaire » est un profil (âge × sexe × région × statut C2S), pas une personne.
- 1 011 prestations ont un type de remboursement inconnu, ce qui empêche d'isoler proprement la part légale.
- Environ 0,5 % des lignes ont un taux négatif ou supérieur à 100 % (régularisations) ; elles sont signalées sur la page Qualité des données.

## Outils

DBeaver · DuckDB · SQL · Parquet · Power BI Desktop · DAX · Power Query

## Source

Open DAMIR, Caisse nationale de l'Assurance maladie, données ouvertes sous Licence Ouverte. Projet réalisé dans le cadre du Master 1 MIAGE.

Auteur : Boubacar
