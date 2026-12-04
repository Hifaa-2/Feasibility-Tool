# Oman Industrial Feasibility Tool

Run online with Streamlit Community Cloud (main file `app.py`), or locally:
`pip install -r requirements.txt` then `streamlit run app.py`.

1. Choose industry and location in the sidebar, then edit inputs.
2. Read results in the tabs. AI advisor needs a Gemini API key (never commit it).
3. Download the Word report and the Excel verification workbook from Reports.
4. Update data by editing `industries.csv` / `locations.csv`. Record source and status.

Many preset values are assumptions. Check the status column before using any result.
Developed with AI assistance (Claude); AI features use Google Gemini.
