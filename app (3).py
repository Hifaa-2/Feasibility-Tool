"""AI-Enabled Techno-Economic Feasibility Tool for Industrial Projects in Oman.
Works for any manufacturing industry: the user enters all project data."""
import json

import pandas as pd
import requests
import streamlit as st

import outputs
from engine import evaluate

st.set_page_config(page_title="Oman Feasibility Tool", page_icon="🏭", layout="wide")
st.markdown("""<style>
[data-testid="stMetric"]{border:1px solid rgba(128,128,128,.3);border-radius:10px;padding:12px}
[data-testid="stMetricValue"]{font-size:1.5rem}
</style>""", unsafe_allow_html=True)
st.title("🏭 Oman Industrial Feasibility Tool")
st.caption("Enter your own industry and data. AI-enabled preliminary assessment only.")

locations = pd.read_csv("locations.csv")
p, labels = {}, {}

# key: (label, official default or None for blank)
GROUPS = {
    "Production": {"capacity": ("Capacity (kg/h of product)", None),
                   "hours": ("Operating hours per year", None),
                   "utilization": ("Capacity utilization (0-1)", None),
                   "life": ("Project life (years)", None)},
    "CAPEX (OMR)": {"equipment": ("Equipment", None), "installation": ("Installation", None),
                    "construction": ("Construction", None), "infrastructure": ("Infrastructure", None),
                    "contingency": ("Contingency rate (0-1)", None),
                    "wc_rate": ("Working capital / fixed capital (0-1)", None)},
    "OPEX": {"raw_material": ("Raw materials (OMR/t product)", None),
             "elec_use": ("Electricity use (kWh/t)", None), "water_use": ("Water use (m3/t)", None),
             "gas_use": ("Natural gas use (MMBtu/t)", None),
             "other_utilities": ("Other variable costs (OMR/t)", None),
             "logistics": ("Logistics (OMR/t)", None), "manpower": ("Manpower (OMR/year)", None),
             "maintenance_rate": ("Maintenance / fixed capital (0-1)", None),
             "land_area": ("Land area (m2)", None),
             "other_fixed": ("Other fixed costs (OMR/year)", None)},
    "Revenue": {"price": ("Selling price (OMR/t)", None),
                "byproduct": ("By-product revenue (OMR/t product)", None)},
    "Financing": {"debt_share": ("Debt share (0-1), rest is equity", None),
                  "interest": ("Interest rate (0-1)", None), "loan_years": ("Loan period (years)", None),
                  "discount_rate": ("Discount rate (0-1)", None)},
    "Tax and VAT": {"tax_rate": ("Corporate income tax (standard 15%)", 0.15),
                    "vat_rate": ("VAT rate (standard 5%)", 0.05),
                    "vat_recovery": ("Share of VAT recoverable (0-1)", None),
                    "local_sales_share": ("Share of sales to Oman/GCC (0-1)", None)},
}
# Starting values so results show immediately; replace with project data
EXAMPLE = dict(capacity=500, hours=8000, utilization=0.85, life=20, equipment=1000000,
    installation=300000, construction=400000, infrastructure=200000, contingency=0.10,
    wc_rate=0.15, raw_material=250, elec_use=330, water_use=0.25, gas_use=1.0,
    other_utilities=30, logistics=20, manpower=250000, maintenance_rate=0.03, land_area=5000,
    other_fixed=50000, price=600, byproduct=0, debt_share=0.6, interest=0.06, loan_years=10,
    discount_rate=0.10, vat_recovery=1.0, local_sales_share=0.5, land_rent=1.0,
    elec_tariff=0.025, water_tariff=1.32, gas_price=1.5, tax_holiday=0, customs_rate=0.05,
    sales_duty=0.05, site_infrastructure=0)
SITE = {"land_rent": "Land rent (OMR/m2/year)", "elec_tariff": "Electricity tariff (OMR/kWh)",
        "water_tariff": "Water tariff (OMR/m3)", "gas_price": "Gas price (OMR/MMBtu)",
        "tax_holiday": "Tax exemption (years)", "customs_rate": "Customs on equipment (0-1)",
        "sales_duty": "Duty on sales to Oman/GCC (0-1)",
        "site_infrastructure": "Extra site infrastructure (OMR)"}

with st.sidebar:
    st.header("Project")
    st.session_state.setdefault("industry", "My project")
    industry = st.text_input("Industry", key="industry", placeholder="Type any industry")
    product = st.text_input("Product", key="product")
    location = st.selectbox("Location", list(locations["location"]), key="location")
    st.header("Your data")
    st.caption("Change the values to match your project. Enter 0 if an item does not apply. Rates are fractions: 10% = 0.10.")
    for group, fields in GROUPS.items():
        with st.expander(group):
            for key, (label, default) in fields.items():
                st.session_state.setdefault(key, float(EXAMPLE[key] if default is None else default))
                p[key] = st.number_input(label, min_value=0.0, value=None, format="%.3f", key=key)
                labels[key] = label
    site_row = locations.set_index("location").loc[location]
    with st.expander("Location conditions"):
        st.caption(str(site_row["source_and_conditions"]))
        for key, label in SITE.items():
            widget = f"{location}|{key}"
            st.session_state.setdefault(widget, float(EXAMPLE[key] if pd.isna(site_row[key]) else site_row[key]))
            p[key] = st.number_input(label, min_value=0.0, value=None, format="%.3f", key=widget)
            labels[key] = label
    sources = st.text_area("Your data sources and notes", key="sources")

missing = [labels[k] for k, v in p.items() if v is None]
if not industry:
    missing.insert(0, "Industry")
if missing:
    st.info(f"Fill in the sidebar to see results. {len(missing)} items are still empty.")
    st.markdown("\n".join(f"- {m}" for m in missing))
    st.stop()
if p["life"] < 1 or p["capacity"] * p["hours"] * p["utilization"] <= 0 or p["utilization"] > 1:
    st.error("Project life must be at least 1, production above zero and utilization at most 1.")
    st.stop()
p["life"] = int(p["life"])
p["cost_of_equity"] = p["discount_rate"]  # engine field, not shown
r = evaluate(p)
# inputs the user has not changed from the starting values
unchanged = {k for k, v in p.items() if k in labels and k in EXAMPLE and v == EXAMPLE[k]
             and not (k in SITE and pd.notna(site_row[k]))}


def money(x):
    return "N/A" if x is None else f"{x:,.0f}"


def pct(x):
    return "N/A" if x is None else f"{x:.1%}"


def years(x):
    return "Not recovered" if x is None else f"{x:.2f} years"


indicators = {
    "Total capital investment (OMR)": money(r["tci"]),
    "Annual fixed cost (OMR)": money(r["fixed"]),
    "Annual variable cost (OMR)": money(r["variable"]),
    "Annual revenue (OMR)": money(r["revenue"]),
    "Net profit, year 1 (OMR)": money(r["net_profit"]),
    "Unit production cost (OMR/t)": money(r["unit_cost"]),
    "Minimum selling price (OMR/t)": money(r["msp"]),
    "Project NPV (OMR)": money(r["npv"]),
    "Project IRR": pct(r["irr"]),
    "ROI": pct(r["roi"]),
    "Simple payback": years(r["payback"]),
    "Discounted payback": years(r["disc_payback"]),
    "Break-even production (t/year)": money(r["breakeven_t"]),
    "Break-even utilization": pct(r["breakeven_util"]),
}

tabs = st.tabs(["📊 Dashboard", "💵 Cash flow", "📈 Risk", "📍 Locations",
                "🤖 AI advisor", "📄 Reports", "📚 Method"])

SWINGS = [("Selling price", "price_f"), ("Raw materials", "raw_f"), ("Capital cost", "capex_f"),
          ("Fixed costs", "fixed_f"), ("Utilization", "util_f"), ("Energy tariffs", "energy_f")]
with tabs[2]:
    swing_pct = st.slider("Sensitivity range (±%)", 5, 50, 20)
    s = swing_pct / 100
    sensitivity = pd.DataFrame(
        {f"-{swing_pct}%": [evaluate(p, **{k: 1 - s})["npv"] for _, k in SWINGS],
         f"+{swing_pct}%": [evaluate(p, **{k: 1 + s})["npv"] for _, k in SWINGS]},
        index=[n for n, _ in SWINGS])
    st.bar_chart(sensitivity, horizontal=True, stack=False)
    st.dataframe(sensitivity.round(0))
    st.subheader("Scenarios: set your own changes (%)")
    changes = st.data_editor(pd.DataFrame(
        {"Price": [0.0, 0.0, 0.0], "Raw materials": [0.0, 0.0, 0.0],
         "CAPEX": [0.0, 0.0, 0.0], "Utilization": [0.0, 0.0, 0.0]},
        index=["Pessimistic", "Realistic", "Optimistic"]), key="scenario_table")
    scen_results = {}
    for name, row in changes.fillna(0).iterrows():
        scen_results[name] = evaluate(p, price_f=1 + row["Price"] / 100,
                                      raw_f=1 + row["Raw materials"] / 100,
                                      capex_f=1 + row["CAPEX"] / 100,
                                      util_f=1 + row["Utilization"] / 100)
    scenarios = pd.Series({n: v["npv"] for n, v in scen_results.items()})
    st.bar_chart(scenarios)
    st.dataframe(scenarios.round(0).rename("NPV (OMR)"))
    scenarios_set = bool((changes.fillna(0) != 0).any().any())

with tabs[3]:
    st.write("Fill the empty cells for each location you want to compare.")
    table = st.data_editor(locations.drop(columns="source_and_conditions"), hide_index=True,
                           key="site_table")
    table = table.set_index("location")
    for key in SITE:
        table[key] = pd.to_numeric(table[key], errors="coerce").fillna(EXAMPLE[key])
        table.loc[location, key] = p[key]
    complete = table.dropna(subset=list(SITE))
    site_results = {n: evaluate({**p, **{k: float(row[k]) for k in SITE}})
                    for n, row in complete.iterrows()}
    site_npv = pd.Series({n: v["npv"] for n, v in site_results.items()})
    st.bar_chart(site_npv)
    st.dataframe(pd.DataFrame({n: {"NPV": money(v["npv"]), "IRR": pct(v["irr"]), "TCI": money(v["tci"]),
                                   "MSP": money(v["msp"])} for n, v in site_results.items()}).T)
    skipped = [n for n in table.index if n not in complete.index]
    if skipped:
        st.warning("Not compared (missing data): " + ", ".join(skipped))
    st.caption("The selected location uses the sidebar values. Empty cells use starting values: replace them before comparing locations.")
    for _, row in locations.iterrows():
        st.caption(f"**{row['location']}**: {row['source_and_conditions']}")

if r["npv"] <= 0:
    verdict = "NOT RECOMMENDED under the entered data: project NPV is not positive."
elif not scenarios_set:
    verdict = "NPV is positive. Define scenarios in the Risk tab before deciding."
elif scenarios["Pessimistic"] <= 0:
    verdict = "CONDITIONAL: NPV is positive but negative in the pessimistic scenario."
else:
    verdict = "PROMISING: NPV stays positive in the pessimistic scenario. Proceed to a detailed study."

swing = (sensitivity.iloc[:, 1] - sensitivity.iloc[:, 0]).abs().sort_values(ascending=False)
risks = [f"Most influential factors: {swing.index[0]}, then {swing.index[1]}."]
if r["msp"] is not None:
    risks.append(f"Entered price {p['price']:,.0f} OMR/t; minimum selling price {r['msp']:,.0f} OMR/t.")
if r["breakeven_util"] is None:
    risks.append("Each tonne sold does not cover its variable cost.")
else:
    risks.append(f"Break-even utilization {r['breakeven_util']:.0%}; planned {p['utilization']:.0%}.")
risks.append("Results are only as reliable as the entered data and their sources.")

with tabs[0]:
    st.subheader(f"{industry} · {location}")
    (st.error if r["npv"] <= 0 else st.info)(verdict)
    if unchanged:
        st.caption(f"{len(unchanged)} inputs are still the starting values.")
    cols = st.columns(3)
    for n, (label, value) in enumerate(indicators.items()):
        cols[n % 3].metric(label, value)
    st.markdown("**Key risks**\n" + "\n".join(f"- {x}" for x in risks))

with tabs[1]:
    flows = pd.DataFrame({"Annual": r["flows"]})
    flows["Cumulative"] = flows["Annual"].cumsum()
    st.subheader("Annual cash flow (OMR)")
    st.bar_chart(flows["Annual"])
    st.subheader("Cumulative cash flow (OMR)")
    st.line_chart(flows["Cumulative"])
    st.dataframe(pd.DataFrame(r["rows"]).set_index("Year").drop(columns="Equity cash flow").round(0))

summary = (f"Industry: {industry}\nProduct: {product}\nLocation: {location}\nVerdict: {verdict}\n"
           + "\n".join(f"{k}: {v}" for k, v in indicators.items())
           + "\nSensitivity NPV:\n" + sensitivity.round(0).to_string()
           + "\nScenario NPV:\n" + scenarios.round(0).to_string()
           + "\nLocation NPV:\n" + site_npv.round(0).to_string()
           + "\nUser inputs:\n" + "\n".join(f"{labels[k]}: {v}" for k, v in p.items() if k in labels)
           + f"\nUnverified starting values: {', '.join(labels[k] for k in unchanged) or 'none'}"
           + f"\nUser source notes: {sources or 'none given'}")


def ask_ai(key, prompt):
    """Try the main model, then backups if it is busy, slow or unavailable."""
    problem = "no response"
    for model in ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite"]:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        try:
            response = requests.post(url, headers={"x-goog-api-key": key.strip()},
                                     json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=90)
        except (requests.Timeout, requests.ConnectionError):
            problem = f"{model} timed out or could not be reached"
            continue
        if response.ok:
            parts = response.json()["candidates"][0]["content"]["parts"]
            st.caption(f"Model used: {model}")
            return "".join(part.get("text", "") for part in parts)
        problem = f"{response.status_code}: {response.text[:300]}"
        if response.status_code not in (404, 429, 500, 503, 504):
            break
    raise RuntimeError(f"AI request failed ({problem}). Try again in a few minutes.")


RULES = ("You are a feasibility advisor for an industrial project in Oman. Use only the numbers "
         "given. Do not calculate new figures or invent data or references. Treat inputs without "
         "a source as unverified. Be concise.\n\n")

with tabs[4]:
    try:
        stored = st.secrets.get("GEMINI_API_KEY", "")
    except Exception:
        stored = ""
    key = stored or st.text_input("Gemini API key", type="password")
    st.caption("Project data are sent to Google's Gemini API. Do not enter confidential data.")
    task = st.radio("Task", ["Interpret results and recommend", "Data assistant",
                             "Generate a risk scenario"])
    question = st.text_area("Question or context (optional)")
    if st.button("Run AI", disabled=not key):
        st.session_state.pop("ai", None)
        try:
            with st.spinner("Waiting for the AI model..."):
                if task == "Generate a risk scenario":
                    text = ask_ai(key, RULES + summary + "\nContext: " + question +
                        '\nPropose one risk scenario. Reply with JSON only: {"name": str, "reason": str, '
                        '"price_f": number, "raw_f": number, "capex_f": number, "util_f": number}. '
                        "Multipliers between 0.5 and 1.5.")
                    data = json.loads(text[text.index("{"):text.rindex("}") + 1])
                    f = {k: min(max(float(data[k]), 0.5), 1.5)
                         for k in ("price_f", "raw_f", "capex_f", "util_f")}
                    answer = (f"**{data['name']}** (AI-proposed assumptions)\n\n{data['reason']}\n\n"
                              f"Multipliers: {f}\n\nNPV calculated by Python: {evaluate(p, **f)['npv']:,.0f} OMR")
                else:
                    extra = ("Interpret the results, name the main risks and recommend a decision."
                             if task.startswith("Interpret") else
                             "Say which data are needed or weak for this industry and who could verify them.")
                    answer = ask_ai(key, RULES + summary + "\n\n" + extra + "\n" + question)
                st.session_state["ai"] = (summary, answer)
        except Exception as error:
            st.error(str(error))
    if st.session_state.get("ai"):
        if st.session_state["ai"][0] != summary:
            st.warning("Inputs changed since this answer. Run the AI again.")
        st.markdown(st.session_state["ai"][1])

with tabs[5]:
    ai = st.session_state.get("ai")
    context = dict(industry=f"{industry} ({product})", location=location, recommendation=verdict,
                   indicators=indicators, flows=r["flows"], sensitivity=sensitivity,
                   scenarios=scenarios.to_dict(), locations=site_npv.to_dict(),
                   risks=risks + [f"Data sources stated by user: {sources or 'none given'}"],
                   ai_text=ai[1] if ai and ai[0] == summary else "",
                   data=[(labels[k], f"{v:g}", "Starting example value" if k in unchanged else "Entered / database value")
                         for k, v in p.items() if k in labels])
    st.download_button("📄 Download feasibility report (Word)", outputs.report(context),
                       "feasibility_report.docx")

with tabs[6]:
    st.markdown("""
- Production = capacity × hours × utilization. TCI = fixed capital + working capital.
- Project NPV and IRR use cash flows before financing; interest affects net profit and ROI.
- MSP: price giving zero project NPV. Break-even covers cash operating costs and depreciation.
- Only non-recoverable VAT is capitalised. Duty on sales applies to the Oman/GCC share.

**Limitations:** constant prices, no construction period or ramp-up, straight-line depreciation,
no salvage value, no tax-loss carry-forward, VAT cash timing ignored.
""")
