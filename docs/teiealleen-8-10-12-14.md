# Teiealleen 8, 10, 12 og 14 — referanse og modell

**Oppdatert visning i nettleseren 13. desember 2026.** Den tidligere koblingen nedenfor plasserte flere gatefasader i neste husrekke. I nettleseren prioriteres nå takomriss fra Kartverkets DOM på 1 m over kote 201 m NN2000. Se [målegrunnlaget](../engine/world/nannestad/teiealleen.json) med kontrollsum og [Blender-skriptet](../tools/visual-data/build_smedhagen.py). Hjørner, høyder, balkongdybder, vindusdeling og terrassetilslutning er anslag. Bygg 14 er et arbeidsnavn for det fjerde volumet. [Adressesøket](https://ws.geonorge.no/adresser/v1/sok?adressenavn=Teiealleen&kommunenavn=Nannestad&utkoordsys=25832&treffPerSide=100) bekreftet ikke dette nummeret.

Google Street View fra Teiealleen, september 2023, mot fasadene ved omtrent 140° for 8 og 12, 130° for 10 og 120° for siste volum. Bildene viser kledning, balkongfelt og terrasser. KIWI ble sett fra innkjøringen mot omtrent 40° i bildene fra august 2026. Referansene brukes til visuell kontroll. Ingen gatebilder er pakket inn i produktet.

### Tidligere studie

Status: alle fire byggene bygget 2026-12-13 i Blender (ett reproduserbart
skript, fire bygg), registrert på eksisterende `studies.json`-nøkler med
korrigert `x_axis_en` per bygg. Design lest av Google Street View (sep. 2023,
egne opptak i ekte Chrome) + Finn 475524068 (Teiealleen 12) — ikke oppmålt på
stedet. `[R]` registrert · `[A]` avledet · `[U]` ikke registrert ·
`[anslag]` visuelt anslag.

## Registrert og adressekartlegging

OSM har **ingen** `addr:*` på bygg-waysene; adressene er kartlagt av savant
(2026-12-13) slik: addr2osm-noder 3123022213 (nr. 8), 9339581962 (nr. 10),
3123022210 (nr. 12) `[R API]` + Google Maps place-geokoder (nr. 14 kun via
Google: 60.2177687, 11.0142089) `[R web]`, TM-konvertert til EPSG:25832 og
matchet mot kompilerte fotspor (artefakt `678c5960…`): de fire
leilighetsbyggene på SØ-siden av Teiealléen i NE→SV-rekkefølge er
617695499 / 1006509993 / 1006509779 / 1006509696 (sentroid-offset fra
adressepunktene: +31/−31, +24/−45, +16/−40, −1/−19 m — alle SØ for gata,
nummer økende mot SV). Finn-bilde av inngang «12» bekrefter nr. 12 = 1006509779.

| Nr. | OSM way | bygningsnr | Fotspor | Nivå | Gatepunkt (Google) | Stil |
|---|---|---|---|---|---|---|
| 8 | 617695499 | 300380677 | 839 m², 32 noder (steg i plan) | 4 `[R]` | 60.2190058, 11.0159124 | mørk trepanel |
| 10 | 1006509993 | 300568264 | 556 m², 12 noder | 4 `[R]` | 60.2186762, 11.0154726 | mørk trepanel |
| 12 | 1006509779 | 300643647 | 640 m², 6 noder | 4 `[R]` | 60.2181634, 11.0146489 | lys trepanel + hvit gavl |
| 14 | 1006509696 | 300688497 | 559 m², 12 noder | 4 `[R]` | 60.2177687, 11.0142089 | brun trepanel |

`height_m=12` i artefaktet er `levels×3`-formel, ikke mål. Etasjehøyder er
**[anslag]**: bakke 3,15 + 3×2,90, gesims 11,85, parapet 12,25.

### Referansebilder med kamerapunkter (egne SV-opptak 2026-12-13, sep. 2023-imagery)

| Kilde | Kamera (pano) | Retning | Viser |
|---|---|---|---|
| SV pano `fE5ZNwLo123b8DMbs6UV_Q` (nr. 8) | 60.2191377, 11.0156525 | 140° | Mørk gråbrun trepanel, individuelle balkonger m/ hvite frosta glassrekkverk, stegvis toppetasje, terrassedører bakke |
| SV pano `96Mkq7b1L0Sge9cuJ_cOVA` (nr. 10) | 60.2187568, 11.015162 | 140° | Samme mørke familie som nr. 8 |
| SV pano `xw6VgEGS2zqIM_8D4dikkw` (nr. 12) | 60.2182162, 11.0144704 | 140° | Lys beige trepanel, **kontinuerlige gallerier** m/ glassrekkverk + stålsøyler, bakke-terrasser |
| SV pano `i2GlD9C9dOUnTwfEnvJ2Gg` (nr. 14) | 60.2178467, 11.013979 | 140° | Brun trepanel, individuelle glassbalkonger, forskjøvede penthouse-volumer |
| Finn 475524068 imgs 03/13/18 (nr. 12) | gårdsplass + gate [anslag] | diverse | Hvit gavl m/ svart «12»-dør + tak over inngang (img 13), kontinuerlige gallerier på begge langfasader (03), bakke-leiligheter m/ egne dører (18) |

Baksidene (SØ/gårdsfasader): kun nr. 12 har direkte foto (Finn img 03 —
kontinuerlige gallerier også der). Nr. 8/10/14 bakside er speilet
fasadedressing **[anslag]**.

## Modellen

- Skript: `tools/visual-data/build_teiealleen_housing.py` —
  `blender -b --factory-startup -P tools/visual-data/build_teiealleen_housing.py -- --overwrite`
  (`--only N` bygger ett bygg)
- Master `.blend` (per bygg, `asset-workspace/`): `Nannestad-Teiealleen8.blend`
  SHA-256 `c01e4db73ef6fbf40dd0294b3057d9208517f6fd5061ee34c38e0ce0969095fe`;
  `…10.blend` `16d96f07e09fa024b54ad5b369bca1c559e2e4a0d35860e5bccde845c9377ce3`;
  `…12.blend` `ed43f2770be3fd00a61729af0b2a4a7b84f9b941c9cc2ca2c633d96944dece93`;
  `…14.blend` `286eca8ecc428bc1cb828e8dbe5c8f0204008b009539a9e658179ccd46688e7e`.
- GLB (`apps/world-viewer/public/assets/landmarks/`), registrert på samme
  `studies.json`-nøkler (ankere/datum **uendret**, kun `file`/`sha256`/`x_axis_en`):
  - `teiealleen_8.glb` (osm:way:617695499) SHA-256 `5aa6f92312fd0e8767bd1026e4de37a059c8f46f78533a9d32e7d4e5b5f69147` (4119684 B), `x_axis_en=[0.6225,0.7826]` (az 38,5°)
  - `teiealleen_10.glb` (osm:way:1006509993) SHA-256 `208c5944a8f7cc223b71c10a6e9c81896fadc40e80775d81c7baecb13b83c7f5` (4757496 B), `x_axis_en=[0.6266,0.7793]` (az 38,8°)
  - `teiealleen_12.glb` (osm:way:1006509779) SHA-256 `ca396a831019f711398a8ea702cf4db1be484284924c85cc7581fd8b29176cca` (3188392 B), `x_axis_en=[0.7254,0.6884]` (az 46,5°)
  - `teiealleen_14.glb` (osm:way:1006509696) SHA-256 `d9405535e410b06ccbb4c05bbc94dba3110a8bd0abc1f75837f93417a801a9cc` (3923200 B), `x_axis_en=[0.4067,0.9135]` (az 24,0°)
  Gamle `nannestad_b<way>.glb` ligger fortsatt i mappen, men refereres ikke lenger.
- Akser per bygg: origin = studies-ankeret (datum pr. bygg), +X = **u** langs
  langaksen mot NE (azimut fra lengste fotsporkanter), +Y = **v** = az−90°
  (mot Teiealléen/gata, rett-hendt), +Z opp. Gatefasaden er max-v-siden.
  Tidligere `[1,0]` er fjernet.
- Innhold: fotspor-prisme (0–11,85) + parapet (12,25) + takdekke;
  etasjebånd pr. etasje; kantbasert fasadedressing fra registrert polygon
  (vinduer cc 2,75, balkongdører, bakke-terrassedører); nr. 8/10 mørk
  trepanel m/ vertikale skjøter + individuelle frosta balkonger cc 5,5 m;
  nr. 14 brun trepanel + individuelle glassbalkonger; nr. 12 lys trepanel +
  **kontinuerlige gallerier** (dekk + glassrekkverk + stolper cc 2,75) på
  begge langfasader + blank hvit plastergavl (Finn) m/ «12»-inngang;
  små penthouse-volumer (nr. 8/10/14) + takventiler **[anslag]**;
  hovedinngang m/ tak, sti og husnummer-tekst pr. bygg (nr. 12 på SV-gavlen
  [R Finn], øvrige på gatefasaden NE-tredel **[anslag]**); betongforplass
  (skalert fotspor +0,16). Alle mesher har UV (`ensure_uv`); GLB-noder identitet.
- Ingen viewer-kode/`landmarks`-endringer.

## Kontrollert

- **Egen verifisering:** adressekartlegging som over (addr2osm-noder,
  Google-geokoder, TM-konvertering, fotspor-match); bygningsnr/nivå via OSM
  API `[R]`; SV-panoer gjenåpnet i ekte Chrome (posisjon/heading fra
  redirect-URLer over); Finn-bilder lest på nytt.
- **Bygg:** headless Blender 4.5.17 ×3 runder (alle fire + enkelt-rebuild
  nr. 12). GLB-parsing: 8–9 noder pr. bygg, alle identitet, alle mesher med
  TEXCOORD_0, 0 teksturer; bounds innen fotspor+forplass.
- **Cycles-QA** i egne scener (master-blender kun åpnet, ikke lagret):
  gate/bakside/luft/gavler pr. bygg i `asset-workspace/qa-teie/teie_<n>_<view>.png`
  (merk: lagt i repo-workspace pga. full `/tmp/opencode`-kvote under arbeidet).
  Fiks i modellaget: (1) penthouse-bokser krympet (store plater i luftvis),
  etasjebånd nedtonet på mørke fasader, nr. 12-inngang flyttet fra
  fotspor-hjørne til flat vestgavl; (2) nr. 12 gavl-vinduer fjernet (blank
  gavl i Finn + kollisjon m/ feltdører).
- **Viewer:** `npm run build:world-viewer` PASS; staget dist-GLB-er matcher
  master-sha. Chrome WebGPU/WebGL2-visuell kontroll er **ikke** kjørt denne
  runden (kun bygg) — se Usikkert.
- Ingen påstand om fotorealisme eller oppmålt nøyaktighet.

### Savant-godkjenning 2026-12-13 (per bygg)

- **Teiealleen 12: GODKJENT.** Kontinuerlige gallerier, lys trepanel, blank
  hvit gavl m/ «12»-inngang — mot SV-pano + Finn 03/13/18. Bevis:
  `teie_12_street.png`, `teie_12_court.png`, `teie_12_gableSW.png`.
- **Teiealleen 8: GODKJENT MED MINDRE ANMERKNINGER.** Mørk trepanel +
  frosta individuelle balkonger mot SV-pano `fE5ZNw…`; stegvis masse fra
  registrert fotspor. Anmerkning: bakside [anslag], toppetasje-forsprang
  forenklet til små penthouse-volumer. Bevis: `teie_8_street.png`, `teie_8_aerial.png`.
- **Teiealleen 10: GODKJENT MED MINDRE ANMERKNINGER.** Samme mørke familie
  mot SV-pano `96Mkq7…`. Anmerkning: bakside [anslag]. Bevis: `teie_10_street.png`, `teie_10_court.png`.
- **Teiealleen 14: GODKJENT MED MINDRE ANMERKNINGER.** Brun trepanel +
  glassbalkonger mot SV-pano `i2GlD9…`. Anmerkning: bakside [anslag];
  liten dørrute-kollisjon i SV-hjørnet (bakke-dør × gavl-vindu) står igjen.
  Bevis: `teie_14_street.png`.
- **Blokkerende avvik: ingen** for noen av de fire.

## Usikkert / neste steg

- Baksider for nr. 8/10/14 er speilet dressing **[anslag]** — foto fra
  gårdsplassene SØ ville lukket dem.
- Hovedinnganger nr. 8/10/14 er plass-anslag på gatefasaden; husnummer-tekst
  på nr. 8/10/14 er ikke foto-verifisert (kun nr. 12 har «12» i foto).
- Etasjehøyder/gesims 11,85 m er **[anslag]** (nivå=4 registrert, høyde ikke).
  Balkong-cc, vindusrytme og penthouse-volumer er rytme-anslag.
- Adressekartleggingen er avledet (geokode + fotspor-match), ikke
  matrikkel-verifisert — en bygningsnr→adresse-oppslag i Kartverket ville
  bekreftet 1:1. Sannsynligheten for bytte mellom naboene 10/12 er lav
  (Finn-«12»-stiltreff + rekkefølge), men ikke null.
- Viewer-visuell kontroll (ingen `?place=`-presets for disse ennå) og
  sink/flyt mot DTM pr. bygg gjenstår. GLB-eksport er ikke
  byte-deterministisk → forny sha i `studies.json`/doc etter ethvert rebuild.
