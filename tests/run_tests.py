#!/usr/bin/env python3
"""Automatische Tests für die Berechnungen im Trainingsbuch.
Start: python3 tests/run_tests.py   (braucht Python-Playwright mit Chromium)
Lädt index.html mit Testdaten und prüft die Formeln gegen Handrechnungen."""
import asyncio, json, math, os, sys, datetime as dt
from playwright.async_api import async_playwright
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
today=dt.date.today(); D=lambda n:(today-dt.timedelta(days=n)).isoformat()
now=0
docs={
 "plans/push":{"name":"Push","kind":"kraft","order":1,"exercises":[{"name":"Kurzhantel-Bankdrücken","muscle":"Brust","reps":"5-8","sets":3}]},
 "plans/pull":{"name":"Pull","kind":"kraft","order":2,"exercises":[{"name":"Schrägbank-Curls","muscle":"Bizeps","reps":"8-12","sets":3}]},
 "plans/beine":{"name":"Beine","kind":"kraft","order":3,"exercises":[{"name":"Beinpresse","muscle":"Quadrizeps","reps":"5-8","sets":3}]},
 "logs/a":{"date":D(3),"planId":"push","planName":"Push","kind":"kraft","entries":[{"name":"Kurzhantel-Bankdrücken","muscle":"Brust","secondary":["Trizeps","Schultern"],"reps":"5-8","sets":[{"w":10,"r":10,"rir":6},{"w":24,"r":8,"rir":3},{"w":24,"r":8,"rir":3}]}]},
 "logs/b":{"date":D(2),"planId":"pull","planName":"Pull","kind":"kraft","entries":[{"name":"Schrägbank-Curls","muscle":"Bizeps","secondary":[],"reps":"8-12","sets":[{"w":14,"r":6,"rir":0},{"w":14,"r":6,"rir":0}]}]},
 "logs/d":{"date":D(4),"planId":None,"planName":"Frei","kind":"kraft","entries":[{"name":"Klimmzüge (assistiert)","muscle":"Rücken","secondary":["Bizeps"],"reps":"6-10","sets":[{"w":120,"r":8,"rir":3},{"w":55,"r":10,"rir":1},{"w":55,"r":10,"rir":1}]}]},
 "logs/e":{"date":D(5),"planId":None,"planName":"Frei2","kind":"kraft","entries":[{"name":"Kabel-Curls","muscle":"Bizeps","secondary":[],"reps":"8-12","sets":[{"w":20,"r":12,"rir":1},{"w":20,"r":12,"rir":1},{"w":17.5,"r":12,"rir":0}]}]},
 "logs/c":{"date":D(1),"planId":"beine","planName":"Beine","kind":"kraft","rpe":7,"durationMin":60,"entries":[{"name":"Beinpresse","muscle":"Quadrizeps","secondary":["Gesäss"],"reps":"5-8","sets":[{"w":40,"r":9,"rir":5},{"w":85,"r":8,"rir":2},{"w":85,"r":8,"rir":1}]}]},
}
for i in range(14):
    docs[f"bodyweight/{D(i)}"]={"date":D(i),"kg":round(80-(13-i)*(-0.5/7)*-1,3)}  # -0.5 kg/Woche
for i in range(10):
    docs[f"garmin/{D(i)}"]={"date":D(i),"hrv":80,"rhr":50,"sleepH":8,"steps":0}
docs[f"logs/h"]={"date":D(8),"planId":"hyrox","planName":"Hyrox","kind":"hyrox","rpe":7,"durationMin":39,"savedAt":f"{D(8)}T14:28:00","entries":[]}
docs[f"garmin/{D(8)}"]["activities"]=[{"type":"hiit","name":"HIIT","start":"13:50","min":38,"avgHr":149,"maxHr":191}]
docs[f"garmin/{D(9)}"]["activities"]=[{"type":"strength_training","name":"Krafttraining","start":"21:00","min":50,"avgHr":120,"maxHr":160}]
for i in range(1,10): docs[f"garmin/{D(i)}"]["resp"]=14.0+(i%3)*0.2
for i in (0,1): docs[f"garmin/{D(i)}"].update({"resp":17.0,"skinTempDev":1.2})  # beide Nächte, damit der Test vor und nach 06:30 gilt
docs[f"garmin/{D(11)}"]={"date":D(11),"steps":200}
docs=json.loads(json.dumps(docs))
for k in docs: docs[k]["_u"]=1
CASES=[
 ("Aufwärmsatz erkannt (40 kg bei 85 kg Top)", "workSets(S.logs.find(l=>l.planId==='beine').entries[0]).length", 2),
 ("Sätze pro Muskel ohne Aufwärmen: Brust", "setsPerMuscle(daysAgo(6))['Brust']", 2),
 ("Mitbeteiligt zählt halb: Trizeps", "setsPerMuscle(daysAgo(6))['Trizeps']", 1),
 ("Rückschritt-Regel: Curls 14 kg × 6 bei 8–12", "progression({name:'Schrägbank-Curls',reps:'8-12'}).kind", "down"),
 ("Rückschritt-Gewicht: 12 kg", "progression({name:'Schrägbank-Curls',reps:'8-12'}).w", 12),
 ("Schnelle Steigerung bei 3 RIR: 24 → 28 kg", "progression({name:'Kurzhantel-Bankdrücken',reps:'5-8'}).w", 28),
 ("Session-RPE: 60 min × 7 → Belastung 12,2", "dayStrain(daysAgo(1)).strain", 12.2),
 ("HRV konstant → z = 0", "Math.round(hrvTrend(todayStr()).z*100)/100", 0),
 ("Gewichtstrend −0,5 kg/Woche", "Math.round(bwTrend().slope*100)/100", -0.5),
 ("TRIMP 60 min Ø 130 bpm (RHR 50, HRmax 191)", "Math.round(trimp(60,130))", round(60*((130-50)/(191-50))*0.64*math.exp(1.92*((130-50)/(191-50))))),
 ("Epley 100 kg × 10 = 133,3", "Math.round(e1rm(100,10)*10)/10", 133.3),
 ("Assistiert: viel Unterstützung = Aufwärmsatz", "workSets(S.logs.find(l=>l.planName==='Frei').entries[0]).length", 2),
 ("Assistiert in lbs: Ziel erreicht → 10 lbs weniger Unterstützung", "progression({name:'Klimmzüge (assistiert)',reps:'6-10'}).w", 45),
 ("lbs → kg: 60 lbs Unterstützung bei 80 kg = 52,8 kg effektiv", "Math.round(effLoad('Klimmzüge (assistiert)',60,'2000-01-01')*10)/10", 52.8),
 ("Assistiert: 1RM aus Körpergewicht minus Unterstützung steigt mit weniger Unterstützung", "e1rm(effLoad('Klimmzüge (assistiert)',50),8) > e1rm(effLoad('Klimmzüge (assistiert)',55),8)", True),
 ("Back-off-Satz nach dem Topsatz zählt (assistiert 70 kg nach 60 kg)", "workSets({name:'Klimmzüge (assistiert)',sets:[{w:60,r:8,rir:2},{w:60,r:8,rir:1},{w:70,r:8,rir:0}]}).length", 3),
 ("Back-off: 3. Satz leichter → nicht steigern", "progression({name:'Kabel-Curls',reps:'8-12'}).kind", "reps"),
 ("Hyrox in der App + HIIT von Garmin = eine Einheit", "dayStrain(daysAgo(8)).items.filter(i=>i.kind!=='alltag').length", 1),
 ("Garmin-Kraft ohne App-Training zählt weiter", "dayStrain(daysAgo(9)).items.filter(i=>i.kind!=='alltag').length", 1),
 ("Warnzeichen: Hauttemperatur +1,2 °C und Atmung hoch → deutlich", "illness(todayStr()).level", 2),
 ("Warnzeichen: normale Nacht → keine", "illness(daysAgo(2)).level", 0),
 ("Warnzeichen deckeln die Erholung auf Rot (≤ 33)", "(()=>{const r=recovery(); return r.ill.level===2 && r.score<=33;})()", True),
 ("Tag ohne Uhr (200 Schritte, keine Nacht) zählt nicht als Schritt-Tag", "stepsOn(daysAgo(11))", None),
 ("Belastungsbalance braucht 21 Tage mit Daten", "loadBalance()", None),
 ("Hauttemperatur +0,6 °C = gelb", "(()=>{const g=gOn(daysAgo(0)); const o=g.skinTempDev; g.skinTempDev=0.6; const l=vitalStat(VITALS[3],daysAgo(0)).lvl; g.skinTempDev=o; return l;})()", 1),
 ("Einarmig: 4 Zeilen (2 pro Arm) = 2 Sätze Rücken", "(()=>{S.logs.unshift({date:todayStr(),entries:[{name:'Einarmiges Kabelrudern',muscle:'Rücken',sets:[{w:42,r:8,rir:2},{w:42,r:8,rir:2},{w:42,r:8,rir:2},{w:42,r:8,rir:2}]}]}); const v=setsPerMuscle(todayStr())['Rücken']; S.logs.shift(); return v;})()", 2),
 ("Rotation: nächster Plan = am längsten nicht trainiert (Push)", "(()=>{const h=nextRow(); return /Push/.test(h);})()", True),
]
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(); pg=await b.new_page(); errs=[]
        pg.on("pageerror",lambda e:errs.append(str(e)))
        await pg.goto("file://"+os.path.join(ROOT,"index.html")); await pg.wait_for_timeout(500)
        await pg.evaluate("d=>LDB.importDocs(d)", docs); await pg.wait_for_timeout(500)
        fails=0
        for name,expr,exp in CASES:
            try: got=await pg.evaluate(expr)
            except Exception as e: got=f"FEHLER {e}"
            ok = got==exp or (isinstance(exp,float) and isinstance(got,(int,float)) and abs(got-exp)<0.06)
            fails+= not ok; print(("✓" if ok else "✗"), name, "" if ok else f"→ erwartet {exp}, erhalten {got}")
        if errs: print("JS-Fehler:",errs); fails+=1
        await b.close(); print(f"\n{len(CASES)-fails if not errs else len(CASES)-fails+1}/{len(CASES)} bestanden"); sys.exit(1 if fails else 0)
asyncio.run(main())
