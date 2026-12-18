# KIWI Nannestad (Teie Gården, Teiealleen) — referanse og modell

Status: bygget 2026-12-13 i Blender (reproduserbart skript) i 2025-renoveringens
tilstand, registrert på eksisterende `studies.json`-nøkkel
`osm:way:1006508940` med korrigert `x_axis_en`. Design lest av foto 2025
(bruker/EUB), Finn 475524068 (Teiealleen 12) og Google Street View aug. 2026
(pano `PdF0_ijIx2qO4jY4LcjuCw`, gjenåpnet i ekte Chrome av savant) — ikke
oppmålt på stedet. `[R]` registrert · `[A]` avledet · `[U]` ikke registrert ·
`[anslag]` visuelt anslag.

## Registrert

- Butikk: OSM node **6053105848** (`shop=supermarket`, `brand=Kiwi` /
  `name=Kiwi Nannestad`, `branch=Nannestad`, `ref:norgesgruppen=642960`,
  `Mo-Sa 07:00-23:00`) `[R API]` — WGS84 60.2194840, 11.0168700 →
  EPSG:25832 E611738,7/N6677573,8 `[A TM-serie, ankerkryssjekk <0,1 m]`.
  Noden er et generisk indre punkt (lokalt u,v ≈ (−5,9, 9,9) inne i nordfløyen),
  **ikke** inngangen — den skal ikke brukes som dørmål.
- Bygning: to `building=retail`-ways som deler vegg (union 1692,6 m²):
  **1006508940** (540,5 m², nordfløy, `ref:bygningsnr=7003048`) +
  **617695492** (1152,1 m², sørfløy, `ref:bygningsnr=7004036`) `[R]`.
  Fotspor fra kompilerte artefakt `678c5960…` omregnet EN→(u,v) mot
  `studies.json`-ankeret og kryssjekket mot oppgitt liste (≤0,02 m avvik):
  byggkanter az 120,85° (u) / 30,92° (v).
- Høyde: DOM−DTM p50 over tak ~4,14–4,19 m `[A kompilert]` → takplan 4,31 m,
  parapet til 5,16 m (beholdt fra eksisterende modell; konsistent med DOM).
- Ingen OSM `amenity=parking`-polygon ved KIWI (nærmeste 54–57 m) `[A]` —
  parkeringsplassen er derfor modellert som GLB-plate i modellen (korrekt
  løsning, jf. REMA-mønsteret).
- Adresse: Teiealleen 12 (Finn-annonsen for boligblokken ved siden av) `[R web]`;
  Teie-Gården-navn på vestfløyen er fra eksisterende GLB-skilt `[A]`
  (ingen OSM-tag/foto bekreftet i denne runden).

### Referansebilder med kamerapunkter

| Kilde | Kamera | Retning | Viser |
|---|---|---|---|
| Google Street View aug. 2026, pano `PdF0_ijIx2qO4jY4LcjuCw` | 60.2191265, 11.0166067 `[R pano]` (lokalt u,v ≈ (3,2, −31,5) — like ved SV-vingens SØ-hjørne) | h40/h85/h345 | h40: hele fronten fra SV på avstand — solid trepanel-seksjon m/ stor grønn pilplakat vest for glassfronten, «KIWI mini pris 7-23»-skilt, P-skilt (»KUNDEPARKERING KIWI mini pris MAX 1 TIME GJELDER HELE PLASSEN») på øy i forgrunnen, SV-vingens østvegg nært til venstre m/ rulleport + trepaneldører. h85: parkeringsplassen øst m/ trehus-liknende struktur på øy. h345: nærbilde av samme vinge-østvegg fra SØ. |
| Brukerfoto 2025-11-17 (`user_kiwi_fasade_2025_11_17.jpg` / `entrance-2025.jpg`, EUB/Truls Bjørnstad) | visuelt SE for inngang [anslag] | ~315° NV | Inngangsparti: grå fascia m/ horisontale skjøter, grønne «KIWI»+«7-23», grå «mini pris», lyst trebånd under fascia (bøyer rundt hjørnet til østfasade), svart baldakinlinje, inntrukket glassfront m/ svarte rammer, grønn sparkesone, 3 grønne bøtter, metallhåndrekker, A-skilt i forgrunnen, samme KIWI-skilt på østfasaden (høyre), glassfasade øst. |
| EUB-2 «June Bjørn ute fasade 2025» (`eub_june_bjorn_ute_fasade.jpg`) | rett foran dørene [anslag] | ~nord | Skyvedører m/ plakatglass begge sider («KIWI PRESSER PRISENE» — abstrakt i modell), frostede prikkrekker på glass i 2 høyder, grønne bøtter ved dørene, grønn sparkesone. |
| Finn 475524068 (Teiealleen 12), bilde 16 (`finn475524068/16.jpg`) | rett front, ~15–20 m S for fasade [anslag] | ~nord | Rett-front: HC-plass malt på asfalt vest for inngangslinjen, HC-skilt i glass, plantekasse + sykkel + A-skilt rett øst for dør, flomlys på fascia vest, skilt «KIWI mini pris 7-23» over inngang, glassbåser m/ mørke panelinnslag, håndrekker langs fronten. |
| Commons / øvrig | — | — | Ingen direkte bakside-/nordfoto funnet i jakten (negativt funn); nord/bakside kun taklinje + satellittservicestripe NV. Østfasaden er skjult bak naboblokk fra offentlig vei — kun skrått sett i brukerbildet. |

Åpningstidene i foto «7-23» stemmer med OSM `Mo-Sa 07:00-23:00` `[R]`.
**Ikke dokumentert ved KIWI** (derfor ikke kopiert fra REMA/kjede generelt):
Posten (ingen tag/foto), EV-lading (ingen ved KIWI), dedikert sykkelparkering
(kun sykkel ved plantekasse sett — 4 bøyler modellert [anslag]), pant-automater
(kun innvendig standardantakelse — grunt interiørskall, ingen produktklutter).

### Observasjoner (2025-renovering)

- **Front (−v, lav-v veggen):** grå fascia m/ horisontale + vertikale skjøter;
  kanal-bokstavskilt «KIWI» (grønn) + «mini pris» (grå, to linjer) + «7-23»
  (grønn) over inngangen (u≈20–28); lyst trebånd under fascia over hele
  fronten, bøyende rundt SE-hjørnet til østfasaden; lagdelt svart
  baldakinlinje over glasset; inntrukket portal m/ skyvedører flankert av
  plakatglass; svarte sprosser; grønn sparkesone nederst; frostprikker i
  2 høyder; 3 grønne bøtter ved dørene; galv håndrekker langs glasset
  (avbrutt ved inngangspassasjen); plantekasse + A-skilt + sykkel øst for dør;
  HC-felt malt i fasaderaden vest for dør; flomlys på fascia.
- **Vest for glassfronten (SV sett):** solid trepanel-seksjon (u≈12,3–17,7)
  m/ stor grønn plakat m/ pil-geometri, grønn vertikal hjørnestolpe ved
  seksjonens østkant (u≈17,9). Glass også vest for tre-seksjonen.
- **Østfasade (+u):** glassbåser i sørpartiet under trebånd/fascia, samme
  «KIWI mini pris»-skilt på fascia ved sørhjørnet, vinduer i nordpartiet.
- **SV-vingens østvegg (u=3,75, fra pano h40/h345 nært):** rulleport i
  sørenden, to trepanelportdører midt på, personaldør m/ lite tak nord —
  posisjoner [anslag] (±2 m), eksistens [R foto].
- **SV-vingens sørvegg:** trepanel-kledning vest (gammel GLB-posisjon) +
  personaldør (u≈−4,0) m/ trappetrinn.
- **Nord/bakside (v=+10,4):** INGEN direkte foto. Personaldører + vinduer på
  gamle GLB-posisjoner (u≈28,7 / 21,2 / −6,6; vinduer 26,3 / 16,2);
  vareleverings-rulleport m/ dokk + 2 avfallscontainere er **[anslag]**
  (plassert NØ, ingen foto). Alcove-dør på nordfløyens sørvegg (u≈−19,9)
  beholdes fra gammel GLB.
- **Vestfløy:** «TEIE-GAARDEN»-skilt (gull, sans-geometri akseptert [anslag])
  på sørvingens vestvegg; vinduer på vestveggene; avfallscontainere vest
  (gammel GLB-posisjon, [anslag]).
- **Tak:** 6 tak-enheter på gamle GLB-posisjoner omregnet EN→(u,v)
  (senter/størrelse fra gamle bounds; EN-boksen rotert til u/v-boks —
  dokumentert transformasjon). Ingen solcelle dokumentert.
- **Parkering:** rektangulær asfaltflate SØ/S for bygget m/ hvite båslinjer
  (fasaderad + sør-rad + midtgang-streker), HC-felt foran dør, P-skilt med
  «MAX 1 TIME» på øy ved SV-vingens østvegg, trehus-øy øst-midt på plassen
  (funksjon `[U]` — modellert som lite trehus m/ skråtak), steinmur +
  stolpe/kjetting-gjerde langs østkanten, grønn stripe langs sørkanten mot
  Smedstuvegen. DTM ved bygghjørner 0,00..+0,33 over datum 194,3 →
  plate-topp z≈+0,22, bunn −0,45.

### Modellen

- Skript: `tools/visual-data/build_kiwi_nannestad.py` —
  `blender -b --factory-startup -P tools/visual-data/build_kiwi_nannestad.py -- --overwrite`
- Master `.blend`: `asset-workspace/Nannestad-KIWI-2025.blend`,
  SHA-256 `00e5a493896a3602ed22564080d7678d7204066200ecfb106a429c645e55599d`
  (3429216 bytes). Gammel `asset-workspace/Nannestad-KIWI.blend` er urørt.
- GLB: `apps/world-viewer/public/assets/landmarks/kiwi_nannestad.glb`,
  SHA-256 `da86a08f10b4e03bb0c22fae831dceff799622523e54cd2cdd10ba1076f56562`
  (2812276 bytes), registrert på **samme** `studies.json`-nøkkel
  `osm:way:1006508940` (`also [osm:way:617695492]` beholdt, anker
  611738,654/6677562,225 og datum 194,3 **uendret**). Kun `sha256` +
  `x_axis_en` er endret i `studies.json`.
- Akser: origin = studies-ankeret på bakken (datum 194,3). Blender +X = u
  (az 120,85°, EN-enhet (0.8585, −0.5128)), +Y = v (az 30,92°,
  (0.5138, 0.8579)), +Z opp — rett-hendt par (det +1,0). Frontfasaden er
  veggen ved lav v vendt −Y. `x_axis_en=[0.8585,-0.5128]` (tidligere
  EN-aligned `[1,0]` er **fjernet** — feil akse ville speilet bygget).
- Innhold: to prism per way (z 0–4,31) + parapet til 5,16 + takdekke;
  materialer per fløy — mørkegrå lamell (0.051, 0.053, 0.055) m/ skjøtlinjer
  som geometri, trepanel (**savant-avvik:** (0.25, 0.155, 0.072) i stedet for
  oppdragets (0.178, 0.102, 0.047) — oppdragets verdi rendret for mørk mot
  Finns solbelyste lyse bånd i begge QA-solretninger; ny verdi innenfor
  fotoområdet, se Kontrollert), grønn aksent #28AA3C lineær
  (0.021, 0.402, 0.045), skiltgrønn #3AB23E lineær (0.042, 0.445, 0.048).
- Front: trepanel-seksjon + abstrakt grønn pilplakat (pil-geometri, ingen
  logo), grønn hjørnestolpe ved seksjonens østkant, glassfront som tynne
  bokser (dybde 0.06) navngitt `Storefront_glass` + sprosser cc 1,55 +
  transom z 2,33 + grønn sparkplate; portal m/ side-plakatglass (abstrakte
  hvite/grønne paneler m/ pil), skyvedører i egen gruppe
  `Entrance_door_glass` (lysere glassmateriale `GlassDoor` α0,55 — EUB-2
  viser interiør-gjennomlysning i dørene), frostprikker i 2 høyder,
  håndrekker (galv rør på stolper), 3 grønne bøtter ved dør.
- Skilt som Blender tekst-geometri (ingen PNG): «KIWI» (størrelse 0.78 →
  cap ≈0,56 m) + «mini pris» tolinjers grå + «7-23» grønn over inngang på
  fascia; samme «KIWI mini pris» på østfasaden (face +X); «TEIE-GAARDEN»
  gull på vestvegg (sans-geometri — foto viser serif [anslag]); alle
  tekst-mesher: convert → `ensure_uv` → rotasjon bakt før join
  (`transform_apply` rotation) — GLB-noder bærer identitet.
- Sider: øst-endefasade vinduer + skilt; NØ-bakside personaldører + vinduer
  + [anslag] rulleport/dokk/containere; SV-vinge østvegg rulleport +
  trepaneldører + personaldør (SV h40) m/ panelskjøter; SV-vinge sør
  trepanel + dør; alcove-notch behold posisjon.
- Tak: 6 RoofUnits på omregnede posisjoner (se ovenfor), ingen solcelle.
- Interiør grunt: gulv/bakvegg/himlingslist + 3 tomme hyllerekker, ingen
  produktklutter (viewer `dress()` dekker uansett bak
  `Storefront_glass`/`Entrance_door_glass`/`Window_KIWI`).
- Parkering (`Ground`-gruppe): tykk asfaltplate (topp +0,22, bunn −0,45) —
  ett polygon-prisme fra fronten SV→SØ + øst-lot + stripe foran SV-vingen
  og øst for den; båslinjer cc 2,6 dybde 5,0 (fasaderad + sør-rad +
  midtgang-streker), HC-felt m/ symbol-blokk foran dør (vest for dør,
  Finn), P-skiltstolpe «P / MAX 1 TIME» på øy ved vinge-østvegg, trehus-øy
  øst-midt (46, −19,5), steinmur-lav kant + gjerdepæler/kjetting øst,
  grønn stripe sør, plantekasse + A-skilt ved dør (sesong), 4 sykkelbøyler
  øst for dør [anslag], 3 grønne bøtter ved dør.
- Alle custom-mesher (prism/tekst/pil/tak) har UV-lag (`ensure_uv()`) —
  viewer merger per materiale.
- **Endringer vs. eksisterende GLB:** EN-aligned → u/v-aligned akser;
  124 noder → 13 grupper; PNG-skilt (`Sign_KIWI`-plan) → tekst-geometri på
  front + øst (nytt); parkering nå eksportert (før kun i `.blend`);
  interiørprodukter fjernet (tomme hyller); vognskjul-rammer fjernet
  (ikke i oppdragets byggliste, ikke synlig ved inngangen i 2025/Finn/SV —
  trehus-øya øst er beholdt som kontraktens `[U]`-struktur i stedet);
  SV-vinge østvegg-detaljer (rulleport/trepaneldører/panelskjøter) tilføyd
  fra savants eget pano-opptak; bakside-levering [anslag] tilføyd.

### Sett i viewer

`npm run build:world-viewer` PASS (exit 0; dist-staget GLB har samme
SHA-256 som master-GLB). Ingen viewer-kode/`landmarks`-endringer gjort.
(`?place=`-preset for KIWI er ikke lagt til i denne runden — kun
bygg-verifisering krevet; visuell kontroll i viewer gjenstår som
oppfølging, jf. Usikkert.)

## Kontrollert

- **Egen verifisering av research (savant, ikke overtatt blindt):**
  fotspor omregnet fra kompilerte artefakt `678c5960…` og kryssjekket mot
  oppgitt (u,v)-liste (≤0,02 m); OSM node 6053105848 + way-tags via API-XML
  (`ref:norgesgruppen=642960`, `bygningsnr` 7003048/7004036);
  eksisterende GLB parslet (124 noder, bounds, RoofUnit-/Sign-/dør-sentre
  EN→(u,v) omregnet — inngang u≈25,6 bekreftet); UTM med TM-serie prosjektet
  (anker-reversjonsfeil <0,1 m) — pano-uv og POI-uv beregnet;
  Street View `PdF0…` gjenåpnet i ekte Chrome (browse-MCP): URL-redirect
  bekrefter pano-ID + eksakt posisjon 60.2191265,11.0166067, heading 85h,
  dato aug. 2026; h40/h85/h345 lest som bilder (h40: vinge-østvegg nært +
  P-skilt-øy + front på avstand; h85: øst-parkering + trehus-øy).
  Finn 475524068 bilde 16 + bruker/EUB-bilder lest på nytt.
  **Merk:** pano-punktet (u≈3,2, v≈−31,5) ligger formelt ~0,3 m inne i
  SV-vingens fotspor-hjørne (TM-usikkerhet) — reelt på veistripen rett øst
  for vingen; QA-kameraet ble derfor plassert på stripen (5,4, −33,2).
- **Bygg:** headless Blender 4.5.17, `--overwrite`-guard (samme mønster som
  REMA); gammel master `.blend` urørt (tidstempel uendret).
- **GLB-parsing etter eksport:** 13 noder, alle identitet (ingen
  rotasjon/translation på GLB-nivå), 29 materialer, 0 bilder (ingen
  teksturer), **alle mesher har TEXCOORD_0**, bounds Blender
  X −24,48..53,27 / Y −36,80..12,72 / Z −0,45..5,80. Node-navn
  `Storefront_glass`, `Entrance_door_glass`, `Window_KIWI` bevart for
  viewer-`dress()`.
- **Cycles-QA i separat scene** (master-`.blend` åpnet lesemodus, QA-gjenstander
  ikke lagret): 8 standardvinkler + dedisert vinge-østvegg-vinkel,
  `/tmp/opencode/kiwi_qa_*.png` (+ `kiwi_qa_panoH40_wide.png`,
  `kiwi_qa_wingeast.png`). Fire runder m/ fiks i modellaget:
  (1) inngangsdører svart void → portalramme + lysere `GlassDoor`;
  skilt-bakplater fjernet + skiltstørrelser økt; vest-plantekasse som sto i
  HC-feltet fjernet; HC-symbol hevet over blå felt (z-fight);
  (2) trepanel lysnet (se ovenfor); (3) vinge-østvegg panelskjøter tilføyd
  etter dedikert QA (veggen var for glatt mot SV h40).
  Sammenlignet mot bruker/EUB (inngang, plakatglass, prikker, bøtter),
  Finn 16 (HC, plantekasse/sykkel/A-skilt øst, flomlys, rett-front-rytme)
  og SV h40/h85 (tre-seksjon + pilplakat, P-øy, vinge-østvegg, øst-lot).
  Ingen speiling: alle skilt lesbare korrekt vei i QA (front/øst/vest).
- **Viewer:** `npm run build:world-viewer` PASS; staget dist-GLB
  SHA-256 stemmer m/ master. Chrome/WebGPU-visuell kontroll i viewer er
  **ikke** kjørt i denne runden (kun bygg) — se Usikkert.
- Ingen påstand om fotorealisme eller oppmålt nøyaktighet.

### Uavhengig savant-godkjenning 2026-12-13

- **Helhet (masse/fotspor/høyde/akser): GODKJENT.** Fotspor fra registrert
  artefakt, rett-hendt (u=az120,85 / v=az30,92), takplan 4,31/parapet 5,16
  konsistent m/ DOM-DTM. Bevis: `kiwi_qa_frontSW.png`, `kiwi_qa_aerial.png`.
- **Sider (front/skilt, øst, vest, SV-vinge, bakside): GODKJENT MED
  MINDRE ANMERKNINGER.** Front/inngang/skilt/plakatglass/prikker/bøtter/
  håndrekker stemmer m/ bruker+EUB+Finn; østfasade m/ sign + sideglass
  stemmer m/ brukerbildets høyre side; vinge-østvegg (rulleport +
  trepaneldører + panelskjøter) stemmer m/ eget SV h40-opptak
  (`kiwi_qa_wingeast.png`); TEIE-GAARDEN lesbar og ikke speilet
  (`kiwi_qa_west.png`). Anmerkninger: nord/bakside-levering er [anslag]
  uten foto; portal-inntrukkethet er modellert som utstående ramme
  (prismeveggen er solid — ekte nisje ville vært okkludert); interiør er
  usynlig bak glass/prisme i QA (viewer-`dress()` dekker). Bevis:
  `kiwi_qa_frontFinn.png`, `kiwi_qa_entrance.png`, `kiwi_qa_east.png`,
  `kiwi_qa_north.png`.
- **Parkering: GODKJENT MED MINDRE ANMERKNINGER.** Plate m/ bås-system,
  HC-felt, P-øy, trehus-øy, steinmur/gjerde øst og grønn stripe leses
  korrekt i luftvisning og stemmer m/ SV h40/h85 + Finn (HC/plantekasse).
  Anmerkninger: trehus-funksjon [U]; eksakte bås-/øy-posisjoner [anslag]
  (±2–3 m); plateklipp mot SØ-veiene er [anslag] ≥3 m fra senterlinjer
  (ikke vei-målt i denne runden). Bevis: `kiwi_qa_aerial.png`,
  `kiwi_qa_panoH40_wide.png`.
- **Skilt: GODKJENT.** Tekst-geometri (INGEN PNG/logo), korrekt siktet på
  alle tre fasader, størrelser innen oppdragets cap-krav for «KIWI»,
  lett lesbar i QA. TEIE-GAARDEN i sans (foto: serif) er dokumentert
  [anslag]. Bevis: `kiwi_qa_frontFinn.png`, `kiwi_qa_east.png`,
  `kiwi_qa_west.png`.
- **Blokkerende avvik: ingen.**

## Runde 2026-12-13 (kameramatching, OSM-kant og Super VL)

- **Kilder i denne runden:** Street View-pano `PdF0_ijIx2qO4jY4LcjuCw` åpnet i offisiell visning: nyeste opptak aug. 2026 (også sep. 2023, apr. 2019) – kun orientering, ikke eksportert. Tillatte foto: `user_kiwi_fasade_2025_11_17.jpg` og `eub_june_bjorn_ute_fasade.jpg` (Canon EOS 1100D, EXIF 2025-11-17) samt Finn 475524068 (publisert 2026-10, opptaksdato UKJENT). Ingen nye foto funnet på Mapillary/KartaView/Commons i denne runden.
- **Kameramatching (estimert, ikke oppmålt):** front (25.6,-33.0,2.3) → (25.6,-9.5,2.1) 46 mm; skrå (31.5,-16.5,1.8) → (24.8,-9.8,2.0) 38 mm; nær (25.6,-12.4,1.65) → (25.6,-9.5,1.65) 45 mm. En andre runde med nærmere kamera ble målt dårligere og forkastet.
- **Restavvik (edge-overlay, fast oppløsning, andel referansekant innen radius):** front 16,9 % / 23,2 % / 32,5 % (2/5/10 px), skrå 25,4 % / 34,1 % / 48,9 %, nær 23,4 % / 25,9 % / 29,8 %. Dette er øvre grense for avvik; foto inneholder trær, biler og interiør som ikke finnes i modellen. Sammenligningsbilder: `compare_front.jpg`, `compare_user.jpg`, `compare_eub.jpg`.
- **OSM-korreksjon av uteområdet:** OSM-fotsti 282279475 ligger 0,03 m fra den gamle parkeringsplaten (asfalten dekket fortauet). Østkanten er klippet 1,5 m vest for fotstiens senterlinje (PLATE østhjørner (50.6,-12.0)/(48.8,-27.0)), og østlige båslinjer er klippet tilsvarende.
- **Nye hasher:** master `asset-workspace/Nannestad-KIWI-2025.blend` `3a58997d…`; GLB `apps/world-viewer/public/assets/landmarks/kiwi_nannestad.glb` `b9cfc98b…` (2 809 772 bytes), oppdatert i `studies.json` under `osm:way:1006508940`.
- **Viewer:** `npm run build:world-viewer` PASS. Åpnet i Chrome mot `127.0.0.1:5173` med `?place=kiwifront` / `?place=kiwi` uten konsollfeil, men KIWI-GLB ble ikke observert lastet i ressurssporet i denne sjekken – visuell bekreftelse av KIWI i viewer er derfor IKKE fullført.
- **Super VL (nvidia/nemotron-3.5-super-vl-120b-a12b) på faktiske bildevedlegg, parvis A=foto/B=render:**
  - Front: silhuett/tak GODKJENT; glass/inngang/skilt MÅ RETTES (mørkt glass, skiltplassering); parkering MÅ RETTES (bl.a. HC-symbol); kantstein/vei GODKJENT.
  - Skrå inngang: silhuett/tak GODKJENT; glass/inngang/skilt MÅ RETTES (skiltlesbarhet, trepanel, glasspaneler); parkering GODKJENT; kantstein/vei GODKJENT.
  - Nær inngang: IKKE SAMMENLIGNBAR – utsnittet er for ulikt (person/prisskilt/bøtter mangler i renderen).
  - Ingen korreksjonsrunde er kjørt og re-verifisert etter denne vurderingen.
- **Korreksjonsrunder 2026-12-14 (etter Super VL):** glass-alfa senket (Glass 0,85→0,38→0,28, GlassDoor 0,55→0,42), «mini pris» økt (front 0,34→0,40, øst 0,28→0,32), HC-feltet fikk eget rullestolpiktogram (hjul-ring + sete/rygg/ben/hode), og interiørlyset ble gjort selvlysende. Edge-overlay ble marginalt bedre: front 35,2 %, skrå 51,7 %, nær 29,8 % innen 10 px (fra 32,5/48,9/29,8). Ny GLB `631fccd7…`, master `388918e0…`; `studies.json` oppdatert.
- **Super VL runde 2 og 3:** «mini pris» vurdert som bedre/lesbar; glasset fortsatt for mørkt (uendret på tross av alfa 0,28); HC-/rullestolpiktogram i vinduene mangler fortsatt; parkering GODKJENT i begge par; silhuett GODKJENT i skråvinkelen; kantstein/vei IKKE SAMMENLIGNBAR. Nærbildet er fortsatt IKKE SAMMENLIGNBAR pga. utsnitt. Glasset kan ikke bli gjennomsiktig uten å bryte den solide prismeveggen bak (samme begrensning som portal-nisjen); videre alfa-justering er derfor ikke en løsning.
- **Runde 2026-12-14 (strukturell åpning):** frontveggen ble utspart med boolean (u4,0–35,0, v−9,9–−4,5, z0,3–3,3), interiøret utvidet til hele fronten (30,4 m) med lysende himling, hyller og to HC-vindusskilt. Super VL: HC-vindusskiltene kan ses og er **GODKJENT**, parkering/kantstein/vei og kjerne-masse GODKJENT, men glasset fortsatt for mørkt.
- **Runde 2026-12-14 (klarere glass):** Glass (0,35/0,40/0,45) alfa 0,14, GlassDoor alfa 0,25. Super VL: fortsatt ikke gjennomsiktig nok i render – **MÅ RETTES**; skiltene ses som flater, ikke lesbare. Glasset er nå så klart materialet tillater uten å fjernes helt; resten er en begrensning i EEVEE/alfa-visning, ikke geometri.
- **SE-anneks fjernet 2026-12-14 (brukerinstruks):** den sørøstlige metallkledde massen (u31,36–35,81, v−9,50–−13,91) ble fjernet under 2025-ombyggingen, men lå fortsatt i kart-/OSM-fotavtrykket. FOOT_S er rettet; fronten er nå uten den høyre grå blokken.
- **Endelig GLB:** `d975dbbd…` (master `.blend` `f3bf556b…`), `studies.json` oppdatert. Edge-overlay front 36,2 %, skrå 48,8 %, nær 29,9 % innen 10 px. Glasset er til slutt lyst og nesten klart (alfa 0,14/0,25), men Super VL vurderer det fortsatt som ikke gjennomsiktig nok i render; parkering, kantstein og HC-vindusskilt er godkjent.

## Usikkert / neste steg

- Nord/bakside: vareleveringsport/dokk/containere **[anslag]** — ingen
  foto; stedsmåling eller gårds-foto trengs. Personaldør-/vindusposisjoner
  bak er gamle GLB-verdier (ikke foto-verifisert).
- Østfasade nordparti + vestfløy vindusrytme er **[anslag]** (kun skrått
  foto / gamle GLB-posisjoner).
- SV-vinge østvegg: rulleport/trepaneldører/personaltdør eksisterer [R SV],
  men nøyaktige posisjoner/bredder er [anslag] (±2 m).
- Trehus-øy øst er funksjon **[U]** (vognskjul? lager? pumpehus?) —
  modellert som lite trehus; foto fra øst-parkeringen ville avklart.
- P-skilt-plassering er triangulert fra pano (bæring) [anslag] (±2 m).
- Parkering: kant mot Smedstuvegen/serviceveier er [anslag]-klippet;
  DTM småskala-variasjon kan flyte/begrave platen lokalt (topp +0,22 er
  forprosess-mål p95; sørkant −0,29 kan stikke).
- Inngang: portal-nisje er flat-forvrengt (se over); skyvedør-automatikk,
  fjærprosent og prikk-mønster er forenklet abstrakte.
- «TEIE-GAARDEN»-skrift er sans-fundament i stedet for foto-seriff;
  skilt-bokstavstørrelser er innenfor foto-området, ikke målt.
- Trehus/skilt/bøtter/plantekasser er sesong-preget dressing fotografert
  2025–2026 — transient tilstand.
- Viewer-visuell kontroll (`?place=`-preset finnes ikke ennå for KIWI) og
  sink/flyt mot DTM i viewer gjenstår — neste runde bør kjøre Chrome
  WebGPU-standard + `renderer=webgl2` fra SV-/Finn-vinkler og evt. legge
  til `?place=kiwi`-preset. GLB-eksport er ikke byte-deterministisk →
  hash i `studies.json`/denne doc-en må fornyes etter ethvert rebuild.
