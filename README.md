# ⛽ Prix des carburants en France — Dashboard interactif

Dashboard d'analyse des prix des carburants dans les ~10 000 stations-service
françaises, construit avec **Python, Streamlit et Plotly** à partir des données
publiques de la DGCCRF.

**🚀 Démo en ligne : https://prix-carburants-france.streamlit.app/**

![Aperçu du dashboard](portfolio-carburants_2026-12-07.jpg)

## Fonctionnalités

- **Carte interactive de France** : chaque station est un point coloré selon son prix
  (vert = pas cher, rouge = cher), avec cadrage automatique sur la sélection
- **Survol détaillé** : commune, adresse et prix de chaque station
- **Filtres** : carburant (Gazole, SP95, E10, E85, GPLc...), départements,
  et stations ouvertes 24h/24
- **KPIs** : nombre de relevés, prix moyen, prix min et max
- **Analyses** : distribution des prix, top 15 des départements les moins chers,
  prix moyen par région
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

## Perspectives d'évolution

- [x] Charger les données réelles DGCCRF
- [x] Carte colorée par prix
- [x] Cadrage automatique et réglages d'affichage
- [x] Consommer l'API du flux instantané v2 (mise à jour toutes les 10 min)
      avec repli sur fichier local
- [x] V2 : colonnes libellées (départements et régions officiels), prix moyen
      par région, filtre 24h/24, note sur les ruptures, axes tronqués assumés
- [ ] Ajouter les enseignes (croisement OpenStreetMap nécessaire : aucune source
      officielle ne les fournit) et une analyse des prix par enseigne
- [x] Déploiement sur Streamlit Community Cloud :
      https://prix-carburants-france.streamlit.app/

## Stack

Python 3 · pandas · Streamlit · Plotly

## Auteur

Yann Kerjan — projet portfolio data analyst
