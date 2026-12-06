"""
Démo Streamlit - Prix des carburants (point de départ)
Lancement :
    pip install streamlit pandas plotly
    streamlit run app.py
Ensuite, remplacez charger_donnees() par le vrai fichier
"Prix des carburants - Flux quotidien" téléchargé sur
https://data.economie.gouv.fr
"""
import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px

st.set_page_config(page_title="Prix des carburants en France", layout="wide")
st.title("⛽ Prix des carburants en France")
st.caption("Données officielles DGCCRF - flux quotidien")

# ---------------------------------------------------------------- données
@st.cache_data
def charger_donnees() -> pd.DataFrame:
    """Charge le flux quotidien réel de la DGCCRF."""
    df = pd.read_csv("prix-carburants-quotidien.csv", sep=";", low_memory=False)

    # Ne garder que les lignes avec un prix relevé et une position valide
    df = df.dropna(subset=["Prix", "geom"])

    # Prix : certains flux donnent des entiers (1758), d'autres des euros (1.758)
    # Conversion automatique selon l'ordre de grandeur
    df["prix"] = np.where(df["Prix"] > 10, df["Prix"] / 1000, df["Prix"]).round(3)

    # geom "lat,lon" -> colonnes latitude / longitude
    coords = df["geom"].str.split(",", expand=True).astype(float)
    df["latitude"] = coords[0]
    df["longitude"] = coords[1]

    # Renommer les colonnes utiles
    df = df.rename(columns={
        "Carburant": "carburant",
        "Numéro Département": "departement",
        "ville": "ville",
        "adresse": "adresse",
    })

    # Casse harmonisée pour les communes et adresses (VELIZY-VILLACOUBLAY -> Vélizy-Villacoublay)
    df = df.dropna(subset=["ville"])
    df["ville"] = df["ville"].astype(str).str.title()
    df["adresse"] = df["adresse"].astype(str).str.title()

    # Département : code texte ("01"..."95", "2A", "2B") + nom
    df = df.dropna(subset=["Département"])
    df["departement"] = df["departement"].astype(str).str.strip()
    # zfill seulement pour les codes purement numériques à 1 chiffre (ex. "1" -> "01")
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
    "Données : « Prix des carburants en France - Flux quotidien » (DGCCRF, data.economie.gouv.fr). "
    "Vert = prix bas, rouge = prix élevé. Astuce : survolez un point pour voir la station."
)
