"""
Croisement stations DGCCRF (prix) <-> Sirene (marques) pour les Yvelines.

Entrées :
  - prix-des-carburants-en-france-flux-instantane-v2.csv (ou repli sur
    prix-carburants-quotidien.csv) : les prix officiels, coordonnées GPS
    dans la colonne geom "(lat, lon)"
  - stations_sirene.csv : sortie de sirene_stations.py (SIRET, marque, GPS)

Sortie :
  - stations_avec_enseignes.csv : une ligne par station DGCCRF des Yvelines,
    enrichie de la marque Sirene la plus proche
  - statistiques de rapprochement en console

Méthode : plus proche voisin en distance orthodromique (Haversine),
accepté sous SEUIL_METRES. Au-delà, la station reste sans marque : on
préfère une absence honnête à une marque fantaisiste.
"""

import csv
import math
import sys

import pandas as pd

PREFIX_CP = "78"
SEUIL_METRES = 150
RAYON_TERRE = 6371000.0


def haversine(lat1, lon1, lat2, lon2):
    """Distance à vol d'oiseau en mètres."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * RAYON_TERRE * math.asin(math.sqrt(a))


def charger_dgccrf():
    """Charge le flux instantané v2 (repli : flux quotidien), Yvelines."""
    for chemin in ("prix-des-carburants-en-france-flux-instantane-v2.csv",
                   "prix-carburants-quotidien.csv"):
        try:
            df = pd.read_csv(chemin, sep=";", low_memory=False)
        except FileNotFoundError:
            continue
        cp = df["Code postal"].astype(str).str.zfill(5)
        df = df[cp.str.startswith(PREFIX_CP)].copy()
        geom = df["geom"].astype(str).str.split(",", expand=True)
        df["lat"] = pd.to_numeric(geom[0], errors="coerce")
        df["lon"] = pd.to_numeric(geom[1], errors="coerce")
        df = df.dropna(subset=["lat", "lon"])
        print(f"Source : {chemin} — stations Yvelines avec GPS : {len(df)}")
        return df
    sys.exit("ERREUR : aucun fichier de prix trouvé.")


def main():
    prix = charger_dgccrf()
    sirene = pd.read_csv("stations_sirene.csv")
    geo = sirene.dropna(subset=["latitude", "longitude"])
    print(f"Sirene avec GPS : {len(geo)} / {len(sirene)}")

    # plus proche voisin DGCCRF -> Sirene
    lignes, appariees, hors_seuil = [], 0, 0
    for _, st in prix.iterrows():
        best, best_d = None, None
        for _, si in geo.iterrows():
            d = haversine(st["lat"], st["lon"], si["latitude"], si["longitude"])
            if best_d is None or d < best_d:
                best, best_d = si, d
        if best_d is not None and best_d <= SEUIL_METRES:
            marque, siret, dist = best["marque"], best["siret"], best_d
            appariees += 1
        else:
            marque, siret, dist = "", "", best_d
            hors_seuil += 1
        lignes.append({
            "id_dgccrf": st["id"],
            "adresse": st["Adresse"],
            "ville": st["Ville"],
            "code_postal": st["Code postal"],
            "latitude": st["lat"],
            "longitude": st["lon"],
            "marque_sirene": marque,
            "siret": siret,
            "distance_m": round(dist) if dist is not None else "",
        })

    sortie = "stations_avec_enseignes.csv"
    with open(sortie, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=lignes[0].keys())
        w.writeheader()
        w.writerows(lignes)

    print(f"\nÉcrit : {sortie}")
    print(f"Appariées ≤ {SEUIL_METRES} m : {appariees} / {len(prix)}"
          f" ({100 * appariees / len(prix):.0f} %)")
    print(f"Hors seuil (marque vide) : {hors_seuil}")

    # contrôle : répartition des marques sur les stations appariées
    marques = {}
    for l in lignes:
        if l["marque_sirene"]:
            marques[l["marque_sirene"]] = marques.get(l["marque_sirene"], 0) + 1
    print("\nMarques sur stations DGCCRF appariées :")
    for m, n in sorted(marques.items(), key=lambda kv: -kv[1]):
        print(f"  {n:3d} × {m}")

    # les suspects : distances > 100 m quand même appariées, et hors-seuil
    print("\nStations DGCCRF sans marque Sirene (hors 150 m) :")
    for l in lignes:
        if not l["marque_sirene"]:
            print(f"  - {l['ville']} | {l['adresse']} | "
                  f"plus proche à {l['distance_m']} m")


if __name__ == "__main__":
    main()
