"""AI-Enabled Techno-Economic Feasibility Tool for Industrial Projects in Oman."""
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
st.caption("AI-enabled preliminary techno-economic assessment. Not a substitute for a detailed study.")

# ---------- databases ----------
industries = pd.read_csv("industries.csv")
locations = pd.read_csv("locations.csv")
with st.sidebar:
    st.header("1. Project")
    for label, name in [("industries.csv", "ind"), ("locations.csv", "loc")]:
        upload = st.file_uploader(f"Update {label} (optional)", type="csv", key=name)
        if upload is not None:
            if name == "ind":
                industries = pd.read_csv(upload)
            else:
                locations = pd.read_csv(upload)
    industry = st.selectbox("Industry", list(industries["industry"].unique()))
    location = st.selectbox("Location", list(locations["location"]))
    product = st.text_input("Product name", industry)

preset = industries[industries["industry"] == industry]
p = {}


def field(key, label, value):
    p[key] = st.number_input(label, min_value=0.0, value=float(value),
                             key=f"{industry}-{key}", format="%.3f")


GROUPS = {"Production": ["capacity", "hours", "utilization", "life"],
          "CAPEX": ["equipment", "installation", "construction", "infrastructure",
                    "contingency", "wc_rate"],
          "OPEX": ["raw_material", "elec_use", "water_use", "gas_use", "other_utilities",
                   "logistics", "manpower", "maintenance_rate", "land_area", "other_fixed"],
          "Revenue": ["price", "byproduct"]}
by_key = preset.set_index("key")
with st.sidebar:
    st.header("2. Inputs")
    for group, keys in GROUPS.items():
        with st.expander(group):
            for key in keys:
                item = by_key.loc[key]
                field(key, f"{item['parameter']} ({item['unit']})", item["value"])
    with st.expander("Financing"):
        field("debt_share", "Debt share (rest equity)", 0.60)
        field("interest", "Interest rate", 0.06)
        field("loan_years", "Loan period (years)", 10)
        field("discount_rate", "Discount rate (project)", 0.10)
        field("cost_of_equity", "Cost of equity", 0.14)
    with st.expander("Tax and trade"):
        field("tax_rate", "Corporate income tax", 0.15)
        field("vat_rate", "VAT rate", 0.05)
        field("vat_recovery", "Share of VAT recoverable", 1.0)
        field("local_sales_share", "Share of sales to Oman/GCC", 1.0)
p["life"] = max(1, int(p["life"]))
p["utilization"] = min(p["utilization"], 1.0)

SITE = ["land_rent", "elec_tariff", "water_tariff", "gas_price", "tax_holiday",
        "customs_rate", "sales_duty", "site_infrastructure"]


def at_site(row):
    return {**p, **{k: float(row[k]) for k in SITE}}


site_row = locations.set_index("location").loc[location]
q = at_site(site_row)
r = evaluate(q)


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
    "Equity NPV (OMR)": money(r["equity_npv"]),
    "Project IRR": pct(r["irr"]),
    "ROI": pct(r["roi"]),
    "Simple payback": years(r["payback"]),
    "Discounted payback": years(r["disc_payback"]),
    "Break-even production (t/year)": money(r["breakeven_t"]),
    "Break-even utilization": pct(r["breakeven_util"]),
}

SWINGS = [("Selling price", "price_f"), ("Raw materials", "raw_f"), ("Capital cost", "capex_f"),
          ("Fixed costs", "fixed_f"), ("Utilization", "util_f"), ("Energy tariffs", "energy_f")]
sensitivity = pd.DataFrame({"-20%": [evaluate(q, **{k: 0.8})["npv"] for _, k in SWINGS],
                            "+20%": [evaluate(q, **{k: 1.2})["npv"] for _, k in SWINGS]},
                           index=[n for n, _ in SWINGS])

with st.sidebar:
    st.header("3. Scenarios")
    SCEN = {}
    for name, d in [("Pessimistic", (0.90, 1.10, 1.15, 0.90)), ("Realistic", (1.0, 1.0, 1.0, 1.0)),
                    ("Optimistic", (1.10, 0.90, 0.95, 1.05))]:
        with st.expander(name):
            SCEN[name] = {k: st.number_input(lbl, 0.1, 3.0, v, key=f"{name}-{k}")
                          for (k, lbl), v in zip([("price_f", "Price x"), ("raw_f", "Raw materials x"),
                                                  ("capex_f", "CAPEX x"), ("util_f", "Utilization x")], d)}
scen_results = {n: evaluate(q, **f) for n, f in SCEN.items()}
scenarios = pd.Series({n: v["npv"] for n, v in scen_results.items()})
site_results = {row["location"]: evaluate(at_site(row)) for _, row in locations.iterrows()}
site_npv = pd.Series({n: v["npv"] for n, v in site_results.items()})

assumed = preset[preset["status"] == "ASSUMED"]
if r["npv"] <= 0:
    verdict = "NOT RECOMMENDED under current inputs: project NPV is not positive."
elif scenarios["Pessimistic"] <= 0:
    verdict = "CONDITIONAL: NPV is positive, but the project loses value in the pessimistic scenario."
else:
    verdict = "PROMISING: NPV stays positive in the pessimistic scenario. Proceed to a detailed study."
if len(assumed):
    verdict += f" This is indicative only: {len(assumed)} preset inputs are assumptions."

swing = (sensitivity["+20%"] - sensitivity["-20%"]).abs().sort_values(ascending=False)
risks = [f"Most influential factors: {swing.index[0]}, then {swing.index[1]}.",
         f"Data quality: {len(assumed)} of {len(preset)} preset industry inputs are assumed."]
if r["msp"] is not None and p["price"]:
    risks.append(f"Selling price is {p['price']:,.0f} OMR/t against a minimum selling price of {r['msp']:,.0f} OMR/t.")
if r["breakeven_util"] is None:
    risks.append("Each tonne sold does not cover its variable cost.")
else:
    risks.append(f"Break-even utilization is {r['breakeven_util']:.0%} against planned {p['utilization']:.0%}.")
risks.append("Incentives depend on eligibility conditions and may change.")

tabs = st.tabs(["📊 Dashboard", "💵 Cash flow", "📈 Risk", "📍 Locations", "🏭 Case studies",
                "🤖 AI advisor", "📄 Reports", "📚 Data & method"])

with tabs[0]:
    st.subheader(f"{product} · {location}")
    (st.error if r["npv"] <= 0 else st.warning if scenarios["Pessimistic"] <= 0 else st.success)(verdict)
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
    st.dataframe(pd.DataFrame(r["rows"]).set_index("Year").round(0))

with tabs[2]:
    st.subheader("Sensitivity: project NPV (OMR)")
    st.bar_chart(sensitivity, horizontal=True, stack=False)
    st.dataframe(sensitivity.round(0))
    st.subheader("Scenarios")
    st.bar_chart(scenarios)
    st.dataframe(pd.DataFrame({n: {"NPV (OMR)": money(v["npv"]), "IRR": pct(v["irr"]),
                                   "Payback": years(v["payback"])} for n, v in scen_results.items()}))

with tabs[3]:
    st.subheader("Project NPV by location (OMR)")
    st.bar_chart(site_npv)
    st.dataframe(pd.DataFrame({n: {"NPV": money(v["npv"]), "IRR": pct(v["irr"]), "TCI": money(v["tci"]),
                                   "MSP": money(v["msp"])} for n, v in site_results.items()}).T)
    st.info(f"Highest NPV with current data: {site_npv.idxmax()}. Several site values are assumed, "
            "so verify them before choosing a location.")
    st.dataframe(locations, hide_index=True)

with tabs[4]:
    st.subheader(f"Both industries at {location} (preset values)")
    cases = {}
    for name, group in industries.groupby("industry"):
        base = {**q, **dict(zip(group["key"], group["value"].astype(float)))}
        base["life"] = int(base["life"])
        x = evaluate(base)
        cases[name] = {"TCI": money(x["tci"]), "NPV": money(x["npv"]), "IRR": pct(x["irr"]),
                       "MSP (OMR/t)": money(x["msp"]), "Preset price": money(base["price"])}
    st.dataframe(pd.DataFrame(cases))

summary = (f"Industry: {industry}\nLocation: {location}\nRule-based verdict: {verdict}\n"
           + "\n".join(f"{k}: {v}" for k, v in indicators.items())
           + "\nSensitivity NPV:\n" + sensitivity.round(0).to_string()
           + "\nScenario NPV:\n" + scenarios.round(0).to_string()
           + "\nLocation NPV:\n" + site_npv.round(0).to_string()
           + "\nInput data status:\n" + preset[["parameter", "value", "unit", "status"]].to_string(index=False))


def ask_ai(key, prompt):
    """Try the main model, then backups if it is busy, slow or unavailable."""
    models = ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite"]
    problem = "no response"
    for model in models:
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
         "given. Do not calculate new figures or invent data or references. State which inputs "
         "are assumptions. Be concise.\n\n")

with tabs[5]:
    try:
        saved = st.secrets.get("GEMINI_API_KEY", "")
    except Exception:
        saved = ""
    key = saved or st.text_input("Gemini API key", type="password")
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
                              f"Multipliers: {f}\n\nNPV calculated by Python: {evaluate(q, **f)['npv']:,.0f} OMR")
                else:
                    extra = ("Interpret the results, name the main risks and recommend a decision."
                             if task.startswith("Interpret") else
                             "Say which data are needed or weak and what type of organisation could verify them.")
                    answer = ask_ai(key, RULES + summary + "\n\n" + extra + "\n" + question)
                st.session_state["ai"] = (industry, location, answer)
        except Exception as error:
            st.error(str(error))
    saved_answer = st.session_state.get("ai")
    if saved_answer:
        st.caption(f"Answer generated for {saved_answer[0]} at {saved_answer[1]}.")
        st.markdown(saved_answer[2])

with tabs[6]:
    ai = st.session_state.get("ai")
    context = dict(industry=product, location=location, recommendation=verdict, indicators=indicators,
                   flows=r["flows"], sensitivity=sensitivity, scenarios=scenarios.to_dict(),
                   locations=site_npv.to_dict(), risks=risks,
                   ai_text=ai[2] if ai and ai[:2] == (industry, location) else "",
                   data=[(row["parameter"], f"{p[row['key']]:g} {row['unit']}",
                          row["status"] if float(row["value"]) == p[row["key"]] else "USER-EDITED")
                         for _, row in preset.iterrows()])
    st.download_button("📄 Download feasibility report (Word)", outputs.report(context),
                       "feasibility_report.docx")
    values = {"TCI": r["tci"], "OPEX per year": r["opex"], "Revenue per year": r["revenue"],
              "Project NPV": r["npv"], "Project IRR": r["irr"]}
    st.download_button("🧮 Download verification workbook (Excel)", outputs.verification(q, values),
                       "verification.xlsx")

with tabs[7]:
    st.subheader("Industry data and sources")
    st.dataframe(preset[["parameter", "value", "unit", "status", "source"]], hide_index=True)
    st.download_button("Download industries.csv", industries.to_csv(index=False), "industries.csv")
    st.download_button("Download locations.csv", locations.to_csv(index=False), "locations.csv")
    st.markdown("""
**Method**
- Production = capacity × hours × utilization. TCI = fixed capital + working capital.
- Project NPV and IRR use cash flows before financing; interest affects net profit, ROI and equity NPV.
- Equity NPV is discounted at the cost of equity.
- MSP: price giving zero project NPV. Break-even covers cash operating costs and depreciation.
- Recoverable VAT is excluded from cost; only the non-recoverable share is capitalised.
- Customs on equipment applies by location; duty on sales applies to the Oman/GCC share.

**Limitations:** constant prices, no construction period or ramp-up, straight-line depreciation,
no salvage value, no tax-loss carry-forward, VAT cash timing ignored.
""")
