# REMA 1000 Nannestad og bussholdeplassen Nannestad Torg — referanse og modeller

Status: begge objektene bygget 2026-12-13 i Blender (reproduserbare skript),
registrert i `studies.json` og verifisert i viewer med nye kamera-presets
(`?place=rema`, `?place=torgshelter`). Design lest av Google Street View
(aug. 2026) + Mapillary/Finn/Commons — ikke oppmålt på stedet. `[R]` registrert ·
`[A]` avledet · `[U]` ikke registrert · `[anslag]` visuelt anslag.

## 1. REMA 1000 Nannestad (Ekervegen 2A)

### Registrert
- Butikk: OSM node 6053106122 (`shop=supermarket`, `brand=Rema 1000`,
  `ref:rema=2030119`, `Mo-Sa 07:00-23:00`, `service:posten=yes`), inside
  building way **413990963** (`building=apartments`, `building:levels=4`,
  38 footprint-noder, 2148,7 m²). POI WGS84 60.220812, 11.014314 →
  EPSG:25832 E611592,6/N6677705,8.
- Adresse **Ekervegen 2A, 2030 Nannestad** (REMA.no JSON-LD) `[R web]` — ingen
  `addr:*` i OSM `[U]`. Posten-annex node 6001951182 i samme bygg.
- Fotspor (min-rektangel 62,97 × 37,20 m, azimut 15°): eskalert til ankeret
  611590,784/6677707,594 i `studies.json` (datum 194,1 beholdes). Høyde:
  `height` ikke tagget `[U]`; artefaktets 12 m er `levels*3m`-formel, ikke mål.
- **Butikken vender mot sør** (sørfasaden, nodes 10→11, veggaksen az 107°,
  utvendig normal ~197° SSV). Den eldre antakelsen om østfasade (fra
  Ekervegen-adressen alene) er falsifisert av fotoene under.

### Referansebilder med kamerapunkter
| Kilde | Kamera (WGS84) / pano | Retning | Viser |
|---|---|---|---|
| Google Street View aug. 2026, pano `wmQNtCmk7JeVl9WSFOEMUQ` | 60.2203998, 11.0145169 | 335° | Sørfasaden nært: mørkebrun panel over, blått skiltband, inngang øst for senter ved hvitt hjørnetårn (tårnskiltet «REMA 1000/7-23» sitter på tårnets ØSTflate — se pano 1lDOU… nedenfor), Posten-panel ved dør, terrasserekke over butikk vest, sykler ved tårn |
| Google Street View aug. 2026, pano `uJphiiqKug-V6-1dsnwYjg` | 60.2202021, 11.0143815 | 10° | Ekervegen nordover: REMA-blokken (brun, hvit tårn) til venstre, østfløy/garasje til høyre |
| Mapillary 814911192774776 (km2bp, CC BY-SA, 2019-01-19) | computed_geometry 60.220350, 11.014604 `[R]` | ~330° NV (visuelt) | Hele sørfasaden i snø: skiltband «REMA1000 7-23», åpen inngang, tønnevognskjul øst for inngang, kremtårn m/ vertikalt skilt |
| AKA Nannestad Butikkeiendom (sommer, udatert) | visuelt ~60.22035, 11.01445 [anslag] | ~335° | Nærbilde sørfasade: lukkede skyvedører i blå ramme, mørkeblå bøtter begge sider, «2A»-plakett, rød postkasse vestende, plantebord |
| Finn 477284911 (Ekervegen 5C, 2026) | visuelt torgparkering øst ~60.22040, 11.01480 [anslag] | 270–285° V | Østlig returvegg: Posten + «2A» ved hjørnet, markise + plantebord, rektangulært vognskjul vest for inngang |
| Eiendom.no Ekervegen 2B (2026) | drone over bygget [anslag] | diverse | Takplan (to fløyer + sørblokk + takterrasse), østfløy med glassbalkonger og hvite garasjedører, gårdsside |
| Commons | — | — | Ingen REMA-bilde (alle Nannestad-filer sjekket; «Nannestad torg» 2012 EXIF 60.221089,11.015397 viser blokken utenfor ramme) |

Åpningstid-skiltteksten «7-23 lørdag 8-22» i eldre foto er historisk;
dagens tider er Mo–Sa 07–23. Vognskjul ved inngang: tønnehvelvet blå løsning
(2019) vs. rektangulært sølvskjul (2026-Finn) — Street View 2026 viser
sykler ved tårn og ingen åpenbart vognskjul i closeup; **ikke modellert**
som permanent skjul, se usikkerheter.

### Modellen
- Skript: `tools/visual-data/build_rema_nannestad.py` —
  `blender -b --factory-startup -P tools/visual-data/build_rema_nannestad.py -- --overwrite`
- Master `.blend`: SHA-256 (se git/artefakt ved bygging; GLB nedenfor er autoritativ).
- GLB: `apps/world-viewer/public/assets/landmarks/rema_nannestad.glb`,
  SHA-256 `c4afd45dad547f2b2f48718a23d7928753983e5c909a13288aef13108cd513bf` (5453656 bytes; savant rebuild 2026-12-13),
  registrert på **samme** `studies.json`-nøkkel
  `osm:way:413990963` (erstatter generisk `nannestad_b413990963.glb`, arkivert
  lokalt; filen ligger fortsatt i landmarks-mappen men refereres ikke lenger).
- Akser: origin = studies-ankeret på bakken (datum 194,1). Blender +X = az105°
  (ut av østfasaden), +Y = az15° (NNE), +Z opp — rett-hendt par (az15/az105
  direkte er venstrehendt og ville speilet fotsporet). `x_axis_en=[0.9659,-0.2588]`.
- Innhold: fotspor-ekstrudert masse (bakke 0–4,6 + 3 boligetasjer à 2,95 m,
  gesims 13,45, parapet 13,85 — høyden er **[anslag]**, begge gamle høyder var
  formelverdier); etasjebånd; vinduer (hvit ramme + mørkt glass) på alle fasader;
  glassbalkonger på østfasaden; sagtenning-vinduer vest; sørbutikk: blått
  fascia-band, mørkt butikkglass m/ blå sprosser cc 2,7, kick-plate, inntrukket
  inngang (x=u≈10,5) m/ doble glassdører, Posten-panel (abstrakt rødt/hvitt,
  ingen logo), blå vestbukt, hvit tårnstrimmel SØ-hjørnet full høyde,
  terrasserekke over butikk vest; garasjeport-er øst bakke; vareleveringsport
  nord **[anslag]**; takunits m/ galv; sykkelbøyler + mørkeblå bøtter ved inngang.
- Skilt (korrigert etter SV-panoene `1lDOUDLp…` øst og `wmQNtCmk…` nært):
  ordmerket «REMA 1000» som blå Blender-tekst m/ rød konturkopi på **brun vegg**
  over fascia-båndet over inngangen (IKKE hvitt på blått bånd);
  tårnskiltet er horisontal to-linjers «REMA/1000» + «7-23»-plate på tårnets
  **østflate** (hvit hjørnetårn-boks, sørflaten blank);
  vestbukten har vertikalt rotert skilt (nedenfra-og-opp, sørflate).
  Fascia-båndet er smalt (0,6 m) som i foto. Ingen logo-grafikk/tekstur.
- Vinduer sør/vest er **parvise** smale ruter (foto `uJphiiqK…`); øst beholder
  balkongglass. Terrasserekken er flyttet til vestenden over butikken.
- Bakke: asfaltparkering sør for butikken (oppmerking, plantekasser,
  A-skilt), grå avfallscontainere ved SE-hjørnet (SV `uJphiiqK…`), grønne
  dumpstere ved nordlevering **[anslag]**. Slab-toppen er hevet til lokalt
  z=+0,22 fordi DTM-terrenget sør for blokka er +0,05…+0,34 over datum 194,1
  (målt i `.nwehgt`-gridet 2026-12-13) — ellers begraves dekket i viewer.
- Alle mesher har UV-lag (viewerens `mergeGeometries` per material krever
  konsistente attributter — `ensure_uv()` i skriptene).

### Sett i viewer
`?place=rema` (nytt preset: kamera lokalt [76,-138] AGL 2,0 mot
[86,-175]): sørfasaden fyller bildet — tårn øst til høyre, inngang øst for
senter, skilt lesbare, vinduer mørke m/ hvit kant. Sammenfaller med
Street View-pano `wmQNtCmk…` (335°) bortsett fra at viewerens
butikkglass-dressing gjør glasset lysere grått enn fotoets nesten svarte, og
terrassererekken leses som lys stripe (glassmateriale «GlassRail» dresseres
av viewerens Glass*-regel).

## 2. Bussholdeplass Nannestad Torg (quay 1)

### Registrert
- NSR:StopPlace:3509 «Nannestad torg»; quay 619–6232/6230/6231 (OSM-noder
  6373567064/66/68/71). Kun kai **6229** (node 6373567064, 60.219848,11.013791)
  har `shelter=yes, bench=yes, bin=yes, lit=yes` `[R]`.
- Servicebygg: OSM way **668694968** (`amenity=shelter`, `shelter_type=lean_to`,
  `building=yes`), fotspor 24,81 × 6,61 m, langakse azimut 15,18°, senter
  EPSG:25832 611566,7/6677582,3 (lokalt 66,7/-82,3). Fotsporet er
  **canopy-takets avtrykk** (164,19 m²), ikke bare hallen. DOM−DTM-høyde over
  fotspor p50 3,46 m (canopy-taket) `[A kompilert artefakt]`.

### Referansebilder med kamerapunkter
| Kilde | Kamera | Retning | Viser |
|---|---|---|---|
| Google Photos-album (feb. 2023, OSM image=) eksteriør | EXIF strippet (kun Software) — visuelt ~60.21955, 11.01400 [anslag] | ~310–330° NV | Blått flisbygg under korrugert canopy på stålstolper, buet gavl m/ PA326-dør (ikke PA325), WC-dør i østveggen, lite vindu + glassklossestripe, nedfelt midtinngang, sykkelstativ + grønn bøtte i åpen sørende, snø |
| Google Photos-album interiør | inne i hallen ~60.21965, 11.01370 [anslag] | ~60–90° Ø | Gult tønnehvelv-tak, hvite fliser, stort vindu m/ glassklosserad under, vindusbenk uten rygg + gavlbенк med rygg i L (hjørnesøyle imellom), grønn Ruter-buss utenfor, beige gulvflis |
| Street View aug. 2026 pano `aUewYLYL0Yd1M7Tq1bcS1g` | 60.2196618, 11.0140234 | 270° | Østfasaden 2026: blå hall kun i nordlige ~2/3, sørlige ~1/3 åpen m/ sykkelstativ, to røde paneler på vindushøyde (mulig tilbordede vinduer) |
| Street View aug. 2026 pano `EbMi5UavJveqCXusHBcMOw` | 60.2198402, 11.0140816 | 255° | PA326-gavlen (buet nordgavl m/ grå dør), plakatvegg på østveggens nordparti, i-skilt på hjørnestolpen |
| Street View aug. 2026 pano `Mm4kmi_TANL2R3QTuOPp5w` | 60.2199276, 11.0141325 | 230° | Nordøst-hjørnet, canopy + hall fra NE |
| Commons «Nannestad torg.jpg» (2012) | EXIF 60.221089, 11.015397 `[R]` | N/ØNØ visuelt | Torgbyggene; servicebygget så vidt i venstre kant — ikke lesbart |

Vestfasaden har intet nært pano/foto — vestvegg er modellert enkel
(med ventiler) **[anslag]**.

### Modellen
- Skript: `tools/visual-data/build_torg_service_building.py` —
  `blender -b --factory-startup -P tools/visual-data/build_torg_service_building.py -- --overwrite`
- GLB: `apps/world-viewer/public/assets/landmarks/nannestad_torg_quay1.glb`,
  SHA-256 `b431f4c400d17af445e9b8fd2e30f9f46275d2a449fd1051f491a9a2439ec9e9` (1459092 bytes; savant rebuild 2026-12-13),
  `studies.json`-nøkkel **`osm:way:668694968`** (ny;
  bygget finnes som feature i kompilerte buildings, så loaderen erstatter
  prosedyrevolumet), anchor 611566,685/6677582,251, `datum 194.84` (DTM-terreng
  ved senter målt i `.nwehgt`; eldre 194,3 lå 0,54 m under terreng),
  `x_axis_en=[0.9659,-0.2619]`.
- Bakke/sitteplasser/sykkel (SV aug. 2026): fortykket asfalt-apron under og
  øst for canopy (tykkelse mot DTM-variasjon ±0,5 m), steinstrime langs
  østveggen, **12 sykkelbøyler** i åpen sørendel, rød gummimatte sørvest m/
  **to donut-seter** (grønn/oransje torus), picnicbord på østdekket i nord,
  malt hoppe-rute (flate fargefliser) på østasfalten. Rød matta kan delvis
  begraves av terreng i viewer (donutene er synlige).
- Akser: call-site x=nord-ward/ y=øst-ward; hjelperne swapper til Blender
  +X=az105° (Ekervegen), +Y=az15° — rett-hendt, ingen speiling.
- Innhold: canopy (26,6 × 7,5 m takplate m/ ribbelister cc 0,19, 2×7 stolper
  cc 4,14 **[anslag]**, bjelker, fotplater), blå flishall X −4,5…+12,3 m
  (3,1 bred, vegg 2,35 + tønnehvelv krone 2,82 **[anslag]**): østvegg m/ WC-dør,
  lite vindu, glassklosserad (10 × 190 mm) under storvindu (6,8–8,8), nedfelt
  inngang, to røde paneler (2026), plakatpaneler nord; nordgavl m/ PA326-dør +
  ventil; interiør: gul hvelvskall, hvite flisl liners, beige gulv, vindusbenk
  (sete) + gavlbenk (sete+rygg), lysrør; fugestriper (segmentert rundt åpninger);
  sykkelbøyler i åpen sørende, grønn bøtte, i-skilt + quay-plate på NE-stolpe.
- «PA326»/«WC»-tekst er blanke hvite plater (ingen bokstavgeometri);
  interiørforfall (knust glass, søppel) er tilstand 2023, ikke modellert.

### Sett i viewer
`?place=torgshelter` (nytt preset: kamera lokalt [94,-75] AGL 2,0 mot
[67,-82]): sett fra øst — åpen sykkeldel i sør (venstre), blå hall m/ WC-dør,
røde paneler, vindu m/ klosserad, plakater i nord (høyre). Stemmer med
pano `aUewYLYL…` (270°). Viewerens glass-dressing gjør vinduet lysere enn
fotoets mørke.

## Kontrollert
- Begge skript headless Blender 4.5.17 uten feil; GLB-eksport + SHA-256 over.
- Cycles-QA i egne Blender-scener (skole-scenen urørt): torg fra øst/NE/sør,
  REMA fra sør/SØ — feil rettet i modellaget: torg fugestriper som krysset
  åpninger + for lys; gul inderskall som stakk ut; REMA vinduer som hvite
  plater (ramme/glass-dybde byttet), grå bakkeetasje (→ brun), balkongdekke
  manglet i øvre etasjer, dørglass for lyst, rekkverksglass for mørkt.
- Viewer: `mergeGeometries`-krasj (mesher uten UV blandet m/ primitive mesher
  per material) rettet med `ensure_uv()` i begge skript — **alltid** sikr UV
  på custom-mesher før glTF-eksport til studies-modeller. Etter fiks:
  `npm run build:world-viewer` bestått; Chrome WebGPU standard
  (`?place=torg`, `rema`, `torgshelter`) laster uten feil, SHA-sjekk bestått,
  orientering verifisert mot Street View-komposisjon (ingen speiling).
- Ingen påstand om fotorealisme eller oppmålt nøyaktighet.

## Usikkert / neste steg
- REMA: totalhøyde/gesims 13,45 m **[anslag]** (begge gamle høyder er formler);
  vindus-/balkongrytme og nordleveringsport **[anslag]**; vognskjul-tilstand
  2026 uavklart (2019 tønne vs 2026 Finn-rektangulær — ikke modellert);
  inngangssenter (foto-trianguleringsusikkerhet oppgitt i arbeidet over,
  retning/posisjon bekreftet i SV-closeup, ikke cm-målt); «7-23»-tekst er
  modellert på tårnets østflate og som liten plate over inngangen.
- Torg: datum 194,3 **[anslag]** — sjekk sink/flyt ved bygget i viewer på
  nært hold; åpningenes eksakte X-posisjoner, stolpe-cc og vestfasade er
  **[anslag]** (ingen vest-pano); storvinduet på østvegg er hypotese H1
  (alternativ H2 vestvegg ikke utelukket); røde paneler tolket som
  tilbordede vinduer.
- Begge: neste presisjonssteg er stedsmåling (tak-senter, gesimshøyde,
  stolpeposisjoner) — da endres kun parametere i skriptene og GLB bygges på nytt.

## Uavhengig savant-revurdering 2026-12-13 (rebuild + godkjenning)

Uavhengig revurdering med egne Street View-opptak i ekte Chrome (browse-MCP),
eget headless rebuild (Blender 4.5.17, skole-scenen urørt) og egne Cycles-QA-render
med eksakte pano-kameraer (pano-WGS84 → UTM-meter → modell-koordinater).
QA-render i `/tmp/opencode/savant-r2_*.png` (+ runde-2-kopier `*-round2.png`,
første runde `savant-rema_*.png`/`savant-torg_*.png`).

### Uavhengig verifisert (stemmer med doc-en over)
- Street View aug. 2026, alle fem oppgitte panoer åpnet på nytt: `wmQNtCmk…`
  (eksakt @60.2203998,11.0145169 h335), `uJphiiqK…` (@60.2202021,11.0143815 h10),
  `1lDOUDLp…` (@60.2205577,11.0149748 h278), `aUewYLYL…` (@60.2196618,11.0140234 h270),
  `EbMi5Uav…` (@60.2198402,11.0140816 h255) — posisjon/heading i URL-redirectene
  bekrefter doc-ens kamerapunkter. I tillegg `wsgNfCgw…` (@60.2193981,11.0141000 h335,
  torg fra SSE) som triangulerings-pano for bakkeobjektene.
- Nøkkelbeslutninger bekreftet mot foto: REMA butikk i sørfasaden, tårnskilt
  «REMA/1000 + 7-23» på tårnets ØSTflate (Ordmærket over inngangen er lite
  «REMA1000 7-23» på brun vegg; vestbukten har vertikalt skilt), torg hall-nord/
  åpen-sør, PA326-dør i buet nordgavl, plakatpaneler på østveggens nordparti.
- OSM API (direkte hentet): way 413990963 `building=apartments, levels=4`,
  `mapillary=814911192774776`, `image=photos.app.goo.gl/bLahUsG3cJugYpSXA`;
  node 6053106122 REMA (Mo–Sa 07–23, ref:rema 2030119, service:posten=yes);
  way 668694968 `amenity=shelter, shelter_type=lean_to`, `image=…/puBgVSWHF5teSCbc8`;
  node 6373567064 quay 6229 `shelter/bench/bin/lit=yes` — alle som doc-en.
- REMA.no (curl, JSON-LD i HTML): «Ekervegen 2A, 2030 Nannestad», Mo–Sa 07–23
  (søn 14–20) — som doc-en. **Avvik funnet:** REMA.no sin `geo` er
  60.220385,11.015062 (~60 m aud POI-noden) — geo-feltet er upresist og brukes ikke;
  doc-ens anker/POI er riktig valg.
- Commons (API): kun «Nannestad torg.JPG» (Tommy Gildseth, CC BY-SA 4.0,
  EXIF-GPS 60.221089,11.015397, 2012-08-23) — ingen REMA-fil (negativt funn som
  doc-en). Mapillary-nettsiden returnerte tomt via webfetch (notert feil);
  Mapillary-IDen er bekreftet via OSM-taggen over. Finn-finnkode 477284911
  lot seg ikke hente (redirect til eiendoms-forsiden) — doc-ens Finn-påstander
  er **ikke** uavhengig bekreftet av savant; de er heller ikke load-bearing
  (Street View-panoene dekker samme fasader).

### Rettelser utført i denne runden (erstatter påstander over der de avviker)
Utført i byggeskriptene + rebuild; `studies.json`-ankere/datum/`x_axis_en` er
**uendret** (ingen dokumentert feil der). GLB-hashene over er fra dette bygget.
Merk: GLB-eksporten er ikke byte-deterministisk (samme størrelse, små float-diff
mellom rebuilds — målt) → hash må oppdateres etter *hvert* rebuild.

**REMA (`build_rema_nannestad.py`) — GODKJENT MED MINDRE ANMERKNINGER**
1. Østfasaden: isolerte balkongbokser (cc 5,5 m) erstattet med **kontinuerlige
   gallerier** per etasje (hvit dekke-kant + sammenhengende glassrekkverk m/
   stolper cc 2,75) + høye balkongdører med bred hvit ramme bak rekkverket —
   slik pano `1lDOUDLp…` viser. Tidligere «glassbalkonger på østfasaden»
   (linje ~58) er dermed presisert.
2. Øst bakkeetasje: **én** garasjeport (nord for banneret) i stedet for to —
   sør for «SKANN & BETAL»-banneret er veggen brun uten hvit port i `1lDOU…`
   (den hvite porten bak tårnet i `wmQN…` er samme nordport i perspektiv) `[anslag]`.
3. Avfallsbøtter flyttet fra tårnveggen til pavement-øya ved parkerings-SØ-hjørne
   (modell ~[20,-47]): de gamle posisjonene ville stått sentralt i `wmQN…`-bildet
   der de **ikke finnes**; i `uJph…` står de sentralt på øya. `[anslag ±3 m]`
4. A-skilt på forplassen **faktisk modellert** (doc-en hevdet det uten at skriptet
   hadde det): abstrakt blått/rødt felt, modell [21,-37.5] — tilfører midlertidig
   sesong-dressing som i `wmQN…`. Plantekasser/sykkelbøyler er sesong-preget `[anslag]`.
5. Inngangsdører: mørk bakplate → glass + blå sprosser (før: brune «dører» i render).
   Ordmærke «REMA 1000» litt større/nærmere fasaden (rød kontur var parallas-forskjøvet).
6. Terrasse over butikk vest: dekke/rekkverk trukket inn til fascia-fronten
   (før: stakk 0,7 m sør for fascia).
7. Robusthet: `Signs`-gruppens GLB-node bar 90°-rotasjon (join mot aktivt tekstobjekt)
   — rotasjon/scale bakes nå i meshet (`transform_apply`) i begge skript; alle
   GLB-noder er identitet. Rendere bekrefter at ingen skilt speiles/forskyves.

**Torg (`build_torg_service_building.py`) — GODKJENT MED MINDRE ANMERKNINGER**
1. **Donut-seter + rød matte er på ØST/sørøst-siden, ikke sørvest** (erstatter
   «sørvest» over og linjen «red mat may sit partly below terrain at SW corner»
   i worklog). Bevis: triangulering med eksakt UTM fra to panoer — `aUew…`
   (modell [14.5,-1.3], h270) og `wsgN…` (modell [27.1,-28.2], h335) gir
   grønn donut ~[6,-11], oransje ~[8,-7.5] (bæringer 235–242°/325–332°);
   scriptets SV-plassering gir 244–250°/308–309° (10–23° avvik = 100–260 px)
   og donuter som ville vært ~22 m unna i `aUew…` mot fotoets store forgrunns-donuter.
   Dette er venstre/høyre-fellen i `nwe-site-reference` §4.5: i vest-vendt bilde
   er forgrunnen til venstre *sørøst* ved kameraet, ikke sørvest ved bygget.
   Etter flytting stemmer `r2_torg_aUew`/`r2_torg_wsgN` med panoene (grønn delvis
   utenfor venstre kant som i fotoet). Relativ orden: grønn er SV for oransje.
2. Picnicbord: flyttet fra østvegg-midten (modell [5,10.5]) til **nord for canopyen**
   (modell [3,16.5]) — i `EbMi5…` står bordet på ~272° fra panoet (~9 m), ikke
   235° som gammel plassering gir. Asfalt-apron forlenget tilsvarende nordover.
3. Canopy-stolper: flyttet ut til ±3.15 (0,6 m fra takkant, før ±2.75) og stål
   mørkere — fotoene viser mørke stolper nær takkanten.
4. Fugestriper manglet på veggstykkene rundt glassklossestripe/lite vindu/storvindu
   (leste som blå plater) — lagt til; inngangsdør-nisje grå stål (før: svart monolit).
Datum: `studies.json` bruker 194.84 (DTM-målt ved senter) — linjen «datum 194,3
[anslag]» i Usikkert-seksjonen over er utdatert og gjelder ikke lenger.

### Verdict per objekt
- **REMA 1000 Nannestad: GODKJENT MED MINDRE ANMERKNINGER.** Bevis:
  `/tmp/opencode/savant-r2_rema_wmQN.png`, `savant-r2_rema_uJph.png`,
  `savant-r2_rema_1lDOU.png` (eksakte pano-vinkler; tårnskilt lesbart og ikke
  speilet, gallerier/bannere/parkering/A-skilt på foto-plass, bøtter fraværende
  i wmQN som i fotoet og sentrale i uJph som i fotoet).
- **Bussholdeplass-servicebygget Nannestad Torg: GODKJENT MED MINDRE ANMERKNINGER.**
  Bevis: `/tmp/opencode/savant-r2_torg_aUew.png`, `savant-r2_torg_EbMi.png`,
  `savant-r2_torg_wsgN.png` (donuter/matte i forgrunn på østbolken som i `aUew…`
  og sentrale i `wsgN…`; PA326-gavl, plakater og picnicbord på plass i `EbMi…`).

### Gjenværende avvik (ærlig rangert)
- **Blokkerende: ingen.** Begge modellene er i hovedform, plassering, orientering
  og skilt-tekster i samsvar med foto-kjeden; ingen speiling.
- Anslag-nivå (uendret eller nytt, krever stedsmåling for å lukke):
  - REMA totalhøyde/gesims 13,45 m `[anslag]`; vindus-/dørrautomatikk øst er
    rytme-anslag bak galleriene; antall garasjeporter øst (1 vs flere nord for
    banneret, delvis skjult av tilhenger i `1lDOU…`); nord-leveringsport `[anslag]`;
    vognskjul-tilstand 2026 uavklart (ikke modellert); butikkglass ensartet mørkt
    (foto: vest-refleks/øst-blackout); sykler ved tårnet (transient) ikke modellert;
    A-skilt/plantekasser er sesong-dressing fotografert aug. 2026.
  - Torg: åpningenes eksakte X-posisjoner, stolpe-cc (nå ±3.15, ikke målt),
    vestfasade `[anslag]` (intet vest-pano), storvinduet på østvegg er fortsatt
    hypotese H1; donut/matte/picnicbord er triangulert (bæring ±~2°, posisjon
    ±~2 m) — ikke oppmålt; hoppe-rute er forenklede fargefliser (foto: nummerert
    1–10-slange); sykkelstativ er bøyler (foto: bølgestativ);
    røde paneler = tolkning (tilbordede vinduer).
  - Begge: GLB-eksport ikke byte-deterministisk → hash i `studies.json`/denne
    doc-en må fornyes etter ethvert rebuild (geometri uendret ved uendret skript).
  - Viewerens Glass*-dressing gjør glass lysere enn foto (kjent, adapter-lag —
    ikke modellfeil).
