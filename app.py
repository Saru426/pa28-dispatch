import datetime
import io
import math
import os
import re
import subprocess
import tempfile
import textwrap
from collections import defaultdict

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.pagebreak import Break
import pandas as pd
from PIL import Image, ImageDraw, ImageFont
import requests
import streamlit as st
import streamlit.components.v1 as components

# ==============================================================================
# PAGE CONFIGURATION & GLOBAL STYLING
# ==============================================================================

st.set_page_config(
    page_title="Skyborne Flight Ops & Logbook Suite",
    page_icon="✈️",
    layout="wide",
)

st.markdown("""
    <style>
        .block-container { padding-top: 2rem; padding-bottom: 2rem; }
        h1, h2, h3, h4 { margin-bottom: 0.2rem !important; padding-bottom: 0 !important; }
        p, li { margin-bottom: 0.5rem !important; font-size: 18px !important; }
        .stNumberInput label p, .stSelectbox label p, .stRadio label p { font-size: 18px !important; font-weight: 600 !important; }
        .stNumberInput div, .stSelectbox div { font-size: 18px !important; }
        .stButton button p { font-size: 20px !important; font-weight: bold !important; }
    </style>
""", unsafe_allow_html=True)


def keep_awake():
    js = '''<script>setInterval(() => fetch(window.location.href), 300000);</script>'''
    components.html(js, height=0)


def scroll_to_top():
    js = '''<script>
        var body = window.parent.document.querySelector(".main");
        if (body) { body.scrollTop = 0; }
        window.parent.scrollTo(0, 0);
    </script>'''
    components.html(js, height=0)


# ==============================================================================
# SHARED AIRCRAFT FLEETS & UNIFIED INSTRUCTOR ROSTER
# ==============================================================================

WARRIOR_FLEET_DATA = {
    "N158ND - SFY200": {"W": 1546, "A": 85.23, "M": 131788},
    "N159ND - SFY201": {"W": 1535, "A": 85.09, "M": 130605},
    "N241ND - SFY202": {"W": 1546, "A": 86.23, "M": 133333},
    "N300DC - SFY203": {"W": 1554, "A": 86.27, "M": 134100},
    "N371DC - SFY204": {"W": 1548, "A": 86.16, "M": 133425},
    "N550PU - SFY205": {"W": 1542, "A": 85.82, "M": 132348},
    "N551PU - SFY206": {"W": 1544, "A": 85.21, "M": 131585},
    "N552PU - SFY207": {"W": 1545, "A": 85.13, "M": 131561},
    "N553PU - SFY208": {"W": 1545, "A": 85.42, "M": 132040},
    "N554PU - SFY209": {"W": 1537, "A": 85.89, "M": 132043},
    "N555PU - SFY210": {"W": 1540, "A": 85.99, "M": 132462},
    "N557PU - SFY550": {"W": 1538, "A": 85.89, "M": 132194},
    "N559PU - SFY552": {"W": 1542, "A": 85.92, "M": 132520},
    "N561PU - SFY553": {"W": 1539, "A": 85.61, "M": 131778},
    "N901FC - SFY555": {"W": 1554, "A": 86.25, "M": 134103},
    "N902FC - SFY556": {"W": 1568, "A": 87.33, "M": 136973},
    "N903FC - SFY557": {"W": 1549, "A": 86.74, "M": 134443},
    "N9287E - SFY558": {"W": 1536, "A": 85.94, "M": 132075},
    "N44426 - SFY426": {"W": 1562, "A": 87.02, "M": 135954},
    "N4443Q - SFY427": {"W": 1563, "A": 87.11, "M": 136217},
    "N4445J - SFY428": {"W": 1563, "A": 87.05, "M": 136120},
    "N4445K - SFY429": {"W": 1558, "A": 87.03, "M": 135650},
    "N4445P - SFY430": {"W": 1563, "A": 87.05, "M": 136120},
    "N4445S - SFY431": {"W": 1557, "A": 86.96, "M": 135462},
    "N4445V - SFY432": {"W": 1559, "A": 86.89, "M": 135524},
    "N4445Y - SFY433": {"W": 1560, "A": 87.13, "M": 135981},
    "N8569Q - SFY434": {"W": 1560, "A": 86.93, "M": 135625},
    "N8570R - SFY435": {"W": 1564, "A": 86.76, "M": 135758},
    "N8571Y - SFY436": {"W": 1563, "A": 86.78, "M": 135670},
    "N8572Z - SFY437": {"W": 1564, "A": 87.12, "M": 136326},
    "N8573J - SFY438": {"W": 1562, "A": 87.21, "M": 136279},
    "N8574K - SFY439": {"W": 1561, "A": 86.92, "M": 135743},
    "N8575W - SFY440": {"W": 1560, "A": 87.01, "M": 135808},
    "N8576X - SFY441": {"W": 1557, "A": 86.97, "M": 135479},
    "N8577Y - SFY442": {"W": 1561, "A": 86.93, "M": 135761},
    "N8578Z - SFY443": {"W": 1557, "A": 86.97, "M": 135479},
    "N8580E - SFY444": {"W": 1555, "A": 86.69, "M": 134866},
    "N8581J - SFY445": {"W": 1561, "A": 86.96, "M": 135783},
}

PILOT_100I_FLEET_DATA = {
    "N772VB - SFY112": {"W": 1605, "A": 86.88, "M": 139490},
    "N8581A - SFY113": {"W": 1614, "A": 87.15, "M": 140712},
    "N8582E - SFY114": {"W": 1621, "A": 86.81, "M": 140704},
    "N8583B - SFY115": {"W": 1619, "A": 86.90, "M": 140759},
    "N8584D - SFY116": {"W": 1624, "A": 86.89, "M": 141123},
    "N8585H - SFY117": {"W": 1633, "A": 87.31, "M": 142594},
    "N8586J - SFY118": {"W": 1632, "A": 87.54, "M": 142877},
    "N8587L - SFY119": {"W": 1631, "A": 85.23, "M": 142296},
    "N8588P - SFY120": {"W": 1633, "A": 87.56, "M": 142987},
    "N8589S - SFY121": {"W": 1631, "A": 87.23, "M": 142285},
    "N8590Z - SFY122": {"W": 1625, "A": 87.15, "M": 141626},
    "N8591C - SFY123": {"W": 1625, "A": 87.39, "M": 142019},
    "N8592E - SFY124": {"W": 1626, "A": 87.45, "M": 142207},
    "N8593G - SFY125": {"W": 1631, "A": 87.24, "M": 142295},
    "N8594F - SFY126": {"W": 1630, "A": 87.47, "M": 142579},
    "N8595D - SFY127": {"W": 1627, "A": 87.62, "M": 142565},
}

WARRIOR_FLEET_REGS = {k.split(" - ")[0] for k in WARRIOR_FLEET_DATA}
PILOT_100I_FLEET_REGS = {k.split(" - ")[0] for k in PILOT_100I_FLEET_DATA}

INSTRUCTOR_ROSTER = {
    "Abbigail Snyder": {"wt": 210, "bag": 15, "last": "Snyder", "first": "Abbigail"},
    "Abel Simorangkir": {"wt": 170, "bag": 10, "last": "Simorangkir", "first": "Abel"},
    "Abraham Barkett": {"wt": 180, "bag": 10, "last": "Barkett", "first": "Abraham"},
    "Alan Haaland": {"wt": 165, "bag": 5, "last": "Haaland", "first": "Alan"},
    "Albert Moe": {"wt": 220, "bag": 5, "last": "Moe", "first": "Albert"},
    "Alexander Balsitis": {"wt": 140, "bag": 10, "last": "Balsitis", "first": "Alexander"},
    "Alexandra Garcia": {"wt": 140, "bag": 10, "last": "Garcia", "first": "Alexandra"},
    "Alexander Michaels": {"wt": 180, "bag": 10, "last": "Michaels", "first": "Alexander"},
    "Allison Coyle": {"wt": 130, "bag": 10, "last": "Coyle", "first": "Allison"},
    "Andrew James": {"wt": 200, "bag": 10, "last": "James", "first": "Andrew"},
    "Austin Boatwright": {"wt": 170, "bag": 10, "last": "Boatwright", "first": "Austin"},
    "Austin Haight": {"wt": 160, "bag": 10, "last": "Haight", "first": "Austin"},
    "Ava Jevizian": {"wt": 135, "bag": 10, "last": "Jevizian", "first": "Ava"},
    "Bailey Youngman": {"wt": 180, "bag": 10, "last": "Youngman", "first": "Bailey"},
    "Benjamin Nist": {"wt": 165, "bag": 10, "last": "Nist", "first": "Benjamin"},
    "Brandon Balnoschan": {"wt": 170, "bag": 10, "last": "Balnoschan", "first": "Brandon"},
    "Brandon Gerwel": {"wt": 230, "bag": 10, "last": "Gerwel", "first": "Brandon"},
    "Brandyn Martin": {"wt": 175, "bag": 10, "last": "Martin", "first": "Brandyn"},
    "Brittany Scheid-Escalante": {"wt": 145, "bag": 10, "last": "Scheid-Escalante", "first": "Brittany"},
    "Caleb Deer": {"wt": 175, "bag": 10, "last": "Deer", "first": "Caleb"},
    "Casine Hale": {"wt": 165, "bag": 10, "last": "Hale", "first": "Casine"},
    "Charlye Howerton": {"wt": 145, "bag": 10, "last": "Howerton", "first": "Charlye"},
    "Christopher Bailey": {"wt": 185, "bag": 10, "last": "Bailey", "first": "Christopher"},
    "Christopher Koszeghy": {"wt": 185, "bag": 15, "last": "Koszeghy", "first": "Christopher"},
    "Christopher Marcinik": {"wt": 135, "bag": 10, "last": "Marcinik", "first": "Christopher"},
    "Christopher Waters": {"wt": 190, "bag": 15, "last": "Waters", "first": "Christopher"},
    "Claire Nolan": {"wt": 125, "bag": 15, "last": "Nolan", "first": "Claire"},
    "Cody Howard": {"wt": 185, "bag": 10, "last": "Howard", "first": "Cody"},
    "Collin Eberle": {"wt": 195, "bag": 10, "last": "Eberle", "first": "Collin"},
    "Connor Field": {"wt": 190, "bag": 10, "last": "Field", "first": "Connor"},
    "Corey Glass": {"wt": 165, "bag": 10, "last": "Glass", "first": "Corey"},
    "Courtney Brown": {"wt": 140, "bag": 10, "last": "Brown", "first": "Courtney"},
    "Courtney Lewis": {"wt": 155, "bag": 15, "last": "Lewis", "first": "Courtney"},
    "Daniel Gage": {"wt": 180, "bag": 10, "last": "Gage", "first": "Daniel"},
    "Daniel Morris": {"wt": 180, "bag": 10, "last": "Morris", "first": "Daniel"},
    "David Avirama": {"wt": 175, "bag": 10, "last": "Avirama", "first": "David"},
    "David Bouler": {"wt": 185, "bag": 10, "last": "Bouler", "first": "David"},
    "David Escobar": {"wt": 210, "bag": 5, "last": "Escobar", "first": "David"},
    "Devin Dames": {"wt": 210, "bag": 5, "last": "Dames", "first": "Devin"},
    "Elijah Caldwell": {"wt": 170, "bag": 10, "last": "Caldwell", "first": "Elijah"},
    "Emanuele More": {"wt": 190, "bag": 5, "last": "More", "first": "Emanuele"},
    "Emerson Swaney": {"wt": 155, "bag": 10, "last": "Swaney", "first": "Emerson"},
    "Emily Gilson": {"wt": 135, "bag": 10, "last": "Gilson", "first": "Emily"},
    "Emily Roche": {"wt": 95, "bag": 10, "last": "Roche", "first": "Emily"},
    "Francisco Ramos": {"wt": 175, "bag": 10, "last": "Ramos", "first": "Francisco"},
    "Frank Larson": {"wt": 215, "bag": 10, "last": "Larson", "first": "Frank"},
    "Gavin Maidment": {"wt": 175, "bag": 10, "last": "Maidment", "first": "Gavin"},
    "Gianvito Viola": {"wt": 180, "bag": 10, "last": "Viola", "first": "Gianvito"},
    "Giuseppe Ruggeri": {"wt": 110, "bag": 10, "last": "Ruggeri", "first": "Giuseppe"},
    "Grant Blaylock": {"wt": 175, "bag": 10, "last": "Blaylock", "first": "Grant"},
    "Harrison Reeb": {"wt": 145, "bag": 10, "last": "Reeb", "first": "Harrison"},
    "Henry Duncan": {"wt": 170, "bag": 10, "last": "Duncan", "first": "Henry"},
    "Isaac Morales": {"wt": 170, "bag": 15, "last": "Morales", "first": "Isaac"},
    "Jack O'Brien": {"wt": 160, "bag": 10, "last": "O'Brien", "first": "Jack"},
    "Jacob Burn": {"wt": 165, "bag": 15, "last": "Burn", "first": "Jacob"},
    "Jacob Jenkins": {"wt": 175, "bag": 10, "last": "Jenkins", "first": "Jacob"},
    "Jacob Pownall": {"wt": 145, "bag": 10, "last": "Pownall", "first": "Jacob"},
    "Jaheem Richards": {"wt": 145, "bag": 10, "last": "Richards", "first": "Jaheem"},
    "Jason Augustus": {"wt": 180, "bag": 10, "last": "Augustus", "first": "Jason"},
    "Jeremy Jurs": {"wt": 175, "bag": 10, "last": "Jurs", "first": "Jeremy"},
    "Jerrod Scheid": {"wt": 185, "bag": 10, "last": "Scheid", "first": "Jerrod"},
    "Jesse Pruitt": {"wt": 172, "bag": 10, "last": "Pruitt", "first": "Jesse"},
    "Jillian Bowles": {"wt": 135, "bag": 10, "last": "Bowles", "first": "Jillian"},
    "John Campuzano": {"wt": 160, "bag": 10, "last": "Campuzano", "first": "John"},
    "John Curtas": {"wt": 135, "bag": 10, "last": "Curtas", "first": "John"},
    "John Pinero": {"wt": 200, "bag": 0, "last": "Pinero", "first": "John"},
    "John Potochak": {"wt": 185, "bag": 10, "last": "Potochak", "first": "John"},
    "Jordan Mann": {"wt": 170, "bag": 10, "last": "Mann", "first": "Jordan"},
    "Joseph Cumming": {"wt": 175, "bag": 10, "last": "Cumming", "first": "Joseph"},
    "Joshua McJunking": {"wt": 180, "bag": 10, "last": "McJunking", "first": "Joshua"},
    "Julie Apoderado": {"wt": 135, "bag": 10, "last": "Apoderado", "first": "Julie"},
    "Kailey Renn": {"wt": 140, "bag": 15, "last": "Renn", "first": "Kailey"},
    "Kathleen Norton": {"wt": 170, "bag": 15, "last": "Norton", "first": "Kathleen"},
    "Kelsey Farber": {"wt": 130, "bag": 10, "last": "Farber", "first": "Kelsey"},
    "Kyle Wood": {"wt": 185, "bag": 15, "last": "Wood", "first": "Kyle"},
    "Larry Hearold": {"wt": 210, "bag": 10, "last": "Hearold", "first": "Larry"},
    "Liam McGrath": {"wt": 185, "bag": 10, "last": "McGrath", "first": "Liam"},
    "Luis Echavarria": {"wt": 240, "bag": 5, "last": "Echavarria", "first": "Luis"},
    "Luke Barreire": {"wt": 175, "bag": 10, "last": "Barreire", "first": "Luke"},
    "Luke Lin": {"wt": 170, "bag": 10, "last": "Lin", "first": "Luke"},
    "Maddison Franco": {"wt": 150, "bag": 20, "last": "Franco", "first": "Maddison"},
    "Madisen Kunkel": {"wt": 140, "bag": 10, "last": "Kunkel", "first": "Madisen"},
    "Marissa Avery": {"wt": 145, "bag": 15, "last": "Avery", "first": "Marissa"},
    "Mary Everett": {"wt": 140, "bag": 10, "last": "Everett", "first": "Mary"},
    "Mattia Costea": {"wt": 170, "bag": 10, "last": "Costea", "first": "Mattia"},
    "Matthew Galiano": {"wt": 195, "bag": 10, "last": "Galiano", "first": "Matthew"},
    "Matthew Love": {"wt": 130, "bag": 10, "last": "Love", "first": "Matthew"},
    "Matthew Mulholland": {"wt": 180, "bag": 10, "last": "Mulholland", "first": "Matthew"},
    "Maya Pyrzynski": {"wt": 135, "bag": 10, "last": "Pyrzynski", "first": "Maya"},
    "Michael DiFederico": {"wt": 220, "bag": 10, "last": "DiFederico", "first": "Michael"},
    "Michael McGraw": {"wt": 195, "bag": 10, "last": "McGraw", "first": "Michael"},
    "Morgan Lane": {"wt": 140, "bag": 10, "last": "Lane", "first": "Morgan"},
    "Natalia Enciso": {"wt": 165, "bag": 10, "last": "Enciso", "first": "Natalia"},
    "Natalie Hanks": {"wt": 160, "bag": 10, "last": "Hanks", "first": "Natalie"},
    "Natalie Roberts": {"wt": 120, "bag": 10, "last": "Roberts", "first": "Natalie"},
    "Nathan Hagen": {"wt": 175, "bag": 10, "last": "Hagen", "first": "Nathan"},
    "Nathaniel Carpio": {"wt": 175, "bag": 10, "last": "Carpio", "first": "Nathaniel"},
    "Nicholas Pagliusi": {"wt": 135, "bag": 15, "last": "Pagliusi", "first": "Nicholas"},
    "Nick Yerxa": {"wt": 175, "bag": 10, "last": "Yerxa", "first": "Nick"},
    "Niklas Eberly": {"wt": 210, "bag": 20, "last": "Eberly", "first": "Niklas"},
    "Oliver Yu": {"wt": 165, "bag": 10, "last": "Yu", "first": "Oliver"},
    "Orlando Olivero": {"wt": 245, "bag": 5, "last": "Olivero", "first": "Orlando"},
    "Patrick Seigh": {"wt": 225, "bag": 10, "last": "Seigh", "first": "Patrick"},
    "Paul Bardwell": {"wt": 205, "bag": 10, "last": "Bardwell", "first": "Paul"},
    "Philip Bregsguard": {"wt": 205, "bag": 10, "last": "Bregsguard", "first": "Philip"},
    "Philip Cruz": {"wt": 175, "bag": 10, "last": "Cruz", "first": "Philip"},
    "Raymond Claudio": {"wt": 190, "bag": 10, "last": "Claudio", "first": "Raymond"},
    "Roka Wolgamott": {"wt": 215, "bag": 20, "last": "Wolgamott", "first": "Roka"},
    "Rona Escano": {"wt": 165, "bag": 15, "last": "Escano", "first": "Rona"},
    "Ryan Finney": {"wt": 150, "bag": 10, "last": "Finney", "first": "Ryan"},
    "Ryan Goonen": {"wt": 215, "bag": 10, "last": "Goonen", "first": "Ryan"},
    "Ryan Kilby": {"wt": 170, "bag": 15, "last": "Kilby", "first": "Ryan"},
    "Samuel Howerton": {"wt": 200, "bag": 15, "last": "Howerton", "first": "Samuel"},
    "Samuel Leonard": {"wt": 240, "bag": 10, "last": "Leonard", "first": "Samuel"},
    "Scarlette McIntyre": {"wt": 135, "bag": 10, "last": "McIntyre", "first": "Scarlette"},
    "Scott Hauser": {"wt": 190, "bag": 10, "last": "Hauser", "first": "Scott"},
    "Shane Reynolds": {"wt": 239, "bag": 10, "last": "Reynolds", "first": "Shane"},
    "Shane Woods": {"wt": 180, "bag": 10, "last": "Woods", "first": "Shane"},
    "Tayshaun Tramel": {"wt": 162, "bag": 15, "last": "Tramel", "first": "Tayshaun"},
    "Thomas Copley": {"wt": 185, "bag": 10, "last": "Copley", "first": "Thomas"},
    "Trent Hill": {"wt": 180, "bag": 10, "last": "Hill", "first": "Trent"},
    "Trevor Schubert": {"wt": 185, "bag": 10, "last": "Schubert", "first": "Trevor"},
    "Tristan French": {"wt": 180, "bag": 20, "last": "French", "first": "Tristan"},
    "Urfa Khallid": {"wt": 140, "bag": 10, "last": "Khallid", "first": "Urfa"},
    "Veronika Wojciechowski": {"wt": 150, "bag": 10, "last": "Wojciechowski", "first": "Veronika"},
    "Yehuda Tenenbaum": {"wt": 175, "bag": 10, "last": "Tenenbaum", "first": "Yehuda"},
    "YuJin Lee": {"wt": 140, "bag": 10, "last": "Lee", "first": "YuJin"},
    "Zachery Allen": {"wt": 215, "bag": 10, "last": "Allen", "first": "Zachery"},
    "Zachery Love": {"wt": 185, "bag": 10, "last": "Love", "first": "Zachery"},
}


def build_instructor_callsign_map() -> dict[str, str]:
    mapping: dict[str, str] = {}
    for full_name, data in INSTRUCTOR_ROSTER.items():
        clean_last = re.sub(r"[^A-Za-z]", "", data["last"]).upper()
        clean_first = re.sub(r"[^A-Za-z]", "", data["first"]).upper()
        callsign = f"{clean_last[:4]}{clean_first[:1]}"
        mapping[callsign] = full_name
    return mapping


INSTRUCTORS_MAP = build_instructor_callsign_map()

# Instructors seen in FlightLogger exports whose weights are NOT on file.
# Logbook name resolution only — deliberately NOT in INSTRUCTOR_ROSTER, so no
# guessed weight ever feeds a W&B calculation. (HOWERS does not follow the
# usual last-4 + first-initial pattern, so it is mapped literally.)
LOGBOOK_ONLY_INSTRUCTOR_CODES = {
    "GOONR": "Ryan Goonen",
    "YOUNB": "Bailey Youngman",
    "HOWERS": "Samuel Howerton",
    "KILBR": "Ryan Kilby",
}
INSTRUCTORS_MAP.update(LOGBOOK_ONLY_INSTRUCTOR_CODES)

# KVRB runway lengths in feet (FAA). The parallel pair must NOT be lumped:
# 12R/30L is the long runway (7,314 ft); 12L/30R is the short one (3,505 ft).
KVRB_RUNWAY_LENGTHS = {
    "12L": 3505, "12R": 7314, "30L": 7314, "30R": 3505,
    "04": 4974, "22": 4974,
}
# Conservative distance check: if the numbers fit the shortest runway at
# KVRB (12L/30R), they fit any runway here.
KVRB_SHORTEST_RUNWAY_FT = 3505
KVRB_SHORTEST_RUNWAY_NAME = "12L/30R"

MAX_GROSS_WT = {"Warrior III": 2400, "Pilot 100i": 2550}
MAX_DEMONSTRATED_XW_KT = 17  # PA-28 max demonstrated crosswind (not a limitation)
FUEL_FULL_GAL = 48  # company policy: full tanks unless overweight or CG out of limits
FUEL_LB_PER_GAL = 6.0
FUEL_BURN_GPH = 11.4
KVRB_FIELD_ELEV_FT = 23


# ==============================================================================
# MODULE 1: PRE-FLIGHT DISPATCH, W&B & PERFORMANCE CALCULATOR
# ==============================================================================

@st.cache_data(ttl=600)
def fetch_metar():
    url = "https://aviationweather.gov/api/data/metar?ids=KVRB&format=raw"
    try:
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            return response.text.strip().split("\n")[0]
    except Exception:
        return None
    return None


def extract_wind_from_metar(metar):
    if not metar:
        return "00000KT"
    match = re.search(r"\b(\d{3}|VRB)(\d{2,3})(G\d{2,3})?(KT|MPS)\b(?:\s+(\d{3})V(\d{3})\b)?", metar)
    return match.group(0).strip() if match else "00000KT"


def parse_metar_wind(wind_str):
    """Return (direction_deg, sustained_kt, gust_kt). Gust is 0 when absent.

    The gust factor is kept — performance and crosswind checks must use it,
    not sustained wind only. VRB returns direction 0.
    """
    wind_str = wind_str.upper()
    multiplier = 1.94384 if "MPS" in wind_str else 1.0
    wind_str = wind_str.replace("KT", "").replace("MPS", "")
    if "V" in wind_str and not wind_str.startswith("VRB"):
        wind_str = wind_str.split()[0]
    gust_kt = 0
    if "G" in wind_str:
        before_g, after_g = wind_str.split("G", 1)
        gust_match = re.match(r"(\d+)", after_g)
        if gust_match:
            gust_kt = int(int(gust_match.group(1)) * multiplier)
        wind_str = before_g
    if wind_str.startswith("VRB"):
        return 0, int(int(wind_str[3:]) * multiplier), gust_kt
    return int(wind_str[:3]), int(int(wind_str[3:]) * multiplier), gust_kt


def calculate_runway_winds(wind_dir, speed, gust_speed=0):
    # All six KVRB runway directions, each with its true length. The parallel
    # pair is split: 12L/30R (3,505 ft) and 12R/30L (7,314 ft) are NOT the
    # same runway, and the wind math must not lump them either.
    runways = {"12L": 120, "12R": 120, "30L": 300, "30R": 300, "04": 40, "22": 220}
    results = []
    for rwy, hdg in runways.items():
        if speed == 0:
            hw, xw, xw_gust = 0.0, 0.0, 0.0
        else:
            angle_rad = math.radians(wind_dir - hdg)
            hw = speed * math.cos(angle_rad)
            xw = abs(speed * math.sin(angle_rad))
            xw_gust = abs(max(speed, gust_speed) * math.sin(angle_rad))
        results.append({
            "Runway": rwy,
            "Headwind (kts)": round(hw, 1),
            "Crosswind (kts)": round(xw, 1),
            "Crosswind gust (kts)": round(xw_gust, 1),
            "Length (ft)": KVRB_RUNWAY_LENGTHS[rwy],
        })
    return results


def get_best_runway(runway_winds_list, speed):
    """Best runway by headwind; among runways within 1 kt of the best
    headwind, prefer the lowest gust crosswind, then the longest runway.

    Returns (runway, headwind_kt, crosswind_kt, gust_crosswind_kt).
    """
    if speed == 0:
        return "12R", 0.0, 0.0, 0.0
    best_hw = max(r["Headwind (kts)"] for r in runway_winds_list)
    contenders = [r for r in runway_winds_list if r["Headwind (kts)"] >= best_hw - 1.0]
    best = min(
        contenders,
        key=lambda x: (x["Crosswind gust (kts)"], -x["Length (ft)"], -x["Headwind (kts)"]),
    )
    return best["Runway"], best["Headwind (kts)"], best["Crosswind (kts)"], best["Crosswind gust (kts)"]


def extract_temperature_from_metar(metar):
    if not metar:
        return 20
    match = re.search(r"\b(M?\d{2})/(M?\d{2})\b", metar)
    if match:
        temp_str = match.group(1)
        return -int(temp_str[1:]) if temp_str.startswith("M") else int(temp_str)
    return 20


def extract_qnh_from_metar(metar):
    """QNH in inches of mercury from a METAR (A2992 -> 29.92). None if absent."""
    if not metar:
        return None
    match = re.search(r"\bA(\d{4})\b", metar)
    if match:
        return int(match.group(1)) / 100.0
    return None


def calc_density_altitude(temp_c, qnh_inhg=None, field_elev_ft=KVRB_FIELD_ELEV_FT):
    """Density altitude (ft) from OAT and QNH. Pressure correction is skipped
    when QNH is unknown (standard 29.92 assumed)."""
    isa_temp = 15.0 - 1.98 * (field_elev_ft / 1000.0)
    da = field_elev_ft + 120.0 * (temp_c - isa_temp)
    if qnh_inhg is not None:
        da += 1000.0 * (29.92 - qnh_inhg)
    return int(round(da / 10.0) * 10)


def cg_is_within_limits(takeoff_weight, cg, ac_type):
    """CG envelope check only — max gross weight is checked separately by
    is_overweight() so the sheet can say which limit actually failed."""
    if ac_type == "Warrior III":
        cg_limits_table = [
            (2000, 83.8, 93), (2050, 84.3, 93), (2100, 84.8, 93),
            (2150, 85.3, 93), (2200, 85.8, 93), (2250, 86.3, 93),
            (2300, 86.8, 93), (2350, 87.3, 93), (2400, 87.8, 93),
        ]
        limits = min(cg_limits_table, key=lambda x: abs(x[0] - takeoff_weight))
        fwd, aft = limits[1], limits[2]
        return fwd, aft, fwd <= cg <= aft
    else:
        aft_limit = 93.0
        fwd_limit = 82.0 if takeoff_weight <= 2050 else 82.0 + ((takeoff_weight - 2050) / 90.0)
        is_within = fwd_limit <= cg <= aft_limit
        return round(fwd_limit, 2), aft_limit, is_within


def instructor_weight(selected_ip: str, override: float) -> tuple[float, float]:
    """Resolve (weight, baggage) for the front-seat instructor.

    - Listed instructor: the roster weight, unless an override is entered
      (e.g. their roster weight is out of date).
    - "None" (instructor not in the list): the manually entered weight,
      if any, otherwise 0 (no instructor aboard). Baggage is unknown
      for an unlisted instructor, so it is 0.
    """
    if selected_ip != "None":
        wt = float(override) if override > 0 else float(INSTRUCTOR_ROSTER[selected_ip]["wt"])
        return wt, float(INSTRUCTOR_ROSTER[selected_ip]["bag"])
    return float(override), 0.0


def is_overweight(weight, ac_type):
    """True when weight exceeds max gross (Warrior 2,400 lb / 100i 2,550 lb)."""
    return weight > MAX_GROSS_WT[ac_type]


def calc_weight_balance(ew, ea, em, front_seat_wt, pax_wt, bag_wt, fuel_gal, lesson_hours, ac_type):
    """Full W&B chain for one fuel load. Returns the wb_dict the dispatch
    sheet consumes. Fuel is the only input that varies between calls, so the
    fuel-offload search reuses this verbatim instead of duplicating math."""
    pilot_arm, pax_arm, fuel_arm = 80.5, 118.1, 95.0
    baggage_arm = 142.8 if ac_type == "Warrior III" else 0
    fuel_wt = fuel_gal * FUEL_LB_PER_GAL
    taxi_wt = -7.0 if ac_type == "Warrior III" else -8.0
    burn_wt = -(lesson_hours * FUEL_BURN_GPH * FUEL_LB_PER_GAL)

    ew_mom = em
    front_mom = front_seat_wt * pilot_arm
    pax_mom = pax_wt * pax_arm
    bag_mom = bag_wt * baggage_arm
    fuel_mom = fuel_wt * fuel_arm

    ramp_wt = ew + front_seat_wt + pax_wt + bag_wt + fuel_wt
    ramp_mom = ew_mom + front_mom + pax_mom + bag_mom + fuel_mom
    ramp_cg = ramp_mom / ramp_wt if ramp_wt > 0 else 0

    taxi_mom = taxi_wt * fuel_arm
    to_wt = ramp_wt + taxi_wt
    to_mom = ramp_mom + taxi_mom
    to_cg = to_mom / to_wt if to_wt > 0 else 0

    burn_mom = burn_wt * fuel_arm
    ld_wt = to_wt + burn_wt
    ld_mom = to_mom + burn_mom
    ld_cg = ld_mom / ld_wt if ld_wt > 0 else 0

    return {
        "bew_wt": ew, "bew_arm": ea, "bew_mom": ew_mom,
        "pilot_wt": front_seat_wt, "pilot_arm": pilot_arm, "pilot_mom": front_mom,
        "pax_wt": pax_wt, "pax_arm": pax_arm, "pax_mom": pax_mom,
        "bag_wt": bag_wt, "bag_arm": baggage_arm, "bag_mom": bag_mom,
        "fuel_wt": fuel_wt, "fuel_arm": fuel_arm, "fuel_mom": fuel_mom,
        "ramp_wt": ramp_wt, "ramp_cg": ramp_cg, "ramp_mom": ramp_mom,
        "taxi_wt": taxi_wt, "taxi_arm": fuel_arm, "taxi_mom": taxi_mom,
        "to_wt": to_wt, "to_cg": to_cg, "to_mom": to_mom,
        "burn_wt": burn_wt, "burn_arm": fuel_arm, "burn_mom": burn_mom,
        "ld_wt": ld_wt, "ld_cg": ld_cg, "ld_mom": ld_mom,
    }


def wb_all_within_limits(wb, ac_type):
    """True when takeoff + landing CG are in the envelope and takeoff weight
    is at or below max gross."""
    _, _, to_ok = cg_is_within_limits(wb["to_wt"], wb["to_cg"], ac_type)
    _, _, ld_ok = cg_is_within_limits(wb["ld_wt"], wb["ld_cg"], ac_type)
    return to_ok and ld_ok and not is_overweight(wb["to_wt"], ac_type)


def suggest_fuel_offload(ew, ea, em, front_seat_wt, pax_wt, bag_wt, lesson_hours, ac_type, fuel_gal=FUEL_FULL_GAL):
    """If the full-fuel calc is overweight or CG out of limits, find the
    largest fuel load (whole gallons) that fixes it — never below the lesson
    burn plus a 45-minute reserve. Returns (offload_gal, new_fuel_gal), or
    None when fuel alone cannot fix it."""
    min_fuel_gal = math.ceil(lesson_hours * FUEL_BURN_GPH + 45.0 / 60.0 * FUEL_BURN_GPH)
    for gal in range(int(fuel_gal) - 1, max(min_fuel_gal, 0) - 1, -1):
        wb = calc_weight_balance(ew, ea, em, front_seat_wt, pax_wt, bag_wt, gal, lesson_hours, ac_type)
        if wb_all_within_limits(wb, ac_type):
            return (int(fuel_gal) - gal, gal)
    return None


def calc_flaps_0_ground_roll_warrior(w, t, hw):
    b = (0.0205 * (t ** 2)) + (18.8268 * t) + 782.8214
    wr = (0.0000004932 * (w ** 2)) - (0.001232 * w) + 1.1184
    dist = b * wr
    return max(0, dist + (hw * ((-0.0135 * dist) - 2.1047)))


def calc_flaps_25_ground_roll_warrior(w, t, hw):
    b = (0.0080 * (t ** 2)) + (13.7589 * t) + 799.4643
    wr = (0.0000002787 * (w ** 2)) - (0.0004820 * w) + 0.5508
    dist = b * wr
    return max(0, dist + (hw * ((-0.0107 * dist) - 5.0694)))


def calc_flaps_0_obstacle_warrior(w, t, hw):
    b = (0.0018 * (t ** 2)) + (24.3607 * t) + 1569.5000
    wr = (0.0000002759 * (w ** 2)) - (0.0002545 * w) + 0.0235
    dist = b * wr
    return max(0, dist + (hw * ((-0.0107 * dist) - 5.3652)))


def calc_flaps_25_obstacle_warrior(w, t, hw):
    b = (-0.0500 * (t ** 2)) + (25.4000 * t) + 1254.0000
    wr = (0.0000001896 * (w ** 2)) - (0.00007642 * w) + 0.0883
    dist = b * wr
    return max(0, dist + (hw * ((-0.0109 * dist) - 4.7111)))


def calc_landing_ground_roll_warrior(w, t, hw):
    b = (0.0046 * (t ** 2)) + (1.8721 * t) + 583.1857
    wr = (0.0000000176 * (w ** 2)) + (0.0003462 * w) + 0.0668
    dist = b * wr
    return max(0, dist + (hw * ((-0.0129 * dist) - 3.5358)))


def calc_landing_obstacle_warrior(w, t, hw):
    b = (2.8714 * t) + 1094.4286
    wr = (-0.0000000392 * (w ** 2)) + (0.0005736 * w) - 0.1512
    dist = b * wr
    return max(0, dist + (hw * ((-0.0047 * dist) - 11.6423)))


def calc_flaps_0_ground_roll_100i(w, t, hw):
    b = (0.0375 * (t ** 2)) + (9.5 * t) + 915.0
    wr = (0.0000000067 * (w ** 2)) + (0.0007405 * w) - 0.9320
    dist = b * wr
    return max(0, dist + (hw * (-0.0143 * dist)))


def calc_flaps_25_ground_roll_100i(w, t, hw):
    b = (0.0375 * (t ** 2)) + (10.25 * t) + 975.0
    wr = (0.000000638 * (w ** 2)) - (0.002054 * w) + 2.089
    dist = b * wr
    return max(0, dist + (hw * (-0.0150 * dist)))


def calc_flaps_0_obstacle_100i(w, t, hw):
    b = (0.075 * (t ** 2)) + (17.0 * t) + 1730.0
    wr = (0.00000038 * (w ** 2)) - (0.00094 * w) + 1.15
    dist = b * wr
    return max(0, dist + (hw * (-0.0105 * dist)))


def calc_flaps_25_obstacle_100i(w, t, hw):
    b = (0.05 * (t ** 2)) + (14.0 * t) + 1390.0
    wr = (0.00000002 * (w ** 2)) + (0.00071 * w) - 0.94
    dist = b * wr
    return max(0, dist + (hw * (-0.0126 * dist)))


def calc_landing_ground_roll_100i(w, t, hw):
    b = (3.375 * t) + 865.0
    wr = (0.00037 * w) + 0.057
    dist = b * wr
    return max(0, dist + (hw * (-0.0161 * dist)))


def calc_landing_obstacle_100i(w, t, hw):
    b = (3.25 * t) + 1352.5
    wr = (0.000199 * w) + 0.4925
    dist = b * wr
    return max(0, dist + (hw * (-0.0134 * dist)))


def get_font(size):
    font_candidates = [
        "Roboto-VariableFont_wdth,wght.ttf",
        "Roboto-Regular.ttf",
        "DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "arial.ttf",
    ]
    for path in font_candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                continue
    try:
        return ImageFont.truetype("Roboto-VariableFont_wdth,wght.ttf", size=size)
    except Exception:
        st.warning("Scalable .ttf font not found; falling back to default bitmap font.")
        return ImageFont.load_default()


def generate_dispatch_sheet(wb_data, perf_data, env_data):
    try:
        img = Image.open("wb_template.jpg").convert("RGB")
    except FileNotFoundError:
        return None

    draw = ImageDraw.Draw(img)
    font_data = get_font(65)
    font_large = get_font(65)
    color = (0, 0, 0)

    x_wt, x_arm, x_mom = 950, 1425, 1910

    def write(x, y, value, fmt="", align="mm", f_override=None):
        if value is not None:
            text = f"{value:{fmt}}" if fmt else str(value)
            font_to_use = f_override if f_override else font_data
            draw.text((x, y), text, fill=color, font=font_to_use, anchor=align)

    # Section 1: Weight & Balance
    write(566, 488, env_data["ac_reg"], align="mm", f_override=font_large)
    write(x_wt, 585, wb_data["bew_wt"], ".1f")
    write(x_arm, 585, wb_data["bew_arm"], ".2f")
    write(x_mom, 585, wb_data["bew_mom"], ".0f")
    write(x_wt, 664, wb_data["pilot_wt"], ".1f")
    write(x_arm, 664, wb_data["pilot_arm"], ".1f")
    write(x_mom, 664, wb_data["pilot_mom"], ".0f")
    write(x_wt, 743, wb_data["pax_wt"], ".1f")
    write(x_arm, 743, wb_data["pax_arm"], ".1f")
    write(x_mom, 743, wb_data["pax_mom"], ".0f")
    write(x_wt, 822, wb_data["bag_wt"], ".1f")
    write(x_arm, 822, wb_data["bag_arm"], ".2f")
    write(x_mom, 822, wb_data["bag_mom"], ".0f")
    write(x_wt, 901, wb_data["fuel_wt"], ".1f")
    write(x_arm, 901, wb_data["fuel_arm"], ".2f")
    write(x_mom, 901, wb_data["fuel_mom"], ".0f")
    write(x_wt, 980, wb_data["ramp_wt"], ".1f")
    write(x_arm, 980, wb_data["ramp_cg"], ".2f")
    write(x_mom, 980, wb_data["ramp_mom"], ".0f")
    write(x_wt, 1059, wb_data["taxi_wt"], ".1f")
    write(x_arm, 1059, wb_data["taxi_arm"], ".2f")
    write(x_mom, 1059, wb_data["taxi_mom"], ".0f")
    write(x_wt, 1206, wb_data["to_wt"], ".1f")
    write(x_arm, 1206, wb_data["to_cg"], ".2f")
    write(x_mom, 1206, wb_data["to_mom"], ".0f")
    write(x_wt, 1292, wb_data["burn_wt"], ".1f")
    write(x_arm, 1292, wb_data["burn_arm"], ".2f")
    write(x_mom, 1292, wb_data["burn_mom"], ".0f")
    write(x_wt, 1444, wb_data["ld_wt"], ".1f")
    write(x_arm, 1444, wb_data["ld_cg"], ".2f")
    write(x_mom, 1444, wb_data["ld_mom"], ".0f")

    # Section 2: Performance
    write(981, 2382, perf_data["roll_0"], ".0f")
    write(1249, 2382, perf_data["roll_25"], ".0f")
    write(1761, 2382, perf_data["obs_0"], ".0f")
    write(1980, 2382, perf_data["obs_25"], ".0f")
    write(1127, 2486, perf_data["Vy"], ".0f")
    write(1127, 2790, perf_data["land_roll"], ".0f")
    write(1876, 2790, perf_data["land_obs"], ".0f")

    # Section 3: Weather & Runway
    # Runway length is the RECOMMENDED runway's true length (12R/30L 7,314 ft,
    # 12L/30R 3,505 ft, 04/22 4,974 ft) — the parallels are never lumped.
    rwy_str = env_data["rwy"]
    rwy_len_int = KVRB_RUNWAY_LENGTHS.get(rwy_str, 4974)
    draw.text((1541, 3077), f"{rwy_str} - {rwy_len_int}'", fill=color, font=font_large, anchor="mm")

    base_x = 2300
    current_y = 530
    draw.text((base_x, current_y), "Current METAR:", fill=color, font=font_large, anchor="lm")
    current_y += 100

    wrapped_metar = textwrap.wrap(env_data["metar"], width=24)
    box_x0, box_x1 = base_x - 30, base_x + 1050
    box_y0, box_y1 = current_y - 40, current_y + (len(wrapped_metar) * 90) + 20
    draw.rectangle([box_x0, box_y0, box_x1, box_y1], outline=color, width=6)

    for line in wrapped_metar:
        draw.text((base_x, current_y), line, fill=color, font=font_data, anchor="lm")
        current_y += 90

    current_y = box_y1 + 90
    hw_txt = f"HW: {env_data['hw']:.1f} kts   |   XW: {env_data['xw']:.1f} kts"
    if env_data.get("gust_kt", 0) > 0:
        hw_txt += f" (gust XW {env_data['xw_gust']:.1f})"
    hw_txt += f" at {rwy_str}"
    draw.text((base_x, current_y), hw_txt, fill=color, font=font_data, anchor="lm")
    current_y += 90

    if env_data.get("da_ft") is not None:
        draw.text((base_x, current_y), f"Density altitude: {env_data['da_ft']:,.0f} ft", fill=color, font=font_data, anchor="lm")
        current_y += 90

    if env_data.get("wx_source") == "Manual":
        draw.text((base_x, current_y), "Weather entered manually", fill=color, font=font_data, anchor="lm")
        current_y += 90

    if env_data.get("xw_gust", 0) > MAX_DEMONSTRATED_XW_KT:
        draw.text((base_x, current_y), f"WARNING: XW gust {env_data['xw_gust']:.0f} kt > 17 kt demonstrated", fill=color, font=font_large, anchor="lm")
        current_y += 90

    max_gross = MAX_GROSS_WT[env_data["ac_type"]]
    if wb_data["to_wt"] > max_gross:
        draw.text((base_x, current_y), f"WARNING: OVERWEIGHT T/O {wb_data['to_wt']:.0f} lb > {max_gross} lb", fill=color, font=font_large, anchor="lm")
        current_y += 90

    _, _, to_ok = cg_is_within_limits(wb_data["to_wt"], wb_data["to_cg"], env_data["ac_type"])
    _, _, ld_ok = cg_is_within_limits(wb_data["ld_wt"], wb_data["ld_cg"], env_data["ac_type"])

    status_txt = "T/O & LND CG: WITHIN LIMITS" if (to_ok and ld_ok) else "WARNING: CG OUT OF LIMITS"
    draw.text((base_x, current_y), status_txt, fill=color, font=font_large, anchor="lm")
    current_y += 90

    max_dist = max([
        perf_data["roll_0"], perf_data["obs_0"],
        perf_data["roll_25"], perf_data["obs_25"],
        perf_data["land_roll"], perf_data["land_obs"],
    ])
    # Distances are checked against the SHORTEST runway at KVRB (12L/30R,
    # 3,505 ft): if they fit the shortest, they fit any runway here.
    dist_status = (
        f"All Distances < {KVRB_SHORTEST_RUNWAY_FT}' shortest RWY (Clear)"
        if max_dist < KVRB_SHORTEST_RUNWAY_FT
        else f"WARNING: Exceeds {KVRB_SHORTEST_RUNWAY_FT}' shortest RWY"
    )
    draw.text((base_x, current_y), dist_status, fill=color, font=font_large, anchor="lm")

    return img


def render_dispatch_app():
    if "dispatch_subpage" not in st.session_state:
        st.session_state.dispatch_subpage = "home"

    if st.session_state.dispatch_subpage == "home":
        scroll_to_top()
        st.subheader("✈️ PA-28 Pre-Flight Dispatch & Performance Calculator")
        st.markdown("Calculate Weight & Balance, METAR crosswinds, and ground roll using active fleet specs.")
        st.markdown("---")

        # Inputs persist across refreshes via the page address (query params),
        # so the student weight does not need retyping every flight.
        qp = st.query_params

        def _qp_float(key, default):
            try:
                return float(qp.get(key, default))
            except (TypeError, ValueError):
                return default

        ac_type_default = qp.get("ac", "Warrior III")
        if ac_type_default not in ("Warrior III", "Pilot 100i"):
            ac_type_default = "Warrior III"
        ac_type_choice = st.radio(
            "Select Aircraft Type:", ["Warrior III", "Pilot 100i"], horizontal=True,
            index=["Warrior III", "Pilot 100i"].index(ac_type_default),
        )
        active_fleet = WARRIOR_FLEET_DATA if ac_type_choice == "Warrior III" else PILOT_100I_FLEET_DATA

        fleet_keys = list(active_fleet.keys())
        reg_default_idx = fleet_keys.index(qp.get("reg")) if qp.get("reg") in fleet_keys else 0

        with st.form("dispatch_form"):
            col1, col2 = st.columns(2)
            with col1:
                ac_selected = st.selectbox("Select Aircraft:", fleet_keys, index=reg_default_idx)
                student_weight = st.number_input("Student/Pilot weight (lbs):", min_value=50.0, max_value=400.0, value=_qp_float("sw", 160.0), step=5.0)
                selected_ip = st.selectbox("Instructor (Adds Weight & Baggage):", ["None"] + sorted(list(INSTRUCTOR_ROSTER.keys())))
                ip_wt_override = st.number_input("Instructor weight (lbs):", min_value=0.0, max_value=400.0, value=0.0, step=5.0,
                    help="Leave 0 to use the roster weight. Enter a weight here if your instructor isn't listed above, or if their roster weight is wrong.")

            with col2:
                pax_weight = st.number_input("Aft Passengers weight (lbs):", min_value=0.0, max_value=400.0, value=0.0, step=5.0)
                if ac_type_choice == "Warrior III":
                    student_baggage = st.number_input("Student Baggage weight (lbs):", min_value=0.0, max_value=200.0, value=0.0, step=5.0)
                else:
                    student_baggage = 0.0
                    st.info("ℹ️ Piper 100i has no baggage compartment. Bags roll into rear passenger weight.")

                lesson_hours = st.number_input("Est. flight duration (hours):", min_value=0.5, max_value=6.0, value=1.5, step=0.1)
                fuel_gal = st.number_input("Fuel on board (US gal):", min_value=0.0, max_value=48.0, value=_qp_float("fuel", float(FUEL_FULL_GAL)), step=1.0, help="Company policy: full tanks (48 gal) unless overweight or CG out of limits.")

            if st.form_submit_button("Calculate & Generate Sheet", type="primary", use_container_width=True):
                st.query_params["ac"] = ac_type_choice
                st.query_params["reg"] = ac_selected
                st.query_params["sw"] = f"{student_weight:.0f}"
                st.query_params["fuel"] = f"{fuel_gal:.0f}"
                st.session_state.ac_type = ac_type_choice
                st.session_state.ew = active_fleet[ac_selected]["W"]
                st.session_state.ea = active_fleet[ac_selected]["A"]
                st.session_state.em = active_fleet[ac_selected]["M"]
                st.session_state.ac_reg = ac_selected.split(" - ")[0]

                ip_wt, ip_bag = instructor_weight(selected_ip, ip_wt_override)

                st.session_state.pw = student_weight + ip_wt
                st.session_state.pax = pax_weight

                if ac_type_choice == "Warrior III":
                    st.session_state.bw = min(200.0, student_baggage + ip_bag)
                else:
                    st.session_state.bw = 0.0
                    st.session_state.pax += ip_bag

                st.session_state.fuel_gal = fuel_gal
                st.session_state.lh = lesson_hours
                st.session_state.dispatch_subpage = "results"
                st.rerun()

    elif st.session_state.dispatch_subpage == "results":
        scroll_to_top()
        st.subheader("📊 Dispatch Results & Performance Summary")
        st.markdown("---")

        fuel_gal = float(st.session_state.get("fuel_gal", FUEL_FULL_GAL))
        wb_dict = calc_weight_balance(
            st.session_state.ew, st.session_state.ea, st.session_state.em,
            st.session_state.pw, st.session_state.pax, st.session_state.bw,
            fuel_gal, st.session_state.lh, st.session_state.ac_type,
        )
        to_wt, to_cg = wb_dict["to_wt"], wb_dict["to_cg"]
        ld_wt, ld_cg = wb_dict["ld_wt"], wb_dict["ld_cg"]

        # --- Weather: live METAR, or manual entry when the METAR fetch fails.
        with st.spinner("Fetching METAR..."):
            metar = fetch_metar()
        manual_wx = st.session_state.get("manual_wx")
        wx_source = "METAR"
        if metar:
            wind_str = extract_wind_from_metar(metar)
            wind_dir, wind_speed, gust_kt = parse_metar_wind(wind_str)
            temp = extract_temperature_from_metar(metar)
            qnh = extract_qnh_from_metar(metar)
            metar_display = metar
        elif manual_wx:
            wind_dir = int(manual_wx["dir"])
            wind_speed = float(manual_wx["speed"])
            gust_kt = float(manual_wx["gust"])
            temp = float(manual_wx["temp"])
            qnh = float(manual_wx["qnh"])
            wx_source = "Manual"
            metar_display = (
                f"Manual weather — wind {wind_dir:03d} at {wind_speed:.0f} kt"
                + (f" gust {gust_kt:.0f} kt" if gust_kt > 0 else "")
                + f", temp {temp:.0f}C, QNH {qnh:.2f}"
            )
        else:
            st.error("Failed to fetch METAR data for KVRB. Enter the weather manually to continue.")
            with st.form("manual_wx_form"):
                m_col1, m_col2 = st.columns(2)
                with m_col1:
                    m_dir = st.number_input("Wind direction (deg):", min_value=0, max_value=360, value=120, step=10)
                    m_speed = st.number_input("Wind speed (kt):", min_value=0.0, max_value=60.0, value=10.0, step=1.0)
                    m_gust = st.number_input("Wind gust (kt, 0 if none):", min_value=0.0, max_value=80.0, value=0.0, step=1.0)
                with m_col2:
                    m_temp = st.number_input("Temperature (C):", min_value=-10.0, max_value=45.0, value=28.0, step=1.0)
                    m_qnh = st.number_input("QNH (inHg):", min_value=28.00, max_value=31.00, value=29.92, step=0.01)
                if st.form_submit_button("Use manual weather", type="primary", use_container_width=True):
                    st.session_state.manual_wx = {"dir": m_dir, "speed": m_speed, "gust": m_gust, "temp": m_temp, "qnh": m_qnh}
                    st.rerun()
            if st.button("🔙 Back to Inputs"):
                st.session_state.dispatch_subpage = "home"
                st.rerun()
            st.stop()

        da_ft = calc_density_altitude(temp, qnh)
        rwy_winds = calculate_runway_winds(wind_dir, wind_speed, gust_kt)
        best_rwy, best_hw, best_xw, best_xw_gust = get_best_runway(rwy_winds, wind_speed)

        env_dict = {
            "metar": metar_display, "rwy": best_rwy, "hw": best_hw, "xw": best_xw,
            "xw_gust": best_xw_gust, "gust_kt": gust_kt, "da_ft": da_ft,
            "wx_source": wx_source,
            "ac_reg": st.session_state.ac_reg, "ac_type": st.session_state.ac_type,
        }

        perf_dict = {}
        if st.session_state.ac_type == "Warrior III":
            perf_dict["roll_0"] = calc_flaps_0_ground_roll_warrior(to_wt, temp, best_hw)
            perf_dict["obs_0"] = calc_flaps_0_obstacle_warrior(to_wt, temp, best_hw)
            perf_dict["roll_25"] = calc_flaps_25_ground_roll_warrior(to_wt, temp, best_hw)
            perf_dict["obs_25"] = calc_flaps_25_obstacle_warrior(to_wt, temp, best_hw)
            perf_dict["land_roll"] = calc_landing_ground_roll_warrior(ld_wt, temp, best_hw)
            perf_dict["land_obs"] = calc_landing_obstacle_warrior(ld_wt, temp, best_hw)
        else:
            perf_dict["roll_0"] = calc_flaps_0_ground_roll_100i(to_wt, temp, best_hw)
            perf_dict["obs_0"] = calc_flaps_0_obstacle_100i(to_wt, temp, best_hw)
            perf_dict["roll_25"] = calc_flaps_25_ground_roll_100i(to_wt, temp, best_hw)
            perf_dict["obs_25"] = calc_flaps_25_obstacle_100i(to_wt, temp, best_hw)
            perf_dict["land_roll"] = calc_landing_ground_roll_100i(ld_wt, temp, best_hw)
            perf_dict["land_obs"] = calc_landing_obstacle_100i(ld_wt, temp, best_hw)

        perf_dict["Vy"] = 79 if st.session_state.ac_type == "Warrior III" else 76

        final_img = generate_dispatch_sheet(wb_data=wb_dict, perf_data=perf_dict, env_data=env_dict)
        if final_img:
            st.image(final_img)
        else:
            st.error("Template 'wb_template.jpg' not found in working directory.")

        # --- The crux, as text below the sheet (just the numbers that matter).
        to_fwd, to_aft, to_cg_ok = cg_is_within_limits(to_wt, to_cg, st.session_state.ac_type)
        ld_fwd, ld_aft, ld_cg_ok = cg_is_within_limits(ld_wt, ld_cg, st.session_state.ac_type)
        max_gross = MAX_GROSS_WT[st.session_state.ac_type]
        max_dist = max([
            perf_dict["roll_0"], perf_dict["obs_0"],
            perf_dict["roll_25"], perf_dict["obs_25"],
            perf_dict["land_roll"], perf_dict["land_obs"],
        ])
        over = is_overweight(to_wt, st.session_state.ac_type)
        xw_flag = best_xw_gust > MAX_DEMONSTRATED_XW_KT
        dist_ok = max_dist < KVRB_SHORTEST_RUNWAY_FT
        all_clear = to_cg_ok and ld_cg_ok and not over and not xw_flag and dist_ok

        st.markdown("### Summary")
        st.markdown(
            f"- **Takeoff:** {to_wt:.0f} lb, CG {to_cg:.2f} (limits {to_fwd:.1f}–{to_aft:.1f}) — {'within limits' if to_cg_ok else 'CG OUT OF LIMITS'}"
            + (f" — **OVERWEIGHT** (max {max_gross} lb)" if over else "")
            + f"\n- **Landing:** {ld_wt:.0f} lb, CG {ld_cg:.2f} — {'within limits' if ld_cg_ok else 'CG OUT OF LIMITS'}"
            + f"\n- **Worst distance:** {max_dist:.0f} ft vs shortest runway {KVRB_SHORTEST_RUNWAY_NAME} ({KVRB_SHORTEST_RUNWAY_FT:,} ft) — {'clear' if dist_ok else 'EXCEEDS'}"
            + f"\n- **Wind:** HW {best_hw:.1f} kt, XW {best_xw:.1f} kt"
            + (f" (gust XW {best_xw_gust:.1f} kt — exceeds 17 kt max demonstrated)" if xw_flag else (f" (gust XW {best_xw_gust:.1f} kt)" if gust_kt > 0 else ""))
            + f" at {best_rwy} ({KVRB_RUNWAY_LENGTHS[best_rwy]:,} ft)"
            + f"\n- **Vy:** {perf_dict['Vy']} kt | **Fuel:** {fuel_gal:.0f} gal ({wb_dict['fuel_wt']:.0f} lb), endurance {fuel_gal / FUEL_BURN_GPH:.1f} hr, reserve after lesson {max(0.0, fuel_gal - st.session_state.lh * FUEL_BURN_GPH):.1f} gal"
            + f"\n- **Density altitude:** {da_ft:,} ft | **Weather:** {wx_source}"
        )
        if all_clear:
            st.success("All checks clear.")
        else:
            problems = []
            if over:
                problems.append(f"overweight (T/O {to_wt:.0f} lb > {max_gross} lb max gross)")
            if not to_cg_ok:
                problems.append("takeoff CG out of limits")
            if not ld_cg_ok:
                problems.append("landing CG out of limits")
            if xw_flag:
                problems.append(f"gust crosswind {best_xw_gust:.1f} kt exceeds 17 kt max demonstrated")
            if not dist_ok:
                problems.append(f"worst distance {max_dist:.0f} ft exceeds shortest runway {KVRB_SHORTEST_RUNWAY_FT:,} ft")
            st.warning("Check: " + "; ".join(problems) + ".")

        st.markdown("**Runway winds (all KVRB runways):**")
        st.dataframe(
            [{
                "Runway": ("★ " if r["Runway"] == best_rwy else "") + r["Runway"],
                "HW (kt)": r["Headwind (kts)"],
                "XW (kt)": r["Crosswind (kts)"],
                "Gust XW (kt)": r["Crosswind gust (kts)"],
                "Length (ft)": f"{r['Length (ft)']:,}",
            } for r in rwy_winds],
            hide_index=True, use_container_width=True,
        )

        # Fuel is full tanks by policy; offload only when weight/CG demand it.
        if over or not to_cg_ok or not ld_cg_ok:
            suggestion = suggest_fuel_offload(
                st.session_state.ew, st.session_state.ea, st.session_state.em,
                st.session_state.pw, st.session_state.pax, st.session_state.bw,
                st.session_state.lh, st.session_state.ac_type, fuel_gal,
            )
            if suggestion:
                off_gal, new_gal = suggestion
                st.info(f"Company policy is full tanks, but offloading **{off_gal} gal** (to {new_gal} gal) brings weight and CG within limits.")
                if st.button(f"Apply offload — use {new_gal} gal", type="primary", use_container_width=True):
                    st.session_state.fuel_gal = float(new_gal)
                    st.query_params["fuel"] = f"{new_gal:.0f}"
                    st.rerun()
            else:
                st.warning("Fuel offload alone cannot fix this (fuel would drop below lesson burn + 45-min reserve) — reduce weight instead.")

        if final_img:
            buf = io.BytesIO()
            final_img.convert("RGB").save(buf, format="PDF", resolution=300.0)

            b1, b2 = st.columns(2)
            b1.download_button(
                label="📄 Download Dispatch Sheet (PDF)",
                data=buf.getvalue(),
                file_name=f"{st.session_state.ac_type.lower().replace(' ', '_')}_dispatch_sheet.pdf",
                mime="application/pdf",
                use_container_width=True,
            )
            if b2.button("🔙 Adjust Inputs", type="primary", use_container_width=True):
                st.session_state.dispatch_subpage = "home"
                st.rerun()


# ==============================================================================
# MODULE 2: FLIGHTLOGGER CSV TO INDIAN DGCA LOGBOOK (PDF EXPORT)
# ==============================================================================

def parse_time_flex(val) -> int:
    if pd.isna(val):
        return 0
    s = str(val).strip()
    if s in ("", "0:00", "0:00:00", "nan", "None"):
        return 0
    if ":" in s:
        parts = s.split(":")
        try:
            h, m = int(parts[0]), int(parts[1])
            sec = int(float(parts[2])) if len(parts) >= 3 else 0
            return h * 60 + m + (1 if sec >= 30 else 0)
        except ValueError:
            return 0
    return 0


def parse_clock_hm(val) -> tuple[int, int]:
    if pd.isna(val) or str(val).strip() in ("", "nan", "None"):
        return 0, 0
    parts = str(val).strip().split(":")
    return int(parts[0]), (int(parts[1]) if len(parts) >= 2 else 0)


def fmt_hmm(minutes: int, zero_as_blank: bool = True) -> str:
    if minutes <= 0:
        return "" if zero_as_blank else "0:00"
    return f"{minutes // 60}:{minutes % 60:02d}"


def is_dst_us_eastern(dt: datetime.datetime) -> bool:
    year = dt.year
    march_1 = datetime.datetime(year, 3, 1)
    second_sun_march = march_1 + datetime.timedelta(days=(6 - march_1.weekday()) % 7 + 7)
    nov_1 = datetime.datetime(year, 11, 1)
    first_sun_nov = nov_1 + datetime.timedelta(days=(6 - nov_1.weekday()) % 7)
    return (
        datetime.datetime(year, 3, second_sun_march.day, 2, 0)
        <= dt
        < datetime.datetime(year, 11, first_sun_nov.day, 2, 0)
    )


def parse_date_universal(d_str: str) -> tuple[int, int, int]:
    s = str(d_str).strip()
    if "-" in s:
        parts = list(map(int, s.split("-")))
        return (parts[2], parts[1], parts[0]) if parts[0] > 1900 else (parts[0], parts[1], parts[2])
    elif "." in s:
        parts = list(map(int, s.split(".")))
        return (parts[0], parts[1], parts[2]) if parts[2] > 1900 else (parts[2], parts[1], parts[0])
    elif "/" in s:
        parts = list(map(int, s.split("/")))
        if parts[2] > 1900:
            return (parts[0], parts[1], parts[2]) if parts[0] > 12 else (parts[1], parts[0], parts[2])
    raise ValueError(f"Unrecognized date format: {d_str}")


def first_present_col(row: pd.Series, candidates: list[str], default=None):
    for col in candidates:
        if col in row.index and pd.notna(row[col]) and str(row[col]).strip() != "":
            return row[col]
    return default


def expand_instructor_name(raw_val: str) -> tuple[str, bool]:
    cleaned = str(raw_val).strip()
    if not cleaned or cleaned.lower() == "nan":
        return "", True
    base_code = re.sub(r"[^A-Za-z]", "", cleaned.split("(")[0]).upper()
    if base_code in INSTRUCTORS_MAP:
        return INSTRUCTORS_MAP[base_code], True
    return cleaned, False


def get_libreoffice_path() -> str | None:
    mac_soffice = "/Applications/LibreOffice.app/Contents/MacOS/soffice"
    if os.path.exists(mac_soffice):
        return mac_soffice
    for cmd in ("soffice", "libreoffice"):
        try:
            res = subprocess.run(["which", cmd], capture_output=True, text=True)
            if res.returncode == 0 and res.stdout.strip():
                return res.stdout.strip()
        except Exception:
            pass
    return None


def export_pdf_via_libreoffice(xlsx_bytes: bytes) -> tuple[bytes | None, str | None]:
    soffice_bin = get_libreoffice_path()
    if not soffice_bin:
        return None, "LibreOffice (`soffice`) not found on host machine."

    with tempfile.TemporaryDirectory() as tmpdir:
        xlsx_path = os.path.join(tmpdir, "logbook.xlsx")
        pdf_path = os.path.join(tmpdir, "logbook.pdf")
        with open(xlsx_path, "wb") as f:
            f.write(xlsx_bytes)

        try:
            proc = subprocess.run(
                [soffice_bin, "--headless", "--convert-to", "pdf", "--outdir", tmpdir, xlsx_path],
                capture_output=True, text=True, timeout=90
            )
            if proc.returncode != 0 or not os.path.exists(pdf_path):
                return None, f"LibreOffice PDF conversion failed: {proc.stderr.strip() or 'No output file'}"
            with open(pdf_path, "rb") as pf:
                return pf.read(), None
        except Exception as exc:
            return None, f"LibreOffice PDF conversion error: {exc}"


def build_dgca_workbook(csv_buffer) -> tuple[bytes, dict]:
    df_raw = pd.read_csv(csv_buffer)
    if df_raw.empty:
        raise ValueError("Uploaded CSV file is empty.")

    notes_log, processed_flights, sim_rows_clean = [], [], []

    for _, row in df_raw.iterrows():
        reg_raw = str(first_present_col(row, ["registration", "aircraft"], "")).strip()
        ac_type_raw = str(first_present_col(row, ["type_of_aircraft", "aircraft_type"], "")).strip()
        flight_type_val = str(first_present_col(row, ["flight_type"], "")).strip()

        total_m = parse_time_flex(first_present_col(row, ["total", "block_time"], 0))
        sim_m = parse_time_flex(first_present_col(row, ["synthetic_training"], 0))
        if sim_m == 0 and flight_type_val.lower() == "sim":
            sim_m = total_m

        is_ground_brief = (
            "GROUND BRIEF" in reg_raw.upper()
            or "BRIEF" in reg_raw.upper()
            or ac_type_raw.upper().startswith("GB ")
        )

        d_raw = first_present_col(row, ["date"], "")
        day, month, year = parse_date_universal(d_raw)
        off_h, off_m = parse_clock_hm(first_present_col(row, ["off_block"], "00:00"))
        on_h, on_m = parse_clock_hm(first_present_col(row, ["on_block"], "00:00"))

        dt_off_local = datetime.datetime(year, month, day, off_h, off_m)
        offset_hr = 4 if is_dst_us_eastern(dt_off_local) else 5
        dt_off_zulu = dt_off_local + datetime.timedelta(hours=offset_hr)

        dt_on_local = datetime.datetime(year, month, day, on_h, on_m)
        if dt_on_local < dt_off_local:
            dt_on_local += datetime.timedelta(days=1)
        dt_on_zulu = dt_on_local + datetime.timedelta(hours=offset_hr)

        if sim_m > 0 and (
            flight_type_val.lower() == "sim"
            or "REDBIRD" in reg_raw.upper()
            or "AATD" in reg_raw.upper()
            or "MCX" in ac_type_raw.upper()
        ):
            remarks_sim = str(
                first_present_col(row, ["remarks_and_endorsements", "comment", "program_name"], "")
            ).strip()
            sim_rows_clean.append({
                "dt_zulu": dt_off_zulu,
                "month_name": dt_off_zulu.strftime("%B %Y"),
                "date_str": dt_off_zulu.strftime("%d/%m"),
                "redbird_no": reg_raw,
                "sim_type": f"{reg_raw} ({ac_type_raw})" if ac_type_raw else reg_raw,
                "start_z": dt_off_zulu.strftime("%H:%M"),
                "end_z": dt_on_zulu.strftime("%H:%M"),
                "time_m": sim_m,
                "nature": str(
                    first_present_col(row, ["type_of_activity", "program_name"], "Simulator Training")
                ).strip(),
                "remarks": remarks_sim,
            })
            if flight_type_val.lower() == "sim":
                continue

        if is_ground_brief or total_m <= 0:
            continue

        night_m = parse_time_flex(first_present_col(row, ["night", "night_time"], 0))
        day_m = max(0, total_m - night_m)
        if_m = parse_time_flex(first_present_col(row, ["if_time", "instrument_time"], 0))
        ac_reg = reg_raw.split(" - ")[0].strip()

        if "PA-44" in ac_type_raw.upper():
            ac_type, engines = "PA-44-180", 2
        elif "100I" in ac_type_raw.upper() or ac_reg in PILOT_100I_FLEET_REGS:
            ac_type, engines = "PA-28-181", 1
        else:
            ac_type, engines = "PA-28-161", 1

        remarks_parts = []
        for col_name in ["remarks_and_endorsements", "program_name", "type_of_activity", "lesson_status", "comment"]:
            if col_name in row.index and pd.notna(row[col_name]) and str(row[col_name]).strip() != "":
                val_txt = str(row[col_name]).strip()
                if col_name == "comment":
                    val_txt = val_txt.split("\n")[0][:90]
                if val_txt not in remarks_parts:
                    remarks_parts.append(val_txt)
        remarks = " / ".join(remarks_parts[:3])

        pic_raw = str(first_present_col(row, ["name_of_pilot_in_command", "pics"], "")).strip()
        inst_raw = str(first_present_col(row, ["instructors"], "")).strip()
        actor_code = inst_raw if inst_raw and inst_raw.lower() != "nan" else pic_raw
        actor_full, is_known = expand_instructor_name(actor_code)

        if actor_code and actor_code != "AI_ICP025_SINGS" and not is_known:
            notes_log.append(
                f"Zulu {dt_off_zulu.strftime('%d/%m/%Y')} ({ac_reg}): Callsign '{actor_code}' not in instructor roster; kept as-is."
            )

        # Dual / solo minutes come from the CSV TIME COLUMNS, never from the
        # remarks text. The export's `dual` and `pilot_in_command_time`
        # columns are the authority: a combined "DUAL / SOLO" remark with
        # 0:24 in `pilot_in_command_time` is a 0:24 solo segment, not dual.
        has_dual_solo_split = bool(
            re.search(r"\bDUAL\s*/\s*SOLO\b|\bSOLO\s*/\s*DUAL\b", remarks.upper())
        )
        dual_col_m = parse_time_flex(first_present_col(row, ["dual", "dual_time", "instruction_received"], 0))
        solo_col_m = parse_time_flex(first_present_col(row, ["solo", "solo_time"], 0))
        pic_col_m = parse_time_flex(first_present_col(row, ["pilot_in_command_time", "pic_time"], 0))

        is_checkride = (
            ("Lesson 32" in remarks and "STAGE CHECK" in remarks.upper())
            or ("Lesson 25" in remarks and "FINAL STAGE CHECK" in remarks.upper())
            or ("Lesson 60" in remarks and "FINAL STAGE CHECK" in remarks.upper())
        )
        # The CSV time columns decide dual vs solo. Remarks text never does:
        # "PRE-SOLO" is a dual stage check, not a solo flight, so a bare
        # "SOLO" substring match must not fire on it.
        col_says_solo = (solo_col_m > 0 or pic_col_m > 0) and dual_col_m == 0
        is_solo = (
            col_says_solo
            or (
                not has_dual_solo_split
                and (
                    flight_type_val.lower() == "solo"
                    or actor_code == "AI_ICP025_SINGS"
                    or (re.search(r"(?<!PRE-)\bSOLO\b", remarks.upper()) is not None and not is_checkride)
                )
            )
        )

        if has_dual_solo_split and dual_col_m == 0 and solo_col_m == 0 and pic_col_m == 0:
            notes_log.append(
                f"Zulu {dt_off_zulu.strftime('%d/%m/%Y')} ({ac_reg}): Combined DUAL/SOLO entry ('{remarks}') logged as Dual by default; verify split minutes in FlightLogger."
            )

        if is_checkride:
            pic_col, copilot_col = "SELF", (actor_full if actor_full else "Examiner")
        elif is_solo:
            pic_col, copilot_col = "SELF", "—"
        else:
            # An instructor whose callsign is not in the roster is shown by
            # callsign, never as SELF — SELF means the student flew solo.
            pic_col, copilot_col = (actor_full if actor_full else (actor_code if actor_code else "Instructor")), "SELF"

        if is_checkride:
            # PI/US: checkride hours are PIC, even though FlightLogger logs
            # the lesson as dual. Names alone are not enough — the hours
            # must move too, or the PIC total comes out short.
            solo_day_m, solo_night_m = day_m, night_m
            dual_day_m, dual_night_m = 0, 0
        elif dual_col_m > 0 or solo_col_m > 0 or pic_col_m > 0:
            effective_solo_m = solo_col_m if solo_col_m > 0 else (pic_col_m if pic_col_m > 0 else max(0, total_m - dual_col_m))
            effective_dual_m = dual_col_m if dual_col_m > 0 else max(0, total_m - effective_solo_m)
            ratio_solo = effective_solo_m / max(1, effective_solo_m + effective_dual_m)
            solo_day_m = round(day_m * ratio_solo)
            dual_day_m = max(0, day_m - solo_day_m)
            solo_night_m = round(night_m * ratio_solo)
            dual_night_m = max(0, night_m - solo_night_m)
        else:
            solo_day_m = day_m if is_solo else 0
            dual_day_m = 0 if is_solo else day_m
            solo_night_m = night_m if is_solo else 0
            dual_night_m = 0 if is_solo else night_m

        ldg_d = int(float(row.get("landings_day", 0))) if pd.notna(row.get("landings_day")) else int(float(first_present_col(row, ["landings"], 0) or 0))
        ldg_n = int(float(row.get("landings_night", 0))) if pd.notna(row.get("landings_night")) else 0
        dep_airport = str(first_present_col(row, ["departure_airport_name", "departure"], "")).strip()
        arr_airport = str(first_present_col(row, ["arrival_airport_name", "arrival"], "")).strip()
        if ldg_d + ldg_n > 1 and dep_airport and arr_airport and dep_airport != arr_airport:
            # The export shows only first departure and final arrival, so a
            # second landing on a one-leg route means an intermediate stop
            # the CSV cannot name — flag it instead of inventing an airport.
            notes_log.append(
                f"Zulu {dt_off_zulu.strftime('%d/%m/%Y')} ({ac_reg}): {ldg_d + ldg_n} landings but the route shows only {dep_airport} - {arr_airport} — intermediate landing point(s) are not in the export."
            )

        processed_flights.append({
            "dt_off_zulu": dt_off_zulu,
            "date_zulu_str": dt_off_zulu.strftime("%d/%m"),
            "month_zulu_name": dt_off_zulu.strftime("%B %Y"),
            "month_zulu_key": dt_off_zulu.strftime("%Y-%m"),
            "ac_type": ac_type,
            "ac_reg": ac_reg,
            "engines": engines,
            "pic": pic_col,
            "copilot": copilot_col,
            "from_to": f"{dep_airport} - {arr_airport}".strip(" -"),
            "atd": dt_off_zulu.strftime("%H:%M"),
            "ata": dt_on_zulu.strftime("%H:%M"),
            "se_day_pic": solo_day_m if engines == 1 else 0,
            "se_day_dual": dual_day_m if engines == 1 else 0,
            "se_night_pic": solo_night_m if engines == 1 else 0,
            "se_night_dual": dual_night_m if engines == 1 else 0,
            "me_day_pic": solo_day_m if engines == 2 else 0,
            "me_day_dual": dual_day_m if engines == 2 else 0,
            "me_night_pic": solo_night_m if engines == 2 else 0,
            "me_night_dual": dual_night_m if engines == 2 else 0,
            "inst_actual": 0,
            "inst_sim": if_m,
            "landings_d": ldg_d,
            "landings_n": ldg_n,
            "landings_str": f"{ldg_d} / {ldg_n}",
            "duty_m": total_m,
            "remarks": remarks,
        })

    if not processed_flights:
        raise ValueError("No valid flight entries found.")

    processed_flights.sort(key=lambda x: x["dt_off_zulu"])
    sim_rows_clean.sort(key=lambda x: x["dt_zulu"])

    wb = openpyxl.Workbook()
    ws_log = wb.active
    ws_log.title = "Logbook"
    ws_sims = wb.create_sheet(title="Sims (AATD)")
    ws_notes = wb.create_sheet(title="Notes")

    font_title = Font(name="Calibri", size=13, bold=True)
    font_subtitle = Font(name="Calibri", size=10, italic=True)
    font_header = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
    font_page_hdr = Font(name="Calibri", size=11, bold=True)
    font_body = Font(name="Calibri", size=10)
    font_totals = Font(name="Calibri", size=10, bold=True)
    font_grand = Font(name="Calibri", size=11, bold=True)

    fill_header = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
    fill_page_hdr = PatternFill(start_color="D9E2F3", end_color="D9E2F3", fill_type="solid")
    fill_totals = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")
    fill_summary = PatternFill(start_color="E2EFDA", end_color="E2EFDA", fill_type="solid")
    fill_grand = PatternFill(start_color="FCE4D6", end_color="FCE4D6", fill_type="solid")

    thin_grey = Side(style="thin", color="B0B0B0")
    border_all = Border(left=thin_grey, right=thin_grey, top=thin_grey, bottom=thin_grey)
    align_center = Alignment(horizontal="center", vertical="center", wrap_text=True)
    align_left = Alignment(horizontal="left", vertical="center", wrap_text=True)
    align_right = Alignment(horizontal="right", vertical="center")

    ws_log["A1"] = "INDIAN LOGBOOK (FLIGHTLOGGER CONVERSION)"
    ws_log["A1"].font = font_title
    ws_log["A2"] = "Times in UTC (Zulu) | 12 entries per page | New page at month end | PI/US applied on Stage Checks"
    ws_log["A2"].font = font_subtitle

    headers_23 = [
        "SL No.", "Date (dd/mm)", "Aircraft Type", "Registration", "Engines",
        "Pilot in Command / Instructor", "Co-Pilot or Student (U/T)", "From-To",
        "Departure Time (ATD)", "Arrival Time (ATA)", "SE Day PIC", "SE Day Dual",
        "SE Night PIC", "SE Night Dual", "ME Day PIC", "ME Day Dual",
        "ME Night PIC", "ME Night Dual", "Instrument Actual", "Instrument Simulated",
        "Instructional Landings (D/N)", "Duty Time", "Remarks",
    ]
    for idx, width in enumerate([8, 11, 13, 13, 8, 21, 14, 22, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 13, 10, 56], 1):
        ws_log.column_dimensions[get_column_letter(idx)].width = width

    hour_keys = [
        "se_day_pic", "se_day_dual", "se_night_pic", "se_night_dual",
        "me_day_pic", "me_day_dual", "me_night_pic", "me_night_dual",
        "inst_actual", "inst_sim",
    ]
    flights_by_month = defaultdict(list)
    for f in processed_flights:
        flights_by_month[f["month_zulu_key"]].append(f)

    curr_row, page_num = 4, 1
    cum_totals = {k: 0 for k in hour_keys + ["ldg_d", "ldg_n", "duty_m"]}

    for m_key in sorted(flights_by_month.keys()):
        m_flights = flights_by_month[m_key]
        m_name = m_flights[0]["month_zulu_name"]
        chunks = [m_flights[i : i + 12] for i in range(0, len(m_flights), 12)]

        for chunk_idx, chunk in enumerate(chunks):
            is_last_chunk = chunk_idx == len(chunks) - 1

            ws_log.merge_cells(start_row=curr_row, start_column=1, end_row=curr_row, end_column=23)
            p_hdr = ws_log.cell(
                row=curr_row, column=1,
                value=f"PAGE {page_num} — {m_name} ({chunk[0]['date_zulu_str']} to {chunk[-1]['date_zulu_str']}) — {len(chunk)} entries"
            )
            p_hdr.font, p_hdr.fill, p_hdr.alignment = font_page_hdr, fill_page_hdr, align_left
            for c in range(1, 24):
                ws_log.cell(row=curr_row, column=c).border = border_all
            curr_row += 1

            for c_idx, h_text in enumerate(headers_23, 1):
                c = ws_log.cell(row=curr_row, column=c_idx, value=h_text)
                c.font, c.fill, c.alignment, c.border = font_header, fill_header, align_center, border_all
            curr_row += 1

            pg_totals = {k: 0 for k in cum_totals}
            for sl_no, flt in enumerate(chunk, 1):
                vals = [
                    sl_no, flt["date_zulu_str"], flt["ac_type"], flt["ac_reg"], flt["engines"],
                    flt["pic"], flt["copilot"], flt["from_to"], flt["atd"], flt["ata"],
                    fmt_hmm(flt["se_day_pic"]), fmt_hmm(flt["se_day_dual"]),
                    fmt_hmm(flt["se_night_pic"]), fmt_hmm(flt["se_night_dual"]),
                    fmt_hmm(flt["me_day_pic"]), fmt_hmm(flt["me_day_dual"]),
                    fmt_hmm(flt["me_night_pic"]), fmt_hmm(flt["me_night_dual"]),
                    fmt_hmm(flt["inst_actual"]), fmt_hmm(flt["inst_sim"]),
                    flt["landings_str"], fmt_hmm(flt["duty_m"]), flt["remarks"],
                ]
                for c_idx, val in enumerate(vals, 1):
                    cell = ws_log.cell(row=curr_row, column=c_idx, value=val)
                    cell.font, cell.border = font_body, border_all
                    cell.alignment = align_center if c_idx in (1, 2, 5, 9, 10, 21) else (align_right if c_idx in range(11, 23) else align_left)

                for k in hour_keys:
                    pg_totals[k] += flt[k]
                pg_totals["ldg_d"] += flt["landings_d"]
                pg_totals["ldg_n"] += flt["landings_n"]
                pg_totals["duty_m"] += flt["duty_m"]
                curr_row += 1

            # Page totals
            ws_log.merge_cells(start_row=curr_row, start_column=1, end_row=curr_row, end_column=10)
            ws_log.cell(row=curr_row, column=1, value=f"Page {page_num} — TOTAL IN THE PAGE")
            for idx_k, k in enumerate(hour_keys, 11):
                ws_log.cell(row=curr_row, column=idx_k, value=fmt_hmm(pg_totals[k], zero_as_blank=False))
            ws_log.cell(row=curr_row, column=21, value=f"{pg_totals['ldg_d']} / {pg_totals['ldg_n']}")
            ws_log.cell(row=curr_row, column=23, value="Flying Hours to be Carried Forward")
            for c in range(1, 24):
                cell = ws_log.cell(row=curr_row, column=c)
                cell.font, cell.fill, cell.border = font_totals, fill_totals, border_all
                cell.alignment = align_right if c in range(11, 21) else (align_center if c == 21 else align_left)
            curr_row += 1

            # Amount forwarded
            ws_log.merge_cells(start_row=curr_row, start_column=1, end_row=curr_row, end_column=10)
            ws_log.cell(row=curr_row, column=1, value=f"Page {page_num} — AMOUNT FORWARDED")
            for idx_k, k in enumerate(hour_keys, 11):
                ws_log.cell(row=curr_row, column=idx_k, value=fmt_hmm(cum_totals[k], zero_as_blank=False))
            ws_log.cell(row=curr_row, column=21, value=f"{cum_totals['ldg_d']} / {cum_totals['ldg_n']}")
            for c in range(1, 24):
                cell = ws_log.cell(row=curr_row, column=c)
                cell.font, cell.fill, cell.border = font_totals, fill_totals, border_all
                cell.alignment = align_right if c in range(11, 21) else (align_center if c == 21 else align_left)
            curr_row += 1

            for k in cum_totals:
                cum_totals[k] += pg_totals[k]

            # Total till date
            ws_log.merge_cells(start_row=curr_row, start_column=1, end_row=curr_row, end_column=10)
            ws_log.cell(row=curr_row, column=1, value=f"Page {page_num} — TOTAL TILL DATE")
            for idx_k, k in enumerate(hour_keys, 11):
                ws_log.cell(row=curr_row, column=idx_k, value=fmt_hmm(cum_totals[k], zero_as_blank=False))
            ws_log.cell(row=curr_row, column=21, value=f"{cum_totals['ldg_d']} / {cum_totals['ldg_n']}")
            ws_log.cell(
                row=curr_row, column=23,
                value=f"Hrs. {cum_totals['duty_m'] // 60} Mins. {cum_totals['duty_m'] % 60:02d}"
            )
            for c in range(1, 24):
                cell = ws_log.cell(row=curr_row, column=c)
                cell.font, cell.fill, cell.border = font_totals, fill_totals, border_all
                cell.alignment = align_right if c in range(11, 21) else (align_center if c == 21 else align_left)
            curr_row += 1

            if is_last_chunk:
                curr_row += 1
                ws_log.merge_cells(start_row=curr_row, start_column=1, end_row=curr_row, end_column=6)
                s_title = ws_log.cell(row=curr_row, column=1, value=f"MONTHLY SUMMARY — {m_name}")
                s_title.font, s_title.fill, s_title.alignment = font_page_hdr, fill_summary, align_center
                for c in range(1, 7):
                    ws_log.cell(row=curr_row, column=c).border = border_all
                curr_row += 1

                ws_log.cell(row=curr_row, column=1, value="A/C TYPE")
                ws_log.merge_cells(start_row=curr_row, start_column=2, end_row=curr_row, end_column=3)
                ws_log.cell(row=curr_row, column=2, value="DAY")
                ws_log.merge_cells(start_row=curr_row, start_column=4, end_row=curr_row, end_column=5)
                ws_log.cell(row=curr_row, column=4, value="NIGHT")
                ws_log.cell(row=curr_row, column=6, value="TOTAL")
                for c in range(1, 7):
                    cell = ws_log.cell(row=curr_row, column=c)
                    cell.font, cell.fill, cell.alignment, cell.border = font_totals, fill_summary, align_center, border_all
                curr_row += 1

                for idx_sub, label_sub in enumerate(["", "DUAL", "PIC", "DUAL", "PIC", ""], 1):
                    c = ws_log.cell(row=curr_row, column=idx_sub, value=label_sub)
                    c.font, c.fill, c.alignment, c.border = font_totals, fill_summary, align_center, border_all
                curr_row += 1

                types_brk = {t: {"dd": 0, "dp": 0, "nd": 0, "np": 0} for t in ["PA-28", "PA-28-181", "PA-28R", "PA-44"]}
                for f in m_flights:
                    if f["ac_type"] == "PA-44-180":
                        tk = "PA-44"
                    elif f["ac_type"] == "PA-28-181":
                        tk = "PA-28-181"
                    else:
                        tk = "PA-28"
                    types_brk[tk]["dd"] += f["se_day_dual"] + f["me_day_dual"]
                    types_brk[tk]["dp"] += f["se_day_pic"] + f["me_day_pic"]
                    types_brk[tk]["nd"] += f["se_night_dual"] + f["me_night_dual"]
                    types_brk[tk]["np"] += f["se_night_pic"] + f["me_night_pic"]

                t_dd = t_dp = t_nd = t_np = 0
                for ac_t in ["PA-28", "PA-28-181", "PA-28R", "PA-44"]:
                    dd = types_brk[ac_t]["dd"]
                    dp = types_brk[ac_t]["dp"]
                    nd = types_brk[ac_t]["nd"]
                    np_ = types_brk[ac_t]["np"]
                    t_dd += dd
                    t_dp += dp
                    t_nd += nd
                    t_np += np_

                    row_s = [
                        ac_t,
                        fmt_hmm(dd, zero_as_blank=False),
                        fmt_hmm(dp, zero_as_blank=False),
                        fmt_hmm(nd, zero_as_blank=False),
                        fmt_hmm(np_, zero_as_blank=False),
                        fmt_hmm(dd + dp + nd + np_, zero_as_blank=False),
                    ]
                    for c_i, val_s in enumerate(row_s, 1):
                        cell = ws_log.cell(row=curr_row, column=c_i, value=val_s)
                        cell.font, cell.fill, cell.border = font_body, fill_summary, border_all
                        cell.alignment = align_left if c_i == 1 else align_right
                    curr_row += 1

                tot_s = [
                    "TOTAL",
                    fmt_hmm(t_dd, zero_as_blank=False),
                    fmt_hmm(t_dp, zero_as_blank=False),
                    fmt_hmm(t_nd, zero_as_blank=False),
                    fmt_hmm(t_np, zero_as_blank=False),
                    fmt_hmm(t_dd + t_dp + t_nd + t_np, zero_as_blank=False),
                ]
                for c_i, val_s in enumerate(tot_s, 1):
                    cell = ws_log.cell(row=curr_row, column=c_i, value=val_s)
                    cell.font, cell.fill, cell.border = font_totals, fill_summary, border_all
                    cell.alignment = align_left if c_i == 1 else align_right
                curr_row += 1

            # One logbook page per printed sheet: a manual page break after
            # this page's last content row, so LibreOffice does not stack
            # two or three logbook pages onto one small A4 sheet.
            ws_log.row_breaks.append(Break(id=curr_row - 1))
            curr_row += 2
            page_num += 1

    curr_row += 1
    ws_log.merge_cells(start_row=curr_row, start_column=1, end_row=curr_row, end_column=10)
    ws_log.cell(row=curr_row, column=1, value="GRAND TOTAL")
    for idx_k, k in enumerate(hour_keys, 11):
        ws_log.cell(row=curr_row, column=idx_k, value=fmt_hmm(cum_totals[k], zero_as_blank=False))
    ws_log.cell(row=curr_row, column=21, value=f"{cum_totals['ldg_d']} / {cum_totals['ldg_n']}")
    ws_log.cell(row=curr_row, column=22, value=fmt_hmm(cum_totals["duty_m"], zero_as_blank=False))
    ws_log.cell(row=curr_row, column=23, value="GRAND TOTAL ALL FLIGHTS")
    for c in range(1, 24):
        cell = ws_log.cell(row=curr_row, column=c)
        cell.font, cell.fill, cell.border = font_grand, fill_grand, border_all
        cell.alignment = align_right if c in range(11, 23) else (align_center if c == 21 else align_left)

    ws_sims["A1"] = "FLIGHT SIMULATOR TRAINING RECORD (AATD)"
    ws_sims["A1"].font = font_title
    ws_sims["A2"] = "Times in UTC (Zulu)"
    ws_sims["A2"].font = font_subtitle
    sim_headers = [
        "Month", "Date", "Redbird No.", "Type of Simulator",
        "Start (Z)", "End (Z)", "Time",
        "Nature of Test / Examination / Practice", "Remarks / Certification",
    ]
    for idx, w in enumerate([16, 11, 12, 24, 10, 10, 10, 46, 56], 1):
        ws_sims.column_dimensions[get_column_letter(idx)].width = w
    for c_idx, h_s in enumerate(sim_headers, 1):
        sc = ws_sims.cell(row=4, column=c_idx, value=h_s)
        sc.font, sc.fill, sc.alignment, sc.border = font_header, fill_header, align_center, border_all
    s_row = 5
    for s_item in sim_rows_clean:
        sim_vals = [
            s_item["month_name"], s_item["date_str"], s_item["redbird_no"], s_item["sim_type"],
            s_item["start_z"], s_item["end_z"], fmt_hmm(s_item["time_m"], zero_as_blank=False),
            s_item["nature"], s_item["remarks"],
        ]
        for c_i, val_s in enumerate(sim_vals, 1):
            c = ws_sims.cell(row=s_row, column=c_i, value=val_s)
            c.font, c.border = font_body, border_all
            c.alignment = align_right if c_i == 7 else (align_center if c_i in (2, 5, 6) else align_left)
        s_row += 1

    ws_notes["A1"] = "CONVERSION & AUDIT NOTES"
    ws_notes["A1"].font = font_title
    ws_notes.column_dimensions["A"].width = 115
    notes_entries = [
        f"Total CSV rows: {len(df_raw)} | Flight rows included: {len(processed_flights)} | Sim rows: {len(sim_rows_clean)}",
        "Ground briefs and zero-time entries are excluded from the flight logbook.",
        "Local US Eastern times are converted to UTC/Zulu (EDT UTC-4, EST UTC-5).",
        "Checkrides (PPL Lesson 32, IR Lesson 25, CPL Lesson 60) are logged as PI/US (SELF as PIC, examiner as Co-Pilot, hours in Day PIC).",
        "The FlightLogger CSV lists only the first departure and final arrival airport per flight — intermediate touch-and-go and full-stop airports are not in the export and do not appear in the From-To column. Cross-check FlightLogger so every airport where a landing was made is properly recorded.",
        "The CSV carries a single instrument-time total per flight with no Actual/Simulated split — all instrument time is shown under Instrument Simulated and Instrument Actual is 0:00. Cross-check the physical logbook for the split.",
    ] + notes_log
    for n_idx, note_txt in enumerate(notes_entries, 3):
        nc = ws_notes.cell(row=n_idx, column=1, value=f"• {note_txt}")
        nc.font = Font(name="Calibri", size=11)
        nc.alignment = align_left

    for ws in (ws_log, ws_sims, ws_notes):
        ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
        ws.page_setup.paperSize = ws.PAPERSIZE_A4
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0

    out = io.BytesIO()
    wb.save(out)
    return out.getvalue(), {
        "flights": len(processed_flights),
        "sims": len(sim_rows_clean),
        "duty": fmt_hmm(cum_totals["duty_m"], zero_as_blank=False),
        "landings": f"{cum_totals['ldg_d']} / {cum_totals['ldg_n']}",
    }


def render_logbook_app():
    st.subheader("📄 FlightLogger CSV to Indian DGCA Logbook Converter")
    st.markdown("Upload a FlightLogger logbook CSV to generate a formatted logbook as **Excel (.xlsx)** and as a **PDF (.pdf)** via LibreOffice.")
    st.markdown("---")

    with st.expander("ℹ️ How to export your CSV from FlightLogger", expanded=True):
        st.markdown("""
        * Open **FlightLogger** and tap your profile photo in the top-right corner.
        * Select **Logbook**.
        * At the top, choose a date range starting from your very first flight and click **Find Report**.
        * Go to the third row, click **Export as**, and choose **CSV (Excel)**.
        * Upload that file below and wait 5-10 sec.
        """)

    st.info(
        "**Disclaimer:** This exported file only lists your departure and final destination airports—it does not show "
        "intermediate stops along the way. When filling out your official logbook, please cross-check FlightLogger "
        "so every airport where you made a landing is properly recorded."
    )

    uploaded_csv = st.file_uploader("Upload FlightLogger CSV", type=["csv"])

    if uploaded_csv is not None:
        try:
            xlsx_bytes, stats = build_dgca_workbook(uploaded_csv)
            pdf_bytes, pdf_err = export_pdf_via_libreoffice(xlsx_bytes)

            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Flight Rows", stats["flights"])
            m2.metric("Sim Sessions", stats["sims"])
            m3.metric("Total Duty Time", stats["duty"])
            m4.metric("Landings (D / N)", stats["landings"])

            if pdf_bytes is not None:
                st.download_button(
                    "📄 Download PDF Logbook (.pdf)",
                    data=pdf_bytes,
                    file_name="dgca_logbook.pdf",
                    mime="application/pdf",
                    type="primary",
                    use_container_width=True,
                )
            else:
                st.error(pdf_err)

            st.download_button(
                "📥 Download Logbook (.xlsx)",
                data=xlsx_bytes,
                file_name="dgca_logbook.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )
        except Exception as exc:
            st.error(f"Conversion error: {exc}")

# ==============================================================================
# SINGLE-PAGE TAB LAYOUT
# ==============================================================================

keep_awake()

st.title("✈️ Skyborne Flight Ops Tools")

tab_dispatch, tab_logbook = st.tabs([
    "Pre-Flight Dispatch & W&B",
    "DGCA Logbook Converter",
])

with tab_dispatch:
    render_dispatch_app()

with tab_logbook:
    render_logbook_app()
