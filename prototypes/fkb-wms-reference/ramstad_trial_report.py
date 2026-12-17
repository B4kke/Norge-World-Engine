"""Read isolated diagnostic exports and produce a per-building Norwegian review."""

import hashlib
import html
import json
from pathlib import Path

from ramstad_trial import verify_export

SITES = {"pr91": "Ramstad · opprinnelig testfelt", "asvegen159": "Åsvegen 159 · adressefelt"}


def result(r, scope):
    if r.get("evaluated_surface") != "closed-top":
        return "Ikke lukket"
    if r["interior_voids"]:
        return "Hull i taket"
    m = r["evaluation"]["photo-5679"][scope]
    if not m["total"] or m["rmse_m"] is None:
        return "Ingen prøve"
    reasons = []
    if 10 * m["within"] < 9 * m["total"]:
        reasons.append("andel")
    if m["rmse_m"] > 0.35:
        reasons.append("RMSE")
    return " + ".join(reasons) or "Bestått"


def label(m):
    if not m["total"] or m["rmse_m"] is None:
        return "–"
    return f"{m['within']} / {m['total']} · {m['rmse_m']:.2f} m"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(folder):
    summary = {}
    sections = []
    for site, title in SITES.items():
        metadata = folder / (site + "-sources.json")
        report = folder / (site + ".json")
        render = folder / (site + "-oblique.png")
        meta = json.loads(metadata.read_text())
        rows = json.loads(report.read_text())
        lines = []
        summary[site] = {
            "total": len(rows),
            "closed": 0,
            "all": 0,
            "elevated": 0,
            "voids": 0,
            "report_sha256": digest(report),
            "metadata_sha256": digest(metadata),
            "render_sha256": digest(render),
        }
        for i, (ident, r) in enumerate(sorted(rows.items())):
            if "ply" in r:
                check = verify_export(folder / r["ply"], meta["origin_xyz_epsg25832_nn2000"], r)
                if r["sha256"] != check["sha256"]:
                    raise ValueError("changed candidate")
                summary[site]["closed"] += 1
                summary[site]["voids"] += int(r["interior_voids"] > 0)
            row = [str(i + 1), ident.split(":")[-1], str(r.get("interior_voids", "–"))]
            for scope in ("all", "elevated"):
                status = result(r, scope)
                summary[site][scope] += int(status == "Bestått")
                row.extend([label(r["evaluation"]["photo-5679"][scope]) if "ply" in r else "–", status])
            lines.append("<tr>" + "".join("<td>" + html.escape(x) + "</td>" for x in row) + "</tr>")
        s = summary[site]
        sections.append(f'''<section><h2>{title}</h2>
        <p>{s["closed"]} av {s["total"]} lukket · {s["voids"]} med innvendige hull ·
        {s["all"]} bestått med alle punkter · {s["elevated"]} bestått med høye punkter</p>
        <img src="{render.name}" alt="Blender, skrått fra sørøst">
        <div><table><tr><th>Nr.</th><th>OSM</th><th>Hull</th><th>Alle · RMSE</th><th>Kontroll</th>
        <th>Høye · RMSE</th><th>Kontroll</th></tr>{"".join(lines)}</table></div>
        <p><a href="{report.name}">Målinger</a> · <a href="{metadata.name}">Kilder</a> ·
        <a href="{html.escape(meta["wms"]["url"])}">FKB Bygning, nord opp</a></p></section>''')
    page = """<!DOCTYPE html><html lang="nb"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1"><title>Ramstad · kontroll av takflater</title>
    <style>body{font:16px/1.5 system-ui;color:#183041;max-width:1120px;margin:2rem auto;padding:0 1rem}
    h2{border-top:2px solid #29556b;padding-top:1rem}a{color:#085970}img{width:100%;background:#f3f6f8}
    div{overflow-x:auto}table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
    td,th{padding:.4rem;text-align:left;border-bottom:1px solid #cad6db;white-space:nowrap}
    tr:nth-child(even){background:#f3f6f8}</style>
    <h1>Ramstad · kontroll av takflater</h1>
    <p><strong>Diagnosemodeller. Ingen bygg er godkjent for produksjon.</strong>
    Blender viser fire plasser per rad i tabellrekkefølge. Tom plass betyr at ingen modell ble eksportert.
    Visningsstørrelsen er tilpasset hvert bygg. Blått er beregnet tak og beige er antatte vegger.</p>
    <p>Tabellen viser antall kontrollpunkter innen 35 cm av modellen delt på alle kontrollpunkter i gruppen.
    RMSE er kvadratisk middelavvik for punktene som traff en taktrekant.
    Manglende treff teller mot andelen. Bestått krever minst 90 % innen 35 cm, RMSE på høyst 35 cm og lukket volum uten innvendige hull.</p>
    <p>Alle inkluderer også lave målinger inne i kartomrisset. Høye omfatter bare punkter mer enn 1,8 m over terrenget.
    Begge bruker en romlig delmengde fra prosjekt 5679 som ble holdt utenfor tilpasningen.
    Modellmetoden er utviklet på disse områdene. Kontrollen kan ikke bekrefte piper, takutstikk eller terrasser.</p>"""
    (folder / "index.html").write_text(
        page + "".join(sections) + "<p>© Kartverket / Geovekst, © OpenStreetMap-bidragsytere</p></html>"
    )
    (folder / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


if __name__ == "__main__":
    import sys

    print(json.dumps(build(Path(sys.argv[1])), indent=2))
