"""
Extraction des stations-service OSM des Yvelines depuis l'extraction
régionale Geofabrik (fichier local, aucune requête réseau).

Source : ile-de-france-latest.osm.pbf (OpenStreetMap, licence ODbL,
téléchargé une fois depuis download.geofabrik.de)
Usage : python3 osm_stations.py
Sortie : stations_osm.csv (id OSM, marque, nom, opérateur, GPS)

On garde les éléments amenity=fuel dans la boîte englobante des
Yvelines. La marque prioritaire est le tag "brand" (la marque des
pompes), complétée par "name" et "operator" pour le diagnostic.
"""

import csv
import sys

import osmium

FICHIER_PBF = "ile-de-france-latest.osm.pbf"
SORTIE = "stations_osm.csv"

# Boîte englobante des Yvelines (lat min, lon min, lat max, lon max)
LAT_MIN, LON_MIN, LAT_MAX, LON_MAX = 48.55, 1.60, 49.15, 2.15
PERIMETRE = "78"

# Format OSM : tags = liste de dictionnaires [{k, v}] en pyosmium 4
def tags_dict(objet):
    return {t.k: t.v for t in objet.tags}


class Collecteur(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.stations = []

    def _garde(self, oid, tags, lat, lon):
        if PERIMETRE != "FR" and not (
                LAT_MIN <= lat <= LAT_MAX and LON_MIN <= lon <= LON_MAX):
            return
        self.stations.append({
            "id_osm": oid,
            "brand": tags.get("brand", ""),
            "name": tags.get("name", ""),
            "operator": tags.get("operator", ""),
            "latitude": round(lat, 6),
            "longitude": round(lon, 6),
        })

    def node(self, n):
        tags = tags_dict(n)
        if tags.get("amenity") != "fuel":
            return
        self._garde(f"n{n.id}", tags, n.location.lat, n.location.lon)

    def way(self, w):
        tags = tags_dict(w)
        if tags.get("amenity") != "fuel":
            return
        # polygone de station : centroïde approximatif de ses sommets
        pts = [(nd.location.lat, nd.location.lon) for nd in w.nodes
               if not (nd.location.lat == 0 and nd.location.lon == 0)]
        if not pts:
            return
        lat = sum(p[0] for p in pts) / len(pts)
        lon = sum(p[1] for p in pts) / len(pts)
        self._garde(f"w{w.id}", tags, lat, lon)


def main():
    # Usage : osm_stations.py [fichier.pbf] [FR]
    #   fichier.pbf : extraction Geofabrik (défaut : Île-de-France)
    #   FR          : pas de filtre géographique (France entière)
    global PERIMETRE
    fichier = sys.argv[1] if len(sys.argv) > 1 else FICHIER_PBF
    PERIMETRE = sys.argv[2] if len(sys.argv) > 2 else "78"
    print(f"Parsing de {fichier} (périmètre {'France' if PERIMETRE == 'FR' else 'Yvelines'})...")
    c = Collecteur()
    # locations=True : indexe les positions des nœuds pour traiter les ways
    # Index "sparse" : sobre en mémoire (essentiel pour la France entière
    # sur une machine à 16 Go), adapté aux identifiants OSM séquentiels.
    c.apply_file(fichier, locations=True, idx="sparse_mem_array")
    stations = c.stations

    with open(SORTIE, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["id_osm", "brand", "name",
                                         "operator", "latitude", "longitude"])
        w.writeheader()
        w.writerows(stations)

    avec_brand = [s for s in stations if s["brand"]]
    print(f"Écrit : {SORTIE}")
    print(f"Stations OSM ({'France' if PERIMETRE == 'FR' else 'Yvelines'}) : {len(stations)}")
    print(f"Avec tag brand : {len(avec_brand)}"
          f" ({100 * len(avec_brand) / len(stations):.0f} %)" if stations else "")

    from collections import Counter
    print("\nTop 25 des marques :")
    for m, n in Counter(s["brand"] for s in avec_brand).most_common(25):
        print(f"  {n:3d} × {m}")


if __name__ == "__main__":
    main()
