#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
====================================================================================
 EW CLAIM SERVICE-HISTORY CHECKER  —  single-file app (Tata Motors EW / SU978DZ)
====================================================================================
What it does:
  • Decodes the VIN (WMI, model year, check digit).
  • Parses a service-history PDF (Tata CRM "Service History" export) / CSV / Excel.
  • Checks every SU978DZ point (A documents, B eligibility, C deviations, D audit,
    M approval matrix) and PINPOINTS service-history DEVIATIONS with the exact
    over-run (km/days) and routing band (MATRIX = C3, SHQ = C2).
  • Produces a verdict + an Excel report + a local web GUI.

Run:
  python ew_checker_app.py                  → web GUI  http://127.0.0.1:8800
  python ew_checker_app.py --cli --input <file> --claim <claim.json>

Dependencies:  pip install flask pypdf openpyxl
====================================================================================
"""
import os, sys, re, io, json, csv, base64, tempfile, logging, calendar, socket
from datetime import date, datetime

# =========================================================== CONSTANTS
OIL_KM_LIMIT = 1000          # oil-change deviation allowance (km)
OIL_DAYS_LIMIT = 30          # oil-change deviation allowance (days)
OIL_KM_UPPER = 3000          # SHQ threshold (km)
OIL_DAYS_UPPER = 90          # SHQ threshold (days)
MAX_DEVIATION_INSTANCES = 2  # C4: max deviations in EW validity
SERVICE_TOL_KM = 2000        # service-gap detection tolerance (km)
SERVICE_TOL_DAYS = 61        # service-gap detection tolerance (days)

# =========================================================== RULES (SU978DZ + EW T&C)
RULES = [
 {"id":"A1","section":"A. Mandatory Documents for EW Pre-Approval","check":"Detailed DIR covering Nature of Defect and Cause of Failure","type":"document"},
 {"id":"A2","section":"A. Mandatory Documents for EW Pre-Approval","check":"GPS-enabled photographs — front & rear of vehicle ~5 m incl. registration plate","type":"document"},
 {"id":"A3","section":"A. Mandatory Documents for EW Pre-Approval","check":"GPS-enabled photograph of chassis imprint and odometer reading","type":"document"},
 {"id":"A4","section":"A. Mandatory Documents for EW Pre-Approval","check":"Failed part photo highlighting affected area + batch code","type":"document"},
 {"id":"A5","section":"A. Mandatory Documents for EW Pre-Approval","check":"Video evidence wherever applicable (noise, leakage, etc.)","type":"document"},
 {"id":"A6","section":"A. Mandatory Documents for EW Pre-Approval","check":"Complete Service History with deviations clearly highlighted","type":"document"},
 {"id":"A7","section":"A. Mandatory Documents for EW Pre-Approval","check":"THD report (mandatory for technical issues and complex failures)","type":"document"},
 {"id":"A8","section":"A. Mandatory Documents for EW Pre-Approval","check":"Detailed estimate with separate Part Number/Description and Job Code/Description","type":"document"},
 {"id":"A9","section":"A. Mandatory Documents for EW Pre-Approval","check":"Vendor inspection report and repair quotation wherever applicable","type":"document"},
 {"id":"A10","section":"A. Mandatory Documents for EW Pre-Approval","check":"Vendor GST Invoice in case of repair","type":"document"},
 {"id":"A11","section":"A. Mandatory Documents for EW Pre-Approval","check":"Scrapping of replaced parts + GPS images of scrapped parts uploaded","type":"document"},
 {"id":"B1","section":"B. EW Claim Eligibility & Pre-Approval Conditions","check":"Vehicle within EW coverage period (age & km) and failure covered under EW T&C","type":"eligibility"},
 {"id":"B2","section":"B. EW Claim Eligibility & Pre-Approval Conditions","check":"All scheduled services carried out at a Tata Motors Authorized Workshop per schedule","type":"eligibility"},
 {"id":"B3","section":"B. EW Claim Eligibility & Pre-Approval Conditions","check":"Oil change service deviation ≤ 1 month or 1,000 km from defined interval","type":"eligibility"},
 {"id":"B4","section":"B. EW Claim Eligibility & Pre-Approval Conditions","check":"Scheduled replacement of filters/fluids/lubricants/coolants/oils/timing belts/kits/FEAD kits/other maintenance items","type":"eligibility"},
 {"id":"B5","section":"B. EW Claim Eligibility & Pre-Approval Conditions","check":"Any service/maintenance deviation clearly recorded & justified by the Recommender","type":"eligibility"},
 {"id":"C1","section":"C. Deviation Approval Guidelines","check":"Deviation with no direct bearing on the failed component — case-to-case per EW Approval Matrix","type":"deviation"},
 {"id":"C2","section":"C. Deviation Approval Guidelines","check":"Missed/delayed replacement directly related to failure, deviation > 3 months or 3,000 km (whichever higher) => mandatory SHQ approval","type":"deviation"},
 {"id":"C3","section":"C. Deviation Approval Guidelines","check":"Service interval deviation between 1mo/1,000km and 3mo/3,000km — per applicable approval authority & matrix","type":"deviation"},
 {"id":"C4","section":"C. Deviation Approval Guidelines","check":"Maximum service interval deviations ≤ 2 instances during EW validity period","type":"deviation"},
 {"id":"D1","section":"D. Claim Audit & Compliance","check":"All EW claims supported by complete, accurate and authentic documentation","type":"audit"},
 {"id":"D2","section":"D. Claim Audit & Compliance","check":"Mismatch / missing document / discrepancy / misrepresentation / malpractice => debit action","type":"audit"},
 {"id":"D3","section":"D. Claim Audit & Compliance","check":"Dealer maintains & produces all supporting documents incl. scrap report","type":"audit"},
 {"id":"M1","section":"Revised EW Claim Approval Matrix","check":"Approver assigned per claim amount & deviation (SHQ triggers)","type":"approval"},
 {"id":"V1","section":"V. Vehicle Identification (VIN)","check":"VIN present, valid 17-char format and check digit","type":"identity"},
 {"id":"V2","section":"V. Vehicle Identification (VIN)","check":"VIN decodes consistently with the claim (manufacturer, model year, model)","type":"identity"},
]
RULES_BY_ID = {r["id"]: r for r in RULES}

# =========================================================== SCHEDULES (owner manuals)
SCHEDULES = {
 "nexon_ice_2022": {"label":"Nexon (ICE — Petrol & Diesel)","manual":"nexon-owner-manual-2022.pdf","fuel":["petrol","diesel"],
  "service_interval":{"km":7500,"months":6},"oil_change":{"km":15000,"months":12},
  "free_services":[{"label":"1st free","km_min":1000,"km_max":2000,"months":2},{"label":"2nd free","km_min":7000,"km_max":8000,"months":6},{"label":"3rd free","km_min":14500,"km_max":15500,"months":12}],
  "replacements":[{"item":"Engine oil & oil filter","km":15000,"months":12},{"item":"Air filter element","km":45000,"months":36},{"item":"Fuel filter (diesel)","km":None,"months":24,"fuel":["diesel"]},{"item":"Coolant","km":60000,"months":36},{"item":"Brake fluid","km":45000,"months":24},{"item":"Transaxle oil","km":75000,"months":60},{"item":"Timing drive kit (belt/tensioner/idler)","km":150000,"months":60},{"item":"Spark plugs (petrol)","km":30000,"months":24,"fuel":["petrol"]},{"item":"Gasoline fuel filter","km":75000,"months":72,"fuel":["petrol"]},{"item":"AC/pollen filter","km":15000,"months":12}]},
 "altroz_ice": {"label":"Altroz (ICE)","manual":"altroz-bsvi-rev-08-03-05-2024.pdf","fuel":["petrol","diesel"],
  "service_interval":{"km":7500,"months":6},"oil_change":{"km":15000,"months":12},
  "free_services":[{"label":"1st free","km_min":1000,"km_max":2000,"months":2},{"label":"2nd free","km_min":7000,"km_max":8000,"months":6},{"label":"3rd free","km_min":14500,"km_max":15500,"months":12}],
  "replacements":[{"item":"Engine oil & oil filter","km":15000,"months":12},{"item":"Air filter element (diesel)","km":30000,"months":24,"fuel":["diesel"]},{"item":"Air filter element (petrol)","km":45000,"months":36,"fuel":["petrol"]},{"item":"Fuel filter (diesel)","km":45000,"months":24,"fuel":["diesel"]},{"item":"Gasoline fuel filter","km":75000,"months":72,"fuel":["petrol"]},{"item":"Coolant","km":60000,"months":36},{"item":"Brake fluid","km":45000,"months":24},{"item":"Transaxle oil","km":75000,"months":60},{"item":"Timing drive kit (belt/tensioner/idler)","km":150000,"months":60,"fuel":["diesel"]},{"item":"Spark plugs (petrol - N.A.)","km":45000,"months":36,"fuel":["petrol"]},{"item":"Spark plugs (petrol - Turbo)","km":30000,"months":24,"fuel":["petrol"]},{"item":"AC/pollen filter","km":15000,"months":12},{"item":"DCT oil","km":120000,"months":96}]},
 "tiago_ice": {"label":"Tiago (ICE — Petrol)","manual":"owners-manual-tiago-bs6-2026.pdf","fuel":["petrol"],
  "service_interval":{"km":10000,"months":12},"oil_change":{"km":10000,"months":12},
  "free_services":[{"label":"1st free","km_min":1000,"km_max":2000,"months":2},{"label":"2nd free","km_min":4500,"km_max":5500,"months":6},{"label":"3rd free","km_min":9500,"km_max":10500,"months":12}],
  "replacements":[{"item":"Engine oil & oil filter","km":10000,"months":12},{"item":"Air filter element","km":50000,"months":36},{"item":"Gasoline fuel filter","km":80000,"months":72,"fuel":["petrol"]},{"item":"Spark plugs (petrol)","km":40000,"months":36,"fuel":["petrol"]},{"item":"Coolant","km":60000,"months":36},{"item":"Brake fluid","km":40000,"months":24},{"item":"Transaxle oil","km":80000,"months":60}]},
 "harrier_ice_diesel": {"label":"Harrier (Diesel)","manual":"harrier-bs6-owners-manual-april-2026.pdf","fuel":["diesel"],
  "service_interval":{"km":7500,"months":6},"oil_change":{"km":15000,"months":12},
  "free_services":[{"label":"1st free","km_min":1500,"km_max":1500,"months":2}],
  "replacements":[{"item":"Engine oil & oil filter","km":15000,"months":12},{"item":"Fuel filter cartridge","km":15000,"months":12},{"item":"Air filter element","km":30000,"months":36},{"item":"Engine coolant","km":60000,"months":36},{"item":"Brake/clutch fluid","km":45000,"months":24},{"item":"Timing drive kit","km":150000,"months":60},{"item":"FEAD kit","km":90000,"months":48},{"item":"AC filter (Pollen filter)","km":15000,"months":12},{"item":"Combi PM2.5 filter","km":15000,"months":12}]},
 "harrier_ice_petrol": {"label":"Harrier (Petrol)","manual":"harrier-gasoline-owners-manual.pdf","fuel":["petrol"],
  "service_interval":{"km":7500,"months":6},"oil_change":{"km":15000,"months":12},
  "free_services":[{"label":"1st free","km_min":1500,"km_max":1500,"months":2}],
  "replacements":[{"item":"Engine oil & oil filter","km":15000,"months":12},{"item":"Fuel filter cartridge","km":75000,"months":72},{"item":"Air filter element","km":30000,"months":36},{"item":"Engine coolant","km":60000,"months":36},{"item":"Brake/clutch fluid","km":45000,"months":24},{"item":"Spark plugs","km":30000,"months":None},{"item":"AC filter (Pollen filter)/Combi PM2.5 filter","km":15000,"months":12}]},
 "safari_ice_diesel": {"label":"Safari (Diesel)","manual":"safari-bsvi-owners-manual-april-2026.pdf","fuel":["diesel"],
  "service_interval":{"km":7500,"months":6},"oil_change":{"km":15000,"months":12},
  "free_services":[{"label":"1st free","km_min":0,"km_max":1500,"months":2},{"label":"2nd free","km_min":1500,"km_max":7500,"months":6},{"label":"3rd free","km_min":7500,"km_max":15000,"months":12}],
  "replacements":[{"item":"Engine oil & oil filter","km":15000,"months":12},{"item":"Fuel filter (diesel)","km":15000,"months":12},{"item":"Air filter element","km":30000,"months":36},{"item":"Engine coolant","km":60000,"months":36},{"item":"Brake fluid","km":45000,"months":24},{"item":"Timing drive kit","km":150000,"months":60},{"item":"FEAD kit","km":90000,"months":48},{"item":"AC/pollen/cabin filter","km":15000,"months":12},{"item":"Combi PM2.5 filter","km":15000,"months":12}]},
 "safari_ice_petrol": {"label":"Safari (Petrol)","manual":"safari-gasoline-owners-manual.pdf","fuel":["petrol"],
  "service_interval":{"km":7500,"months":6},"oil_change":{"km":15000,"months":12},
  "free_services":[{"label":"1st free","km_min":0,"km_max":1500,"months":2},{"label":"2nd free","km_min":1500,"km_max":7500,"months":6},{"label":"3rd free","km_min":7500,"km_max":15000,"months":12}],
  "replacements":[{"item":"Engine oil & oil filter","km":15000,"months":12},{"item":"Fuel filter (petrol)","km":75000,"months":72},{"item":"Air filter element","km":15000,"months":12},{"item":"Engine coolant","km":60000,"months":36},{"item":"Brake fluid","km":45000,"months":24},{"item":"Spark plugs","km":30000,"months":24},{"item":"AC/pollen/cabin filter","km":15000,"months":12}]},
 "curvv_ice": {"label":"Curvv (ICE — Petrol & Diesel)","manual":"curvv-owner-manual-2025.pdf","fuel":["petrol","diesel"],
  "service_interval":{"km":7500,"months":6},"oil_change":{"km":15000,"months":12},
  "free_services":[{"label":"1st free","km_min":1500,"km_max":1500,"months":2},{"label":"2nd free","km_min":7500,"km_max":7500,"months":6}],
  "replacements":[{"item":"Engine oil & oil filter","km":15000,"months":12},{"item":"Air filter element","km":45000,"months":36},{"item":"Fuel filter (diesel)","km":45000,"months":24,"fuel":["diesel"]},{"item":"Gasoline fuel filter","km":75000,"months":72,"fuel":["petrol"]},{"item":"Engine coolant","km":60000,"months":36},{"item":"Brake/clutch fluid","km":45000,"months":24},{"item":"Transaxle oil","km":None,"months":None},{"item":"DCT oil & oil filter","km":None,"months":None},{"item":"Timing drive kit","km":150000,"months":60},{"item":"Spark plugs (petrol)","km":30000,"months":None,"fuel":["petrol"]},{"item":"AC filter (pollen filter)","km":15000,"months":12},{"item":"Combi PM2.5 filter","km":15000,"months":12}]},
 "curvv_ev": {"label":"Curvv EV","manual":"curvv-ev-owners-manual.pdf","fuel":["ev"],
  "service_interval":{"km":7500,"months":6},"oil_change":None,
  "free_services":[{"label":"1st free","km_min":1500,"km_max":1500,"months":2},{"label":"2nd free","km_min":7500,"km_max":7500,"months":6}],
  "replacements":[{"item":"Coolant (BCS & TCS)","km":60000,"months":36},{"item":"Brake fluid","km":45000,"months":24},{"item":"Reduction gearbox oil","km":7500,"months":6},{"item":"AC filter (pollen filter)","km":15000,"months":12},{"item":"Combi PM2.5 filter","km":15000,"months":12}]},
 "nexon_ev": {"label":"Nexon EV","manual":"nexon-ev-new-owners-manual.pdf","fuel":["ev"],
  "service_interval":{"km":7500,"months":6},"oil_change":None,"free_services":[],
  "replacements":[{"item":"Brake fluid","km":45000,"months":24},{"item":"Coolant","km":60000,"months":36},{"item":"Reduction gearbox oil","km":7500,"months":6},{"item":"Pollen filter","km":None,"months":None},{"item":"Combi PM2.5 filter","km":None,"months":None}]},
 "harrier_ev": {"label":"Harrier EV","manual":"harrier-ev-onwers-manual.pdf","fuel":["ev"],
  "service_interval":{"km":7500,"months":6},"oil_change":None,"free_services":[],
  "replacements":[{"item":"Brake fluid","km":45000,"months":24},{"item":"Coolant","km":60000,"months":36},{"item":"Transaxle oil (front e-drive)","km":7500,"months":6},{"item":"Pollen filter","km":None,"months":None},{"item":"Combi PM2.5 filter","km":None,"months":None}]},
 "sierra_ev": {"label":"Sierra EV","manual":"sierra-ev.pdf","fuel":["ev"],
  "service_interval":{"km":10000,"months":12},"oil_change":None,"free_services":[],
  "replacements":[{"item":"Brake fluid","km":40000,"months":24},{"item":"Coolant","km":60000,"months":36},{"item":"Transaxle oil (front e-drive)","km":7500,"months":6},{"item":"Pollen filter","km":None,"months":None},{"item":"Combi PM2.5 filter","km":None,"months":None}]},
 "zest_ice": {"label":"Zest (ICE)","manual":"zest-owner-manual.pdf","fuel":["petrol","diesel"],
  "service_interval":{"km":15000,"months":12},"oil_change":{"km":15000,"months":12},
  "free_services":[{"label":"1st free","km_min":4500,"km_max":5500,"months":3},{"label":"2nd free","km_min":14500,"km_max":15500,"months":12},{"label":"3rd free","km_min":29500,"km_max":30500,"months":24}],
  "replacements":[{"item":"Engine oil & oil filter","km":15000,"months":12},{"item":"Air filter element","km":45000,"months":None},{"item":"Fuel filter (diesel)","km":15000,"months":None,"fuel":["diesel"]},{"item":"Fuel filter (petrol)","km":30000,"months":None,"fuel":["petrol"]},{"item":"Coolant","km":60000,"months":24},{"item":"Brake fluid","km":45000,"months":24},{"item":"Transaxle/gear oil","km":15000,"months":None,"fuel":["petrol"]},{"item":"Timing chain","km":60000,"months":None,"fuel":["diesel"]},{"item":"Timing belt","km":105000,"months":60,"fuel":["petrol"]},{"item":"Accessory drive belt","km":60000,"months":None,"fuel":["petrol"]},{"item":"Spark plugs","km":30000,"months":None,"fuel":["petrol"]}]},
 "bolt_ice": {"label":"Bolt (ICE)","manual":"bolt-owner-manual.pdf","fuel":["petrol","diesel"],
  "service_interval":{"km":15000,"months":12},"oil_change":{"km":15000,"months":12},
  "free_services":[{"label":"1st free","km_min":4500,"km_max":5500,"months":3},{"label":"2nd free","km_min":14500,"km_max":15500,"months":12},{"label":"3rd free","km_min":29500,"km_max":30500,"months":24}],
  "replacements":[{"item":"Engine oil & oil filter","km":15000,"months":12},{"item":"Air filter element","km":45000,"months":None},{"item":"Fuel filter (diesel)","km":15000,"months":None,"fuel":["diesel"]},{"item":"Fuel filter (petrol)","km":30000,"months":None,"fuel":["petrol"]},{"item":"Coolant","km":60000,"months":24},{"item":"Brake fluid","km":45000,"months":24},{"item":"Transaxle/gear oil","km":15000,"months":None,"fuel":["petrol"]},{"item":"Timing chain","km":60000,"months":None,"fuel":["diesel"]},{"item":"Timing belt","km":105000,"months":60,"fuel":["petrol"]},{"item":"Accessory drive belt","km":60000,"months":None,"fuel":["petrol"]},{"item":"Spark plugs","km":30000,"months":None,"fuel":["petrol"]},{"item":"Exhaust rubber hanger","km":30000,"months":None}]},
 "punch_ice": {"label":"Punch (ICE — Petrol)","manual":"punch-bsvi-09-09-21.pdf","fuel":["petrol"],
  "service_interval":{"km":7500,"months":6},"oil_change":{"km":15000,"months":12},"free_services":[],
  "replacements":[{"item":"Engine oil & oil filter","km":15000,"months":12},{"item":"Air filter element","km":45000,"months":36},{"item":"Gasoline fuel filter","km":75000,"months":60},{"item":"Spark plugs (petrol - NA)","km":45000,"months":36},{"item":"Coolant","km":60000,"months":36},{"item":"Brake fluid","km":45000,"months":24},{"item":"Transaxle oil","km":75000,"months":60}]},
 "punch_ev": {"label":"Punch EV","manual":"punch-ev-mce-rev00-07-04-26.pdf","fuel":["ev"],
  "service_interval":{"km":7500,"months":6},"oil_change":None,"free_services":[],
  "replacements":[{"item":"Coolant (BCS & TCS)","km":60000,"months":36},{"item":"Brake fluid","km":45000,"months":24},{"item":"Reduction gearbox oil","km":7500,"months":6},{"item":"Pollen filter","km":15000,"months":12},{"item":"Combi PM2.5 filter","km":15000,"months":12}]},
 "aeris_ice": {"label":"Aeris (Petrol/CNG)","manual":"aeris-owners-manual.pdf","fuel":["petrol","cng"],
  "service_interval":{"km":10000,"months":12},"oil_change":{"km":10000,"months":12},"free_services":[],
  "replacements":[{"item":"Engine oil & oil filter","km":10000,"months":12},{"item":"Air filter element","km":50000,"months":36},{"item":"Fuel filter (FDM)","km":80000,"months":72},{"item":"Spark plugs (petrol)","km":40000,"months":36},{"item":"Engine coolant","km":60000,"months":36},{"item":"Transaxle oil","km":80000,"months":60},{"item":"Brake/clutch fluid","km":40000,"months":24}]},
 "tigor_ice": {"label":"Tigor (ICE — Petrol)","manual":"tigor-owners-manual-2025.pdf","fuel":["petrol"],
  "service_interval":{"km":7500,"months":6},"oil_change":{"km":15000,"months":12},"free_services":[],
  "replacements":[{"item":"Engine oil & oil filter","km":15000,"months":12},{"item":"Air filter element","km":30000,"months":24},{"item":"Fuel filter (FDM)","km":75000,"months":72},{"item":"Spark plugs (petrol)","km":30000,"months":24},{"item":"Engine coolant","km":60000,"months":36},{"item":"Transaxle oil","km":75000,"months":60},{"item":"Brake/clutch fluid","km":45000,"months":24}]},
 "tigor_ev": {"label":"Tigor EV","manual":"tigor-owners-manual.pdf","fuel":["ev"],
  "service_interval":{"km":7500,"months":6},"oil_change":None,"free_services":[],
  "replacements":[{"item":"Coolant (BCS & TCS)","km":60000,"months":48},{"item":"Brake fluid","km":45000,"months":36},{"item":"Reduction gearbox oil","km":30000,"months":24},{"item":"Pollen filter","km":15000,"months":12}]},
 "tiago_ev": {"label":"Tiago EV","manual":"tiago-ev-mce-2.pdf","fuel":["ev"],
  "service_interval":{"km":10000,"months":12},"oil_change":None,
  "free_services":[{"label":"1st free","km_min":1500,"km_max":1500,"months":2},{"label":"2nd free","km_min":5000,"km_max":5000,"months":6},{"label":"3rd free","km_min":10000,"km_max":10000,"months":12}],
  "replacements":[{"item":"Coolant (BCS & TCS)","km":60000,"months":36},{"item":"Brake fluid","km":40000,"months":24},{"item":"E-drive oil","km":5000,"months":6},{"item":"Pollen filter","km":10000,"months":12},{"item":"Combi PM2.5 filter","km":10000,"months":12}]},
}

# =========================================================== PARTS COVERAGE (B1)
PARTS_COVERAGE = {
 "km_sub_caps": {"50000":["clutch","clutch cable","master cylinder","slave cylinder","clutch hp pipe","adas","360 camera","parking sensor","radar","rear view camera","reverse sensor","motorized orvm","gearshift cable","brake disc","brake drum","brake caliper","suspension bush","shock absorber","strut","control arm","wishbone","spring"],
                 "100000":["brake caliper","brake disc","brake drum"]},
 "covered_keywords": ["turbocharger","turbo","cylinder head","gasket","oil pump","crankshaft","bearing","timing gear","timing chain","camshaft","cam follower","valve","valve gear","piston","piston ring","connecting rod","gudgeon pin","manifold","cylinder bore","liner","waste gate","intercooler","egr","cam box","tensioner","flywheel","glow plug","mount","clutch","master cylinder","slave cylinder","scr","dpf","def","egr valve","lambda","o2 sensor","nox","exhaust temperature sensor","throttle","oil separator","fuel injection pump","injector","fuel rail","tank sender","pressure regulator","radiator","fan motor","water pump","thermostat","oil cooler","expansion tank","ignition coil","immobilizer","lock set","start/stop switch","peps","cng","regulator","crank sensor","cam sensor","air mass","vehicle speed sensor","knock sensor","coolant temperature sensor","position sensor","rail pressure","tmap","accelerator pedal","ems ecu","airbag","srs","clock spring","tcu","bcm","esp","abs","ipc","dcu","starter motor","alternator","wiper motor","washer pump","window winder","ambient temp","rain light sensor","door latch","instrument cluster","combination switch","compressor","condenser","evaporator","thermal expansion","thermistor","blower","heater unit","pressure switch","fatc","hvac","transmission","amt","dca","gearbox","gear","synchronizer","selector fork","drive shaft","crown wheel","pinion","differential","transfer case","epas","steering column","steering rack","power steering","abs ecu","modulator","wheel speed sensor","brake booster","brake pedal","pdcc","charging inlet","power distribution unit","dc-dc","dc dc","on-board charger","obc","vecu","pdu","traction motor","e-drive motor","inverter","charging"],
 "excluded_keywords": ["battery","tyre","tire","tube","windshield","glass","paint","trim","decorative","decal","body panel","upholstery","carpet","seat cover","bumper","grille","door hinge","fender","moulding","cladding","emblem","weather strip","wheel","wiring harness","bulb","fuse","relay","socket","horn","head lamp","tail lamp","wireless charger","tpms","sunroof","air purifier","e-call","key","wiper blade","wiper linkage","bush","pipe","tube","hose","seal","gasket","washer","bracket","sealant","timing cover","cylinder head cover","timing kit","fead kit","spark plug","engine oil","coolant","oil filter","air filter","drain plug","oil seal","fastener","bolt","exhaust pipe","muffler","catalytic converter","fuel filter","fuel tank cap","ht cable","head unit","music system","infotainment","speaker","amplifier","paddle shifter","gear oil","twist beam","steering wheel","brake pad","brake liner","brake shoe","brake fluid","ac pipe","ac gas","compressor oil","wiring","hv battery","dead axle","charging cable","gun","clutch plate","pressure plate","release bearing"],
}

# =========================================================== VIN REFERENCE
VIN_REFERENCE = {
 "wmi": {"MAT":"Tata Motors — Passenger Vehicles","MB1":"Tata Motors — Commercial","MBX":"Tata Motors — Commercial"},
 "plant_codes": {"P":"Pune","S":"Sanand","G":"Sanand (G)","J":"Jamshedpur","L":"Lucknow","H":"Pune (H)","R":"Ranjangaon"},
 "model_codes": {},   # fill with official Tata VIN model-code map to auto cross-check model
}

# =========================================================== VIN DECODER (ISO 3779)
MODEL_YEAR = {"A":1980,"B":1981,"C":1982,"D":1983,"E":1984,"F":1985,"G":1986,"H":1987,"J":1988,"K":1989,"L":1990,"M":1991,"N":1992,"P":1993,"R":1994,"S":1995,"T":1996,"V":1997,"W":1998,"X":1999,"Y":2000,"1":2001,"2":2002,"3":2003,"4":2004,"5":2005,"6":2006,"7":2007,"8":2008,"9":2009}
TRANS = {"A":1,"B":2,"C":3,"D":4,"E":5,"F":6,"G":7,"H":8,"J":1,"K":2,"L":3,"M":4,"N":5,"P":7,"R":9,"S":2,"T":3,"U":4,"V":5,"W":6,"X":7,"Y":8,"Z":9}
WEIGHTS = [8,7,6,5,4,3,2,10,0,9,8,7,6,5,4,3,2]
VALID_CHARS = set("ABCDEFGHJKLMNPRSTUVWXYZ0123456789")

def model_year_for(code, ref=None):
    base = MODEL_YEAR.get(code)
    if base is None: return None
    if ref is not None:
        return min([base, base+30], key=lambda y: abs(y-ref))
    return base

def vin_check_digit(vin):
    if len(vin) != 17: return None, None, False
    total = sum((int(ch) if ch.isdigit() else TRANS.get(ch, 0)) * WEIGHTS[i] for i, ch in enumerate(vin) if i != 8)
    exp = "X" if total % 11 == 10 else str(total % 11)
    return exp, vin[8], (vin[8] == exp)

def decode_vin(vin, ref_year=None):
    r = {"vin":(vin or "").strip().upper(),"valid_format":False,"errors":[],"wmi":None,"manufacturer":None,
         "model_code":None,"model_char":None,"check_digit_expected":None,"check_digit_actual":None,
         "check_digit_valid":None,"model_year_code":None,"model_year":None,"plant_code":None,"plant":None,"serial":None}
    if not vin:
        r["errors"].append("VIN not supplied"); return r
    v = str(vin).strip().upper(); r["vin"] = v
    if len(v) != 17:
        r["errors"].append("VIN must be 17 characters (got %d)" % len(v)); return r
    bad = [c for c in v if c not in VALID_CHARS]
    if bad:
        r["errors"].append("Invalid VIN characters: %s" % "".join(sorted(set(bad)))); return r
    r["valid_format"] = True
    r["wmi"] = v[0:3]; r["manufacturer"] = VIN_REFERENCE["wmi"].get(v[0:3])
    r["model_code"] = v[3:8]; r["model_char"] = v[3]
    r["model_year_code"] = v[9]; r["model_year"] = model_year_for(v[9], ref_year)
    r["plant_code"] = v[10]; r["plant"] = VIN_REFERENCE["plant_codes"].get(v[10])
    r["serial"] = v[11:17]
    exp, act, ok = vin_check_digit(v)
    r["check_digit_expected"] = exp; r["check_digit_actual"] = act; r["check_digit_valid"] = ok
    if not ok:
        if act in ("0","X"): r["errors"].append("check digit not computed (position 9 = %s, placeholder)" % act)
        else: r["errors"].append("check digit mismatch (expected %s, got %s)" % (exp, act))
    return r

# =========================================================== HELPERS
def parse_date(s):
    if s in (None, "", "None"): return None
    if isinstance(s, (date, datetime)): return s.date() if isinstance(s, datetime) else s
    s = str(s).strip()
    for fmt in ("%Y-%m-%d","%d-%m-%Y","%d/%m/%Y","%Y/%m/%d","%d.%m.%Y","%b %d %Y","%d %b %Y"):
        try: return datetime.strptime(s, fmt).date()
        except ValueError: pass
    m = re.match(r"^(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})$", s)
    if m:
        d, mo, y = m.groups()
        return date(int(y) if len(y) == 4 else 2000+int(y), int(mo), int(d))
    return None

def _num(v):
    if v in (None, "", "None"): return None
    try: return float(str(v).replace(",", "").strip())
    except (ValueError, TypeError): return None

def add_months(d, months):
    m = d.month - 1 + months
    y = d.year + m // 12; m = m % 12 + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))

def classify_gap(gap_km, gap_days, interval_km, interval_months):
    km_over = round(gap_km - interval_km, 1)
    days_over = gap_days - round(interval_months * 30.44)
    if km_over > OIL_KM_UPPER or days_over > OIL_DAYS_UPPER: band = "SHQ"
    elif km_over > OIL_KM_LIMIT or days_over > OIL_DAYS_LIMIT: band = "MATRIX"
    else: band = "OK"
    return band, km_over, days_over

def fmt_dev(d):
    over = []
    if d["km_over"] > 0: over.append("+%d km" % int(d["km_over"]))
    if d["days_over"] > 0: over.append("+%d d" % int(d["days_over"]))
    ov = " & ".join(over) if over else "on time"
    band_txt = {"MATRIX":"matrix approval (C3)","SHQ":"SHQ approval (C2)"}.get(d["band"], d["band"])
    return "%s: %s → %s = %s over %s → %s" % (d["type"], d["from"], d["to"], ov, d["interval"], band_txt)

ITEM_ALIASES = {
    "coolant": ["coolant"],
    "brake fluid": ["brake fluid","brake oil","clutch fluid"],
    "spark plug": ["spark plug", "serv sch kit", "service kit", "schedule kit"],
    "timing": ["timing"],
    "fead": ["fead","accessory belt","auxiliary belt"],
    "transaxle": ["gear oil","transaxle","atf","gearbox oil","transmission oil"],
    "pollen": ["pollen","polan","ac filter","cabin filter","pm2.5","pm 2.5"],
    "fuel filter": ["fuel filter","diesel filter","serv sch kit","service kit","schedule kit"],
    "air filter": ["air filter","filtering element","serv sch kit","service kit","schedule kit"],
}
SKIP_ITEM_WORDS = ("engine oil", "oil filter")

def item_aliases(item_name):
    low = item_name.lower(); kws = []
    for key, aliases in ITEM_ALIASES.items():
        if key in low: kws.extend(aliases)
    return kws

def dedup_devs(devs):
    seen, out = {}, []
    for d in devs:
        fm = re.search(r"\d+", d["from"]); to = re.search(r"\d+", d["to"])
        key = (int(fm.group(0)) if fm else None, int(to.group(0)) if to else None)
        if key in seen: seen[key]["type"] += " + " + d["type"]
        else:
            seen[key] = dict(d); out.append(seen[key])
    return out

# =========================================================== PARSER (PDF / CSV / XLSX)
DATE_RE = re.compile(r"\b(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})\b")
KM_RE = re.compile(r"\b(\d{1,3}(?:,\d{3})+|\d{4,6})\s*(?:km|kms)?\b", re.I)
SERVICE_TYPE_RE = re.compile(r"(\d[\d,]*)\s*(Running\s+Repairs|Paid\s+Service|First\s+Free\s+Service|Second\s+Free\s+Service|Third\s+Free\s+Service|Campaign|Emergency\s+Breakdown|Accident|Breakdown)\b", re.I)
SH_RE = re.compile(r"SH-Int-\S*")
OIL_RE = re.compile(r"0w20|5w30|10w40|15w40|engine oil|oil change|oil\s*&\s*filter|oil filter|major service|serv sch kit|synthetic", re.I)
ITEM_RE = re.compile(r"coolant|brake fluid|brake oil|clutch fluid|air filter|cabin filter|polan filter|ac filter|fuel filter|diesel filter|pollen filter|pm2\.5|pm 2\.5|spark plug|timing|fead|accessory belt|auxiliary belt|gear oil|transaxle|atf|gearbox oil|transmission oil|engine oil|oil filter|serv sch kit|filtering element|glow plug", re.I)
COL_ALIASES = {"service_date":["service_date","date","service date","date of service"],"odometer_km":["odometer_km","odometer","km","kms","odometer reading","odo"],
 "workshop":["workshop","dealer","service center","asc"],"authorized":["authorized","authorized_workshop","auth","tata"],
 "oil_change":["oil_change","oil change","engine oil"],"major_service":["major_service","major service"],
 "items_replaced":["items_replaced","items replaced","parts replaced","replaced"],"operations_performed":["operations_performed","operations","work done","job"],
 "deviation":["deviation","deviated"],"deviation_justification":["deviation_justification","justification","remarks","notes","note"]}

def _norm(s): return re.sub(r"[^a-z0-9]", "", str(s or "").lower())
def _to_bool(v):
    if isinstance(v, bool): return v
    return str(v).strip().lower() in ("1","yes","y","true","t","x","✓","authorized","authorised")
def _cell_date(v):
    if v in (None, ""): return ""
    if isinstance(v, datetime): return v.strftime("%Y-%m-%d")
    return str(v).strip()
def _mk_date(m):
    y = int(m.group(3)); y = y + 2000 if y < 100 else y
    try: return date(y, int(m.group(2)), int(m.group(1)))
    except ValueError: return None

def _map_columns(headers):
    hmap = {}
    for i, h in enumerate(headers):
        key = _norm(h)
        for canon, aliases in COL_ALIASES.items():
            if key in [_norm(a) for a in aliases] and canon not in hmap:
                hmap[canon] = i
    return hmap

def parse_xlsx(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True)
    claim, history, docs = {}, [], []
    if "Claim" in wb.sheetnames:
        for row in wb["Claim"].iter_rows(min_row=2, values_only=True):
            if row and row[0]: claim[_norm(row[0])] = _cell_date(row[1] if len(row) > 1 else "")
    if "ServiceHistory" in wb.sheetnames:
        rows = list(wb["ServiceHistory"].iter_rows(values_only=True))
        if rows:
            hmap = _map_columns([str(h) if h else "" for h in rows[0]])
            for row in rows[1:]:
                if not row or all(c in (None,"") for c in row): continue
                rec = {}
                for canon, idx in hmap.items():
                    v = row[idx] if idx < len(row) else ""
                    if canon in ("authorized","oil_change","major_service","deviation"): rec[canon] = _to_bool(v)
                    elif canon == "odometer_km": rec[canon] = v
                    else: rec[canon] = str(v).strip() if v not in (None,"") else ""
                rec["service_date"] = _cell_date(rec.get("service_date")); history.append(rec)
    if "Documents" in wb.sheetnames:
        for row in wb["Documents"].iter_rows(min_row=2, values_only=True):
            if row and row[0]:
                docs.append({"doc_id":str(row[0]).strip().upper(),"status":str(row[1]).strip().lower() if len(row) > 1 and row[1] else "missing","note":str(row[2]).strip() if len(row) > 2 and row[2] else ""})
    return claim, history, docs

def parse_csv(path):
    claim, history, docs = {}, [], []
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        reader = list(csv.reader(f))
    if not reader: return claim, history, docs
    hmap = _map_columns([h.strip() for h in reader[0]])
    for row in reader[1:]:
        if not row or all(c in (None,"") for c in row): continue
        rec = {}
        for canon, idx in hmap.items():
            v = row[idx] if idx < len(row) else ""
            if canon in ("authorized","oil_change","major_service","deviation"): rec[canon] = _to_bool(v)
            else: rec[canon] = str(v).strip() if v not in (None,"") else ""
        rec["service_date"] = _cell_date(rec.get("service_date")); history.append(rec)
    return claim, history, docs

def parse_pdf(path):
    from pypdf import PdfReader
    logging.getLogger("pypdf").setLevel(logging.ERROR)
    r = PdfReader(path)
    full = "\n".join((p.extract_text() or "") for p in r.pages)
    records = []
    shs = list(SH_RE.finditer(full))
    if shs:
        for i, m in enumerate(shs):
            end = shs[i+1].start() if i+1 < len(shs) else len(full)
            block = full[m.start():end]
            d = DATE_RE.search(block); t = SERVICE_TYPE_RE.search(block)
            if not (d and t): continue
            dd = _mk_date(d)
            if dd is None: continue
            km = t.group(1).replace(",", ""); low = block.lower()
            records.append({"service_date":dd.isoformat(),"odometer_km":km,"workshop":"","authorized":True,
                "oil_change":bool(OIL_RE.search(low)),"major_service":("major service" in low),"service_type":t.group(2),
                "items_replaced":", ".join(sorted(set(x.title() for x in ITEM_RE.findall(low)))),
                "operations_performed":block[:200],"deviation":False,"deviation_justification":""})
    if not records:
        lines = full.splitlines()
        date_hits, km_hits = [], []
        for i, line in enumerate(lines):
            cleaned = line
            for m in DATE_RE.finditer(line):
                dd = _mk_date(m)
                if dd: date_hits.append((dd, i)); cleaned = cleaned.replace(m.group(0), " ", 1)
            for m in KM_RE.finditer(cleaned):
                val = m.group(1).replace(",", "")
                if val.isdigit() and len(val) >= 4: km_hits.append((int(val), i, cleaned))
        used = set()
        for d, di in date_hits:
            best = None
            for k, ki, kline in km_hits:
                if ki in used: continue
                dist = abs(ki - di)
                if dist <= 2 and (best is None or dist < best[0]): best = (dist, k, ki, kline)
            if best:
                dist, k, ki, kline = best; used.add(ki)
                ctx = (lines[di] + " " + kline) if 0 <= di < len(lines) else kline
                records.append({"service_date":d.isoformat(),"odometer_km":k,"workshop":"","authorized":True,
                    "oil_change":bool(OIL_RE.search(ctx)),"major_service":False,"service_type":"",
                    "items_replaced":", ".join(sorted(set(x.title() for x in ITEM_RE.findall(ctx)))),
                    "operations_performed":ctx.strip()[:200],"deviation":False,"deviation_justification":""})
    records.sort(key=lambda x: (x["service_date"], int(x["odometer_km"]) if str(x["odometer_km"]).isdigit() else 0))
    seen, out = set(), []
    for rec in records:
        key = (rec["service_date"], rec["odometer_km"])
        if key in seen: continue
        seen.add(key); out.append(rec)
    return {}, out, []

def parse_input(path):
    ext = os.path.splitext(path)[1].lower()
    if ext in (".xlsx", ".xlsm"): return parse_xlsx(path)
    if ext == ".csv": return parse_csv(path)
    if ext == ".pdf": return parse_pdf(path)
    raise ValueError("unsupported input type: %s" % ext)

# =========================================================== CHECKER ENGINE
class Checker:
    def __init__(self):
        self._devs = []

    def _sched(self, claim): return SCHEDULES.get(claim.get("model"))

    def _res(self, rid, status, reason):
        r = RULES_BY_ID[rid]
        return {"id":rid, "section":r["section"], "check":r["check"], "verdict":status, "reason":reason}

    def run(self, claim, history, docs=None):
        docs = docs or []
        self._devs = self._detect_deviations(claim, history)
        results = []
        for fn in (self.v_check, self.a_check, self.b_check, self.c_check, self.d_check, self.m_check):
            results.extend(fn(claim, history, docs))
        return {"claim":claim, "results":results, "overall":self.compose(results), "deviations":self._devs}

    # ---- deviations (the core purpose) ----
    def _detect_deviations(self, claim, history):
        s = self._sched(claim)
        if not s: return []
        cd = parse_date(claim.get("claim_date")); ckm = _num(claim.get("claim_odometer_km")); dd = parse_date(claim.get("delivery_date"))
        if not (cd and ckm is not None and dd): return []
        def ordered(records):
            out = []
            for r in records:
                rk = _num(r.get("odometer_km") or r.get("km")); rd = parse_date(r.get("service_date") or r.get("date"))
                if rk is not None and rd is not None: out.append((rd, rk))
            out.sort(); return out
        devs = []
        # 1) service interval gaps
        si = s["service_interval"]
        prev_km, prev_date = 0.0, dd
        for rd, rk in ordered(history):
            if rk <= ckm and rd <= cd:
                band, ko, do = classify_gap(rk - prev_km, (rd - prev_date).days, si["km"], si["months"])
                if band != "OK":
                    devs.append({"type":"service gap","from":"%dkm/%s"%(int(prev_km),prev_date),"to":"%dkm/%s"%(int(rk),rd),
                        "gap_km":round(rk-prev_km),"gap_days":(rd-prev_date).days,"km_over":ko,"days_over":do,"band":band,
                        "interval":"%dkm/%dmo"%(si["km"],si["months"])})
                prev_km, prev_date = rk, rd
        if prev_km > 0:
            band, ko, do = classify_gap(ckm - prev_km, (cd - prev_date).days, si["km"], si["months"])
            if band != "OK":
                devs.append({"type":"service gap","from":"%dkm/%s"%(int(prev_km),prev_date),"to":"claim %dkm/%s"%(int(ckm),cd),
                    "gap_km":round(ckm-prev_km),"gap_days":(cd-prev_date).days,"km_over":ko,"days_over":do,"band":band,
                    "interval":"%dkm/%dmo"%(si["km"],si["months"])})
        # 2) oil-change gaps
        if s.get("oil_change"):
            oc = s["oil_change"]
            oils = ordered([r for r in history if bool(r.get("oil_change"))])
            if not oils: oils = ordered([r for r in history if bool(r.get("major_service"))])
            prev_km, prev_date = 0.0, dd
            for rd, rk in oils:
                if rk <= ckm and rd <= cd:
                    band, ko, do = classify_gap(rk - prev_km, (rd - prev_date).days, oc["km"], oc["months"])
                    if band != "OK":
                        devs.append({"type":"oil change","from":"%dkm/%s"%(int(prev_km),prev_date),"to":"%dkm/%s"%(int(rk),rd),
                            "gap_km":round(rk-prev_km),"gap_days":(rd-prev_date).days,"km_over":ko,"days_over":do,"band":band,
                            "interval":"%dkm/%dmo"%(oc["km"],oc["months"])})
                    prev_km, prev_date = rk, rd
            if prev_km > 0:
                band, ko, do = classify_gap(ckm - prev_km, (cd - prev_date).days, oc["km"], oc["months"])
                if band != "OK":
                    devs.append({"type":"oil change","from":"%dkm/%s"%(int(prev_km),prev_date),"to":"claim %dkm/%s"%(int(ckm),cd),
                        "gap_km":round(ckm-prev_km),"gap_days":(cd-prev_date).days,"km_over":ko,"days_over":do,"band":band,
                        "interval":"%dkm/%dmo"%(oc["km"],oc["months"])})
        # 3) scheduled part/fluid replacement gaps (non-oil items)
        fuel = (claim.get("fuel_type") or "").lower()
        for item in s.get("replacements", []):
            low = item["item"].lower()
            if any(w in low for w in SKIP_ITEM_WORDS): continue
            f = item.get("fuel")
            if f:
                fuels = f if isinstance(f, list) else [f]
                if fuel not in [x.lower() for x in fuels]: continue
            ikm = item.get("km"); imo = item.get("months")
            if not ikm or not imo: continue
            kws = item_aliases(item["item"])
            if not kws: continue
            repl = []
            for r in history:
                rk = _num(r.get("odometer_km") or r.get("km"))
                if rk is None or rk > ckm: continue
                hay = ((r.get("items_replaced") or "") + " | " + (r.get("operations_performed") or "")).lower()
                if any(kw in hay for kw in kws): repl.append(rk)
            repl.sort()
            if not repl:
                due = (ikm <= ckm) or (dd and add_months(dd, imo) <= cd)
                if due:
                    band, ko, _ = classify_gap(ckm, 0, ikm, imo)
                    if band != "OK":
                        devs.append({"type":item["item"],"from":"0km","to":"claim %dkm"%int(ckm),
                            "gap_km":round(ckm),"gap_days":0,"km_over":ko,"days_over":0,"band":band,
                            "interval":"%dkm/%dmo"%(ikm,imo)})
                continue
            prev = 0.0
            for rk in repl:
                band, ko, _ = classify_gap(rk - prev, 0, ikm, imo)
                if band != "OK":
                    devs.append({"type":item["item"],"from":"%dkm"%int(prev),"to":"%dkm"%int(rk),
                        "gap_km":round(rk-prev),"gap_days":0,"km_over":ko,"days_over":0,"band":band,
                        "interval":"%dkm/%dmo"%(ikm,imo)})
                prev = rk
            if prev > 0:
                band, ko, _ = classify_gap(ckm - prev, 0, ikm, imo)
                if band != "OK":
                    devs.append({"type":item["item"],"from":"%dkm"%int(prev),"to":"claim %dkm"%int(ckm),
                        "gap_km":round(ckm-prev),"gap_days":0,"km_over":ko,"days_over":0,"band":band,
                        "interval":"%dkm/%dmo"%(ikm,imo)})
        return dedup_devs(devs)

    # ---- V: VIN ----
    def v_check(self, claim, history, docs):
        vin = claim.get("vin"); dd = parse_date(claim.get("delivery_date"))
        d = decode_vin(vin, dd.year if dd else None)
        out = []
        if not vin: out.append(self._res("V1","FAIL","VIN not supplied"))
        elif not d["valid_format"]: out.append(self._res("V1","FAIL","; ".join(d["errors"])))
        elif d["check_digit_valid"]: out.append(self._res("V1","PASS","VIN %s: format valid, check digit OK"%d["vin"]))
        elif d["check_digit_actual"] in ("0","X"): out.append(self._res("V1","REVIEW","VIN %s: format valid; position-9=%s (placeholder)"%(d["vin"],d["check_digit_actual"])))
        else: out.append(self._res("V1","REVIEW","VIN %s: check digit %s ≠ computed %s (possible typo)"%(d["vin"],d["check_digit_actual"],d["check_digit_expected"])))
        if not vin or not d["valid_format"]:
            out.append(self._res("V2","FAIL","VIN cannot be decoded (see V1)")); return out
        issues = []
        if d["wmi"] != "MAT" and not d["manufacturer"]: issues.append("WMI %s is not a Tata passenger-vehicle WMI"%d["wmi"])
        if d["model_year"] is not None and dd and abs(d["model_year"]-dd.year) > 1:
            issues.append("VIN model year %s vs delivery year %s mismatch"%(d["model_year"],dd.year))
        ref = VIN_REFERENCE["model_codes"]; model = claim.get("model"); model_verified = False
        if ref and model and ref.get(model):
            if d["model_char"] in ref[model]: model_verified = True
            else: issues.append("VIN model code '%s' does not match claimed model '%s'"%(d["model_char"],model))
        if issues: out.append(self._res("V2","FAIL","; ".join(issues)))
        elif not model_verified: out.append(self._res("V2","REVIEW","WMI=%s (%s); VIN MY=%s vs delivery %s; model code '%s' not auto-verified"%(d["wmi"],d["manufacturer"],d["model_year"],dd.year if dd else "?",d["model_code"])))
        else: out.append(self._res("V2","PASS","WMI=%s (%s); VIN MY=%s vs delivery %s; model code '%s' matches '%s'"%(d["wmi"],d["manufacturer"],d["model_year"],dd.year if dd else "?",d["model_char"],model)))
        return out

    # ---- A: documents ----
    def a_check(self, claim, history, docs):
        out = []
        dmap = {d.get("doc_id"): d for d in docs}
        def st(did):
            d = dmap.get(did, {}); return (d.get("status") or "missing").lower(), (d.get("note") or "")
        for rid, did in [("A1","A1"),("A2","A2"),("A3","A3"),("A4","A4"),("A8","A8"),("A11","A11")]:
            s, note = st(did)
            status = "PASS" if s == "present" else ("N_A" if s == "n_a" else "MISSING")
            out.append(self._res(rid, status, "%s: %s%s" % (did, s, (" — " + note) if note else "")))
        s, note = st("A5"); ft = (claim.get("failure_type") or "").lower()
        needs_video = any(k in ft for k in ("noise","leak","vibration","smoke","sound"))
        if s == "present": out.append(self._res("A5","PASS","video present"+((" — "+note) if note else "")))
        elif needs_video: out.append(self._res("A5","MISSING","failure_type='%s' requires video evidence"%ft))
        else: out.append(self._res("A5","N_A","failure_type='%s' does not require video evidence"%ft))
        s, note = st("A7"); cat = (claim.get("failure_category") or "").lower()
        needs_thd = any(k in cat for k in ("technical","complex"))
        if s == "present": out.append(self._res("A7","PASS","THD present"+((" — "+note) if note else "")))
        elif needs_thd: out.append(self._res("A7","MISSING","failure_category='%s' requires THD report"%cat))
        else: out.append(self._res("A7","N_A","failure_category='%s' not technical/complex"%cat))
        s9, n9 = st("A9")
        out.append(self._res("A9", ("PASS" if s9=="present" else "MISSING") if claim.get("vendor_involved") else "N_A",
            ("vendor involved; inspection report/quotation "+s9) if claim.get("vendor_involved") else "no external vendor involved"))
        s10, n10 = st("A10")
        out.append(self._res("A10", ("PASS" if s10=="present" else "MISSING") if claim.get("vendor_repair") else "N_A",
            ("vendor repair; GST invoice "+s10) if claim.get("vendor_repair") else "no external vendor repair"))
        s6, n6 = st("A6")
        out.append(self._res("A6","PASS" if s6=="present" else "MISSING","service history %s"%s6))
        return out

    # ---- B: eligibility ----
    def b_check(self, claim, history, docs):
        return [self._b1(claim), self._b2(claim, history), self._b3(claim, history), self._b4(claim, history), self._b5(claim, history)]

    def _b1(self, claim):
        cd = parse_date(claim.get("claim_date")); es = parse_date(claim.get("ew_start_date")); ee = parse_date(claim.get("ew_end_date"))
        ckm = _num(claim.get("claim_odometer_km")); cap = _num(claim.get("ew_km_cap")); part = (claim.get("failed_component") or "").lower()
        window_ok = bool(cd and es and ee and es <= cd <= ee)
        km_ok = (ckm is not None and cap is not None and ckm <= cap)
        excluded = any(k in part for k in PARTS_COVERAGE["excluded_keywords"]) if part else False
        covered = any(k in part for k in PARTS_COVERAGE["covered_keywords"]) if part else False
        issues = []
        if not window_ok: issues.append("date %s outside EW %s..%s"%(claim.get("claim_date"),claim.get("ew_start_date"),claim.get("ew_end_date")))
        if not km_ok: issues.append("km %s exceeds cap %s"%(ckm,cap))
        if excluded: issues.append("'%s' is in Parts-Not-Covered"%part)
        if issues: return self._res("B1","FAIL"," | ".join(issues))
        subcap = None
        for capkm, keys in PARTS_COVERAGE["km_sub_caps"].items():
            if part and any(k in part for k in keys): subcap = int(capkm)
        if subcap is not None and ckm is not None and ckm > subcap:
            return self._res("B1","REVIEW","part '%s' covered but km sub-cap exceeded (%s km > %s km)"%(part,ckm,subcap))
        if covered: return self._res("B1","PASS","in window, km=%s/%s, part '%s' covered"%(ckm,cap,part))
        return self._res("B1","REVIEW","part '%s' not in the covered/excluded reference lists — verify manually"%part)

    def _b2(self, claim, history):
        s = self._sched(claim)
        if not s: return self._res("B2","MISSING","no schedule for model '%s'"%claim.get("model"))
        cd = parse_date(claim.get("claim_date")); ckm = _num(claim.get("claim_odometer_km"))
        if not (cd and ckm is not None): return self._res("B2","MISSING","claim_date/claim_odometer_km required")
        recs = [r for r in history if _num(r.get("odometer_km") or r.get("km")) is not None and parse_date(r.get("service_date") or r.get("date")) is not None]
        recs = [r for r in recs if _num(r.get("odometer_km") or r.get("km")) <= ckm and parse_date(r.get("service_date") or r.get("date")) <= cd]
        if not recs: return self._res("B2","FAIL","no service records found before the claim point")
        unauth = [r for r in recs if not bool(r.get("authorized", r.get("authorized_workshop", True)))]
        if unauth: return self._res("B2","FAIL","%d service(s) at a non-authorized workshop"%len(unauth))
        devs = [d for d in self._devs if d["type"] == "service gap"]
        if devs:
            details = "; ".join(fmt_dev(d) for d in devs[:4]) + ("…" if len(devs) > 4 else "")
            return self._res("B2","REVIEW","%d service gap(s): %s"%(len(devs),details))
        return self._res("B2","PASS","%d service visits; no gap exceeds %dkm/%dmo"%(len(recs),s["service_interval"]["km"],s["service_interval"]["months"]))

    def _b3(self, claim, history):
        s = self._sched(claim)
        if not s or not s.get("oil_change"):
            fuel = (claim.get("fuel_type") or "").lower()
            if fuel == "ev" or (s and "ev" in s.get("fuel", [])): return self._res("B3","N_A","EV model — no engine oil-change schedule")
            return self._res("B3","MISSING","no oil-change interval for model '%s'"%claim.get("model"))
        oils = [r for r in history if bool(r.get("oil_change"))]
        if not oils: oils = [r for r in history if bool(r.get("major_service"))]
        if not oils: return self._res("B3","FAIL","no oil-change records detected in the service history")
        devs = [d for d in self._devs if d["type"] == "oil change"]
        if devs:
            details = "; ".join(fmt_dev(d) for d in devs[:4]) + ("…" if len(devs) > 4 else "")
            return self._res("B3","REVIEW","%d oil-change deviation(s): %s"%(len(devs),details))
        oc = s["oil_change"]
        return self._res("B3","PASS","%d oil changes found; within %dkm/%dmo (+%dd/%dkm)"%(len(oils),oc["km"],oc["months"],OIL_DAYS_LIMIT,OIL_KM_LIMIT))

    def _b4(self, claim, history):
        s = self._sched(claim)
        if not s: return self._res("B4","MISSING","no schedule for model '%s'"%claim.get("model"))
        devs = [d for d in self._devs if d["type"] not in ("service gap","oil change")]
        if devs:
            details = "; ".join(fmt_dev(d) for d in devs[:4]) + ("…" if len(devs) > 4 else "")
            return self._res("B4","REVIEW","%d part/fluid replacement gap(s): %s"%(len(devs),details))
        return self._res("B4","PASS","all due non-oil consumables/fluids replaced on schedule")

    def _b5(self, claim, history):
        devs = [r for r in history if r.get("deviation") or r.get("deviation_justification")]
        unjust = [r for r in devs if not (r.get("deviation_justification") or claim.get("recommender_justification"))]
        if unjust: return self._res("B5","FAIL","%d deviation(s) without justification"%len(unjust))
        if devs: return self._res("B5","PASS","%d deviation(s) recorded & justified"%len(devs))
        return self._res("B5","N_A","no deviations recorded in the supplied history")

    # ---- C: deviation routing ----
    def c_check(self, claim, history, docs):
        out = []
        devs = self._devs
        out.append(self._res("C4","PASS" if len(devs) <= MAX_DEVIATION_INSTANCES else "FAIL","deviation instances=%d (limit %d)"%(len(devs),MAX_DEVIATION_INSTANCES)))
        shq_devs = [d for d in devs if d["band"] == "SHQ"]; matrix_devs = [d for d in devs if d["band"] == "MATRIX"]
        if shq_devs: out.append(self._res("C2","FAIL",fmt_dev(shq_devs[0]) + ("…" if len(shq_devs) > 1 else "")))
        else: out.append(self._res("C2","PASS","no deviation beyond 3 months / 3,000 km"))
        if matrix_devs: out.append(self._res("C3","REVIEW","; ".join(fmt_dev(d) for d in matrix_devs[:3])))
        else: out.append(self._res("C3","PASS","no deviation in the 1mo/1,000km..3mo/3,000km band"))
        if devs: out.append(self._res("C1","REVIEW","%d deviation(s) — if unrelated to '%s', case-to-case per matrix"%(len(devs),claim.get("failed_component"))))
        else: out.append(self._res("C1","N_A","no deviation to classify"))
        return out

    # ---- D: audit ----
    def d_check(self, claim, history, docs):
        out = []
        dmap = {d.get("doc_id"): d for d in docs}
        missing = [did for did in ("A1","A2","A3","A4","A6","A8","A11") if (dmap.get(did, {}).get("status") or "missing").lower() != "present"]
        flags = claim.get("audit_flags") or []
        complete = not missing and not flags
        out.append(self._res("D1","PASS" if complete else "FAIL","docs complete=%s; missing=%s; flags=%s"%(complete,missing,flags)))
        out.append(self._res("D2","FAIL" if flags else "PASS","discrepancies/malpractice=%s; debit action=%s"%(flags or "none","yes" if flags else "no")))
        scrap = dmap.get("A11", {}).get("status","missing").lower()
        out.append(self._res("D3","PASS" if scrap == "present" else "FAIL","retained set incl. scrap report=%s"%scrap))
        return out

    # ---- M: approval matrix ----
    def m_check(self, claim, history, docs):
        amt = _num(claim.get("claim_amount"))
        if amt is None: return [self._res("M1","MISSING","claim_amount not supplied")]
        band = "≤5,000" if amt <= 5000 else ">5,000"
        init, appr = ("Warranty Claim Manager","Service Manager/GM") if amt <= 5000 else ("Service Manager/GM","CCM/ACCM")
        shq = any(d["band"] == "SHQ" for d in self._devs)
        return [self._res("M1","REVIEW" if shq else "PASS","amount=%s (%s) ⇒ initiator=%s, approver=%s; SHQ required=%s"%(amt,band,init,appr,shq))]

    # ---- overall ----
    def _issue(self, r):
        cat = "Other"
        if r["id"].startswith("V"): cat = "Vehicle ID (VIN)"
        elif r["id"].startswith("A"): cat = "Documents"
        elif r["id"].startswith("B"): cat = "Service history / coverage"
        elif r["id"].startswith("C") or r["id"] == "M1": cat = "Deviation / approval"
        return {"id":r["id"],"check":r["check"],"verdict":r["verdict"],"reason":r["reason"],"category":cat}

    def _headline(self, blocking):
        for r in blocking:
            if r["id"] == "B1":
                m = re.search(r"'([^']*)'", r["reason"])
                if "Parts-Not-Covered" in r["reason"] and m: return "Failed part “%s” is NOT covered under EW"%m.group(1)
                if "outside EW" in r["reason"] or "exceeds cap" in r["reason"]: return "Vehicle is outside the EW coverage window"
                return "Failure is not covered under EW"
        for r in blocking:
            if r["id"].startswith("V"): return "VIN / vehicle identity issue"
        return "Claim not eligible"

    def compose(self, results):
        devs = self._devs
        shq_devs = [d for d in devs if d["band"] == "SHQ"]
        blocking = [r for r in results if r["verdict"] == "FAIL" and (r["id"].startswith("B") or r["id"].startswith("V"))]
        missing_a = [r for r in results if r["verdict"] == "MISSING" and r["id"].startswith("A")]
        notes = [r for r in results if r["verdict"] == "REVIEW" and r["id"].startswith("V")]
        if blocking:
            status, headline, issues = "NOT COVERED", self._headline(blocking), [self._issue(r) for r in blocking]
        elif len(devs) > MAX_DEVIATION_INSTANCES:
            status, headline, issues = "NOT COVERED", "%d deviations — exceeds max %d"%(len(devs),MAX_DEVIATION_INSTANCES), []
        elif missing_a:
            status, headline, issues = "HOLD — incomplete documentation", "Mandatory documents missing", [self._issue(r) for r in missing_a]
        elif shq_devs:
            status, headline, issues = "SHQ APPROVAL REQUIRED", "%d deviation(s) beyond 3 months / 3,000 km — SHQ approval required"%len(shq_devs), []
        elif devs:
            status, headline, issues = "REFER to Approval Matrix", "%d service-history deviation(s) — matrix approval (C3)"%len(devs), []
        else:
            status, headline, issues = "COVERED — recommend approval", "No service-history deviations", [self._issue(r) for r in notes]
        summary = "; ".join(x["reason"] for x in issues) if issues else "all checks passed (N_A justified)"
        return {"status":status,"headline":headline,"summary":summary,"issues":issues}

# =========================================================== EXCEL REPORT
def generate_report(result, out_path):
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
    wb = openpyxl.Workbook()
    claim = result.get("claim", {}); results = result.get("results", []); overall = result.get("overall", {})
    bold = Font(bold=True)
    fills = {"PASS":PatternFill("solid",fgColor="C6EFCE"),"FAIL":PatternFill("solid",fgColor="FFC7CE"),
             "REVIEW":PatternFill("solid",fgColor="FFEB9C"),"MISSING":PatternFill("solid",fgColor="D9D9D9"),
             "N_A":PatternFill("solid",fgColor="F2F2F2")}
    ws = wb.active; ws.title = "Summary"
    ws["A1"] = "EW Claim Service-History Check — Summary"; ws["A1"].font = Font(bold=True, size=13)
    r = 3
    for k in ["reg_no","vin","model","fuel_type","dealer_name","failed_component","delivery_date","ew_start_date","ew_end_date","ew_km_cap","claim_date","claim_odometer_km","claim_amount"]:
        ws.cell(r,1,k.replace("_"," ").title()).font = bold; ws.cell(r,2,claim.get(k,"")); r += 1
    r += 1; ws.cell(r,1,"OVERALL VERDICT").font = bold
    c = ws.cell(r,2,overall.get("status","")); c.font = Font(bold=True, size=12)
    if overall.get("status","").startswith("COVERED"): c.fill = fills["PASS"]
    elif "SHQ" in overall.get("status",""): c.fill = fills["REVIEW"]
    elif overall.get("status","").startswith(("NOT","HOLD")): c.fill = fills["FAIL"]
    else: c.fill = fills["REVIEW"]
    r += 1; ws.cell(r,1,"Headline").font = bold; ws.cell(r,2,overall.get("headline",""))
    # deviations
    devs = result.get("deviations", [])
    if devs:
        r += 2; ws.cell(r,1,"DEVIATIONS (%d)"%len(devs)).font = Font(bold=True, size=12)
        for d in devs:
            r += 1; ws.cell(r,1,"[%s]"%d["band"]).font = bold; ws.cell(r,2,fmt_dev(d))
    ws2 = wb.create_sheet("Verdicts")
    for i,h in enumerate(["Id","Section","Check","Verdict","Reason"],1):
        ws2.cell(1,i,h).font = bold
    for res in results:
        ws2.append([res["id"],res["section"],res["check"],res["verdict"],res["reason"]])
        ws2.cell(ws2.max_row,4).fill = fills.get(res["verdict"],PatternFill())
    for i,w in enumerate([6,34,46,14,80],1):
        ws2.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w
    for row in ws2.iter_rows(min_row=2):
        for cell in row: cell.alignment = Alignment(wrap_text=True, vertical="top")
    ws3 = wb.create_sheet("ServiceHistory")
    ws3.append(["service_date","odometer_km","workshop","authorized","oil_change","major_service","items_replaced","operations_performed"])
    for rec in result.get("_history", []):
        ws3.append([rec.get("service_date",""),rec.get("odometer_km",""),rec.get("workshop",""),
                    "Y" if rec.get("authorized") else "N","Y" if rec.get("oil_change") else "",
                    "Y" if rec.get("major_service") else "",rec.get("items_replaced",""),rec.get("operations_performed","")])
    wb.save(out_path); return out_path

# =========================================================== WEB APP (Flask)
HTML = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>EW Claim Service-History Checker</title>
<style>
:root{--ok:#1a7f37;--fail:#c62828;--rev:#b26a00;--miss:#616161;--na:#8a8a8a;--bg:#f4f6f8;--card:#fff;--line:#dde3e8}
*{box-sizing:border-box}body{margin:0;font:14px/1.5 "Segoe UI",system-ui,Arial,sans-serif;background:var(--bg);color:#1c2733}
header{background:#14213d;color:#fff;padding:14px 22px}header h1{font-size:19px;margin:0}.wrap{max-width:1100px;margin:18px auto;padding:0 14px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:18px;margin-bottom:16px}.card h2{font-size:15px;margin:0 0 14px;border-bottom:1px solid var(--line);padding-bottom:8px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:12px}.field{display:flex;flex-direction:column;gap:4px}
.field label{font-size:12px;color:#455a64;font-weight:600}.field input,.field select{height:34px;border:1px solid #c8d1d8;border-radius:6px;padding:0 8px;font-size:14px}
.flag{display:flex;gap:16px;flex-wrap:wrap;margin-top:14px}table.docs{width:100%;border-collapse:collapse;font-size:13px}
table.docs th,table.docs td{border:1px solid var(--line);padding:6px 8px;text-align:left}table.docs th{background:#eef2f6}
table.docs select{width:110px;height:30px}table.docs input{width:100%;height:30px;border:1px solid #c8d1d8;border-radius:5px;padding:0 6px}
.upload{border:2px dashed #b6c2cc;border-radius:10px;padding:20px;text-align:center;background:#fafbfc}
button.run{background:#14213d;color:#fff;border:0;border-radius:8px;padding:12px 26px;font-size:15px;font-weight:600;cursor:pointer;margin-top:14px}
button.ghost{background:#eef2f6;border:1px solid #c8d1d8;border-radius:6px;padding:5px 10px;cursor:pointer;font-size:12px}
.banner{display:none;padding:14px 16px;border-radius:8px;font-size:15px;font-weight:600;margin:16px 0 6px}
.banner.ok{background:#e6f4ea;color:var(--ok);border:1px solid #a5d6b0}.banner.fail{background:#fdecea;color:var(--fail);border:1px solid #f5b7b1}
.banner.rev{background:#fff4e0;color:var(--rev);border:1px solid #f2d49b}
.igroup h3{font-size:12px;color:#14213d;margin:12px 0 5px;text-transform:uppercase;letter-spacing:.05em;border-bottom:1px solid var(--line);padding-bottom:3px}
.icard{display:flex;gap:10px;border-left:4px solid #ccc;background:#fafbfc;border-radius:6px;padding:8px 10px;margin-bottom:5px}
.icard.FAIL{border-left-color:var(--fail)}.icard.REVIEW{border-left-color:var(--rev)}.icard.MISSING{border-left-color:var(--miss)}
.icard .id{font-weight:700;color:#14213d;min-width:40px;font-size:12px}.icard .why{font-size:13px;color:#37474f}.icard .why small{color:#78909c}
.hist{margin-top:8px;border:1px solid var(--line);border-radius:6px;overflow:auto;max-height:230px}.hist table{width:100%;border-collapse:collapse;font-size:12px}
.hist th,.hist td{border-bottom:1px solid var(--line);padding:5px 8px;text-align:left;white-space:nowrap}.hist th{background:#f6f8fa;position:sticky;top:0}
.warn{background:#fff8e1;border:1px solid #f2d49b;color:#7a5c00;border-radius:6px;padding:10px 12px;margin:10px 0;font-size:13px}
.age{margin-top:12px;font-size:13px;color:#37474f;background:#f6f8fa;border-radius:6px;padding:10px 12px}
table.res{width:100%;border-collapse:collapse;font-size:13px;background:#fff;margin-top:10px}table.res th,table.res td{border:1px solid var(--line);padding:7px 9px;text-align:left;vertical-align:top}
table.res th{background:#eef2f6}td.PASS{color:var(--ok);font-weight:700}td.FAIL{color:var(--fail);font-weight:700}td.REVIEW{color:var(--rev);font-weight:700}td.MISSING{color:var(--miss)}td.N_A{color:var(--na)}
.muted{color:#78909c;font-size:12px}.err{color:var(--fail);font-weight:600;margin-top:10px}
</style></head><body>
<header><h1>EW Claim Service-History Checker</h1><div class="muted" style="color:#cfd8e3">SU978DZ A/B/C/D · per-model schedules · deviation finder</div></header>
<div class="wrap">
<div class="card"><h2>1 · Vehicle &amp; claim details</h2><div class="grid">
<div class="field"><label>Model</label><select id="model"><option>loading…</option></select></div>
<div class="field"><label>Fuel type</label><select id="fuel"><option value="petrol">petrol</option><option value="diesel">diesel</option><option value="cng">cng</option><option value="ev">ev</option></select></div>
<div class="field"><label>Registration no.</label><input id="reg_no"></div>
<div class="field"><label>VIN (17 chars)</label><input id="vin" maxlength="17" style="text-transform:uppercase"><div id="vinHint" class="muted"></div></div>
<div class="field"><label>Dealer name</label><input id="dealer_name"></div>
<div class="field"><label>Delivery / sale date</label><input id="delivery_date" type="date"></div>
<div class="field"><label>OEM warranty (years)</label><input id="oem_years" type="number" value="3"></div>
<div class="field"><label>EW tenure (years)</label><input id="ew_years" type="number" value="2"></div>
<div class="field"><label>EW start date</label><input id="ew_start_date" type="date"></div>
<div class="field"><label>EW end date</label><input id="ew_end_date" type="date"></div>
<div class="field"><label>EW km cap</label><input id="ew_km_cap" type="number" value="125000"></div>
<div class="field"><label>Claim date</label><input id="claim_date" type="date"></div>
<div class="field"><label>Odometer at claim (km)</label><input id="claim_odometer_km" type="number"></div>
<div class="field"><label>Failed component</label><input id="failed_component"></div>
<div class="field"><label>Failure category</label><select id="failure_category"><option value="technical">technical</option><option value="complex">complex</option><option value="simple">simple</option></select></div>
<div class="field"><label>Failure type</label><select id="failure_type"><option value="mechanical">mechanical</option><option value="noise">noise</option><option value="leakage">leakage</option><option value="electrical">electrical</option><option value="other">other</option></select></div>
<div class="field"><label>Claim amount (INR)</label><input id="claim_amount" type="number" value="5000"></div>
<div class="field"><label>Recommender</label><select id="recommender"><option>Warranty Claim Manager</option><option>Service Manager/GM</option></select></div>
</div>
<div class="flag"><label><input type="checkbox" id="vendor_involved"> external vendor involved</label><label><input type="checkbox" id="vendor_repair"> vendor performed repair</label><label><input type="checkbox" id="deviation_related"> deviation related to failed part</label></div>
<div class="muted" style="margin-top:6px"><button class="ghost" type="button" id="autodates">Auto-calc EW dates</button> from delivery + OEM + EW years (or type the CRMDMS dates)</div>
</div>
<div class="card"><h2>2 · Mandatory documents (Annexure A)</h2><table class="docs" id="docsTable"><thead><tr><th>Doc</th><th>Status</th><th>Note</th></tr></thead><tbody></tbody></table></div>
<div class="card"><h2>3 · Service history</h2><div class="upload"><div>Attach service-history file</div><div class="muted">PDF (Tata CRM auto-read) · CSV · Excel — re-select to change</div><input type="file" id="file" accept=".pdf,.csv,.xlsx,.xlsm"><div id="fileName" style="margin-top:8px;font-weight:600;color:#14213d"></div></div></div>
<button class="run" id="run">Check claim</button>
<div id="out"></div></div>
<script>
const DOC_DEFAULTS=[["A1","present","DIR — nature & cause"],["A2","present","GPS front/rear + reg plate"],["A3","present","GPS chassis + odometer"],["A4","present","GPS failed part + batch"],["A5","present","Video (noise/leakage)"],["A6","present","Service history"],["A7","present","THD report"],["A8","present","Estimate"],["A9","n_a","Vendor report/quotation"],["A10","n_a","Vendor GST invoice"],["A11","present","Scrap + GPS images"]];
function buildDocs(){const tb=document.querySelector("#docsTable tbody");DOC_DEFAULTS.forEach(d=>{const tr=document.createElement("tr");tr.innerHTML=`<td>${d[0]}</td><td><select><option value="present">present</option><option value="absent">absent</option><option value="n_a">n/a</option></select></td><td><input value="${d[2]}"></td>`;tr.querySelector("select").value=d[1];tb.appendChild(tr);});}
async function loadModels(){const r=await fetch("/api/models");const ms=await r.json();const sel=document.getElementById("model");sel.innerHTML="";ms.forEach(m=>{const o=document.createElement("option");o.value=m.key;o.textContent=m.label;sel.appendChild(o);});if(ms.length){sel.value=ms[0].key;applyFuel();}}
function applyFuel(){const lbl=document.getElementById("model").selectedOptions[0].textContent.toLowerCase();if(lbl.includes("ev"))document.getElementById("fuel").value="ev";}
document.getElementById("model").addEventListener("change",applyFuel);
document.getElementById("vin").addEventListener("input",function(){const v=this.value.toUpperCase().replace(/[^A-Z0-9]/g,"");this.value=v;const h=document.getElementById("vinHint");if(v.length>=3){const wmi=v.slice(0,3),my=v[9]||"";h.textContent=`WMI ${wmi}${wmi==="MAT"?" (Tata)":""}${my?` · MY code ${my}`:""}`;}else h.textContent="";});
document.getElementById("file").addEventListener("change",function(){const f=this.files[0];document.getElementById("fileName").textContent=f?("Selected: "+f.name+" ("+Math.round(f.size/1024)+" KB) — click Check claim to use it"):"";});
document.getElementById("autodates").addEventListener("click",()=>{const d=document.getElementById("delivery_date").value,oy=parseInt(document.getElementById("oem_years").value||"0",10),ey=parseInt(document.getElementById("ew_years").value||"0",10);if(!d){alert("Enter delivery date first");return;}const addY=(s,y)=>{const dt=new Date(s);dt.setFullYear(dt.getFullYear()+y);return dt.toISOString().slice(0,10);};document.getElementById("ew_start_date").value=addY(d,oy);document.getElementById("ew_end_date").value=addY(d,oy+ey);});
document.getElementById("run").addEventListener("click",async()=>{const g=id=>document.getElementById(id).value;const claim={model:g("model"),fuel_type:g("fuel"),reg_no:g("reg_no"),vin:g("vin").toUpperCase(),dealer_name:g("dealer_name"),delivery_date:g("delivery_date"),ew_start_date:g("ew_start_date"),ew_end_date:g("ew_end_date"),ew_km_cap:g("ew_km_cap"),claim_date:g("claim_date"),claim_odometer_km:g("claim_odometer_km"),failed_component:g("failed_component"),failure_category:g("failure_category"),failure_type:g("failure_type"),claim_amount:g("claim_amount"),recommender:g("recommender"),vendor_involved:document.getElementById("vendor_involved").checked,vendor_repair:document.getElementById("vendor_repair").checked,deviation_related:document.getElementById("deviation_related").checked};
const docs=[];document.querySelectorAll("#docsTable tbody tr").forEach(tr=>{const t=tr.querySelectorAll("td");docs.push({doc_id:t[0].textContent,status:t[1].querySelector("select").value,note:t[2].querySelector("input").value});});
function _b64(buf){const b=new Uint8Array(buf);let s="";for(let i=0;i<b.length;i+=0x8000){s+=String.fromCharCode(...b.subarray(i,i+0x8000));}return btoa(s);}
let file={};const f=document.getElementById("file").files[0];if(f){const buf=await f.arrayBuffer();file={name:f.name,data:_b64(buf)};}
const out=document.getElementById("out");out.innerHTML='<div class="muted">Checking…</div>';
try{const r=await fetch("/api/check",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({claim,docs,file})});const j=await r.json();if(j.error){out.innerHTML=`<div class="err">${j.error}</div>`;return;}render(j);}catch(e){out.innerHTML=`<div class="err">${e}</div>`;}});
function render(j){const out=document.getElementById("out"),res=j.result,ov=res.overall||{},age=res.age||{};let cls="rev";if(ov.status.startsWith("COVERED"))cls="ok";else if(ov.status.startsWith("NOT")||ov.status.startsWith("HOLD"))cls="fail";let html=`<div class="banner ${cls}" style="display:block"><span style="font-size:22px">${ov.status}</span><br><span>${ov.headline||""}</span></div>`;
const devs=res.deviations||[];if(devs.length){html+=`<div class="igroup"><h3 style="color:#b26a00">Deviations — ${devs.length} found</h3>`;devs.forEach(d=>{const over=[];if(d.km_over>0)over.push(`+${Math.round(d.km_over)} km`);if(d.days_over>0)over.push(`+${Math.round(d.days_over)} d`);const c=d.band==="SHQ"?"FAIL":"REVIEW",t=d.band==="SHQ"?"SHQ approval (C2)":"matrix approval (C3)";html+=`<div class="icard ${c}"><span class="id">${d.band}</span><span class="why">${d.type}: ${d.from} → ${d.to}<br><small>${over.join(" & ")||"on time"} over ${d.interval} → ${t}</small></span></div>`;});html+="</div>";}
if(age&&age.vehicle_age_text){html+=`<div class="age">Vehicle age: <b>${age.vehicle_age_text}</b> · EW ${age.ew_window[0]} → ${age.ew_window[1]} ${age.within_ew_window?"<b style='color:var(--ok)'>✓</b>":"<b style='color:var(--fail)'>✗</b>"}</div>`;}
const hist=res._history||[];if(hist.length){const rows=hist.map(h=>`<tr><td>${h.service_date||""}</td><td>${h.odometer_km||""}</td><td>${h.oil_change?"✓":""}</td><td>${(h.items_replaced||h.operations_performed||"").replace(/</g,"&lt;")}</td></tr>`).join("");html+=`<div class="muted" style="margin-top:12px">Service records read: <b>${hist.length}</b></div><div class="hist"><table><thead><tr><th>Date</th><th>Km</th><th>Oil</th><th>Work/parts</th></tr></thead><tbody>${rows}</tbody></table></div>`;}else{html+=`<div class="warn">⚠ Could not auto-read records. If the PDF is scanned, use CSV/Excel.</div>`;}
const issues=ov.issues||[];if(issues.length){const g={};issues.forEach(x=>{(g[x.category]=g[x.category]||[]).push(x);});for(const cat of Object.keys(g)){html+=`<div class="igroup"><h3>${cat}</h3>`;g[cat].forEach(x=>{html+=`<div class="icard ${x.verdict}"><span class="id">${x.id}</span><span class="why">${x.check}<br><small>${x.reason.replace(/</g,"&lt;")}</small></span></div>`;});html+="</div>";}}
html+=`<table class="res"><thead><tr><th>Id</th><th>Check</th><th>Verdict</th><th>Reason</th></tr></thead><tbody>`;(res.results||[]).forEach(x=>{html+=`<tr><td>${x.id}</td><td>${x.check}</td><td class="${x.verdict}">${x.verdict}</td><td>${x.reason.replace(/</g,"&lt;")}</td></tr>`;});html+="</tbody></table>";
if(j.xlsx_b64){html+=`<div style="margin-top:12px"><button class="ghost" onclick="dl(this)">Download Excel report</button></div>`;}out.innerHTML=html;if(j.xlsx_b64)out._b64=j.xlsx_b64;}
function dl(btn){const b=document.getElementById("out")._b64;if(!b)return;const bin=atob(b),u=new Uint8Array(bin.length);for(let i=0;i<bin.length;i++)u[i]=bin.charCodeAt(i);const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([u],{type:"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}));a.download="claim_report.xlsx";a.click();}
buildDocs();loadModels();
</script></body></html>"""

def create_app():
    from flask import Flask, request, jsonify
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 40 * 1024 * 1024

    @app.route("/")
    def index(): return HTML

    @app.route("/api/models")
    def models():
        return jsonify([{"key": k, "label": v.get("label", k), "fuel": v.get("fuel", [])} for k, v in SCHEDULES.items()])

    @app.route("/api/check", methods=["POST"])
    def check():
        data = request.get_json(force=True, silent=True) or {}
        claim = data.get("claim") or {}; docs = data.get("docs") or []; fobj = data.get("file") or {}
        history, parsed_docs = [], []
        fname = (fobj.get("name") or "").lower()
        if fobj.get("data"):
            try: raw = base64.b64decode(fobj["data"])
            except Exception as e: return jsonify({"error": "Could not decode file: %s" % e}), 400
            suffix = os.path.splitext(fname)[1] or ".pdf"
            tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix); tmp.write(raw); tmp.close()
            try:
                _, history, parsed_docs = parse_input(tmp.name)
            except Exception as e:
                return jsonify({"error": "Could not read %s: %s" % (fname or "file", e)}), 400
            finally:
                try: os.unlink(tmp.name)
                except OSError: pass
        if parsed_docs and not docs: docs = parsed_docs
        for k in ("vendor_involved","vendor_repair","shq_required","major_service_missed","scheduled_part_missed","deviation_related"):
            v = claim.get(k)
            if isinstance(v, str): claim[k] = v.strip().lower() in ("1","yes","y","true","t","x")
        try:
            result = Checker().run(claim, history, docs)
        except Exception as e:
            return jsonify({"error": "Checker error: %s" % e}), 500
        result["_history"] = history; result["_docs"] = docs
        d_del = parse_date(claim.get("delivery_date")); d_clm = parse_date(claim.get("claim_date"))
        if d_del and d_clm:
            months = (d_clm.year - d_del.year) * 12 + (d_clm.month - d_del.month) - (1 if d_clm.day < d_del.day else 0)
            ew_s = parse_date(claim.get("ew_start_date")); ew_e = parse_date(claim.get("ew_end_date"))
            result["age"] = {"delivery_date": str(d_del), "claim_date": str(d_clm), "vehicle_age_months": max(0, months),
                "vehicle_age_text": "%d years %d months" % (months // 12, months % 12),
                "ew_window": (str(ew_s), str(ew_e)), "within_ew_window": bool(ew_s and ew_e and ew_s <= d_clm <= ew_e)}
        xlsx_b64 = ""
        try:
            out = tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx"); out.close()
            generate_report(result, out.name)
            with open(out.name, "rb") as f: xlsx_b64 = base64.b64encode(f.read()).decode()
            os.unlink(out.name)
        except Exception: pass
        return jsonify({"result": result, "xlsx_b64": xlsx_b64})
    return app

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

# =========================================================== MAIN
def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    if "--cli" in sys.argv:
        import argparse
        ap = argparse.ArgumentParser()
        ap.add_argument("--input", required=True); ap.add_argument("--claim"); ap.add_argument("--out", default=".")
        a = ap.parse_args([x for x in sys.argv[1:] if x != "--cli"])
        claim, history, docs = parse_input(a.input)
        if a.claim:
            extra = json.load(open(a.claim, encoding="utf-8"))
            if isinstance(extra, dict) and "docs" in extra: docs = extra.pop("docs") or docs
            claim.update(extra)
        result = Checker().run(claim, history, docs)
        result["_history"] = history; result["_docs"] = docs
        base = os.path.splitext(os.path.basename(a.input))[0]
        generate_report(result, os.path.join(a.out, base + "_report.xlsx"))
        print("\n===== OVERALL =====\n%s\n%s" % (result["overall"]["status"], result["overall"]["headline"]))
        print("\n===== DEVIATIONS =====")
        for d in result["deviations"]: print("  [%s] %s" % (d["band"], fmt_dev(d)))
        if not result["deviations"]: print("  none")
        print("\n===== POINT-WISE =====")
        for r in result["results"]: print("  [%s] %s | %s" % (r["verdict"], r["id"], r["reason"]))
        return
    # web mode
    try:
        import flask
    except ImportError:
        print("Flask not installed. Run: pip install flask pypdf openpyxl"); sys.exit(1)
    port = int(os.environ.get("PORT", "8800"))
    print("EW Claim Checker running:")
    print("  Local: http://127.0.0.1:%d" % port)
    for ip in lan_ips():
        print("  LAN:   http://%s:%d   (use this from other computers)" % (ip, port))
    create_app().run(host="0.0.0.0", port=port, debug=False, threaded=True)

if __name__ == "__main__":
    main()
