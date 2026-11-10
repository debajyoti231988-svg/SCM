# SCM

Extended Warranty Checker and the reusable WCM workshop review process.

## Quick start

Use Python 3.12 or a compatible Python 3 version. Run these commands from the repository root to install the dependencies and check the synthetic example.

~~~powershell
python -m pip install -r EW_Checker/requirements.txt
python EW_Checker/engine/run_claim.py --input EW_Checker/sample/service_history.csv --claim EW_Checker/sample/claim.json
~~~

Start the web app with python EW_Checker/webapp/server.py and open http://127.0.0.1:8800.

- [Checker documentation](EW_Checker/README.md)
- [WCM operating instructions](WCM/SKILL.md)
- [Technical review and workshop handoff](WCM/references/technical-case-controls.md)

The starter workbook contains example values. Verify all claim fields against the applicable source documents. Keep customer records, photos, private correspondence, dealer workbooks, original manuals and circulars, and generated reports in authorized local storage.
