import streamlit as st

from src.loader import canton_seats, load_lists, proporz_lists
from src.validation import reproduce_2023
from src.views import canton_detail, closest_gains, closest_seats, heatmaps, overview, validation_view

st.set_page_config(page_title="Sitzgewinn", page_icon="🪑", layout="wide")


@st.cache_data
def get_data():
    df = load_lists()
    proporz = proporz_lists(df)
    seats_by_canton = canton_seats(proporz)
    return proporz, seats_by_canton


@st.cache_data
def get_validation():
    result = reproduce_2023()
    # DataFrames inside the dict survive caching fine; nothing to strip.
    return result


VIEWS = [
    "Knappste Mandate",
    "Grösste Herausforderer",
    "Parteien",
    "Kanton im Detail",
    "Übersicht",
    "Validierung",
]

st.sidebar.title("Sitzgewinn")
view = st.sidebar.radio("Ansicht", VIEWS, index=0)

validation = get_validation()

if view == "Übersicht":
    overview.render()
elif view == "Validierung":
    validation_view.render()
elif not validation["passed"]:
    st.title(view)
    st.error(
        "Der Reproduktionstest (siehe Validierung) ist nicht bestanden. "
        "Solange die Sitzzuteilung nicht korrekt reproduziert wird, sind "
        "Margenzahlen wertlos und werden hier nicht angezeigt."
    )
else:
    proporz, seats_by_canton = get_data()
    if view == "Knappste Mandate":
        closest_seats.render(proporz, seats_by_canton)
    elif view == "Grösste Herausforderer":
        closest_gains.render(proporz, seats_by_canton)
    elif view == "Kanton im Detail":
        canton_detail.render(proporz, seats_by_canton)
    elif view == "Parteien":
        heatmaps.render(proporz, seats_by_canton)
