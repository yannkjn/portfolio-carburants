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
API_V2 = ("https://data.economie.gouv.fr/api/explore/v2.1/catalog/datasets/"
          "prix-des-carburants-en-france-flux-instantane-v2/exports/csv")

# Colonnes de prix du flux instantané (format large : 1 ligne = 1 station)
PRIX_V2 = {
    "gazole_prix": "Gazole",
    "sp95_prix": "SP95",
    "sp98_prix": "SP98",
    "e10_prix": "E10",
    "e85_prix": "E85",
    "gplc_prix": "GPLc",
}

# Noms officiels des départements (le flux v2 ne fournit que le code postal)
DEPARTEMENTS = {
    "01": "Ain", "02": "Aisne", "03": "Allier", "04": "Alpes-de-Haute-Provence",
    "05": "Hautes-Alpes", "06": "Alpes-Maritimes", "07": "Ardèche",
    "08": "Ardennes", "09": "Ariège", "10": "Aube", "11": "Aude",
    "12": "Aveyron", "13": "Bouches-du-Rhône", "14": "Calvados",
    "15": "Cantal", "16": "Charente", "17": "Charente-Maritime",
    "18": "Cher", "19": "Corrèze", "2A": "Corse-du-Sud", "2B": "Haute-Corse",
    "21": "Côte-d'Or", "22": "Côtes-d'Armor", "23": "Creuse",
    "24": "Dordogne", "25": "Doubs", "26": "Drôme", "27": "Eure",
    "28": "Eure-et-Loir", "29": "Finistère", "30": "Gard", "31": "Haute-Garonne",
    "32": "Gers", "33": "Gironde", "34": "Hérault", "35": "Ille-et-Vilaine",
    "36": "Indre", "37": "Indre-et-Loire", "38": "Isère", "39": "Jura",
    "40": "Landes", "41": "Loir-et-Cher", "42": "Loire", "43": "Haute-Loire",
    "44": "Loire-Atlantique", "45": "Loiret", "46": "Lot", "47": "Lot-et-Garonne",
    "48": "Lozère", "49": "Maine-et-Loire", "50": "Manche", "51": "Marne",
    "52": "Haute-Marne", "53": "Mayenne", "54": "Meurthe-et-Moselle",
    "55": "Meuse", "56": "Morbihan", "57": "Moselle", "58": "Nièvre",
    "59": "Nord", "60": "Oise", "61": "Orne", "62": "Pas-de-Calais",
    "63": "Puy-de-Dôme", "64": "Pyrénées-Atlantiques", "65": "Hautes-Pyrénées",
    "66": "Pyrénées-Orientales", "67": "Bas-Rhin", "68": "Haut-Rhin",
    "69": "Rhône", "70": "Haute-Saône", "71": "Saône-et-Loire",
    "72": "Sarthe", "73": "Savoie", "74": "Haute-Savoie", "75": "Paris",
    "76": "Seine-Maritime", "77": "Seine-et-Marne", "78": "Yvelines",
    "79": "Deux-Sèvres", "80": "Somme", "81": "Tarn", "82": "Tarn-et-Garonne",
    "83": "Var", "84": "Vaucluse", "85": "Vendée", "86": "Vienne",
    "87": "Haute-Vienne", "88": "Vosges", "89": "Yonne", "90": "Territoire de Belfort",
    "91": "Essonne", "92": "Hauts-de-Seine", "93": "Seine-Saint-Denis",
    "94": "Val-de-Marne", "95": "Val-d'Oise", "971": "Guadeloupe",
    "972": "Martinique", "973": "Guyane", "974": "La Réunion",
    "976": "Mayotte",
}


def _departement_depuis_cp(cp: pd.Series) -> pd.Series:
    """Code postal -> code de département ('78', '2A', '974'...)."""
    cp = cp.astype(str).str.zfill(5)
    code = cp.str[:2]
    # Corse : les cp 20xxx sont répartis entre 2A et 2B
    corse = code == "20"
    code = code.where(~corse, np.where(cp <= "20179", "2A", "2B"))
    # Outre-mer : 97x et 976
    outre_mer = cp.str.startswith("97")
    code = code.where(~outre_mer, cp.str[:3])
    return code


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

    # Format large -> format long : 1 ligne par station et par carburant
    df = df.rename(columns={"cp": "code_postal"})
    prix = df.melt(
        id_vars=["id", "code_postal", "adresse", "ville", "geom"],
        value_vars=list(PRIX_V2),
        var_name="carburant_col",
        value_name="prix",
    ).dropna(subset=["prix"])
    prix["carburant"] = prix["carburant_col"].map(PRIX_V2)
    prix = prix.dropna(subset=["geom", "ville"])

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

    # Département : déduit du code postal (le flux v2 ne le fournit pas)
    prix["code_dep"] = _departement_depuis_cp(prix["code_postal"])
    prix = prix[prix["code_dep"].isin(DEPARTEMENTS)]
    prix["departement"] = prix["code_dep"].map(DEPARTEMENTS)
    prix["departement"] = prix["code_dep"] + " - " + prix["departement"]

    return prix[["carburant", "prix", "departement", "ville", "adresse",
                 "latitude", "longitude"]].reset_index(drop=True)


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
    return df[["carburant", "prix", "departement", "ville", "adresse",
               "latitude", "longitude"]].copy()


df = charger_donnees()

# ---------------------------------------------------------------- filtres
st.sidebar.header("Filtres")
carburant = st.sidebar.selectbox("Carburant", sorted(df["carburant"].unique()))
departement = st.sidebar.multiselect(
    "Département", sorted(df["departement"].unique()),
    default=sorted(df["departement"].unique()),
)

vues = df[(df["carburant"] == carburant) & (df["departement"].isin(departement))]

# ---------------------------------------------------------------- KPIs
col1, col2, col3, col4 = st.columns(4)
col1.metric("Relevés de prix", len(vues))
col2.metric("Prix moyen", f"{vues['prix'].mean():.3f} €/L")
col3.metric("Le moins cher", f"{vues['prix'].min():.3f} €/L")
col4.metric("Le plus cher", f"{vues['prix'].max():.3f} €/L")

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
    hover_data={"ville": True, "adresse": True, "prix": ":.3f",
                "latitude": False, "longitude": False},
    labels={"prix": "Prix (€/L)"},
)
fig_carte.update_traces(
    marker={"size": taille},
    hovertemplate=("<b>%{customdata[0]}</b><br>%{customdata[1]}"
                   "<br>Prix : %{customdata[2]:.3f} €/L<extra></extra>"),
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
    st.plotly_chart(
        px.bar(prix_departement, x="departement", y="prix",
               title="Les 15 départements les moins chers (prix moyen €/L)"),
        use_container_width=True,
    )

st.subheader("Détail des stations")
st.dataframe(vues.sort_values("prix"), use_container_width=True, height=300)

st.info(
    "Données : « Prix des carburants en France - Flux instantané v2 » (DGCCRF, data.economie.gouv.fr), "
    "mises à jour toutes les 10 minutes. "
    "Vert = prix bas, rouge = prix élevé. Astuce : survolez un point pour voir la station."
)
