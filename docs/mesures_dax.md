# Mesures DAX

Toutes les mesures sont rangées dans la table `_Mesures`, par dossier. Le script complet est dans `powerbi/scripts/01_mesures.tmdl` (à coller dans la vue TMDL de Power BI Desktop).

| Dossier | Mesure | Définition | Format |
| --- | --- | --- | --- |
| 1. Montants | Dépense totale | Somme de depense_totale | € |
| 1. Montants | Montant remboursé | Somme de montant_rembourse | € |
| 1. Montants | Reste à charge | Somme de reste_a_charge | € |
| 1. Montants | Taux de remboursement | Montant remboursé ÷ Dépense totale (taux pondéré) | % |
| 1. Montants | Montant remboursé C2S | Montant remboursé pour les bénéficiaires de la C2S | € |
| 1. Montants | Part C2S | Montant remboursé C2S ÷ Montant remboursé | % |
| 1. Montants | Montant moyen par profil | Montant remboursé ÷ nombre de profils bénéficiaires | € |
| 2. Volumes | Nombre d'actes | Somme de nb_actes | nombre |
| 2. Volumes | Montant moyen par acte | Montant remboursé ÷ Nombre d'actes | € |
| 3. Évolutions | Montant remboursé M-1 | Montant du mois précédent (EDATE sur mois_soin, fonctionne sur plusieurs années) | € |
| 3. Évolutions | Évolution montant remboursé vs M-1 | (M − M-1) ÷ M-1, vide si pas de mois précédent | % |
| 3. Évolutions | Reste à charge M-1 / Évolution reste à charge vs M-1 | Même logique sur le reste à charge | €, % |
| 4. Qualité des données | Lignes taux négatif, Lignes taux supérieur à 100 %, Lignes taux manquant, Lignes totales, Part de lignes en anomalie | Comptages de contrôle | nombre, % |
| 5. Indicateur dynamique | Indicateur choisi, Titre indicateur choisi | Valeur et titre selon le choix de l'utilisateur (table ChoixMesure) | — |
| 6. Libellés | Source et période | Texte du pied de page, calculé à partir des données | texte |

## Changements par rapport à la version 1

| Avant | Après | Pourquoi |
| --- | --- | --- |
| Avg_Taux_Remboursement = AVERAGE(taux_remboursement) | Taux de remboursement = Montant remboursé ÷ Dépense totale | La moyenne simple donnait −3,6 milliards (lignes à dépense quasi nulle) ; le taux pondéré vaut 93,8 % |
| Reste_Charge_MoM recalculait dépense − remboursé | Évolution reste à charge vs M-1 utilise [Reste à charge] | Une seule définition |
| MoM basées sur le numéro de mois − 1 | M-1 basé sur la date (EDATE) | Fonctionne sur plusieurs années, janvier compris |
| Montant_moyen_par_beneficiaire | Montant moyen par profil | Un id_beneficiaire est un profil agrégé, pas une personne |
| Mesures dans F_REMBOURSEMENTS | Table _Mesures avec dossiers, descriptions, formats | Lisibilité |
