"""Local diagnostic page. WMS requested live without persistence or vectorization."""

import html

import numpy as np
from PIL import Image, ImageDraw

from photo_surface_patches import read_ply


def review(folder, report, buildings):
    w, s, e, n = report["bounds"]

    def pixel(xy):
        return ((xy[0] - w) * 1024 / (e - w), (n - xy[1]) * 1024 / (n - s))

    canvas = Image.new("RGB", (1024, 1024), "#f3f6f7")
    draw = ImageDraw.Draw(canvas)
    rows = []
    sources = sorted(set(report["sources"]) | {"dom-417", "dtm-417", "lidar-417"})
    header = "".join(f"<th>{html.escape(k)}</th>" for k in sources)
    sample_rows = []
    for ident, r in report["buildings"].items():
        poly = buildings[ident]
        draw.polygon([pixel(p) for p in poly.exterior.coords], fill="#d8e1e6")
        if "ply" in r:
            v, t = read_ply(folder / r["ply"], np.array(report["origin_enu_m"]))
            for tri in t:
                draw.polygon([pixel(p) for p in v[tri]], fill="#00796e")
        draw.line([pixel(p) for p in poly.exterior.coords], fill="#274764", width=1)

        def percent(key, r=r):
            return f"{r[key]:.1%}" if key in r else "–"

        sample_rows.append(
            "<tr><td>"
            + html.escape(ident)
            + "</td>"
            + "".join(f"<td>{r['samples_inside'].get(k, '–')}</td>" for k in sources)
            + "</tr>"
        )
        fields = [
            ident,
            r.get("roof", {}).get("kind", "–"),
            r.get("interior", {}).get("model", {}).get("kind", "–"),
            percent("core_coverage"),
            percent("supported_core_fraction"),
            f"{r['exterior_roof_continuation_m2']:.2f}" if "exterior_roof_continuation_m2" in r else "–",
            r.get("closure", {}).get("reason", "lukket" if "closure" in r else "–"),
            str(
                r["upstands"]["detail_count"]
                if r.get("upstands", {}).get("status") == "preview-candidate"
                else 0
            ),
            str(len(r.get("low_platform_candidates", []))),
        ]
        rows.append("<tr>" + "".join("<td>" + html.escape(x) + "</td>" for x in fields) + "</tr>")
    name = report["site"]
    canvas.save(folder / (name + ".png"))
    url = html.escape(report["wms"]["url"], quote=True)
    page = f'''<!doctype html><html lang="nb"><meta charset="utf-8"><title>Ramstad · {name}</title>
    <style>body{{font:16px system-ui;margin:2rem;color:#16354a}}img{{width:49%}}
    table{{width:100%;text-align:left}}td,th{{padding:.4rem;border-bottom:1px solid #ddd}}</style>
    <h1>Ramstad · {name}</h1>
    <p>Nord opp · EPSG:25832 · {e - w} × {n - s} m. Til venstre vises FKB Bygning direkte fra Kartverket.
    Til høyre viser grått OSM-omriss og grønt trekanter med høydestøtte fra begge årganger.</p>
    <img alt="FKB WMS" src="{url}"><img alt="Samsvar mellom høydedata" src="{name}.png">
    <p>© Kartverket / Geovekst · © OpenStreetMap-bidragsytere. Form er et modellforslag.
    Dekning og samsvar gjelder andel av kartarealet. Ingen av delene måler andelen riktige bygg.
    Oppbygg og lave flater er kandidater. Null betyr ingen godkjent kandidat.</p>
    <table><tr><th>OSM</th><th>Form</th><th>Indre form</th><th>Dekning</th><th>Samsvar</th><th>Utenfor (m²)</th><th>Volum</th><th>Oppbygg</th><th>Lave flater</th></tr>
    {"".join(rows)}</table>
    <p>Indre form vurderes 0,8 m innenfor omrisset. Utenfor viser areal med mulig fortsettelse
    av takflaten utover OSM-omrisset. Vegglivet er ukjent.</p>
    <h2>Målinger innenfor hvert omriss</h2>
    <p>Antall punkter eller gyldige rasterceller. Strek betyr at laget mangler i utsnittet.
    Null betyr at filen ble lest uten gyldige målinger her. DOM og LiDAR fra samme prosjekt er avhengige.</p>
    <table><tr><th>OSM</th>{header}</tr>{"".join(sample_rows)}</table>
    <p><a href="{name}.json">Kildeliste, kontrollsummer og resultater per bygg</a></p></html>'''
    (folder / (name + ".html")).write_text(page)
