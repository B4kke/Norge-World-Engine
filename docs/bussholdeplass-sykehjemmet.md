# Bussholdeplass ved Nannestad sykehjem — referanse og modell

Status: modell bygget 2026-12-13 i Blender (reproduserbart skript), plassert i
viewer for begge kjøreretninger. Designet er lest av Google Street View-fotografier
(aug. 2026) fra Preståsvegen FV1611 — ikke målt på stedet. Alt som er anslag er
merket **[anslag]**; registrerte data er merket med kilde.

## Hvor holdeplassene er (registrert)

To kaier, én stoppested (NSR:StopPlace:3529 «Nannestad sykehjem»):

| Kai | OSM-node | WGS84 | EPSG:25832 | Betjener | Kilder |
|---|---|---|---|---|---|
| 6270 (NV-side) | 1357053129 | 60.221807, 11.019850 | 611895.8 / 6677825.9 | trafikk mot sentrum (VSV) | OSM `shelter=yes, bench=yes, bin=yes, lit=no`; NVDB-skilt 512 obj 83882663 |
| 6271 (SØ-side) | 2862170219 | 60.221722, 11.020116 | 611910.8 / 6677816.9 | trafikk bort fra sentrum (ØNØ) | OSM `shelter=yes, bench=yes, bin=yes, lit=yes`; NVDB-skilt 512 obj 83882644 + skiltpunkt 83882645 |

OSM-nodene ligger på gang-/sykkelvegen parallelt med Preståsvegen (6,3–6,9 m fra
vegsenterlinjen), ikke i taksenteret. NVDB-skiltpunktene er senterlinje-referanser
og brukes ikke som stolpeposisjon. Viewer-kameraet `place=holdeplass`
(`landmarks.json:11`, kamera lokalt [374,-308] → E 611874/N 6677808, mål [419,-326])
er et kamera-preset, ikke geometri.

## Referansebilder med eksakte kamerapunkter

### Google Street View, aug. 2026 (direkte skurfoto — hovedkilden)

Alle tatt fra kjørebanen på Preståsvegen, «2 Preståsvegen, Teigebyen». Pano-ID og
posisjon står i URL-en; heading er kompassretning fra panoen.

| Pano-ID | Pano-posisjon (WGS84) | Heading | Viser |
|---|---|---|---|
| `EP9DWb5EikVJnxduIetn_Q` | 60.2217796, 11.0201606 | 170° | SØ-sidens skur (6271) i halvprofil, plakatpanel i østenden, sykkelveg og sving vestover i forgrunnen |
| `EP9DWb5EikVJnxduIetn_Q` | samme | 185° | 6271 front på tvers av vegen: mørk ramme, buetak, glassbak, benk, betongpad |
| `EP9DWb5EikVJnxduIetn_Q` | samme | 197°, fov 60 | 6271 nær**: to kontraststriper i glasset (ca. 0,9 og 1,5 m), sete uten rygg mot bakglass, plakatpanel med rød nedre del i østenden innvendig flate, glass i vestenden |
| `KFQT9hX3XbCFGrlzN1AAfA` | 60.2217259, 11.0198106 | 335° | NV-sidens skur (6270) i høyre bildekant: hvitt plakatpanel i vestenden, sykehjemsbygg bak furuene |
| `KFQT9hX3XbCFGrlzN1AAfA` | samme | 25°, fov 75 | 6270 trekvart front: plakatpanel vest, glassbak/sider, benk, svart søppelbøtte ved østenden, pad bak gangvegen |
| `XFWaeQN6eGbUkvU97YYeVw` | 60.2216682, 11.0194458 | 95° | Begge skurene i ett bilde langs Preståsvegen mot ØNØ (6270 venstre kant, 6271 ca. 45 m i sentrum-høyre) |
| `GD5Wr5075ncc0V_LbsPQdw` | 60.2218855, 11.0208658 | 235° | Preståsvegen vestover fra krysset i øst; veggeometri og siktlinje mot 6271 |

URL-mønster brukt for reproduserbar heading:
`https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=<lat>,<lon>&heading=<grad>&pitch=-3&fov=<grad>`
Bildene er kun lest som referanse i nettleseren; ingenting er lastet ned i repoet
eller brukt som tekstur (Street View-lisens).

### Øvrige referanser (kontekst, ingen viser sykehjemsskurene direkte)

- Wikimedia Commons, alle CC BY-SA 4.0, med EXIF-GPS: «Smedstuvegen 1» (60.220506, 11.017444, kurs 88,6° — rundkjøringen og Teievegen-skiltet ca. 250 m vest for kaiene), «Elgvegen sett fra Engelsrudhagan» (60.221083, 11.021000, kurs 139,6° — strukturen i bakgrunnen er garasje/carport, ikke skur), «Teiealleen» (60.217383, 11.013392, kurs 79,0°), «Nannestad torg» (60.221089, 11.015397). Ingen Commons-fil viser holdeplassen ved sykehjemmet.
- Nannestad torg (1): OSM-way 668694968 `image=`-tag (Google Photos, feb. 2023) viser et helt annet, blått flislagt servicebygg med WC — **skal ikke kopieres** til sykehjemsskurene.
- Finn-annonse Smedstuvegen 62 (finnkode 478858478): blått skilt 512 med hvit buss på stolpe ved Nannestad vgs., kamerapunkt visuelt utledet ca. 60.22010, 11.01855 mot Ø (~80–100°). Kontekst for skiltutseende, ikke skurform.

## Hva fotografiene viser (begge sider, samstemt)

- Mørk (tilnærmet svart/bronse) stålramme: bakstolper + to hjørnestolper foran, åpen front mot vegen.
- **Buetak** (tønnehvelv på tvers) i mørkt, sotet materiale, overheng foran og bak.
- Bakvegg: sammenhengende glass i tre felt med vertikale sprosser; **to lysere horisontale bånd** i glasset (kontrastmarkering, jf. Statens vegvesen Håndbok V123: 0,9 og 1,5 m).
- Ende glass i den ene enden; **plakat-/lyskassepanel** i den andre enden — nedstrøms ende på begge sider (6271: østenden, 6270: vestenden). Plakatene er utflytende i nedlastet oppløsning; innholdet er ikke lesbart og modelleres abstrakt (hvitt øvre felt, rød nedre stripe på SØ-siden) **[anslag]**.
- Benk uten rygg: trelemmer på stålbein, mot bakglasset, sentrert mot høyre felt (sett fra front) **[anslag for eksakt plassering]**.
- Liten betongpad under skuret, bak gang-/sykkelvegen med en smal grassone mellom.
- Svart søppelbøtte ved østenden på NV-siden (OSM `bin=yes` også på SØ-siden).
- **Ingen skiltstolpe ved siden av skurene** i panoramiene. Skilt 512 finnes i NVDB (se tabellen over) og rendres av viewerens skiltlag; det er derfor ikke modellert inn i skurassetet.

## Modellen

- Skript: `tools/visual-data/build_bus_shelter.py` —
  `blender -b --factory-startup -P tools/visual-data/build_bus_shelter.py -- --overwrite`
- Master: `asset-workspace/Nannestad-Bussholdeplass.blend`
  (SHA-256 `23a450ad974c4aa718328e321fdce00d66c4fe3cabb26624dd10f033b7cdb329` ved bygging 2026-12-13)
- GLB: `apps/world-viewer/public/assets/landmarks/BusShelter.glb`
  (SHA-256 `4d2250460cba7132ad4db5b2ee5ec69e80f7d59648de9cdae601194ccc853b13`, 400 348 bytes)
- Mål (modellrom, meter): pad 5,40 × 2,30 × 0,12; stolperamme 4,80 × 1,50;
  totalt høyde 2,78 inkl. buetak; glass 0,15–2,37 over pad-topp med bånd ved
  0,90/1,5 m over pad; benk sete 0,45 over pad, 2,60 lang; plakatpanel
  1,46 bred × 2,25 høy i nedstrøms ende (lokal −X); bøtte Ø0,35 h0,65 ved
  motsatt front-hjørne.
  Lengden 4,80 m er **[anslag]** fra vinkelmåling i pano `EP9D…` (ca. 4,6–4,9 m
  avhengig av antatt kameravstand 12 m og skjev synsvinkel) — ikke oppmålt.
  Dybde og høyder er valgt innenfor dokumentert norsk leskurnorm
  (Nannestad veinorm: leskur inntil 5 m × 2 m; V123: fri dybde ≥1,6 m,
  benk 45 cm, glassbånd 0,9/1,5 m) og avstemt mot plasmabredde/høyde i fotoene.
- Akser lokalt: +X mot glassenden (oppstrøms), −X plakatenden (nedstrøms),
  bakglass ved glTF z<0, åpen front mot glTF z>0. Origin i pad-senter på
  bakkenivå. Verdensyaw bakes ikke inn; `traffic.mjs` roterer etter kjørefelt.
- Materialer: `ShelterFrame` (mørk metall), `RoofDark`, `Glass`
  (alpha 0,20, BLEND — navnet treffer viewerens glasshåndtering),
  `GlassEtch`, `BenchTimber/2`, `PadConcrete`, `PosterWhite/PosterRed`,
  `BinDark`, `BoltGalv`. Ingen teksturer, ingen tekst/logo på plakat.
- Plassering i viewer (`apps/world-viewer/src/explore/traffic.mjs`): nærmeste
  punkt på kjørefeltet til OSM-noden (boarding-punkt på gangvegen), deretter
  vinkelrett ut med `best.distance + 3.4` m (minimum 7 m) — senter av pad
  bak gangvegen, jf. fotoene. Dette er avledet plassering **[anslag]**, ikke
  registrert geometri; bussens stopp-m (linjeindeks) endres ikke.

Erstatter den tidligere håndlagde `BusShelter.glb` (25 288 bytes, blank
skiltplate, kun venstre sideglass, ingen pad/plakat) som lå i
`asset-workspace/Nannestad-StreetAssets.blend` (samlingen `GRBusShelter`
beholdes urørt der; standalone benk/bollard/bøtte i den filen er ikke eksportert).
Gammel GLB er arkivert lokalt utenfor repoet ved byggetidspunktet.

## Kontrollert

- Blender 4.5.17 headless: skript kjører uten feil; GLB-parsing bekrefter
  8 noder (`Shelter_Pad/Frame/Roof/Glass/Etch/Poster/Bench/Bin`),
  `Glass` alphaMode BLEND, bounds X −2,70…2,92, Y 0…2,78, Z −1,10…1,20.
- Blender live-QA (egen scene, skole-scenen urørt): Cycles-render front,
  sørvest trekvart (samme vinkel som pano `EP9D…` heading 197) og innvendig —
  buetak uten fascia-rygger, plakatpanel til tak, lesbar benk/glassbånd.
- Viewer: `npm run build:world-viewer` bestått. Chrome-skjermbilder fra
  `?place=holdeplass&graphics=high` (samme kamera før/etter ikke kjørt —
  før-bilde av gammel modell mangler) og `?place=holdeplass&rain=70&graphics=high&renderer=webgl2`:
  begge skurene orientert riktig (åpen front mot veg, plakat nedstrøms),
  pad bak gangvegene, glass transparent i regn, ingen konsollfeil observert
  i #app-teksten. Standard WebGPU-oppstart også kjørt uten feil.
- Ingen påstand om fotorealistisk likhet: en vellykket rendering bekrefter
  ikke beliggenhet (jf. AGENTS.md). Plassering og lengde er estimater med
  kilde over; bekreftelse krever måling på stedet eller oppmålt grunnlag.

## Usikkert / neste steg

- Eksakt tak-senter og avstand til kantstein er ikke registrert noe sted;
  `+3.4 m` fra OSM-noden er valgt fra gangveggeometri i fotoene.
- Skurlengde 4,80 m **[anslag]** (se metode over). Hvis oppmåling blir
  tilgjengelig, endres kun `L` i skriptet og GLB bygges på nytt.
- Plakatinnhold og benkeplassering er abstrakte lesninger av lavoppløslig foto.
- Skilt 512s fysiske stolpeposisjon er ikke verifisert; skiltlaget plasserer
  fra NVDB-senterlinje etter egen presentasjonsregel — separat sak.
