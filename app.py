"""
Dashboard Streamlit - Prix des carburants en France
Lancement :
    pip install streamlit pandas plotly
    streamlit run app.py
Données : API du flux instantané v2 de la DGCCRF (data.economie.gouv.fr),
avec repli sur le fichier CSV local "prix-carburants-quotidien.csv".
"""
import io

import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px

st.set_page_config(page_title="Prix des carburants en France", layout="wide")
st.title("⛽ Prix des carburants en France")
st.caption("Données officielles DGCCRF - flux instantané")

# ---------------------------------------------------------------- données
# Même API officielle, avec les libellés : fournit en plus Département, Région,
# Automate 24-24 et les ruptures détaillées (découvert via le "harvest.uri" de
# la fiche data.gouv du jeu "amélioré" : les deux sources sont identiques)
API_V2 = ("https://data.economie.gouv.fr/api/explore/v2.1/catalog/datasets/"
          "prix-des-carburants-en-france-flux-instantane-v2/exports/csv"
          "?use_labels=true")

# Colonnes de prix du flux instantané (format large : 1 ligne = 1 station)
PRIX_V2 = {
    "Prix Gazole": "Gazole",
    "Prix SP95": "SP95",
    "Prix SP98": "SP98",
    "Prix E10": "E10",
    "Prix E85": "E85",
    "Prix GPLc": "GPLc",
}


@st.cache_data(ttl=600, show_spinner="Chargement des données DGCCRF...")
def charger_donnees() -> pd.DataFrame:
    """Charge le flux instantané v2 via l'API, avec repli sur le CSV local."""
    source = "API DGCCRF (flux instantané v2)"
    try:
        import requests
        reponse = requests.get(API_V2, timeout=30)
        reponse.raise_for_status()
        df = pd.read_csv(io.BytesIO(reponse.content), sep=";", low_memory=False)
    except Exception:
        # Hors connexion ou API indisponible : repli sur le CSV local éventuel
        try:
            df = pd.read_csv("prix-carburants-quotidien.csv", sep=";",
                             low_memory=False)
            source = "Fichier local (flux quotidien, secours)"
            return _preparer_quotidien(df)
        except FileNotFoundError:
            st.error("Impossible de joindre l'API et aucun fichier local "
                     "de secours trouvé.")
            st.stop()

    st.session_state["source"] = source

    # Colonnes techniques du flux non utilisées (dont une colonne "prix" déjà
    # présente dans le flux, qui entre en conflit avec notre valeur aplatie)
    df = df.drop(columns=["prix"], errors="ignore")

    # Colonnes d'identification / localisation, libellées
    df = df.rename(columns={"Code postal": "code_postal",
                             "Adresse": "adresse",
                             "Ville": "ville"})

    # Format large -> format long : 1 ligne par station et par carburant
    prix = df.melt(
        id_vars=["id", "code_postal", "adresse", "ville", "geom",
                 "code_departement", "Département", "Région",
                 "Automate 24-24 (oui/non)", "Carburants en rupture definitive"],
        value_vars=list(PRIX_V2),
        var_name="carburant_col",
        value_name="prix",
    ).dropna(subset=["prix"])
    prix["carburant"] = prix["carburant_col"].map(PRIX_V2)
    prix = prix.dropna(subset=["geom", "ville", "code_departement", "Département"])

    # Attention : les colonnes latitude/longitude du flux v2 sont en
    # Lambert-93 (des mètres !). Les vraies coordonnées sont dans "geom",
    # au format "lat,lon" en degrés décimaux.
    coords = prix["geom"].astype(str).str.split(",", expand=True)
    prix["latitude"] = pd.to_numeric(coords[0], errors="coerce")
    prix["longitude"] = pd.to_numeric(coords[1], errors="coerce")
    prix = prix.dropna(subset=["latitude", "longitude"])

    # Prix : certains flux donnent des entiers (1758), d'autres des euros (1.758)
    prix["prix"] = np.where(prix["prix"] > 10, prix["prix"] / 1000,
                            prix["prix"]).round(3)

    # Casse harmonisée (VELIZY-VILLACOUBLAY -> Vélizy-Villacoublay)
    prix["ville"] = prix["ville"].astype(str).str.title()
    prix["adresse"] = prix["adresse"].astype(str).str.title()

    # Département : colonne officielle du flux (remplace l'heuristique
    # code postal utilisée en V1)
    prix["departement"] = (prix["code_departement"].astype(str).str.strip()
                           + " - " + prix["Département"].astype(str))

    # Région, automate 24h/24 et ruptures définitives, conservés pour les filtres
    prix["region"] = prix["Région"].astype(str)
    prix["automate_24"] = (prix["Automate 24-24 (oui/non)"]
                           .astype(str).str.lower().eq("oui"))

    # Ruptures définitives : les carburants concernés n'ont pas de prix, ils
    # n'apparaissent donc pas dans le tableau. On compte les stations en
    # rupture par carburant pour l'afficher comme information.
    ruptures_flux = df["Carburants en rupture definitive"].fillna("").str.lower()
    st.session_state["ruptures"] = {
        nom: int(ruptures_flux.str.contains(nom.lower()).sum())
        for nom in PRIX_V2.values()
    }

    return prix[["id", "carburant", "prix", "departement", "region", "ville",
                 "adresse", "latitude", "longitude", "automate_24"]
                ].reset_index(drop=True)


def _preparer_quotidien(df: pd.DataFrame) -> pd.DataFrame:
    """Prépare l'ancien flux quotidien (CSV local) au même format."""
    df = df.dropna(subset=["Prix", "geom"])
    df["prix"] = np.where(df["Prix"] > 10, df["Prix"] / 1000, df["Prix"]).round(3)
    coords = df["geom"].str.split(",", expand=True).astype(float)
    df["latitude"] = coords[0]
    df["longitude"] = coords[1]
    df = df.rename(columns={"Carburant": "carburant",
                            "Numéro Département": "departement",
                            "ville": "ville", "adresse": "adresse"})
    df = df.dropna(subset=["ville", "Département"])
    df["ville"] = df["ville"].astype(str).str.title()
    df["adresse"] = df["adresse"].astype(str).str.title()
    df["departement"] = df["departement"].astype(str).str.strip()
    df["departement"] = df["departement"].where(
        ~df["departement"].str.fullmatch(r"\d"), df["departement"].str.zfill(2)
    )
    df["departement"] = df["departement"] + " - " + df["Département"].astype(str)
    # Colonnes de la V2 absentes du flux quotidien : valeurs neutres
    df["region"] = "Inconnue"
    df["automate_24"] = False
    st.session_state["ruptures"] = {}
    return df[["id", "carburant", "prix", "departement", "region", "ville",
               "adresse", "latitude", "longitude", "automate_24"]].copy()


df = charger_donnees()

# ------------------------------------------------------------- enseignes
# Table des enseignes dérivée par le pipeline du projet (fusion DGCCRF x
# OSM x Sirene, cf. fusion_nationale.py) : versionnée avec le dépôt.
# Une station sans enseigne identifiée devient "Non identifiée".
try:
    enseignes = pd.read_csv("stations_finales.csv", dtype={"id_dgccrf": str})
    # identifiants au format texte des deux côtés ("1" != 1 en jointure)
    df["id"] = df["id"].astype(str).str.replace(r"\.0$", "", regex=True)
    df = df.merge(enseignes[["id_dgccrf", "marque"]],
                  left_on="id", right_on="id_dgccrf", how="left")
    df = df.drop(columns=["id_dgccrf"])
except FileNotFoundError:
    df["marque"] = ""
    st.warning("stations_finales.csv introuvable : lancez fusion_nationale.py "
               "pour enrichir l'app des enseignes.")
df["marque"] = df["marque"].fillna("").replace("", "Non identifiée")

# ---------------------------------------------------------------- filtres
st.sidebar.header("Filtres")
carburant = st.sidebar.selectbox("Carburant", sorted(df["carburant"].unique()))
departement = st.sidebar.multiselect(
    "Département", sorted(df["departement"].unique()),
    default=sorted(df["departement"].unique()),
)

vues = df[(df["carburant"] == carburant) & (df["departement"].isin(departement))]

# Filtre enseigne : vide = toutes. Triées par nombre de stations.
enseigne = st.sidebar.multiselect(
    "Enseigne (vide = toutes)",
    df["marque"].value_counts().index.tolist(),
)
if enseigne:
    vues = vues[vues["marque"].isin(enseigne)]

# Filtres qualité de service
if st.sidebar.checkbox("Uniquement les stations 24h/24", value=False):
    vues = vues[vues["automate_24"]]

# ---------------------------------------------------------------- KPIs
col1, col2, col3, col4 = st.columns(4)
col1.metric("Relevés de prix", len(vues))
col2.metric("Prix moyen", f"{vues['prix'].mean():.3f} €/L")
col3.metric("Le moins cher", f"{vues['prix'].min():.3f} €/L")
col4.metric("Le plus cher", f"{vues['prix'].max():.3f} €/L")

# Information ruptures (affichée comme note, pas comme filtre : les stations
# en rupture définitive d'un carburant n'ont pas de prix et ne sont pas dans les données)
nb_ruptures = st.session_state.get("ruptures", {}).get(carburant)
if nb_ruptures:
    st.caption(f"ℹ️ {nb_ruptures} stations en rupture définitive de {carburant} "
               "(sans prix relevé) n'apparaissent pas sur la carte.")

# ---------------------------------------------------------------- carte + graphiques
st.subheader(f"Carte des stations ({carburant})")

# Curseurs d'affichage dans la barre latérale
opacite = st.sidebar.slider("Opacité des points", 0.1, 1.0, 0.4, 0.1)
taille = st.sidebar.slider("Taille des points", 4, 40, 12, 2)
vue_cadre = st.sidebar.checkbox("Recentrer sur la sélection", value=True)

# Cadre de la carte : France entière, ou recentrage sur la sélection
if vue_cadre and len(vues) > 0:
    center_carte = {"lat": vues["latitude"].mean(), "lon": vues["longitude"].mean()}
    etendue = max(vues["latitude"].max() - vues["latitude"].min(),
                  vues["longitude"].max() - vues["longitude"].min())
    # Zoom doux : marge de confort autour de la sélection
    zoom_carte = 12 - min(int(np.log2(etendue + 1) * 4), 7)
else:
    center_carte = {"lat": 46.6, "lon": 2.4}
    zoom_carte = 4.5

fig_carte = px.scatter_map(
    vues,
    lat="latitude",
    lon="longitude",
    color="prix",
    color_continuous_scale="RdYlGn_r",   # vert = pas cher, rouge = cher
    range_color=(vues["prix"].quantile(0.02), vues["prix"].quantile(0.98)),
    opacity=opacite,
    zoom=zoom_carte,
    center=center_carte,
    map_style="open-street-map",
    hover_data={"marque": True, "ville": True, "adresse": True,
                "prix": ":.3f", "latitude": False, "longitude": False},
    labels={"prix": "Prix (€/L)"},
)
fig_carte.update_traces(
    marker={"size": taille},
    hovertemplate=("<b>%{customdata[0]}</b> — %{customdata[1]}"
                   "<br>%{customdata[2]}"
                   "<br>Prix : %{customdata[3]:.3f} €/L<extra></extra>"),
)
# uirevision : conserve le zoom/déplacement de l'utilisateur entre les mises à jour
fig_carte.update_layout(margin={"r": 0, "t": 0, "l": 0, "b": 0}, uirevision="carte-carburants")
st.plotly_chart(fig_carte, use_container_width=True, height=600)

col_g1, col_g2 = st.columns(2)
with col_g1:
    st.plotly_chart(
        px.histogram(vues, x="prix", nbins=25, title="Distribution des prix (€/L)"),
        use_container_width=True,
    )
with col_g2:
    prix_departement = (vues.groupby("departement")["prix"].mean()
                        .sort_values().head(15).reset_index())
    fig_dep = px.bar(prix_departement, x="departement", y="prix",
                     title="Les 15 départements les moins chers (prix moyen €/L)")
    # Axe tronqué pour rendre les écarts visibles (les prix sont tous du même
    # ordre de grandeur) : noté explicitement, car tronquer un bar chart
    # exagère visuellement les différences
    fig_dep.update_yaxes(range=[prix_departement["prix"].min() - 0.05,
                                prix_departement["prix"].max() + 0.05])
    st.plotly_chart(fig_dep, use_container_width=True)
    st.caption("⚠️ Axe vertical tronqué (ne part pas de 0) pour rendre "
               "les écarts visibles.")

st.subheader(f"Prix moyen par région ({carburant})")
prix_region = (vues.groupby("region")["prix"].mean()
               .sort_values().reset_index())
fig_region = px.bar(prix_region, x="region", y="prix",
                    title="Prix moyen par région (€/L)")
fig_region.update_yaxes(range=[prix_region["prix"].min() - 0.05,
                               prix_region["prix"].max() + 0.05])
st.plotly_chart(fig_region, use_container_width=True)
st.caption("⚠️ Axe vertical tronqué (ne part pas de 0) pour rendre "
           "les écarts visibles.")

st.subheader("Prix moyen par enseigne")
# Enseignes avec au moins 10 relevés dans la sélection courante : en
# dessous, la moyenne n'est pas significative (une station isolee dirait tout)
comptes = vues["marque"].value_counts()
marques_fiables = comptes[comptes >= 10].index
prix_marque = (vues[vues["marque"].isin(marques_fiables)]
               .groupby("marque")["prix"].mean().sort_values().reset_index())
fig_marque = px.bar(prix_marque, x="marque", y="prix",
                    title=f"Prix moyen par enseigne ({carburant}, €/L)")
fig_marque.update_yaxes(range=[prix_marque["prix"].min() - 0.05,
                               prix_marque["prix"].max() + 0.05])
st.plotly_chart(fig_marque, use_container_width=True)
st.caption("⚠️ Axe vertical tronqué (ne part pas de 0) pour rendre "
           "les écarts visibles. Enseignes d'au moins 10 relevés ; "
           "identification par OSM (83 % des stations) avec repli Sirene.")

st.subheader("Détail des stations")
st.dataframe(vues.sort_values("prix"), use_container_width=True, height=300)

st.info(
    "Données : « Prix des carburants en France - Flux instantané v2 » (DGCCRF, data.economie.gouv.fr), "
    "mises à jour toutes les 10 minutes. "
    "Enseignes : pipeline maison de fusion DGCCRF × OpenStreetMap × Sirene "
    "(cf. fusion_nationale.py). "
    "Vert = prix bas, rouge = prix élevé. Astuce : survolez un point pour voir la station."
)
