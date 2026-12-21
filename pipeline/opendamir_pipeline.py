"""
Pipeline Open DAMIR -> schéma en étoile (Parquet) pour le rapport Power BI.

Ce que fait le script, à chaque lancement :
  1. Il liste les fichiers mensuels publiés par l'Assurance Maladie (A{AAAAMM}.csv.gz)
     depuis le mois de début (config.json) jusqu'à aujourd'hui.
  2. Il télécharge seulement les mois qui ne sont pas encore traités.
  3. Il agrège chaque fichier avec DuckDB (≈ 1 Go compressé -> quelques dizaines de Mo)
     et supprime le fichier brut pour économiser la place (option "garder_bruts").
  4. Il reconstruit les tables du modèle dans data/model/ :
     F_REMBOURSEMENTS, D_BENEFICIAIRE, D_PRESTATION, D_ORGANISME, D_TEMPS
     et le fichier de contrôle data/quality/distribution_cles_dim.csv.

Les noms et types de colonnes sont identiques à ceux que lit le rapport Power BI :
après le script, il suffit de cliquer sur « Actualiser » dans Power BI.

Utilisation :
    python pipeline/opendamir_pipeline.py              # mise à jour normale
    python pipeline/opendamir_pipeline.py --reconstruire   # reconstruit le modèle sans rien télécharger
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import re
import shutil
import sys
import time
from pathlib import Path

import duckdb
import openpyxl
import requests

RACINE = Path(__file__).resolve().parent.parent
CONFIG = json.loads((Path(__file__).resolve().parent / "config.json").read_text(encoding="utf-8"))

DATA = RACINE / CONFIG.get("dossier_donnees", "data")
RAW = DATA / "raw"            # fichiers .csv.gz téléchargés (temporaires)
STAGING = DATA / "staging"    # un Parquet agrégé par mois de flux
MODEL = DATA / "model"        # tables lues par Power BI
QUALITY = DATA / "quality"
REF = DATA / "ref"            # descriptif officiel des variables (libellés)
ETAT = STAGING / "etat.json"  # mois déjà traités

SITE = "https://open-data-assurance-maladie.ameli.fr/depenses/"
LISTE = SITE + "download.php?Dir_Rep=Open_DAMIR&Annee={annee}"

# Variables dont on garde la distribution brute (page « Qualité des données »)
VARIABLES_CONTROLE = ["ASU_NAT", "ATT_NAT", "BEN_CMU_TOP", "BEN_QLT_COD", "BEN_RES_REG",
                      "BEN_SEX_COD", "AGE_BEN_SNDS", "ORG_CLE_REG", "PRS_REM_TYP"]

log = logging.getLogger("opendamir")


# --------------------------------------------------------------------------- utilitaires
def mois_entre(debut: str, fin: dt.date) -> list[str]:
    a, m = int(debut[:4]), int(debut[5:7])
    res = []
    while (a, m) <= (fin.year, fin.month):
        res.append(f"{a}{m:02d}")
        a, m = (a + 1, 1) if m == 12 else (a, m + 1)
    return res


def lire_etat() -> dict:
    return json.loads(ETAT.read_text(encoding="utf-8")) if ETAT.exists() else {"traites": {}}


def ecrire_etat(etat: dict) -> None:
    ETAT.write_text(json.dumps(etat, indent=2, ensure_ascii=False), encoding="utf-8")


# --------------------------------------------------------------------------- téléchargement
def ouvrir_liste(session: requests.Session, annee: int) -> dict[str, str]:
    """Renvoie {AAAAMM: url} pour une année. Le site limite le nombre de connexions :
    on réessaie tant qu'il répond « trop d'utilisateurs connectés »."""
    for essai in range(CONFIG.get("essais_site", 20)):
        r = session.get(LISTE.format(annee=annee), timeout=60)
        r.encoding = "iso-8859-1"
        if "trop d'utilisateurs" in r.text:
            log.info("Site occupé (liste %s), nouvel essai dans 60 s…", annee)
            time.sleep(60)
            continue
        liens = re.findall(r'href="\./(download_file\.php\?token=[0-9a-f]+&file=Open_DAMIR/A(\d{6})\.csv\.gz)"', r.text)
        return {mois: SITE + lien for lien, mois in liens}
    raise RuntimeError(f"Le site Open DAMIR est resté occupé, liste {annee} non lue.")


def telecharger(session: requests.Session, annee: int, mois: str, cible: Path) -> None:
    """Télécharge un fichier mensuel. Le site refuse souvent (trop d'utilisateurs, quota) :
    on redemande alors un lien neuf (le jeton expire) et on attend de plus en plus longtemps."""
    tmp = cible.with_suffix(".part")
    attente = 60
    for essai in range(1, CONFIG.get("essais_site", 30) + 1):
        url = ouvrir_liste(session, annee).get(mois)
        if not url:
            raise RuntimeError(f"Lien introuvable pour {mois}")
        with session.get(url, stream=True, timeout=120) as r:
            r.raise_for_status()
            if "html" in r.headers.get("Content-Type", ""):
                texte = re.sub(r"<[^>]+>", " ", r.text)
                texte = re.sub(r"\s+", " ", texte).strip()[:160]
                log.info("Refus du site (essai %s) : %s. Nouvel essai dans %s min.", essai, texte or "page HTML", attente // 60)
                time.sleep(attente)
                attente = min(attente * 2, 900)
                continue
            total = int(r.headers.get("Content-Length", 0))
            fait = 0
            with open(tmp, "wb") as f:
                for bloc in r.iter_content(chunk_size=8 * 1024 * 1024):
                    f.write(bloc)
                    fait += len(bloc)
            if total and fait != total:
                log.info("Téléchargement coupé (%s / %s octets), on recommence.", fait, total)
                time.sleep(attente)
                continue
        tmp.replace(cible)
        return
    raise RuntimeError(f"Le site refuse toujours le fichier A{mois}.csv.gz")


# --------------------------------------------------------------------------- agrégation d'un mois
SQL_AGREGAT = """
COPY (
  WITH src AS (
    SELECT
      TRY_CAST(SOI_ANN AS INTEGER)      AS soi_ann,
      TRY_CAST(SOI_MOI AS INTEGER)      AS soi_moi,
      TRY_CAST(AGE_BEN_SNDS AS INTEGER) AS tranche_age,
      TRY_CAST(BEN_SEX_COD AS INTEGER)  AS sexe,
      TRY_CAST(BEN_RES_REG AS INTEGER)  AS region,
      TRY_CAST(BEN_CMU_TOP AS INTEGER)  AS statut_cmu,
      TRY_CAST(ORG_CLE_REG AS INTEGER)  AS code_organisme,
      TRY_CAST(PRS_NAT AS INTEGER)      AS nature_prestation,
      TRY_CAST(PRS_REM_TYP AS INTEGER)  AS type_remboursement,
      TRY_CAST(PRS_ACT_QTE AS DOUBLE)   AS nb_actes,
      TRY_CAST(PRS_PAI_MNT AS DOUBLE)   AS depense,
      TRY_CAST(PRS_REM_MNT AS DOUBLE)   AS rembourse
    FROM read_csv('{fichier}', delim=';', header=true, all_varchar=true, ignore_errors=true)
  )
  SELECT soi_ann, soi_moi, tranche_age, sexe, region, statut_cmu, code_organisme,
         nature_prestation, type_remboursement,
         SUM(nb_actes)  AS nb_actes,
         SUM(depense)   AS depense_totale,
         SUM(rembourse) AS montant_rembourse,
         COUNT(*)       AS nb_lignes_source
  FROM src
  WHERE soi_ann IS NOT NULL AND soi_moi BETWEEN 1 AND 12
  GROUP BY ALL
) TO '{sortie}' (FORMAT PARQUET, COMPRESSION ZSTD);
"""

SQL_DISTRIB = """
COPY (
  {unions}
) TO '{sortie}' (FORMAT PARQUET);
"""


def agreger_mois(con: duckdb.DuckDBPyConnection, fichier: Path, mois: str) -> None:
    sortie = STAGING / f"flux_{mois}.parquet"
    con.execute(SQL_AGREGAT.format(fichier=fichier.as_posix(), sortie=sortie.as_posix()))
    unions = "\nUNION ALL\n".join(
        f"SELECT '{v.lower()}' AS variable, TRY_CAST({v} AS INTEGER) AS valeur, COUNT(*) AS nb "
        f"FROM read_csv('{fichier.as_posix()}', delim=';', header=true, all_varchar=true, ignore_errors=true) GROUP BY 2"
        for v in VARIABLES_CONTROLE)
    con.execute(SQL_DISTRIB.format(unions=unions, sortie=(STAGING / f"distrib_{mois}.parquet").as_posix()))


# --------------------------------------------------------------------------- libellés
def lire_libelles() -> dict[str, dict[int, str]]:
    """Lit la feuille « MOD OPEN DAMIR » du descriptif officiel le plus récent de data/ref."""
    fichiers = sorted(REF.glob("*descriptif*open-damir*.xlsx"))
    if not fichiers:
        raise FileNotFoundError("Descriptif des variables introuvable dans data/ref/")
    wb = openpyxl.load_workbook(fichiers[-1], read_only=True)
    ws = wb["MOD OPEN DAMIR"]
    mods: dict[str, dict[int, str]] = {}
    courant = None
    for a, b, *_ in ws.iter_rows(values_only=True):
        if isinstance(a, str) and re.fullmatch(r"[A-Z0-9_]+", a.strip()) and "_" in a and b:
            courant = a.strip(); mods[courant] = {}
        elif courant and a is not None and b is not None:
            try:
                mods[courant][int(str(a).strip())] = str(b).strip()
            except ValueError:
                pass
    log.info("Libellés lus dans %s", fichiers[-1].name)
    return mods


# --------------------------------------------------------------------------- construction du modèle
def construire_modele(con: duckdb.DuckDBPyConnection) -> None:
    debut = CONFIG["mois_debut"]  # 'AAAA-MM' : premier mois de soins gardé
    a0, m0 = int(debut[:4]), int(debut[5:7])
    flux = (STAGING / "flux_*.parquet").as_posix()
    mods = lire_libelles()

    # Tables de libellés -> DuckDB
    for var, nom in [("AGE_BEN_SNDS", "lib_age"), ("BEN_SEX_COD", "lib_sexe"), ("BEN_RES_REG", "lib_region"),
                     ("BEN_CMU_TOP", "lib_cmu"), ("ORG_CLE_REG", "lib_org"), ("PRS_NAT", "lib_prs"),
                     ("PRS_REM_TYP", "lib_rem")]:
        lignes = list(mods.get(var, {}).items()) or [(-1, "")]
        con.execute(f"CREATE OR REPLACE TEMP TABLE {nom}(code INTEGER, libelle VARCHAR)")
        con.executemany(f"INSERT INTO {nom} VALUES (?, ?)", lignes)

    con.execute(f"""
      CREATE OR REPLACE TEMP TABLE agg AS
      SELECT soi_ann, soi_moi, tranche_age, sexe, region, statut_cmu, code_organisme,
             nature_prestation, type_remboursement,
             SUM(nb_actes) nb_actes, SUM(depense_totale) depense_totale, SUM(montant_rembourse) montant_rembourse
      FROM read_parquet('{flux}')
      WHERE (soi_ann, soi_moi) >= ({a0}, {m0})
        AND make_date(soi_ann, soi_moi, 1) <= current_date
      GROUP BY ALL
    """)

    def lib(table, code):  # libellé officiel, sinon « Code X »
        return f"COALESCE((SELECT libelle FROM {table} WHERE code = {code}), 'Code ' || {code})"

    con.execute(f"""
      CREATE OR REPLACE TEMP TABLE d_benef AS
      SELECT ROW_NUMBER() OVER (ORDER BY tranche_age, sexe, region, statut_cmu)::BIGINT id_beneficiaire,
             tranche_age::BIGINT tranche_age, {lib('lib_age','tranche_age')} libelle_age,
             sexe::BIGINT sexe, {lib('lib_sexe','sexe')} libelle_sexe,
             region::BIGINT region, {lib('lib_region','region')} libelle_region,
             statut_cmu::BIGINT statut_cmu, {lib('lib_cmu','statut_cmu')} libelle_statut_cmu
      FROM (SELECT DISTINCT tranche_age, sexe, region, statut_cmu FROM agg);

      CREATE OR REPLACE TEMP TABLE d_org AS
      SELECT ROW_NUMBER() OVER (ORDER BY code_organisme)::BIGINT id_organisme,
             code_organisme::BIGINT code_organisme, {lib('lib_org','code_organisme')} libelle_organisme
      FROM (SELECT DISTINCT code_organisme FROM agg);

      CREATE OR REPLACE TEMP TABLE d_prest AS
      SELECT ROW_NUMBER() OVER (ORDER BY nature_prestation, type_remboursement)::BIGINT id_prestation,
             nature_prestation::BIGINT nature_prestation, type_remboursement::BIGINT type_remboursement,
             {lib('lib_prs','nature_prestation')} libelle_nature_prestation,
             {lib('lib_rem','type_remboursement')} libelle_remboursement
      FROM (SELECT DISTINCT nature_prestation, type_remboursement FROM agg);

      CREATE OR REPLACE TEMP TABLE d_temps AS
      SELECT ROW_NUMBER() OVER (ORDER BY soi_ann, soi_moi)::BIGINT id_temps,
             make_date(soi_ann, soi_moi, 1)::TIMESTAMP mois_soin,
             soi_ann::BIGINT annee_soin, soi_moi::BIGINT mois,
             'T' || ((soi_moi + 2) // 3) trimestre
      FROM (SELECT DISTINCT soi_ann, soi_moi FROM agg);
    """)

    MODEL.mkdir(parents=True, exist_ok=True)
    for table, nom in [("d_benef", "D_BENEFICIAIRE"), ("d_org", "D_ORGANISME"),
                       ("d_prest", "D_PRESTATION"), ("d_temps", "D_TEMPS")]:
        con.execute(f"COPY {table} TO '{(MODEL / (nom + '.tmp.parquet')).as_posix()}' (FORMAT PARQUET)")

    con.execute(f"""
      COPY (
        SELECT b.id_beneficiaire, o.id_organisme, p.id_prestation, t.id_temps,
               a.nb_actes, a.depense_totale, a.montant_rembourse,
               a.depense_totale - a.montant_rembourse AS reste_a_charge,
               CASE WHEN a.depense_totale <> 0 THEN a.montant_rembourse / a.depense_totale END AS taux_remboursement
        FROM agg a
        JOIN d_benef b USING (tranche_age, sexe, region, statut_cmu)
        JOIN d_org   o USING (code_organisme)
        JOIN d_prest p USING (nature_prestation, type_remboursement)
        JOIN d_temps t ON t.annee_soin = a.soi_ann AND t.mois = a.soi_moi
      ) TO '{(MODEL / 'F_REMBOURSEMENTS.tmp.parquet').as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD)
    """)

    # On remplace les anciens fichiers seulement quand tout est écrit (Power BI ne lit jamais un fichier à moitié fait)
    # La toute première fois, on met de côté les fichiers d'origine (V1, 2024) au lieu de les écraser.
    sauvegarde = MODEL / "_v1_origine"
    if not sauvegarde.exists():
        sauvegarde.mkdir()
        for f in MODEL.glob("*.parquet"):
            if not f.name.endswith(".tmp.parquet"):
                shutil.copy2(f, sauvegarde / f.name)
        log.info("Fichiers d'origine copiés dans %s", sauvegarde)
    for nom in ["D_BENEFICIAIRE", "D_ORGANISME", "D_PRESTATION", "D_TEMPS", "F_REMBOURSEMENTS"]:
        (MODEL / f"{nom}.tmp.parquet").replace(MODEL / f"{nom}.parquet")

    # Fichier de contrôle (page Qualité des données)
    QUALITY.mkdir(parents=True, exist_ok=True)
    distrib = (STAGING / "distrib_*.parquet").as_posix()
    if list(STAGING.glob("distrib_*.parquet")):
        con.execute(f"""
          COPY (SELECT variable, valeur, SUM(nb)::BIGINT nb FROM read_parquet('{distrib}')
                GROUP BY ALL ORDER BY variable, valeur)
          TO '{(QUALITY / 'distribution_cles_dim.csv').as_posix()}' (HEADER, DELIMITER ',')
        """)

    # Résumé dans le journal
    for annee, n, rem, dep in con.execute("""
        SELECT soi_ann, COUNT(*), SUM(montant_rembourse)/1e9, SUM(depense_totale)/1e9
        FROM agg GROUP BY 1 ORDER BY 1""").fetchall():
        log.info("Soins %s : %s lignes, %.1f Md€ remboursés, %.1f Md€ de dépense", annee, f"{n:,}".replace(",", " "), rem, dep)


# --------------------------------------------------------------------------- programme principal
def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--reconstruire", action="store_true", help="reconstruit le modèle sans télécharger")
    args = p.parse_args()

    for d in (RAW, STAGING, MODEL, QUALITY, REF, RACINE / "logs"):
        d.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.StreamHandler(sys.stdout),
                  logging.FileHandler(RACINE / "logs" / "pipeline.log", encoding="utf-8")])

    con = duckdb.connect()
    con.execute(f"SET temp_directory='{(DATA / 'tmp_duckdb').as_posix()}'")
    con.execute(f"SET memory_limit='{CONFIG.get('memoire_duckdb', '4GB')}'")

    nouveaux = 0
    if not args.reconstruire:
        etat = lire_etat()
        session = requests.Session()
        session.headers["User-Agent"] = "OpenDamir-pipeline (projet etudiant)"
        aujourd_hui = dt.date.today()
        # Les soins du mois de début arrivent aussi dans les fichiers de flux suivants : on part du mois de début.
        a_traiter = [m for m in mois_entre(CONFIG["mois_debut"], aujourd_hui) if m not in etat["traites"]]
        listes: dict[int, dict[str, str]] = {}
        for mois in a_traiter:
            annee = int(mois[:4])
            if annee not in listes:
                listes[annee] = ouvrir_liste(session, annee)
            if not listes[annee].get(mois):
                log.info("Mois %s pas encore publié.", mois)
                continue
            brut = RAW / f"A{mois}.csv.gz"
            if not brut.exists():
                log.info("Téléchargement de A%s.csv.gz…", mois)
                try:
                    telecharger(session, annee, mois, brut)
                except Exception as e:  # le site bloque : on garde ce qui est fait, on reprendra au prochain lancement
                    log.warning("%s. Arrêt des téléchargements pour aujourd'hui ; relancez plus tard, "
                                "le script reprendra à A%s.", e, mois)
                    break
            log.info("Agrégation de A%s…", mois)
            agreger_mois(con, brut, mois)
            etat["traites"][mois] = dt.datetime.now().isoformat(timespec="seconds")
            ecrire_etat(etat)
            if not CONFIG.get("garder_bruts", False):
                brut.unlink()
            nouveaux += 1

    if nouveaux or args.reconstruire or not (MODEL / "F_REMBOURSEMENTS.parquet").exists():
        log.info("Construction du schéma en étoile…")
        construire_modele(con)
        log.info("Terminé. Ouvrez le rapport Power BI et cliquez sur Actualiser.")
    else:
        log.info("Aucun nouveau fichier publié : rien à faire.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
