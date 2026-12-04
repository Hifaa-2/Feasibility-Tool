"""Calculation engine. All numbers are computed here; the AI never calculates."""


def solve(f, low, high):
    """Bisection root of f between low and high; None if there is no sign change."""
    f_low = f(low)
    if f_low * f(high) > 0:
        return None
    for _ in range(100):
        mid = (low + high) / 2
        if (f(mid) > 0) == (f_low > 0):
            low = mid
        else:
            high = mid
    return (low + high) / 2


def npv(rate, flows):
    return sum(v / (1 + rate) ** t for t, v in enumerate(flows))


def payback(flows, rate=0.0):
    total = flows[0]
    for t, v in enumerate(flows[1:], 1):
        value = v / (1 + rate) ** t
        if total + value >= 0 > total:
            return t - 1 + (-total / value)
        total += value
    return None


def core(p, price_f=1.0, raw_f=1.0, capex_f=1.0, fixed_f=1.0, util_f=1.0, energy_f=1.0):
    production = p["capacity"] * p["hours"] * min(p["utilization"] * util_f, 1.0) / 1000
    direct = (p["equipment"] * (1 + p["customs_rate"]) + p["installation"]
              + p["construction"] + p["infrastructure"] + p["site_infrastructure"])
    base = (p["equipment"] + p["installation"] + p["construction"]
            + p["infrastructure"] + p["site_infrastructure"])
    vat_cost = base * p["vat_rate"] * (1 - p["vat_recovery"])
    fci = (direct * (1 + p["contingency"]) + vat_cost) * capex_f
    wc = fci * p["wc_rate"]
    tci = fci + wc

    var_per_t = (p["raw_material"] * raw_f
                 + (p["elec_use"] * p["elec_tariff"]
                    + p["gas_use"] * p["gas_price"]) * energy_f
                 + p["water_use"] * p["water_tariff"]
                 + p["other_utilities"] + p["logistics"])
    variable = var_per_t * production
    fixed = (p["manpower"] + p["maintenance_rate"] * fci
             + p["land_area"] * p["land_rent"] + p["other_fixed"]) * fixed_f
    opex = variable + fixed
    # Customs duty borne on the share of sales entering the GCC market
    duty = p["sales_duty"] * p["local_sales_share"]
    revenue_per_t = (p["price"] * price_f + p["byproduct"]) * (1 - duty)
    revenue = revenue_per_t * production

    life = int(p["life"])
    dep = fci / life
    ebitda = revenue - opex

    def tax_on(profit, year):
        return 0.0 if year <= p["tax_holiday"] else max(profit, 0) * p["tax_rate"]

    # Project cash flows (before financing): used for NPV, IRR, payback, MSP
    flows = [-tci] + [ebitda - tax_on(ebitda - dep, y) for y in range(1, life + 1)]
    flows[-1] += wc

    # Financing view: equal annual loan instalments
    loan = tci * p["debt_share"]
    n = max(1, min(int(p["loan_years"]), life))
    i = p["interest"]
    instalment = loan / n if i == 0 else loan * i / (1 - (1 + i) ** -n)
    balance, rows = loan, []
    equity_flows = [-(tci - loan)]
    for year in range(1, life + 1):
        interest = balance * i if year <= n else 0.0
        principal = instalment - interest if year <= n else 0.0
        balance -= principal
        tax = tax_on(ebitda - dep - interest, year)
        profit = ebitda - dep - interest - tax
        equity_cf = profit + dep - principal + (wc if year == life else 0)
        equity_flows.append(equity_cf)
        rows.append({"Year": year, "Revenue": revenue, "OPEX": opex,
                     "Depreciation": dep, "Interest": interest, "Tax": tax,
                     "Net profit": profit, "Project cash flow": flows[year],
                     "Equity cash flow": equity_cf})

    return {"production": production, "fci": fci, "wc": wc, "tci": tci,
            "fixed": fixed, "variable": variable, "opex": opex,
            "revenue": revenue, "var_per_t": var_per_t,
            "revenue_per_t": revenue_per_t, "dep": dep, "flows": flows,
            "equity_flows": equity_flows, "rows": rows,
            "npv": npv(p["discount_rate"], flows)}


def evaluate(p, **factors):
    r = core(p, **factors)
    rows = r["rows"]
    r["irr"] = solve(lambda x: npv(x, r["flows"]), -0.9, 2.0)
    r["equity_npv"] = npv(p["cost_of_equity"], r["equity_flows"])
    r["net_profit"] = rows[0]["Net profit"]
    r["roi"] = (sum(x["Net profit"] for x in rows) / len(rows) / r["tci"]
                if r["tci"] else None)
    r["payback"] = payback(r["flows"])
    r["disc_payback"] = payback(r["flows"], p["discount_rate"])
    q = r["production"]
    r["unit_cost"] = (r["opex"] + r["dep"]) / q if q else None
    margin = r["revenue_per_t"] - r["var_per_t"]
    capacity_t = p["capacity"] * p["hours"] / 1000
    r["breakeven_t"] = (r["fixed"] + r["dep"]) / margin if margin > 0 else None
    r["breakeven_util"] = (r["breakeven_t"] / capacity_t
                           if r["breakeven_t"] is not None and capacity_t else None)
    r["msp"] = solve(lambda price: core({**p, "price": price},
                                        **{**factors, "price_f": 1.0})["npv"],
                     0.0, 1e6) if q else None
    return r
