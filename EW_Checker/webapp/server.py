"""
EW Claim Service-History Checker — local web GUI for workshop staff.

Run:  python server.py  (serves http://127.0.0.1:8800)
"""
import os, sys, io, json, base64, tempfile, logging, socket
from datetime import date, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ENGINE = os.path.join(ROOT, "engine")
sys.path.insert(0, ENGINE)

from flask import Flask, request, jsonify
from checker import Checker
from parse_service_history import parse_input
from report import generate_report

logging.getLogger("pypdf").setLevel(logging.ERROR)
logging.getLogger("werkzeug").setLevel(logging.WARNING)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 40 * 1024 * 1024  # 40 MB uploads

def load_models():
    p = os.path.join(ROOT, "schedules", "schedules.json")
    with open(p, encoding="utf-8") as f:
        return json.load(f)["models"]

def parse_d(s):
    if not s:
        return None
    if isinstance(s, (date, datetime)):
        return s.date() if isinstance(s, datetime) else s
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d", "%d.%m.%Y"):
        try:
            return datetime.strptime(str(s).strip(), fmt).date()
        except ValueError:
            continue
    return None

def age_between(d0, d1):
    """Calendar-accurate age in months, then split into years+months."""
    if not d0 or not d1:
        return None
    if d1 < d0:
        d0, d1 = d1, d0
    months = (d1.year - d0.year) * 12 + (d1.month - d0.month)
    if d1.day < d0.day:
        months -= 1
    months = max(0, months)
    return {"months": months, "years": months // 12, "rem_months": months % 12}

@app.route("/")
def index():
    return HTML

@app.route("/api/models")
def models():
    m = load_models()
    return jsonify([{"key": k, "label": v.get("label", k), "fuel": v.get("fuel", [])} for k, v in m.items()])

@app.route("/api/check", methods=["POST"])
def check():
    data = request.get_json(force=True, silent=True) or {}
    claim = data.get("claim") or {}
    docs = data.get("docs") or []
    fobj = data.get("file") or {}

    history, parsed_docs = [], []
    fname = (fobj.get("name") or "").lower()
    if fobj.get("data"):
        try:
            raw = base64.b64decode(fobj["data"])
        except Exception as e:
            return jsonify({"error": "Could not decode uploaded file: %s" % e}), 400
        suffix = os.path.splitext(fname)[1] or ".pdf"
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
        tmp.write(raw); tmp.close()
        try:
            _, history, parsed_docs = parse_input(tmp.name)
        except Exception as e:
            return jsonify({"error": "Could not read %s: %s" % (fname or "file", e)}), 400
        finally:
            try:
                os.unlink(tmp.name)
            except OSError:
                pass
    if parsed_docs and not docs:
        docs = parsed_docs

    # normalise booleans sent as strings
    for k in ("vendor_involved", "vendor_repair", "shq_required", "major_service_missed", "scheduled_part_missed", "deviation_related"):
        v = claim.get(k)
        if isinstance(v, str):
            claim[k] = v.strip().lower() in ("1", "yes", "y", "true", "t", "x")

    try:
        result = Checker().run(claim, history, docs)
    except Exception as e:
        return jsonify({"error": "Checker error: %s" % e}), 500

    result["_history"] = history
    result["_docs"] = docs

    # age summary
    d_del = parse_d(claim.get("delivery_date"))
    d_clm = parse_d(claim.get("claim_date"))
    age = age_between(d_del, d_clm)
    ew_start = parse_d(claim.get("ew_start_date"))
    ew_end = parse_d(claim.get("ew_end_date"))
    window_ok = bool(ew_start and ew_end and d_clm and ew_start <= d_clm <= ew_end)
    result["age"] = {
        "delivery_date": str(d_del or ""),
        "claim_date": str(d_clm or ""),
        "vehicle_age_months": age["months"] if age else None,
        "vehicle_age_text": ("%d years %d months" % (age["years"], age["rem_months"])) if age else "",
        "ew_window": (str(ew_start), str(ew_end)),
        "within_ew_window": window_ok,
    }

    # build Excel report bytes
    xlsx_b64 = ""
    try:
        out = tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx"); out.close()
        generate_report(result, out.name)
        with open(out.name, "rb") as f:
            xlsx_b64 = base64.b64encode(f.read()).decode()
        os.unlink(out.name)
    except Exception as e:
        app.logger.warning("report gen failed: %s", e)

    return jsonify({"result": result, "xlsx_b64": xlsx_b64})

HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>EW Claim Service-History Checker</title>
<style>
:root{--ok:#1a7f37;--fail:#c62828;--rev:#b26a00;--miss:#616161;--na:#8a8a8a;--bg:#f4f6f8;--card:#fff;--line:#dde3e8}
*{box-sizing:border-box}
body{margin:0;font:14px/1.5 "Segoe UI",system-ui,Arial,sans-serif;background:var(--bg);color:#1c2733}
header{background:#14213d;color:#fff;padding:14px 22px;display:flex;align-items:center;gap:14px}
header h1{font-size:19px;margin:0;font-weight:600}
header .sub{font-size:12px;opacity:.75}
.wrap{max-width:1100px;margin:18px auto;padding:0 14px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:18px;margin-bottom:16px;box-shadow:0 1px 2px rgba(0,0,0,.04)}
.card h2{font-size:15px;margin:0 0 14px;padding-bottom:8px;border-bottom:1px solid var(--line)}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:12px}
.field{display:flex;flex-direction:column;gap:4px}
.field label{font-size:12px;color:#455a64;font-weight:600}
.field input,.field select{height:34px;border:1px solid #c8d1d8;border-radius:6px;padding:0 8px;font-size:14px;background:#fff}
.field input:focus,.field select:focus{outline:2px solid #2d6cdf33;border-color:#2d6cdf}
.flag{display:flex;align-items:center;gap:6px;margin-top:20px}
table.docs{width:100%;border-collapse:collapse;font-size:13px}
table.docs th,table.docs td{border:1px solid var(--line);padding:6px 8px;text-align:left}
table.docs th{background:#eef2f6}
table.docs select{width:110px;height:30px}
table.docs input{width:100%;height:30px;border:1px solid #c8d1d8;border-radius:5px;padding:0 6px}
.upload{border:2px dashed #b6c2cc;border-radius:10px;padding:20px;text-align:center;color:#546e7a;background:#fafbfc}
.upload input{display:block;margin:8px auto}
button.run{background:#14213d;color:#fff;border:0;border-radius:8px;padding:12px 26px;font-size:15px;font-weight:600;cursor:pointer}
button.run:hover{background:#1e3a66}
button.ghost{background:#eef2f6;border:1px solid #c8d1d8;border-radius:6px;padding:5px 10px;cursor:pointer;font-size:12px}
#out{margin-top:16px}
.banner{display:none;padding:14px 16px;border-radius:8px;font-size:15px;font-weight:600;margin-bottom:14px;white-space:pre-line}
.banner.ok{background:#e6f4ea;color:var(--ok);border:1px solid #a5d6b0}
.banner.fail{background:#fdecea;color:var(--fail);border:1px solid #f5b7b1}
.banner.rev{background:#fff4e0;color:var(--rev);border:1px solid #f2d49b}
table.res{width:100%;border-collapse:collapse;font-size:13px;background:#fff}
table.res th,table.res td{border:1px solid var(--line);padding:7px 9px;text-align:left;vertical-align:top}
table.res th{background:#eef2f6;position:sticky;top:0}
td.v{font-weight:700;white-space:nowrap;text-align:center}
td.PASS{color:var(--ok)}td.FAIL{color:var(--fail)}td.REVIEW{color:var(--rev)}td.MISSING{color:var(--miss)}td.N_A{color:var(--na)}
.age{margin-top:12px;font-size:13px;color:#37474f;background:#f6f8fa;border-radius:6px;padding:10px 12px}
.age b{color:#14213d}
.err{color:var(--fail);font-weight:600;margin-top:10px}
.muted{color:#78909c;font-size:12px}
.issues{display:flex;flex-direction:column;gap:2px;margin-bottom:14px}
.igroup h3{font-size:12px;color:#14213d;margin:12px 0 5px;text-transform:uppercase;letter-spacing:.05em;border-bottom:1px solid var(--line);padding-bottom:3px}
.icard{display:flex;gap:10px;align-items:flex-start;border-left:4px solid #ccc;background:#fafbfc;border-radius:6px;padding:8px 10px;margin-bottom:5px}
.icard.FAIL{border-left-color:var(--fail)}.icard.REVIEW{border-left-color:var(--rev)}.icard.MISSING{border-left-color:var(--miss)}.icard.PASS{border-left-color:var(--ok)}
.icard .id{font-weight:700;color:#14213d;min-width:36px;font-size:12px;padding-top:1px}
.icard .why{font-size:13px;color:#37474f}
.icard .why small{color:#78909c;font-size:12px}
.hist{margin-top:8px;border:1px solid var(--line);border-radius:6px;overflow:auto;max-height:230px}
.hist table{width:100%;border-collapse:collapse;font-size:12px}
.hist th,.hist td{border-bottom:1px solid var(--line);padding:5px 8px;text-align:left;white-space:nowrap}
.hist th{background:#f6f8fa;position:sticky;top:0}
.warn{background:#fff8e1;border:1px solid #f2d49b;color:#7a5c00;border-radius:6px;padding:10px 12px;margin:10px 0;font-size:13px}
</style>
</head>
<body>
<header><div><h1>EW Claim Service-History Checker</h1><div class="sub">SU978DZ Annexures A/B/C/D &middot; per-model owner-manual schedules</div></div></header>
<div class="wrap">

  <div class="card">
    <h2>1 &middot; Vehicle &amp; claim details</h2>
    <div class="grid">
      <div class="field"><label>Model</label><select id="model"><option>loading…</option></select></div>
      <div class="field"><label>Fuel type</label><select id="fuel"><option value="petrol">petrol</option><option value="diesel">diesel</option><option value="cng">cng</option><option value="ev">ev</option></select></div>
      <div class="field"><label>Registration no.</label><input id="reg_no" placeholder="MH01AB1234"></div>
      <div class="field"><label>VIN (17 chars)</label><input id="vin" maxlength="17" placeholder="MAT…" style="text-transform:uppercase"><div id="vinHint" class="muted" style="margin-top:2px"></div></div>
      <div class="field"><label>Dealer name</label><input id="dealer_name" placeholder="Workshop name"></div>
      <div class="field"><label>Delivery / sale date</label><input id="delivery_date" type="date"></div>
      <div class="field"><label>OEM warranty (years)</label><input id="oem_years" type="number" value="3" min="0"></div>
      <div class="field"><label>EW tenure (years)</label><input id="ew_years" type="number" value="2" min="1"></div>
      <div class="field"><label>EW start date</label><input id="ew_start_date" type="date"></div>
      <div class="field"><label>EW end date</label><input id="ew_end_date" type="date"></div>
      <div class="field"><label>EW km cap</label><input id="ew_km_cap" type="number" value="125000"></div>
      <div class="field"><label>Claim date</label><input id="claim_date" type="date"></div>
      <div class="field"><label>Odometer at claim (km)</label><input id="claim_odometer_km" type="number"></div>
      <div class="field"><label>Failed component</label><input id="failed_component" placeholder="e.g. Turbocharger"></div>
      <div class="field"><label>Failure category</label><select id="failure_category"><option value="technical">technical</option><option value="complex">complex</option><option value="simple">simple</option></select></div>
      <div class="field"><label>Failure type</label><select id="failure_type"><option value="mechanical">mechanical</option><option value="noise">noise</option><option value="leakage">leakage</option><option value="electrical">electrical</option><option value="other">other</option></select></div>
      <div class="field"><label>Claim amount (INR)</label><input id="claim_amount" type="number" value="5000"></div>
      <div class="field"><label>Recommender</label><select id="recommender"><option>Warranty Claim Manager</option><option>Service Manager/GM</option></select></div>
    </div>
    <div class="grid" style="margin-top:12px">
      <div class="field"><label>Recommender justification (deviations)</label><input id="recommender_justification" placeholder="optional"></div>
      <div class="field"><label>Deviation item (C1/C2/C3)</label><input id="deviation_item" placeholder="optional"></div>
      <div class="field"><label>Deviation Δ days</label><input id="deviation_delta_days" type="number" placeholder="optional"></div>
      <div class="field"><label>Deviation Δ km</label><input id="deviation_delta_km" type="number" placeholder="optional"></div>
    </div>
    <div class="flag">
      <label><input type="checkbox" id="vendor_involved"> external vendor involved</label>
      <label><input type="checkbox" id="vendor_repair"> vendor performed repair</label>
      <label><input type="checkbox" id="deviation_related"> deviation related to failed part</label>
    </div>
    <div class="muted" style="margin-top:6px">EW start/end auto-fill from delivery date + OEM + EW years. Click <button class="ghost" type="button" id="autodates">Auto-calc EW dates</button> — or type the dates from CRMDMS.</div>
  </div>

  <div class="card">
    <h2>2 &middot; Mandatory documents (Annexure A)</h2>
    <table class="docs" id="docsTable">
      <thead><tr><th>Doc</th><th>Status</th><th>Note</th></tr></thead>
      <tbody></tbody>
    </table>
  </div>

  <div class="card">
    <h2>3 &middot; Service history</h2>
    <div class="upload">
      <div>Attach service-history file</div>
      <div class="muted">PDF (auto-read, best-effort) &middot; CSV &middot; Excel — or download the <a href="/static/template" id="tpl">blank Excel template</a></div>
      <input type="file" id="file" accept=".pdf,.csv,.xlsx,.xlsm"><div id="fileName" style="margin-top:8px;font-weight:600;color:#14213d"></div>
    </div>
  </div>

  <button class="run" id="run">Check claim</button>
  <div id="out"></div>
</div>

<script>
const DOC_DEFAULTS = [
 ["A1","present","DIR — nature of defect & cause of failure"],
 ["A2","present","GPS photos front/rear ~5m + reg plate"],
 ["A3","present","GPS photos chassis + odometer"],
 ["A4","present","GPS photo failed part + batch code"],
 ["A5","present","Video (noise/leakage)"],
 ["A6","present","Complete service history, deviations highlighted"],
 ["A7","present","THD report (technical/complex)"],
 ["A8","present","Estimate with part nos + job codes"],
 ["A9","n_a","Vendor inspection report + quotation"],
 ["A10","n_a","Vendor GST invoice"],
 ["A11","present","Scrap + GPS images of scrapped parts"],
];
function buildDocs(){
  const tb = document.querySelector("#docsTable tbody");
  DOC_DEFAULTS.forEach(d=>{
    const tr=document.createElement("tr");
    tr.innerHTML = `<td>${d[0]}</td><td><select><option value="present">present</option><option value="absent">absent</option><option value="n_a">n/a</option></select></td><td><input value="${d[2]}"></td>`;
    tr.querySelector("select").value = d[1];
    tb.appendChild(tr);
  });
}
async function loadModels(){
  const r = await fetch("/api/models"); const ms = await r.json();
  const sel = document.getElementById("model"); sel.innerHTML="";
  ms.forEach(m=>{const o=document.createElement("option");o.value=m.key;o.textContent=m.label;sel.appendChild(o);});
  if(ms.length){ sel.value=ms[0].key; applyFuel(); }
}
function applyFuel(){
  // simple: leave fuel dropdown manual; pre-pick ev if model label contains EV
  const lbl = document.getElementById("model").selectedOptions[0].textContent.toLowerCase();
  if(lbl.includes("ev")) document.getElementById("fuel").value="ev";
}
document.getElementById("model").addEventListener("change", applyFuel);
document.getElementById("vin").addEventListener("input", function(){
  const v=this.value.toUpperCase().replace(/[^A-Z0-9]/g,"");
  this.value=v;
  const hint=document.getElementById("vinHint");
  if(v.length>=3){
    const wmi=v.slice(0,3); const my=v[9]||"";
    hint.textContent=`WMI ${wmi}${wmi==="MAT"?" (Tata passenger)":""}${my?` · model-year code ${my}`:""}`;
  } else { hint.textContent=""; }
});
document.getElementById("file").addEventListener("change", function(){
  const f=this.files[0];
  document.getElementById("fileName").textContent = f ? ("Selected: "+f.name+" ("+Math.round(f.size/1024)+" KB) — click Check claim to use it") : "";
});
document.getElementById("autodates").addEventListener("click", ()=>{
  const d = document.getElementById("delivery_date").value;
  const oy = parseInt(document.getElementById("oem_years").value||"0",10);
  const ey = parseInt(document.getElementById("ew_years").value||"0",10);
  if(!d){alert("Enter delivery date first");return;}
  const addY=(s,y)=>{const dt=new Date(s);dt.setFullYear(dt.getFullYear()+y);return dt.toISOString().slice(0,10);};
  document.getElementById("ew_start_date").value=addY(d,oy);
  document.getElementById("ew_end_date").value=addY(d,oy+ey);
});
document.getElementById("run").addEventListener("click", async ()=>{
  const g=id=>document.getElementById(id).value;
  const claim={
    model:g("model"),fuel_type:g("fuel"),reg_no:g("reg_no"),vin:g("vin").toUpperCase(),dealer_name:g("dealer_name"),
    delivery_date:g("delivery_date"),ew_start_date:g("ew_start_date"),ew_end_date:g("ew_end_date"),
    ew_km_cap:g("ew_km_cap"),claim_date:g("claim_date"),claim_odometer_km:g("claim_odometer_km"),
    failed_component:g("failed_component"),failure_category:g("failure_category"),failure_type:g("failure_type"),
    claim_amount:g("claim_amount"),recommender:g("recommender"),
    recommender_justification:g("recommender_justification"),
    deviation_item:g("deviation_item"),deviation_delta_days:g("deviation_delta_days"),deviation_delta_km:g("deviation_delta_km"),
    vendor_involved:document.getElementById("vendor_involved").checked,
    vendor_repair:document.getElementById("vendor_repair").checked,
    deviation_related:document.getElementById("deviation_related").checked,
  };
  const docs=[];
  document.querySelectorAll("#docsTable tbody tr").forEach(tr=>{
    const t=tr.querySelectorAll("td");
    docs.push({doc_id:t[0].textContent,status:t[1].querySelector("select").value,note:t[2].querySelector("input").value});
  });
  let file={};
  const f=document.getElementById("file").files[0];
  if(f){
    const buf=await f.arrayBuffer();
    const b=new Uint8Array(buf);let s="";
    for(let i=0;i<b.length;i+=0x8000){s+=String.fromCharCode(...b.subarray(i,i+0x8000));}
    file={name:f.name,data:btoa(s)};
  }
  const out=document.getElementById("out");
  out.innerHTML='<div class="muted">Checking…</div>';
  try{
    const r=await fetch("/api/check",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({claim,docs,file})});
    const j=await r.json();
    if(j.error){out.innerHTML=`<div class="err">${j.error}</div>`;return;}
    render(j);
  }catch(e){out.innerHTML=`<div class="err">${e}</div>`;}
});
function render(j){
  const out=document.getElementById("out");
  const res=j.result, ov=res.overall||{}, age=res.age||{};
  let cls="rev";
  if(ov.status.startsWith("COVERED"))cls="ok";
  else if(ov.status.startsWith("NOT")||ov.status.startsWith("HOLD"))cls="fail";
  else if(ov.status.startsWith("SHQ")||ov.status.startsWith("REFER"))cls="rev";
  let html=`<div class="banner ${cls}" style="display:block"><span style="font-size:22px;display:block;letter-spacing:.02em">${ov.status}</span><span style="display:block;margin-top:5px;font-weight:500">${ov.headline||""}</span></div>`;
  const devs=res.deviations||[];
  if(devs.length){
    html+=`<div class="igroup"><h3 style="font-size:14px;color:#b26a00">Service-history deviations — ${devs.length} found</h3>`;
    devs.forEach(d=>{
      const over=[];
      if(d.km_over>0)over.push(`+${Math.round(d.km_over)} km`);
      if(d.days_over>0)over.push(`+${Math.round(d.days_over)} d`);
      const bandCls=(d.band==="SHQ")?"FAIL":"REVIEW";
      const bandTxt=(d.band==="SHQ")?"SHQ approval (C2)":"matrix approval (C3)";
      html+=`<div class="icard ${bandCls}"><span class="id">${d.band}</span><span class="why">${d.type}: ${d.from} → ${d.to}<br><small>${over.join(" & ")||"on time"} over ${d.interval} → ${bandTxt}</small></span></div>`;
    });
    html+=`</div>`;
  }
  if(age.vehicle_age_text){
    html+=`<div class="age">Vehicle age at claim: <b>${age.vehicle_age_text}</b> (${age.vehicle_age_months} months) &nbsp;&middot;&nbsp; EW window <b>${age.ew_window[0]} → ${age.ew_window[1]}</b> ${age.within_ew_window?"<b style='color:var(--ok)'>✓ in window</b>":"<b style='color:var(--fail)'>✗ outside</b>"}</div>`;
  }
  const hist=res._history||[];
  if(hist.length){
    const rows=hist.map(h=>`<tr><td>${h.service_date||""}</td><td>${h.odometer_km||""}</td><td>${h.oil_change?"✓":""}</td><td>${(h.items_replaced||h.operations_performed||"").replace(/</g,"&lt;")}</td></tr>`).join("");
    html+=`<div class="muted" style="margin-top:12px">Service records read from your file: <b>${hist.length}</b></div><div class="hist"><table><thead><tr><th>Date</th><th>Km</th><th>Oil</th><th>Work / parts</th></tr></thead><tbody>${rows}</tbody></table></div>`;
  } else {
    html+=`<div class="warn">⚠ Could not auto-read service records from the attached file. If it is a scanned/image PDF, upload a <b>CSV or Excel</b> service history instead (see the blank template).</div>`;
  }
  const issues=ov.issues||[];
  if(issues.length){
    const groups={};
    issues.forEach(x=>{(groups[x.category]=groups[x.category]||[]).push(x);});
    html+=`<div class="issues">`;
    for(const cat of Object.keys(groups)){
      html+=`<div class="igroup"><h3>${cat}</h3>`;
      groups[cat].forEach(x=>{
        html+=`<div class="icard ${x.verdict}"><span class="id">${x.id}</span><span class="why">${x.check}<br><small>${x.reason.replace(/</g,"&lt;")}</small></span></div>`;
      });
      html+=`</div>`;
    }
    html+=`</div>`;
  }
  html+=`<table class="res"><thead><tr><th>Id</th><th>Section</th><th>Check</th><th>Verdict</th><th>Reason</th></tr></thead><tbody>`;
  (res.results||[]).forEach(x=>{
    html+=`<tr><td>${x.id}</td><td>${x.section}</td><td>${x.check}</td><td class="v ${x.verdict}">${x.verdict}</td><td>${x.reason.replace(/</g,"&lt;")}</td></tr>`;
  });
  html+="</tbody></table>";
  if(j.xlsx_b64){html+=`<div style="margin-top:12px"><button class="ghost" onclick="dl(this)">Download Excel report</button></div>`;}
  out.innerHTML=html;
  if(j.xlsx_b64){out._b64=j.xlsx_b64;}
}
function dl(btn){
  const b=document.getElementById("out")._b64; if(!b)return;
  const bin=atob(b),u=new Uint8Array(bin.length);
  for(let i=0;i<bin.length;i++)u[i]=bin.charCodeAt(i);
  const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([u],{type:"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}));a.download="claim_report.xlsx";a.click();
}
buildDocs();loadModels();
</script>
</body>
</html>"""

@app.route("/static/template")
def template_download():
    p = os.path.join(ROOT, "templates", "claim_template.xlsx")
    if not os.path.exists(p):
        # regenerate if missing
        import subprocess
        subprocess.run([sys.executable, os.path.join(ENGINE, "make_template.py")], check=False)
    from flask import send_file
    return send_file(p, as_attachment=True, download_name="claim_template.xlsx")

def lan_ips():
    ips = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        if ip and not ip.startswith("127."): ips.append(ip)
        s.close()
    except Exception:
        pass
    try:
        hn = socket.gethostbyname(socket.gethostname())
        if hn and not hn.startswith("127.") and hn not in ips: ips.append(hn)
    except Exception:
        pass
    return ips

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8800"))
    print("EW Claim Checker running:")
    print("  Local: http://127.0.0.1:%d" % port)
    for ip in lan_ips():
        print("  LAN:   http://%s:%d   (use this from other computers)" % (ip, port))
    app.run(host="0.0.0.0", port=port, debug=False, threaded=True)
