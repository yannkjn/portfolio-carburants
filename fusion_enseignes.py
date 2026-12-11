"""
Fusion finale : marque de chaque station DGCCRF des Yvelines.

Sources, par ordre de priorité :
  1. OSM (stations_osm.csv) : la marque des pompes, 92 % de couverture,
     via appariement géographique <= 150 m
  2. Sirene (stations_avec_enseignes.csv) : marque dérivée de la raison
     sociale, en repli quand OSM ne connaît pas la station

La marque retenue est normalisée : les variantes d'orthographe OSM
(Total / TotalEnergies, U / Super U / Système U...) sont regroupées
en familles canoniques par TABLE_NORMAGE.

Usage : python3 fusion_enseignes.py
Sortie : stations_finales.csv + statistiques en console
"""

import csv
import math
import re
import sys
import unicodedata

import pandas as pd

SEUIL_METRES = 150
RAYON_TERRE = 6371000.0

# Variantes OSM/Sirene -> famille canonique.
# Chaque motif est cherché (insensible à la casse) dans le libellé brut.
TABLE_NORMAGE = [
    # réseaux discount distingués des réseaux classiques : les prix y
    # sont réellement différents, les garder séparés est significatif
    (r"total\s*access|total\s*contact", "Total Access"),
    (r"esso\s*express", "Esso Express"),
    (r"fulli", "TotalEnergies"),   # enseigne des aires autoroutières TotalEnergies
    (r"total", "TotalEnergies"),
    (r"e\.?\s*leclerc", "E.Leclerc"),
    (r"netto", "Netto"),
    (r"carrefour", "Carrefour"),
    (r"auchan", "Auchan"),
    (r"intermarche", "Intermarché"),
    (r"el[ae]n\b", "Elan"),
    (r"\beni\b", "Eni"),
    (r"dyneff", "Dyneff"),
    (r"vito", "Vito"),
    (r"super\s*u|station\s*u|systeme\s*u|système\s*u|\bu\b", "Système U"),
    (r"esso", "Esso"),
    (r"as\s*24", "AS 24"),
    (r"shell", "Shell"),
    (r"\bbp\b", "BP"),
    (r"avia", "Avia"),
    (r"\bjet\b", "JET"),
    (r"independent|ind[eé]pendant", "Indépendant"),
    (r"renault|air\s*liquide|g20|casino", "Autre"),
]


def haversine(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * RAYON_TERRE * math.asin(math.sqrt(a))


def normalise(libelle):
    if not libelle:
        return ""
    # repli des accents : "Intermarché" doit matcher le motif "intermarche"
    d = unicodedata.normalize("NFKD", libelle.lower())
    d = "".join(c for c in d if not unicodedata.combining(c))
    for motif, famille in TABLE_NORMAGE:
        if re.search(motif, d):
            return famille
    return libelle.strip()


def main():
    # station DGCCRF + marque Sirene (sortie du croisement précédent)
    try:
        dgccrf = pd.read_csv("stations_avec_enseignes.csv", dtype=str)
    except FileNotFoundError:
        sys.exit("ERREUR : lancez d'abord croisement_sirene_dgccrf.py")
    try:
        osm = pd.read_csv("stations_osm.csv")
    except FileNotFoundError:
        sys.exit("ERREUR : lancez d'abord osm_stations.py")

    def texte(valeur):
        """Champ CSV -> str : pandas lit les cases vides comme NaN (float)."""
        if isinstance(valeur, str):
            return valeur.strip()
        return ""

    lignes = []
    for _, st in dgccrf.iterrows():
        marque_osm, id_osm, dist = "", "", None
        best, best_d = None, None
        for _, o in osm.iterrows():
            d = haversine(float(st["latitude"]), float(st["longitude"]),
                          o["latitude"], o["longitude"])
            if best_d is None or d < best_d:
                best, best_d = o, d
        if best_d is not None and best_d <= SEUIL_METRES:
            id_osm = best["id_osm"]
            dist = round(best_d)
            if texte(best["brand"]):
                marque_osm = texte(best["brand"])
            elif texte(best["name"]):    # pas de brand : le nom contient
                marque_osm = texte(best["name"])   # souvent l'enseigne
        marque_sirene = texte(st.get("marque_sirene"))
        marque_retenue = normalise(marque_osm) or marque_sirene
        source = "OSM" if marque_osm else ("Sirene" if marque_sirene else "")
        lignes.append({
            "id_dgccrf": st["id_dgccrf"],
            "adresse": st["adresse"],
            "ville": st["ville"],
            "code_postal": st["code_postal"],
            "latitude": st["latitude"],
            "longitude": st["longitude"],
            "marque": marque_retenue,
            "source_marque": source,
            "id_osm": id_osm,
            "distance_m": dist if dist is not None else "",
        })

    sortie = "stations_finales.csv"
    with open(sortie, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=lignes[0].keys())
        w.writeheader()
        w.writerows(lignes)

    # statistiques de contrôle
    avec = [l for l in lignes if l["marque"]]
    par_source = {}
    for l in lignes:
        if l["source_marque"]:
            par_source[l["source_marque"]] = par_source.get(l["source_marque"], 0) + 1
    print(f"Écrit : {sortie}")
    print(f"Stations DGCCRF : {len(lignes)}")
    print(f"Avec marque     : {len(avec)} ({100 * len(avec) / len(lignes):.0f} %)")
    print("Origine de la marque :", par_source)

    print("\nRépartition des marques normalisées :")
    marques = {}
    for l in avec:
        marques[l["marque"]] = marques.get(l["marque"], 0) + 1
    for m, n in sorted(marques.items(), key=lambda kv: -kv[1]):
        print(f"  {n:3d} × {m}")

    sans = [l for l in lignes if not l["marque"]]
    if sans:
        print(f"\nStations sans marque ({len(sans)}) :")
        for l in sans:
            print(f"  - {l['ville']} | {l['adresse']}")


if __name__ == "__main__":
    main()
