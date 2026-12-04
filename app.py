"""Techno-economic feasibility tool - first version. Default values are DEMO values."""
import pandas as pd
import streamlit as st

CONTINGENCY, WC_RATE, MAINTENANCE = 0.10, 0.15, 0.03


def evaluate(p, price_f=1.0, raw_f=1.0, capex_f=1.0):
    production = p["capacity"] * p["hours"] * p["utilization"] / 1000
    fci = (p["equipment"] + p["installation"] + p["construction"]
           + p["infrastructure"]) * (1 + CONTINGENCY) * capex_f
    wc = fci * WC_RATE
    tci = fci + wc
    opex = ((p["raw_material"] * raw_f + p["utilities"] + p["logistics"]) * production
            + p["manpower"] + MAINTENANCE * fci + p["other_fixed"])
    revenue = p["price"] * price_f * production
    depreciation = fci / p["life"]
    tax = max(revenue - opex - depreciation, 0) * p["tax_rate"]
    cf = revenue - opex - tax
    flows = [-tci] + [cf] * p["life"]
    flows[-1] += wc

    def npv(rate):
        return sum(v / (1 + rate) ** t for t, v in enumerate(flows))

    irr = None
    if npv(0) > 0 and npv(1) < 0:
        low, high = 0.0, 1.0
        for _ in range(100):
            irr = (low + high) / 2
            low, high = (irr, high) if npv(irr) > 0 else (low, irr)

    return {"production": production, "tci": tci, "opex": opex,
            "revenue": revenue, "npv": npv(p["discount_rate"]), "irr": irr,
            "payback": tci / cf if cf > 0 else None, "flows": flows}


st.set_page_config(page_title="Feasibility Tool", layout="wide")
st.title("Techno-Economic Feasibility Tool")
st.warning("Default values are demo values, not real data.")

fields = [
    ("capacity", "Capacity (kg/h)", 500.0),
    ("hours", "Operating hours per year", 8000.0),
    ("utilization", "Utilization (0-1)", 0.85),
    ("equipment", "Equipment cost (OMR)", 1_000_000.0),
    ("installation", "Installation (OMR)", 300_000.0),
    ("construction", "Construction (OMR)", 400_000.0),
    ("infrastructure", "Infrastructure (OMR)", 200_000.0),
    ("raw_material", "Raw material (OMR/t product)", 250.0),
    ("utilities", "Utilities (OMR/t product)", 40.0),
    ("logistics", "Logistics (OMR/t product)", 20.0),
    ("manpower", "Manpower (OMR/year)", 250_000.0),
    ("other_fixed", "Other fixed costs (OMR/year)", 50_000.0),
    ("price", "Selling price (OMR/t)", 600.0),
    ("discount_rate", "Discount rate (0-1)", 0.10),
    ("tax_rate", "Tax rate (0-1)", 0.15),
]
st.sidebar.header("Inputs")
p = {key: st.sidebar.number_input(label, min_value=0.0, value=value)
     for key, label, value in fields}
p["life"] = int(st.sidebar.number_input("Plant life (years)", min_value=1, value=20))

r = evaluate(p)
c = st.columns(4)
c[0].metric("Production (t/year)", f"{r['production']:,.0f}")
c[1].metric("TCI (OMR)", f"{r['tci']:,.0f}")
c[2].metric("OPEX (OMR/year)", f"{r['opex']:,.0f}")
c[3].metric("Revenue (OMR/year)", f"{r['revenue']:,.0f}")
c = st.columns(3)
c[0].metric("NPV (OMR)", f"{r['npv']:,.0f}")
c[1].metric("IRR", "N/A" if r["irr"] is None else f"{r['irr']:.2%}")
c[2].metric("Payback (years)", "Never" if r["payback"] is None else f"{r['payback']:.2f}")

st.subheader("Cumulative cash flow (not discounted)")
st.line_chart(pd.Series(r["flows"]).cumsum())

st.subheader("Sensitivity: NPV (OMR)")
st.table(pd.DataFrame(
    {label: [f"{evaluate(p, **{key: f})['npv']:,.0f}" for f in (0.8, 1.0, 1.2)]
     for label, key in [("Selling price", "price_f"), ("Raw material", "raw_f"),
                        ("Capital cost", "capex_f")]},
    index=["-20%", "Base", "+20%"]))

st.subheader("Scenarios (demo assumptions)")
rows = []
for name, factors in [("Pessimistic", (0.90, 1.10, 1.15)),
                      ("Base", (1.0, 1.0, 1.0)),
                      ("Optimistic", (1.10, 0.90, 0.95))]:
    value = evaluate(p, *factors)["npv"]
    rows.append({"Scenario": name, "NPV (OMR)": f"{value:,.0f}",
                 "Decision": "Feasible" if value > 0 else "Not feasible"})
st.table(pd.DataFrame(rows).set_index("Scenario"))
