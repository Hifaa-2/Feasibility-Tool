"""AI-Enabled Techno-Economic Feasibility Assessment Tool for Industrial Projects in Oman.
Sections follow the course project's minimum functional requirements."""
import json

import pandas as pd
import requests
import streamlit as st

import outputs
from engine import evaluate

st.set_page_config(page_title="Oman Feasibility Tool", page_icon="🏭", layout="wide")
st.markdown("""<style>
.block-container{padding-top:2.5rem;max-width:1200px}
.hero{background:linear-gradient(120deg,#0f4c81,#12897a);color:#fff;border-radius:16px;padding:22px 26px;margin-bottom:14px}
.hero h1{color:#fff;margin:0;padding:0;font-size:1.8rem}.hero p{margin:6px 0 0;opacity:.9}
.band{color:#fff;border-radius:8px;padding:7px 14px;font-weight:600;margin-bottom:6px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px;margin-bottom:14px}
.card{border-radius:12px;padding:12px 14px;background:#fff;color:#1f2937;border:1px solid #e5e7eb;border-top:5px solid}
.card small{display:block;color:#6b7280}.card b{font-size:1.35rem}
.stTabs [data-baseweb="tab-list"]{gap:6px;flex-wrap:wrap}
.stTabs [data-baseweb="tab"]{background:rgba(15,76,129,.10);border-radius:8px;padding:6px 14px}
.stTabs [aria-selected="true"]{background:rgba(18,137,122,.28)}
</style>
<div class="hero"><h1>🏭 Industrial Feasibility Tool · Oman</h1>
<p>AI-enabled preliminary techno-economic assessment for any manufacturing industry</p></div>""",
            unsafe_allow_html=True)

locations = pd.read_csv("locations.csv")
# Starting values so results show immediately; replace with project data
EXAMPLE = dict(capacity=500, hours=8000, utilization=0.85, life=20, equipment=1000000,
    installation=300000, construction=400000, infrastructure=200000, contingency=0.10,
    wc_rate=0.15, raw_material=250, elec_use=330, water_use=0.25, gas_use=1.0,
    other_utilities=30, logistics=20, manpower=250000, maintenance_rate=0.03, land_area=5000,
    other_fixed=50000, price=600, byproduct=0, debt_share=0.6, interest=0.06, loan_years=10,
    discount_rate=0.10, vat_recovery=1.0, local_sales_share=0.5, land_rent=1.0,
    elec_tariff=0.025, water_tariff=1.32, gas_price=1.5, tax_holiday=0, customs_rate=0.05,
    sales_duty=0.05, site_infrastructure=0)
SITE = ["land_rent", "elec_tariff", "water_tariff", "gas_price", "tax_holiday",
        "customs_rate", "sales_duty", "site_infrastructure"]
EXAMPLE["raw_duty"] = 0.0
p, labels = {}, {}

tabs = st.tabs(["📝 Inputs", "📊 Results", "📈 Sensitivity & scenarios", "📍 Locations",
                "🤖 AI assistant", "📄 Report", "📚 Database & method"])

PERCENT = {"utilization", "contingency", "wc_rate", "maintenance_rate", "debt_share", "interest",
           "discount_rate", "tax_rate", "vat_rate", "vat_recovery", "raw_duty",
           "local_sales_share", "customs_rate", "sales_duty"}
DECIMALS = {"elec_tariff": 3, "water_tariff": 3, "gas_price": 2, "land_rent": 2,
            "water_use": 2, "gas_use": 2}


def band(title, color):
    st.markdown(f'<div class="band" style="background:{color}">{title}</div>', unsafe_allow_html=True)


def field(column, key, label, start=None, widget=None):
    """Rates are typed as percentages and stored as fractions."""
    widget = widget or key
    scale = 100.0 if key in PERCENT else 1.0
    start = EXAMPLE[key] if start is None else start
    st.session_state.setdefault(widget, round(float(start) * scale, 6))
    digits = 1 if key in PERCENT else DECIMALS.get(key, 0)
    shown = f"{label} (%)" if key in PERCENT else label
    value = column.number_input(shown, min_value=0.0, format=f"%.{digits}f",
                                step=1.0 if digits < 2 else 10.0 ** -digits, key=widget)
    p[key] = round(value / scale, 8)
    labels[key] = label


def section(title, color, items, site_row=None):
    with st.container(border=True):
        band(title, color)
        columns = st.columns(3)
        for n, (key, label) in enumerate(items):
            if site_row is None:
                field(columns[n % 3], key, label)
            else:
                start = EXAMPLE[key] if pd.isna(site_row[key]) else site_row[key]
                field(columns[n % 3], key, label, start, f"{location}|{key}")


with tabs[0]:
    st.write("Change any value and the results update automatically.")
    with st.container(border=True):
        band("🏭 Project specification", "#0f4c81")
        a, b, c = st.columns(3)
        st.session_state.setdefault("industry", "My project")
        industry = a.text_input("Industry", key="industry")
        product = b.text_input("Product type", key="product")
        location = c.selectbox("Location", list(locations["location"]), key="location")
        columns = st.columns(4)
        for column, (key, label) in zip(columns, [
                ("capacity", "Production capacity (kg/h)"), ("hours", "Operating hours per year"),
                ("utilization", "Capacity utilization"), ("life", "Project lifetime (years)")]):
            field(column, key, label)
    site_row = locations.set_index("location").loc[location]
    section("🏗️ Capital expenditure (CAPEX, OMR)", "#7c3aed", [
        ("equipment", "Equipment"), ("installation", "Installation"), ("construction", "Construction"),
        ("infrastructure", "Infrastructure"), ("contingency", "Contingency rate"),
        ("wc_rate", "Working capital (share of fixed capital)")])
    section("⚙️ Operating expenditure (OPEX)", "#c2410c", [
        ("raw_material", "Raw materials (OMR/t product)"), ("elec_use", "Electricity use (kWh/t)"),
        ("water_use", "Water use (m3/t)"), ("gas_use", "Natural gas use (MMBtu/t)"),
        ("other_utilities", "Other variable costs (OMR/t)"), ("logistics", "Logistics (OMR/t)"),
        ("manpower", "Manpower (OMR/year)"), ("maintenance_rate", "Maintenance (share of fixed capital)"),
        ("other_fixed", "Other fixed costs (OMR/year)")])
    section(f"📍 Location conditions: {location}", "#12897a", [
        ("land_rent", "Land rental (OMR/m2/year)"), ("elec_tariff", "Electricity tariff (OMR/kWh)"),
        ("water_tariff", "Water tariff (OMR/m3)"), ("gas_price", "Natural gas price (OMR/MMBtu)"),
        ("site_infrastructure", "Site infrastructure cost (OMR)"),
        ("tax_holiday", "Tax exemption (years)"), ("customs_rate", "Customs duty on equipment"),
        ("sales_duty", "Duty on sales into Oman/GCC")], site_row)
    field(st, "land_area", "Land area required (m2)")
    st.caption(str(site_row["source_and_conditions"]))
    with st.container(border=True):
        band("🧾 Taxation and regulations", "#be123c")
        columns = st.columns(3)
        field(columns[0], "tax_rate", "Corporate income tax rate", 0.15)
        field(columns[1], "vat_rate", "VAT rate", 0.05)
        field(columns[2], "vat_recovery", "Share of VAT recoverable")
        field(columns[0], "raw_duty", "Customs duty on raw materials")
        field(columns[1], "local_sales_share", "Share of sales into Oman/GCC")
    section("💰 Revenue", "#15803d", [("price", "Product selling price (OMR/t)"),
                        ("byproduct", "By-product revenue (OMR/t product)")])
    section("🏦 Project financing", "#1d4ed8", [
        ("debt_share", "Debt share (the rest is equity)"), ("interest", "Interest rate"),
        ("loan_years", "Financing period (years)"), ("discount_rate", "Discount rate")])
    sources = st.text_area("Data sources and references", key="sources")

if p["life"] < 1 or p["capacity"] * p["hours"] * p["utilization"] <= 0 or p["utilization"] > 1:
    st.error("Project life must be at least 1, production above zero and utilization at most 1.")
    st.stop()
p["life"] = int(p["life"])
p["cost_of_equity"] = p["discount_rate"]  # engine field, not shown


def model_inputs(values):
    """Add raw-material duty and non-recoverable VAT to the raw-material cost."""
    extra = (1 + values["raw_duty"]) * (1 + values["vat_rate"] * (1 - values["vat_recovery"]))
    return {**values, "raw_material": values["raw_material"] * extra}


def run(values, **factors):
    return evaluate(model_inputs(values), **factors)


r = run(p)
unchanged = {k for k, v in p.items() if k in labels and k in EXAMPLE and v == EXAMPLE[k]
             and not (k in SITE and pd.notna(site_row[k]))}


def money(x):
    return "N/A" if x is None else f"{x:,.0f}"


def pct(x):
    return "N/A" if x is None else f"{x:.1%}"


def years(x):
    return "Not recovered" if x is None else f"{x:.2f} years"


breakeven_kgh = (None if r["breakeven_util"] is None else r["breakeven_util"] * p["capacity"])
indicators = {
    "Total capital investment (OMR)": money(r["tci"]),
    "Annual fixed operating cost (OMR)": money(r["fixed"]),
    "Annual variable operating cost (OMR)": money(r["variable"]),
    "Annual revenue (OMR)": money(r["revenue"]),
    "Net profit, year 1 (OMR)": money(r["net_profit"]),
    "Unit production cost (OMR/t)": money(r["unit_cost"]),
    "Minimum selling price (OMR/t)": money(r["msp"]),
    "Net present value (OMR)": money(r["npv"]),
    "Internal rate of return": pct(r["irr"]),
    "Return on investment": pct(r["roi"]),
    "Simple payback period": years(r["payback"]),
    "Discounted payback period": years(r["disc_payback"]),
    "Break-even production (t/year)": money(r["breakeven_t"]),
    "Break-even capacity (kg/h)": money(breakeven_kgh),
}

SWINGS = [("Selling price", "price_f"), ("Raw materials", "raw_f"), ("Capital cost", "capex_f"),
          ("Fixed costs", "fixed_f"), ("Utilization", "util_f"), ("Energy tariffs", "energy_f")]
with tabs[2]:
    st.subheader("Sensitivity analysis")
    swing_pct = st.slider("Sensitivity range (±%)", 5, 50, 20)
    s = swing_pct / 100
    sensitivity = pd.DataFrame(
        {f"-{swing_pct}%": [run(p, **{k: 1 - s})["npv"] for _, k in SWINGS],
         f"+{swing_pct}%": [run(p, **{k: 1 + s})["npv"] for _, k in SWINGS]},
        index=[n for n, _ in SWINGS])
    st.bar_chart(sensitivity, horizontal=True, stack=False, color=["#dc2626", "#15803d"])
    st.dataframe(sensitivity.round(0))
    st.subheader("Scenario analysis: change from your inputs (%)")
    changes = st.data_editor(pd.DataFrame(
        {"Price": [-10.0, 0.0, 10.0], "Raw materials": [10.0, 0.0, -10.0],
         "CAPEX": [15.0, 0.0, -5.0], "Utilization": [-10.0, 0.0, 5.0]},
        index=["Pessimistic", "Realistic", "Optimistic"]), key="scenario_table")
    scen_results = {}
    for name, row in changes.fillna(0).iterrows():
        scen_results[name] = run(p, price_f=1 + row["Price"] / 100,
                                 raw_f=1 + row["Raw materials"] / 100,
                                 capex_f=1 + row["CAPEX"] / 100,
                                 util_f=1 + row["Utilization"] / 100)
    scenarios = pd.Series({n: v["npv"] for n, v in scen_results.items()})
    st.bar_chart(scenarios, color="#7c3aed")
    st.dataframe(pd.DataFrame({n: {"NPV (OMR)": money(v["npv"]), "IRR": pct(v["irr"]),
                                   "Payback": years(v["payback"])} for n, v in scen_results.items()}))

with tabs[3]:
    st.subheader("Location comparison")
    table = st.data_editor(locations.drop(columns="source_and_conditions"), hide_index=True,
                           key="site_table").set_index("location")
    for key in SITE:
        table[key] = pd.to_numeric(table[key], errors="coerce").fillna(EXAMPLE[key])
        table.loc[location, key] = p[key]
    site_results = {n: run({**p, **{k: float(row[k]) for k in SITE}}) for n, row in table.iterrows()}
    site_npv = pd.Series({n: v["npv"] for n, v in site_results.items()})
    st.bar_chart(site_npv, color="#12897a")
    st.dataframe(pd.DataFrame({n: {"NPV": money(v["npv"]), "IRR": pct(v["irr"]), "TCI": money(v["tci"]),
                                   "MSP": money(v["msp"])} for n, v in site_results.items()}).T)
    st.caption("The selected location uses the Inputs tab. Empty cells use starting values: "
               "enter sourced data before ranking locations.")

if r["npv"] <= 0:
    verdict = "NOT RECOMMENDED: project NPV is not positive."
elif scenarios["Pessimistic"] <= 0:
    verdict = "CONDITIONAL: NPV is positive but negative in the pessimistic scenario."
else:
    verdict = "PROMISING: NPV stays positive in the pessimistic scenario. Proceed to a detailed study."

swing = (sensitivity.iloc[:, 1] - sensitivity.iloc[:, 0]).abs().sort_values(ascending=False)
risks = [f"Most influential factors: {swing.index[0]}, then {swing.index[1]}."]
if r["msp"] is not None:
    risks.append(f"Selling price {p['price']:,.0f} OMR/t; minimum selling price {r['msp']:,.0f} OMR/t.")
if r["breakeven_util"] is None:
    risks.append("Each tonne sold does not cover its variable cost.")
else:
    risks.append(f"Break-even utilization {r['breakeven_util']:.0%}; planned {p['utilization']:.0%}.")
risks.append("Results are only as reliable as the input data and their sources.")

with tabs[1]:
    st.subheader(f"{industry} · {location}")
    (st.error if r["npv"] <= 0 else st.info)(verdict)
    if unchanged:
        st.caption(f"{len(unchanged)} inputs are still the starting values.")
    values = list(indicators.items())
    for title, color, rows in [("Investment and operations", "#0f4c81", values[:4]),
                               ("Profit and price", "#15803d", values[4:7]),
                               ("Investment performance", "#7c3aed", values[7:12]),
                               ("Break-even", "#c2410c", values[12:])]:
        band(title, color)
        cards = "".join(f'<div class="card" style="border-top-color:{color}"><small>{k}</small>'
                        f'<b>{v}</b></div>' for k, v in rows)
        st.markdown(f'<div class="cards">{cards}</div>', unsafe_allow_html=True)
    flows = pd.DataFrame({"Annual": r["flows"]})
    flows["Cumulative"] = flows["Annual"].cumsum()
    left, right = st.columns(2)
    left.subheader("Annual cash flow (OMR)")
    left.bar_chart(flows["Annual"], color="#0f4c81")
    right.subheader("Cumulative cash flow (OMR)")
    right.line_chart(flows["Cumulative"], color="#12897a")
    st.dataframe(pd.DataFrame(r["rows"]).set_index("Year").drop(columns="Equity cash flow").round(0))
    st.markdown("**Risks and key factors**\n" + "\n".join(f"- {x}" for x in risks))

summary = (f"Industry: {industry}\nProduct: {product}\nLocation: {location}\nVerdict: {verdict}\n"
           + "\n".join(f"{k}: {v}" for k, v in indicators.items())
           + "\nSensitivity NPV:\n" + sensitivity.round(0).to_string()
           + "\nScenario NPV:\n" + scenarios.round(0).to_string()
           + "\nLocation NPV:\n" + site_npv.round(0).to_string()
           + "\nInputs:\n" + "\n".join(f"{labels[k]}: {v:g}" for k, v in p.items() if k in labels)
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
                              f"Multipliers: {f}\n\nNPV calculated by Python: {run(p, **f)['npv']:,.0f} OMR")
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
    st.subheader("Automated feasibility report")
    ai = st.session_state.get("ai")
    context = dict(industry=f"{industry} ({product})", location=location, recommendation=verdict,
                   indicators=indicators, flows=r["flows"], sensitivity=sensitivity,
                   scenarios=scenarios.to_dict(), locations=site_npv.to_dict(),
                   risks=risks + [f"Data sources stated by user: {sources or 'none given'}"],
                   ai_text=ai[1] if ai and ai[0] == summary else "",
                   data=[(labels[k], f"{v:.1%}" if k in PERCENT else f"{v:g}", "Starting example value" if k in unchanged
                          else "Entered / database value") for k, v in p.items() if k in labels])
    st.download_button("📄 Download report (Word)", outputs.report(context), "feasibility_report.docx")

with tabs[6]:
    st.subheader("Oman location database")
    st.dataframe(locations, hide_index=True)
    st.download_button("Download locations.csv to update it", locations.to_csv(index=False),
                       "locations.csv")
    st.caption("Sources checked December 2026. To update: edit the file and upload it to the repository.")
    st.markdown("""
**Method**
- Production = capacity × hours × utilization. TCI = fixed capital + working capital.
- Project NPV and IRR use cash flows before financing; interest affects net profit and ROI.
- MSP: price giving zero NPV. Break-even covers operating costs and depreciation.
- Only non-recoverable VAT is added to cost. Free zone incentives come from the location values.

**Limitations:** constant prices, no construction period or ramp-up, straight-line depreciation,
no salvage value, no tax-loss carry-forward, VAT cash timing ignored.
""")
