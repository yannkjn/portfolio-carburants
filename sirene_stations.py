"""
Extraction des stations-service des Yvelines depuis l'API Sirene (INSEE).

Source : API Sirene 3.11, plan "api key" (portail-api.insee.fr)
Usage : python3 sirene_stations.py [code_postal_prefix] [naf]
Sortie : stations_sirene.csv (SIRET, marque, dénomination, commune, lat, lon)

La clé API est lue dans insee.env (exclu de Git par .gitignore).
Le code NAF 2025 du commerce de détail de carburants est 47.30Y
(l'ancien 47.30Z de la NAF rév. 2 n'existe plus dans le nouveau modèle).
"""

import csv
import math
import os
import re
import sys
import time

import requests

# ---------------------------------------------------------------- constante

API_URL = "https://api.insee.fr/api-sirene/3.11/siret"
DEFAUT_PREFIX_CP = "78"      # Yvelines
DEFAUT_NAF = "47.30Y"        # Commerce de détail de carburants (NAF 2025)
TAILLE_PAGE = 100

# --------------------------------------------------- table marque (dérivée)
# Clé = motif (insensible à la casse) cherché dans la dénomination.
# Valeur = marque normalisée affichée dans le portfolio.
# Les pétroliers exploitent via des filiales : la raison sociale peut
# différer de la marque des pompes (ex. EG RETAIL opère des Esso).
TABLE_MARQUES = [
    (r"total|totalenergies", "TotalEnergies"),
    (r"e\.?leclerc", "E.Leclerc"),
    (r"intermarche", "Intermarché"),
    (r"super\s*u|système\s*u|systeme\s*u", "Super U"),
    (r"carrefour", "Carrefour"),
    (r"auchan", "Auchan"),
    (r"casino|superette|vival", "Casino"),
    (r"eg\s*retail|esso", "Esso"),
    (r"shell", "Shell"),
    (r"bp\b", "BP"),
    (r"\belf\b", "Elf"),
    (r"avia", "Avia"),
    (r"\bjet\b", "JET"),
    (r"motel|m0tel", "Motel"),
    (r"attos|atos", "Atos"),
    (r"sfera|essence\s*de\s*province", "Essence de Province"),
    (r"esso", "Esso"),
]

# ------------------------------------------------------- Lambert-93 -> GPS
# Projection conique conforme, ellipsoïde GRS80. Précision ~ 1 m,
# largement suffisante pour apparier des stations (elles sont espacées
# de plusieurs centaines de mètres au minimum).
A = 6378137.0
F = 1 / 298.257222101
E2 = F * (2 - F)
E = math.sqrt(E2)
LON0 = math.radians(3.0)      # méridien central
PHI0 = math.radians(46.5)    # latitude d'origine
PHI1 = math.radians(44.0)    # parallèle automatique sud
PHI2 = math.radians(49.0)    # parallèle automatique nord
XS, YS = 700000.0, 6600000.0


def _m(phi):
    return math.cos(phi) / math.sqrt(1 - E2 * math.sin(phi) ** 2)


def _t(phi):
    return (math.tan(math.pi / 4 - phi / 2)
            / (((1 - E * math.sin(phi)) / (1 + E * math.sin(phi))) ** (E / 2)))


N = (math.log(_m(PHI1)) - math.log(_m(PHI2))) / (math.log(_t(PHI1)) - math.log(_t(PHI2)))
C = _m(PHI1) / (N * _t(PHI1) ** N)
RHO0 = A * C * _t(PHI0) ** N


def lambert93_vers_gps(x, y):
    """Convertit (x, y) Lambert-93 en (latitude, longitude) WGS84."""
    xrel = x - XS
    yrel = RHO0 - (y - YS)
    gamma = math.atan2(xrel, yrel)
    rho = math.hypot(xrel, yrel)
    lon = LON0 + gamma / N
    t = (rho / (A * C)) ** (1 / N)
    phi = math.pi / 2 - 2 * math.atan(t)
    for _ in range(5):  # itération de convergence sur la latitude
        phi = math.pi / 2 - 2 * math.atan(
            t * ((1 - E * math.sin(phi)) / (1 + E * math.sin(phi))) ** (E / 2))
    return math.degrees(phi), math.degrees(lon)


# ------------------------------------------------------------------ marque

def derive_marque(denomination):
    """Dérive la marque depuis la dénomination légale, sinon Indépendant."""
    if not denomination:
        return "Indépendant"
    d = denomination.lower()
    for motif, marque in TABLE_MARQUES:
        if re.search(motif, d):
            return marque
    return "Indépendant"


# --------------------------------------------------------------- extraction

def lire_cle():
    if not os.path.exists("insee.env"):
        sys.exit("ERREUR : fichier insee.env introuvable dans ce dossier.")
    with open("insee.env") as f:
        for ligne in f:
            if "=" in ligne and not ligne.strip().startswith("#"):
                k, v = ligne.strip().split("=", 1)
                os.environ[k] = v
    cle = os.environ.get("INSEE_API_KEY", "")
    if not cle:
        sys.exit("ERREUR : INSEE_API_KEY absente de insee.env.")
    return cle


def extraire(cle, prefix_cp, naf):
    """Extrait tous les établissements actifs du secteur, par pages.

    prefix_cp = "FR" (ou "*") pour la France entière, sinon un préfixe
    de code postal ("78" pour les Yvelines).
    """
    if prefix_cp in ("FR", "*"):
        q = f"activitePrincipaleNAF25Etablissement:{naf}"
    else:
        q = (f"activitePrincipaleNAF25Etablissement:{naf} "
             f"AND codePostalEtablissement:{prefix_cp}*")
    entetes = {"X-INSEE-Api-Key-Integration": cle}
    resultats, debut = [], 0
    total = None
    while True:
        r = None
        for tentative in range(5):  # recul poli en cas de quota dépassé
            r = requests.get(API_URL, headers=entetes,
                             params={"q": q, "nombre": TAILLE_PAGE, "debut": debut},
                             timeout=30)
            if r.status_code != 429:
                break
            attente = 60 * (tentative + 1)
            print(f"  Quota atteint, pause de {attente} s...")
            time.sleep(attente)
        if r is None:
            break
        if r.status_code == 404:
            total = 0
            break  # plus de résultats
        if r.status_code != 200:
            sys.exit(f"ERREUR API {r.status_code} : {r.text[:200]}")
        d = r.json()
        total = d["header"]["total"]
        page = d["etablissements"]
        if not page:
            break
        resultats.extend(page)
        if total and debut % 500 == 0:
            print(f"  ... {debut} / {total}")
        debut += len(page)
        if debut >= total:
            break
    return resultats, total


# -------------------------------------------------------------------- main

def main():
    prefix_cp = sys.argv[1] if len(sys.argv) > 1 else DEFAUT_PREFIX_CP
    naf = sys.argv[2] if len(sys.argv) > 2 else DEFAUT_NAF

    cle = lire_cle()
    etabs, total = [], 0
    for code_naf in naf.split(","):
        res, tot = extraire(cle, prefix_cp, code_naf)
        print(f"  NAF {code_naf} : {len(res)} / {tot}")
        etabs.extend(res)
        total += tot
    print(f"Extraits : {len(etabs)} (NAF {naf}, CP {prefix_cp}*)")
    if not etabs:
        return

    lignes, sans_gps = [], 0
    for e in etabs:
        ul = e.get("uniteLegale") or {}
        adr = e.get("adresseEtablissement") or {}
        denom = ul.get("denominationUniteLegale")
        x = adr.get("coordonneeLambertAbscisseEtablissement")
        y = adr.get("coordonneeLambertOrdonneeEtablissement")
        lat = lon = None
        if x and y and "[ND]" not in (x, y):
            lat, lon = lambert93_vers_gps(float(x), float(y))
        else:
            sans_gps += 1
        lignes.append({
            "siret": e["siret"],
            "marque": derive_marque(denom),
            "denomination": denom or "",
            "commune": adr.get("libelleCommuneEtablissement") or "",
            "code_postal": adr.get("codePostalEtablissement") or "",
            "latitude": round(lat, 6) if lat is not None else "",
            "longitude": round(lon, 6) if lon is not None else "",
        })

    sortie = "stations_sirene.csv"
    with open(sortie, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=lignes[0].keys())
        w.writeheader()
        w.writerows(lignes)
    print(f"Écrit : {sortie} ({len(lignes)} stations, {sans_gps} sans coordonnées)")

    # statistiques de contrôle
    marques = {}
    for l in lignes:
        marques[l["marque"]] = marques.get(l["marque"], 0) + 1
    print("\nRépartition des marques :")
    for marque, n in sorted(marques.items(), key=lambda kv: -kv[1]):
        print(f"  {n:3d} × {marque}")


if __name__ == "__main__":
    main()
