# ⛽ Prix des carburants en France — Dashboard interactif

Dashboard d'analyse des prix des carburants dans les ~10 000 stations-service
françaises, construit avec **Python, Streamlit et Plotly** à partir des données
publiques de la DGCCRF.

**🚀 Démo en ligne : https://prix-carburants-france.streamlit.app/**

![Aperçu du dashboard](portfolio-carburants_2026-12-07.jpg)

## Fonctionnalités

- **Carte interactive de France** : chaque station est un point coloré selon son prix
  (vert = pas cher, rouge = cher), avec cadrage automatique sur la sélection
- **Survol détaillé** : enseigne, commune, adresse et prix de chaque station
- **Enseigne de chaque station** : enrichissement par un pipeline maison croisant
  OpenStreetMap et Sirene (83 % des stations identifiées, méthode ci-dessous)
- **Filtres** : carburant (Gazole, SP95, E10, E85, GPLc...), départements,
  enseignes, et stations ouvertes 24h/24
- **KPIs** : nombre de relevés, prix moyen, prix min et max
- **Analyses** : distribution des prix, top 15 des départements les moins chers,
  prix moyen par région, prix moyen par enseigne
- **Transparence** : note sur les stations en rupture (sans prix relevé)
- **Réglages d'affichage** : taille et opacité des points, recentrage automatique

## Données

- Source : [Prix des carburants en France - Flux instantané v2](https://data.economie.gouv.fr/explore/dataset/prix-des-carburants-en-france-flux-instantane-v2/)
  (DGCCRF, data.economie.gouv.fr), consommé via son API d'export avec libellés
  ( `use_labels=true` : mêmes prix, plus de colonnes - département, région, automate)
- **Couverture** : stations-service ouvertes au public, pour lesquelles la déclaration
  des prix est obligatoire (environ 10 000 stations)
- **Fraîcheur** : flux instantané mis à jour toutes les 10 minutes, mis en cache
  10 minutes côté application
- **Robustesse** : si l'API est indisponible, repli automatique sur le fichier local
  du flux quotidien s'il est présent (les colonnes de la V2 prennent alors des
  valeurs neutres)
- **Enquête de source** : le jeu « amélioré » de transport.data.gouv s'est avéré être
  le même flux avec libellés (vérifié via l'API de data.gouv, recouvrement des
  identifiants : 9 835/9 835), d'où le choix de l'API officielle directement
- **Limites** : ne sont listées que les stations ayant relevé le carburant sélectionné ;
  les stations en rupture définitive sont signalées en note mais pas affichées

## Enseignes des stations : pipeline DGCCRF × OpenStreetMap × Sirene

Aucune source officielle ne dit *quelle enseigne exploite quelle station*. Le flux
DGCCRF n'identifie les stations que par un numéro. Pour analyser les prix par
enseigne (la vraie question d'un automobiliste), il fallait construire cette
donnée en croisant trois sources publiques :

| Source | Rôle | Atout | Limite |
|---|---|---|---|
| Flux DGCCRF | stations + prix | officiel, temps réel | aucune enseigne |
| OpenStreetMap | enseigne des pompes | 87 % des stations taggées `brand` | qualité collaborative inégale |
| Sirene (INSEE) | filet de sécurité | officiel, exhaustif | raison sociale ≠ enseigne (91 % « indépendants »), 30 % sans coordonnées |

```mermaid
flowchart LR
    A[DGCCRF\n~9 800 stations + prix] --> C{Fusion\nappariement spatial\n≤ 150 m}
    B[OpenStreetMap\n12 120 stations\n87 % avec enseigne] --> C
    D[Sirene\n7 867 établissements\nrepli] --> C
    C --> E[stations_finales.csv\n83 % des stations\navec enseigne]
    E --> F[Dashboard\nfiltre + prix par enseigne]
```

**Méthode** (chaque script est relançable en une commande) :

1. `sirene_stations.py` — extraction INSEE des établissements NAF 47.30Y
   (stations-service) avec conversion Lambert-93 → WGS84 et dérivation de
   l'enseigne depuis la raison sociale ; gère le quota de 30 req/min par
   recul automatique
2. `osm_stations.py` — parsing de l'extraction régionale Geofabrik
   (fichier `.osm.pbf` local, index mémoire sobre) : stations `amenity=fuel`
   avec leur tag `brand`
3. `fusion_nationale.py` — appariement spatial par **KD-tree** (SciPy) :
   les stations sont projetées en 3D sur la sphère unité, la recherche du
   plus proche voisin est exacte et en O(n log n) ; priorité OSM,
   repli Sirene, puis **normalisation** des orthographes (accents repliés :
   `E.Leclerc`/`E. Leclerc` ; familles regroupées : `Total`/`TotalEnergies` ;
   réseaux discount **conservés distincts** : `Total Access`, `Esso Express`,
   `Netto`)

**Résultat** : 8 153 / 9 835 stations (83 %) rattachées à leur enseigne, chaque
ligne traçant sa source (`OSM`, `OSM (nom)`, `Sirene`) et sa distance
d'appariement. Premier enseignement : sur le gazole, la grande distribution
et le discount dominent (Intermarché en tête), loin devant les réseaux
pétroliers classiques.

**Limites assumées** :

- Seuil d'appariement à **150 m** : au-delà, le risque de coller la mauvaise
  enseigne en zone dense dépasse le gain de couverture
- **17 % de stations non identifiées** (aires d'autoroute et zones rurales
  moins cartographiées dans OSM) : affichées « Non identifiée » plutôt que
  devinées
- Les enseignes évoluent peu mais pas jamais : la table se régénère en
  relançant le pipeline

## Méthode et choix techniques


Nettoyage et intégration des données (autant d'étapes que d'erreurs rencontrées, chacune documentée) :

- **Format large → long** : le flux instantané livre 1 ligne par station avec les prix
  par carburant en colonnes ; un `melt` produit le format long utilisé par l'application
- **Système de coordonnées** : piège Lambert-93, les colonnes `latitude`/`longitude`
  du flux sont en mètres (projection officielle française) ; les vraies coordonnées
  en degrés sont extraites du champ `geom`
- **Départements officiels** : depuis la V2, colonnes `Département`/`code_departement`
  du flux ; la V1 déduisait le département du code postal (heuristique remplacée,
  avec son cas particulier Corse 2A/2B)
- **Relevés manquants** : seules les lignes avec un prix et une position valide sont conservées
- **Format des prix** : détection automatique de l'ordre de grandeur (certains flux
  fournissent des entiers à diviser par 1 000, d'autres des euros)
- **Casse** : harmonisation des communes et adresses (`VELIZY-VILLACOUBLAY` →
  `Vélizy-Villacoublay`), méthode `.title()` avec ses limites connues
- **Filtre qui ne filtre rien** : détection qu'un filtre « masquer les ruptures »
  ne pouvait rien masquer (un carburant en rupture définitive n'a pas de prix,
  donc pas de ligne) ; remplacé par une note d'information

Choix de visualisation :

- **Échelle de couleur calée sur les quantiles (2 % / 98 %)** pour éviter que quelques
  prix extrêmes écrasent le dégradé
- **Axes tronqués et assumés** : les bar charts de prix (départements, régions) ne
  partent pas de zéro pour rendre les écarts visibles, avec note explicite, car
  tronquer un bar chart exagère visuellement les différences
- **Survol personnalisé** via `hovertemplate` pour une lisibilité maximale
- **Cadrage automatique** avec un zoom adapté à l'étendue géographique sélectionnée
  (limitation Streamlit connue : le zoom manuel est réinitialisé à chaque interaction,
  le recentrage automatique en tire parti)

## Lancer en local

```bash
pip install -r requirements.txt
# Optionnel : placer le CSV "prix-carburants-quotidien.csv" dans le dossier
# (mode de secours si l'API est indisponible)
streamlit run app.py
```

Le dashboard s'ouvre sur http://localhost:8501

La table des enseignes (`stations_finales.csv`, ~2 Mo) est versionnée avec le
dépôt : l'application démarre enrichie sans rien régénérer. Pour la produire
de zéro, voir la section « Enseignes » ci-dessus (trois scripts, une commande
chacun ; les données volumineuses, dont l'extraction OSM de la France,
se téléchargent et restent hors dépôt via `.gitignore`).

## Perspectives d'évolution

- [x] Charger les données réelles DGCCRF
- [x] Carte colorée par prix
- [x] Cadrage automatique et réglages d'affichage
- [x] Consommer l'API du flux instantané v2 (mise à jour toutes les 10 min)
      avec repli sur fichier local
- [x] V2 : colonnes libellées (départements et régions officiels), prix moyen
      par région, filtre 24h/24, note sur les ruptures, axes tronqués assumés
- [x] Ajouter les enseignes : pipeline DGCCRF × OSM × Sirene (appariement
      spatial KD-tree à 150 m, normalisation des marques, 83 % de couverture),
      filtre par enseigne et prix moyen par enseigne dans le dashboard
- [x] Déploiement sur Streamlit Community Cloud :
      https://prix-carburants-france.streamlit.app/

## Stack

Python 3 · pandas · Streamlit · Plotly · requests
Pipeline enseignes : SciPy (KD-tree) · pyosmium (parsing OpenStreetMap) ·
API Sirene (INSEE)

## Auteur

Yann Kerjan — projet portfolio data analyst
