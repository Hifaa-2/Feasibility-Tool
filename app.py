"""AI-enabled preliminary feasibility tool (CHPE5412)."""
import io
import json

import pandas as pd
import requests
import streamlit as st
from docx import Document

from engine import evaluate

st.set_page_config(page_title="Oman Feasibility Tool", page_icon="🏭", layout="wide")
st.title("🏭 Oman Industrial Feasibility Tool")
st.caption("Preliminary techno-economic screening. Default values are DEMO assumptions, "
           "not verified data.")

locations = pd.read_csv("locations.csv")

# ---------- inputs ----------
p = {}


def number(key, label, value):
    p[key] = st.number_input(label, min_value=0.0, value=float(value))


with st.sidebar:
    st.header("Project inputs")
    product = st.text_input("Product", "Demo product")
    location = st.selectbox("Location", locations["location"])
    site = locations.set_index("location").loc[location]
    with st.expander("Production", expanded=True):
        number("capacity", "Capacity (kg/h)", 500)
        number("hours", "Operating hours per year", 8000)
        number("utilization", "Utilization (0-1)", 0.85)
        p["life"] = st.number_input("Project life (years)", 1, 50, 20)
    with st.expander("CAPEX (OMR)"):
        number("equipment", "Equipment", 1_000_000)
        number("installation", "Installation", 300_000)
        number("construction", "Construction", 400_000)
        number("infrastructure", "Infrastructure", 200_000)
        number("contingency", "Contingency rate", 0.10)
        number("wc_rate", "Working capital (share of FCI)", 0.15)
        number("customs_rate", "Customs duty rate on equipment", 0)
        number("vat_nonrecoverable", "Non-recoverable VAT (OMR)", 0)
    with st.expander("OPEX"):
        number("raw_material", "Raw material (OMR/t product)", 250)
        number("elec_use", "Electricity use (kWh/t)", 330)
        number("water_use", "Water use (m3/t)", 0.25)
        number("other_utilities", "Other utilities incl. gas (OMR/t)", 30)
        number("logistics", "Logistics (OMR/t)", 20)
        number("manpower", "Manpower (OMR/year)", 250_000)
        number("maintenance_rate", "Maintenance (share of FCI)", 0.03)
        number("land_area", "Land area (m2)", 5000)
        number("other_fixed", "Other fixed costs (OMR/year)", 50_000)
    with st.expander("Revenue"):
        number("price", "Selling price (OMR/t)", 600)
        number("byproduct", "By-product revenue (OMR/t product)", 0)
    with st.expander("Financing and tax"):
        number("debt_share", "Debt share (rest is equity)", 0.60)
        number("interest", "Interest rate", 0.06)
        p["loan_years"] = st.number_input("Loan period (years)", 1, 50, 10)
        number("discount_rate", "Discount rate", 0.10)
        number("tax_rate", "Corporate income tax rate", 0.15)

SITE_KEYS = ["land_rent", "elec_tariff", "water_tariff", "tax_holiday"]


def at_site(row):
    return {**p, **{k: float(row[k]) for k in SITE_KEYS}}


p = at_site(site)
r = evaluate(p)


def money(x):
    return "N/A" if x is None else f"{x:,.0f}"


def pct(x):
    return "N/A" if x is None else f"{x:.1%}"


def years(x):
    return "Not recovered" if x is None else f"{x:.2f} years"


indicators = {
    "Total capital investment (OMR)": money(r["tci"]),
    "Fixed operating cost (OMR/year)": money(r["fixed"]),
    "Variable operating cost (OMR/year)": money(r["variable"]),
    "Annual revenue (OMR)": money(r["revenue"]),
    "Net profit, year 1 (OMR)": money(r["net_profit"]),
    "Unit production cost, excl. interest (OMR/t)": money(r["unit_cost"]),
    "Minimum selling price (OMR/t)": money(r["msp"]),
    "Project NPV (OMR)": money(r["npv"]),
    "Equity NPV (OMR)": money(r["equity_npv"]),
    "Project IRR": pct(r["irr"]),
    "ROI (average net profit / TCI)": pct(r["roi"]),
    "Simple payback": years(r["payback"]),
    "Discounted payback": years(r["disc_payback"]),
    "Break-even production (t/year)": money(r["breakeven_t"]),
    "Break-even utilization": pct(r["breakeven_util"]),
}

SWINGS = [("Selling price", "price_f"), ("Raw material", "raw_f"),
          ("Capital cost", "capex_f"), ("Fixed costs", "fixed_f"),
          ("Utilization", "util_f")]
sensitivity = pd.DataFrame(
    {"-20%": [evaluate(p, **{k: 0.8})["npv"] for _, k in SWINGS],
     "+20%": [evaluate(p, **{k: 1.2})["npv"] for _, k in SWINGS]},
    index=[n for n, _ in SWINGS])

SCENARIOS = {"Pessimistic": dict(price_f=0.90, raw_f=1.10, capex_f=1.15),
             "Realistic": {},
             "Optimistic": dict(price_f=1.10, raw_f=0.90, capex_f=0.95)}
scenarios = pd.DataFrame({"NPV (OMR)": {n: evaluate(p, **f)["npv"]
                                        for n, f in SCENARIOS.items()}})

tabs = st.tabs(["📊 Overview", "💵 Cash flows", "📈 Risk", "📍 Locations",
                "🤖 AI advisor", "📄 Report", "📚 Data & method"])

with tabs[0]:
    if r["npv"] > 0:
        st.success("Project NPV is positive under the current assumptions.")
    else:
        st.error("Project NPV is not positive under the current assumptions.")
    cols = st.columns(3)
    for n, (label, value) in enumerate(indicators.items()):
        cols[n % 3].metric(label, value)

with tabs[1]:
    st.subheader("Cumulative project cash flow (OMR)")
    st.line_chart(pd.Series(r["flows"]).cumsum())
    st.subheader("Annual cash flows")
    st.bar_chart(pd.Series(r["flows"]))
    st.caption(f"Year 0: project investment {r['tci']:,.0f} OMR.")
    st.dataframe(pd.DataFrame(r["rows"]).set_index("Year").round(0))

with tabs[2]:
    st.subheader("Sensitivity: project NPV (OMR)")
    st.bar_chart(sensitivity, horizontal=True, stack=False)
    st.dataframe(sensitivity.round(0))
    st.subheader("Scenarios (assumed multipliers)")
    st.bar_chart(scenarios)
    st.dataframe(scenarios.round(0))

with tabs[3]:
    st.write("Edit the values below. Rows marked ASSUMED must be replaced with sourced data.")
    edited = st.data_editor(locations, hide_index=True)
    comparison = pd.DataFrame(
        {row["location"]: {"NPV (OMR)": evaluate(at_site(row))["npv"]}
         for _, row in edited.iterrows()}).T
    st.bar_chart(comparison)
    st.dataframe(comparison.round(0))
    st.info("Locations with identical inputs give identical results. "
            "Do not rank them until their data are verified.")

summary = (f"Product: {product}\nLocation: {location}\n"
           + "\n".join(f"{k}: {v}" for k, v in indicators.items())
           + "\n\nSensitivity (NPV):\n" + sensitivity.round(0).to_string()
           + "\n\nScenarios (NPV):\n" + scenarios.round(0).to_string())


def ask_ai(key, prompt):
    """Try the main model, then backups if it is busy or unavailable."""
    models = [st.secrets.get("GEMINI_MODEL", "gemini-3.8-flash"),
              "gemini-3.6-flash", "gemini-3.5-flash-lite"]
    for model in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        response = requests.post(url, headers={"x-goog-api-key": key.strip()},
                                 json={"contents": [{"parts": [{"text": prompt}]}]},
                                 timeout=60)
        if response.ok:
            parts = response.json()["candidates"][0]["content"]["parts"]
            text = "".join(part.get("text", "") for part in parts)
            st.caption(f"Model used: {model}")
            return text
        if response.status_code not in (404, 429, 500, 503):
            break
    raise RuntimeError(f"AI request failed ({response.status_code}): {response.text[:300]}")


RULES = ("You are a feasibility advisor for an industrial project in Oman. Use only the "
         "numbers given. Do not calculate new figures or invent data or references. "
         "Say that inputs are unverified demo assumptions unless stated otherwise.\n\n")

with tabs[4]:
    try:
        saved_key = st.secrets.get("GEMINI_API_KEY", "")
    except Exception:
        saved_key = ""
    key = saved_key or st.text_input("Gemini API key", type="password")
    st.caption("Results are sent to Google's Gemini API. Do not enter confidential data.")
    task = st.radio("Task", ["Interpret results and recommend", "Data assistant",
                             "Generate a risk scenario"])
    question = st.text_area("Question or context (optional)")
    if st.button("Run AI", disabled=not key):
        try:
            if task == "Generate a risk scenario":
                prompt = (RULES + summary + "\nContext: " + question +
                          '\nPropose one risk scenario. Reply with JSON only: {"name": str, '
                          '"reason": str, "price_f": number, "raw_f": number, "capex_f": number}. '
                          "Multipliers must be between 0.5 and 1.5.")
                text = ask_ai(key, prompt)
                data = json.loads(text[text.index("{"):text.rindex("}") + 1])
                factors = {k: min(max(float(data[k]), 0.5), 1.5)
                           for k in ("price_f", "raw_f", "capex_f")}
                st.session_state["ai_text"] = (
                    f"**{data['name']}** (AI-proposed assumptions)\n\n{data['reason']}\n\n"
                    f"Multipliers: {factors}\n\nNPV calculated by Python: "
                    f"{evaluate(p, **factors)['npv']:,.0f} OMR")
            else:
                extra = ("Interpret the results, name the main risks, and recommend a decision."
                         if task.startswith("Interpret") else
                         "Explain which data are needed and where an investor could verify them.")
                st.session_state["ai_text"] = ask_ai(
                    key, RULES + summary + "\n\n" + extra + "\n" + question)
        except Exception as error:
            st.error(str(error))
    st.markdown(st.session_state.get("ai_text", ""))


def make_report():
    doc = Document()
    doc.add_heading("Preliminary Feasibility Assessment", 0)
    doc.add_paragraph(f"Product: {product}. Location: {location}.")
    doc.add_paragraph("Inputs are demo assumptions unless verified by the user.")
    for title, items in [("Economic indicators", indicators),
                         ("Inputs", {k: str(v) for k, v in p.items()}),
                         ("Scenario NPV (OMR)",
                          {k: money(v) for k, v in scenarios["NPV (OMR)"].items()}),
                         ("Sensitivity NPV, -20% / +20% (OMR)",
                          {i: f"{money(a)} / {money(b)}"
                           for i, a, b in sensitivity.itertuples()})]:
        doc.add_heading(title, 1)
        table = doc.add_table(rows=0, cols=2, style="Light List Accent 1")
        for k, v in items.items():
            cells = table.add_row().cells
            cells[0].text, cells[1].text = k, v
    if st.session_state.get("ai_text"):
        doc.add_heading("AI commentary (verify independently)", 1)
        doc.add_paragraph(st.session_state["ai_text"].replace("**", ""))
    doc.add_heading("Limitations", 1)
    doc.add_paragraph("Constant prices and production, straight-line depreciation without "
                      "salvage value, no tax-loss carry-forward, no construction period.")
    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


with tabs[5]:
    st.download_button("Download report (Word)", make_report(), "feasibility_report.docx")

with tabs[6]:
    st.subheader("Location database")
    st.dataframe(locations, hide_index=True)
    st.markdown("""
**Method**
- Project NPV and IRR use cash flows before financing; interest affects only net profit, ROI and equity NPV.
- MSP is the price at which project NPV equals zero.
- Break-even production covers operating costs and depreciation (no interest).
- Straight-line depreciation, constant prices, no construction period, no tax-loss carry-forward.
""")
