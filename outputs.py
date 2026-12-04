"""Word report and Excel verification workbook."""
import io

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from docx import Document
from docx.shared import Inches
from openpyxl import Workbook
from openpyxl.styles import Font


def chart(draw):
    fig, ax = plt.subplots(figsize=(6, 3))
    draw(ax)
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, dpi=150)
    plt.close(fig)
    buf.seek(0)
    return buf


def table(doc, rows):
    t = doc.add_table(rows=0, cols=len(rows[0]), style="Light List Accent 1")
    for row in rows:
        for cell, value in zip(t.add_row().cells, row):
            cell.text = str(value)


def report(c):
    doc = Document()
    doc.add_heading("Preliminary Feasibility Assessment", 0)
    doc.add_paragraph(f"Industry: {c['industry']}. Location: {c['location']}.")
    doc.add_heading("Recommendation", 1)
    doc.add_paragraph(c["recommendation"])
    doc.add_heading("Economic indicators", 1)
    table(doc, list(c["indicators"].items()))
    doc.add_heading("Cumulative cash flow (OMR)", 1)
    total, cumulative = 0, []
    for v in c["flows"]:
        total += v
        cumulative.append(total)
    doc.add_picture(chart(lambda ax: (ax.plot(cumulative), ax.axhline(0, color="grey"),
                                      ax.set_xlabel("Year"))), width=Inches(5.5))
    doc.add_heading("Sensitivity: NPV (OMR)", 1)
    table(doc, [("Factor", "-20%", "+20%")] +
          [(i, f"{a:,.0f}", f"{b:,.0f}") for i, a, b in c["sensitivity"].itertuples()])
    for title, series in [("Scenario NPV (OMR)", c["scenarios"]),
                          ("Location NPV (OMR)", c["locations"])]:
        doc.add_heading(title, 1)
        table(doc, [(k, f"{v:,.0f}") for k, v in series.items()])
    doc.add_heading("Risks and uncertainties", 1)
    for risk in c["risks"]:
        doc.add_paragraph(risk, style="List Bullet")
    if c["ai_text"]:
        doc.add_heading("AI commentary (verify independently)", 1)
        doc.add_paragraph(c["ai_text"].replace("**", ""))
    doc.add_heading("Data used", 1)
    table(doc, [("Parameter", "Value", "Status")] + c["data"])
    doc.add_heading("Limitations", 1)
    doc.add_paragraph("Constant prices and output, no construction period, straight-line "
                      "depreciation without salvage value, no tax-loss carry-forward, VAT cash "
                      "timing ignored. Location data are partly assumed.")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def verification(p, app_values):
    """Excel recalculation of the main indicators with live formulas."""
    wb = Workbook()
    ins = wb.active
    ins.title = "Inputs"
    ref = {}
    for n, (k, v) in enumerate(p.items(), 1):
        ins.append([k, float(v)])
        ins.cell(n, 2).font = Font(color="0000FF")
        ref[k] = f"Inputs!$B${n}"
    calc = wb.create_sheet("Calculations")

    def row(key, formula):
        calc.append([key, "=" + formula.format(**ref)])
        ref[key] = f"Calculations!$B${calc.max_row}"

    row("production", "{capacity}*{hours}*MIN({utilization},1)/1000")
    row("base", "{equipment}+{installation}+{construction}+{infrastructure}+{site_infrastructure}")
    row("fci", "({base}+{equipment}*{customs_rate})*(1+{contingency})+{base}*{vat_rate}*(1-{vat_recovery})")
    row("wc", "{fci}*{wc_rate}")
    row("tci", "{fci}+{wc}")
    row("var_t", "{raw_material}+{elec_use}*{elec_tariff}+{gas_use}*{gas_price}+{water_use}*{water_tariff}+{other_utilities}+{logistics}")
    row("fixed", "{manpower}+{maintenance_rate}*{fci}+{land_area}*{land_rent}+{other_fixed}")
    row("opex", "{var_t}*{production}+{fixed}")
    row("revenue", "({price}+{byproduct})*(1-{sales_duty}*{local_sales_share})*{production}")
    row("dep", "{fci}/{life}")
    life = int(p["life"])
    cf = wb.create_sheet("Cash flows")
    cf.append(["Year", "Project cash flow"])
    cf.append([0, "=-" + ref["tci"]])
    for y in range(1, life + 1):
        f = ("={revenue}-{opex}-IF(A%d<={tax_holiday},0,MAX({revenue}-{opex}-{dep},0)*{tax_rate})" % (y + 2)).format(**ref)
        cf.append([y, f + ("+" + ref["wc"] if y == life else "")])
    last = life + 2
    check = wb.create_sheet("Check", 0)
    check.append(["Indicator", "Excel", "App", "Match?"])
    items = [("TCI", "=" + ref["tci"]), ("OPEX per year", "=" + ref["opex"]),
             ("Revenue per year", "=" + ref["revenue"]),
             ("Project NPV", f"='Cash flows'!B2+NPV({ref['discount_rate']},'Cash flows'!B3:B{last})"),
             ("Project IRR", f"=IFERROR(IRR('Cash flows'!B2:B{last}),\"N/A\")")]
    for n, (name, formula) in enumerate(items, 2):
        value = app_values[name]
        check.append([name, formula, "N/A" if value is None else value,
                      f'=IF(ISNUMBER(B{n}),IF(ABS(B{n}-C{n})<=MAX(0.0001,ABS(C{n})*0.0001),"YES","CHECK"),IF(B{n}=C{n},"YES","CHECK"))'])
        for col in (2, 3):
            check.cell(n, col).number_format = "0.00%" if "IRR" in name else "#,##0"
    for ws in wb:
        ws.column_dimensions["A"].width = 26
        ws.column_dimensions["B"].width = 20
        ws.column_dimensions["C"].width = 20
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
