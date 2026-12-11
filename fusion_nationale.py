"""
Fusion nationale : marque de chaque station DGCCRF de France.

Sources, par ordre de priorité :
  1. OSM (stations_osm.csv, national) : marque des pompes, 87 % de
     couverture, appariement géographique <= 150 m
  2. Sirene (stations_sirene.csv, national) : marque dérivée de la
     raison sociale, en repli

L'appariement utilise un index spatial KD-tree (SciPy) : les stations
sont projetées en 3D sur la sphère unité, la recherche du plus proche
voisin est alors un problème résolu en O(n log n) au lieu du balayage
quadratique. Indispensable à l'échelle de 15 000 stations.

Usage : python3 fusion_nationale.py
Sortie : stations_finales.csv (national) + statistiques
"""

import csv
import math
import sys

import pandas as pd
from scipy.spatial import cKDTree

from fusion_enseignes import normalise

SEUIL_METRES = 150
RAYON_TERRE = 6371000.0
# seuil converti en distance corde sur la sphère unité :
# pour d petits, corde = 2·sin(d / 2R) (l'argument est déjà en radians)
SEUIL_CORDE = 2 * math.sin(SEUIL_METRES / (2 * RAYON_TERRE))


def sphere_xyz(lat, lon):
    """(lat, lon) degrés -> point 3D sur la sphère unité."""
    la, lo = math.radians(lat), math.radians(lon)
    return (math.cos(la) * math.cos(lo),
            math.cos(la) * math.sin(lo),
            math.sin(la))


def corde_vers_metres(corde):
    return 2 * RAYON_TERRE * math.asin(corde / 2)


def charger_dgccrf():
    """Flux instantané national (repli : flux quotidien), sans filtre."""
    for chemin in ("prix-des-carburants-en-france-flux-instantane-v2.csv",
                   "prix-carburants-quotidien.csv"):
        try:
            df = pd.read_csv(chemin, sep=";", low_memory=False)
        except FileNotFoundError:
            continue
        geom = df["geom"].astype(str).str.split(",", expand=True)
        df["lat"] = pd.to_numeric(geom[0], errors="coerce")
        df["lon"] = pd.to_numeric(geom[1], errors="coerce")
        df = df.dropna(subset=["lat", "lon"]).copy()
        print(f"Source prix : {chemin} — stations avec GPS : {len(df)}")
        return df
    sys.exit("ERREUR : aucun fichier de prix trouvé.")


def texte(valeur):
    """Champ CSV -> str (pandas lit les cases vides comme NaN, un float)."""
    if isinstance(valeur, str):
        return valeur.strip()
    return ""


def main():
    prix = charger_dgccrf()
    try:
        osm = pd.read_csv("stations_osm.csv")
        sirene = pd.read_csv("stations_sirene.csv")
    except FileNotFoundError as e:
        sys.exit(f"ERREUR : {e.filename} manquant (lancez d'abord "
                 "osm_stations.py et sirene_stations.py)")

    # index spatiaux : un KD-tree par source de marques
    pts_osm = [sphere_xyz(la, lo) for la, lo in
               zip(osm["latitude"], osm["longitude"])]
    arbre_osm = cKDTree(pts_osm)
    sirene_geo = sirene.dropna(subset=["latitude", "longitude"])
    pts_sirene = [sphere_xyz(la, lo) for la, lo in
                  zip(sirene_geo["latitude"], sirene_geo["longitude"])]
    arbre_sirene = cKDTree(pts_sirene)
    print(f"Index construits : {len(osm)} OSM, {len(sirene_geo)} Sirene géolocalisés")

    lignes = []
    for _, st in prix.iterrows():
        p = sphere_xyz(st["lat"], st["lon"])

        # 1. source primaire : OSM (query renvoie (distance_corde, indice))
        marque, source, id_osm, dist_m = "", "", "", None
        dist_corde, idx = arbre_osm.query(p)
        if dist_corde <= SEUIL_CORDE:
            o = osm.iloc[idx]
            dist_m = round(corde_vers_metres(dist_corde))
            id_osm = str(o["id_osm"])
            if texte(o["brand"]):
                marque = normalise(texte(o["brand"]))
                source = "OSM"
            elif texte(o["name"]):
                marque = normalise(texte(o["name"]))
                source = "OSM (nom)"

        # 2. repli : Sirene
        if not marque:
            dist_corde_s, idx_s = arbre_sirene.query(p)
            if dist_corde_s <= SEUIL_CORDE:
                s = sirene_geo.iloc[idx_s]
                if texte(s["marque"]):
                    marque = normalise(texte(s["marque"]))
                    source = "Sirene"

        lignes.append({
            "id_dgccrf": str(st["id"]),
            "adresse": texte(st.get("Adresse")),
            "ville": texte(st.get("Ville")),
            "code_postal": texte(st.get("Code postal")),
            "latitude": st["lat"],
            "longitude": st["lon"],
            "marque": marque,
            "source_marque": source,
            "id_osm": id_osm,
            "distance_m": dist_m if dist_m is not None else "",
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
    print(f"\nÉcrit : {sortie}")
    print(f"Stations DGCCRF : {len(lignes)}")
    print(f"Avec marque     : {len(avec)} ({100 * len(avec) / len(lignes):.0f} %)")
    print("Origine de la marque :", par_source)

    print("\nRépartition des marques normalisées (top 30) :")
    marques = {}
    for l in avec:
        marques[l["marque"]] = marques.get(l["marque"], 0) + 1
    for m, n in sorted(marques.items(), key=lambda kv: -kv[1])[:30]:
        print(f"  {n:5d} × {m}")


if __name__ == "__main__":
    main()
