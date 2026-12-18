# NWE Spatial Debugger

Et selvstendig lokalt program for å undersøke FORGE-eksporter uten NWE-webappen,
Vercel eller en kjørende spillmotor. Nettvisningen sammenholder 3D og FKB
med samme kartutsnitt, målestokk og akser. Data er lesbare, ikke skrivbare.

## Lokal oppstart

Node.js 22.12 eller nyere:

```sh
cd tools/spatial-debugger
npm ci
npm test
npm run build
NWE_DEBUG_DATA=/absolutt/sti/til/eksport npm start
```

Åpne http://127.0.0.1:7871/ på PC-en. Endre port med
`NWE_DEBUG_PORT`. Tjenesten lytter som standard bare på loopback. Åpne FKB-panelet for
sammenligning; da hentes valgte kartlag fra Kartverket. Terreng, GLB og rapport
er lokale. FKB-oppslag sender kartutsnittet til Kartverket, ikke modellfiler.
Bruk `?fkb=0` for kun 3D. Et tomt kart er ikke dokumentasjon på at et objekt mangler.

- Drei, panorer, velg et delområde eller vis hele terrengområdet med 250 m fliser.
- Sammenlign kart og 3D side om side eller legg dem over hverandre.
- Velg en referanse og et tilsvarende punkt i 3D for fortegnet øst-/nordavvik.
- Eksporter JSON-bevis med visningsinnstillinger, måling, status og kontrollsummer.

### Mobil på lokalnettet

Legg til `NWE_DEBUG_LAN=<PC-ens private IPv4-adresse>` ved oppstart, og åpne
`http://<PC-ens-IP>:<port>/` fra samme Wi-Fi. Bruk kun et betrodd lokalnett.
Tjenesten binder bare den valgte lokale adressen og loopback; det finnes ingen
offentlig deling, innlogging eller MCP over HTTP. Kontrollerte filer verifiseres
med SHA-256 også i nettleseren på vanlig lokal HTTP.

På mobil vises et forenklet terrengnett, maksimalt 257 × 257 punkter, uten å
endre kildegrunnlaget eller bygningsmesh. Visningen tegner bare nye bilder ved
endring. Bruk **Velg bygg** og trykk i kartet for å se bygnings-ID.

### A/B sammenligning av to eksporter

```sh
NWE_DEBUG_DATA=/sti/til/eksportA NWE_DEBUG_DATA_B=/sti/til/eksportB npm start
```

På bred skjerm vises A og B side om side med samme kamera. På mobil bytter
du med knappene A/B; B lastes ikke før du velger det. FKB-panelet følger
det viste datasettet (A i delt visning).
Bruk `?mode=single` for å tvinge enkelvisning selv med to datasett.

## MCP for Codex eller OpenCode

Bruk lokal stdio. Eksempel på prosjektkonfigurasjon for OpenCode:

```json
{
  "mcp": {
    "nwe-spatial-debugger": {
      "type": "local",
      "command": ["node", "/absolutt/sti/tools/spatial-debugger/mcp.mjs"],
      "environment": {"NWE_DEBUG_DATA": "/absolutt/sti/til/eksport"},
      "enabled": true
    }
  }
}
```

For andre stdio-klienter er kommandoen `node /absolutt/sti/mcp.mjs`, med
samme miljøvariabel. Nettleserserveren trenger ikke være startet.

### MCP-verktøy (v0.2.0)

| Verktøy | Funksjon |
|---|---|
| `dataset_info` | Kildeversjon, koordinatsystem, avgrensning, høydegrunnlag og antall bygg |
| `verify_dataset` | Beregner SHA-256 fra filene, kontrollerer GLB og teller trekanter uavhengig |
| `list_buildings` | Bla i eller filtrer diagnostiske bygg og PLY-kontrollsummer |
| `terrain_coverage` | Tell faktiske rasterprøver og vis dekning per flis |
| `measure_offset` | Beregn signert øst/nord og avstand mellom to punkter |
| `elevation_stats` | Elevasjonsstatistikk (min, max, mean, median, stddev, percentiler) for hele flisen eller delområde |
| `elevation_profile` | Elevasjonsprofil langs en linje mellom to punkter |
| `cross_section` | Tverrsnitt ved konstant østing eller nording |
| `analyze_buildings_glb` | Detaljert GLB mesh-analyse: trekantantall, verteksantall, bounds, materialer per bygg |
| `validate_geometry` | Grunnleggende geometrisk validering: degenerate bounds, manglende normaler/UVs, trekantantall vs manifest |
| `compare_datasets` | Sammenlign to debug-eksporter (A/B): manifest, terreng, bygg. Krever `NWE_DEBUG_DATA_B` |
| `generate_evidence_report` | Generer omfattende bevisrapport med verifisering, statistikk, geometrivalidering |
| `laz_info` | Analyser LAZ-fil: header, punktantall, bounds, klassifisering, intensitet |
| `laz_compare` | Sammenlign to LAZ-filer: punktantall, bounds, klassifisering, intensitet |
| `laz_density_grid` | Beregn punkt tetthetsnett fra LAZ-fil |
| `analyze_glb_performance` | Analyser GLB for GPU-yteevne: trekanter, draw calls, teksturbruk, estimert GPU-minne |
| `estimate_render_cost` | Estimer rendingkostnad for nåværende scene basert på geometristatistikk |
| `analyze_terrain_performance` | Analyser terrain.bin for rendingyting: trekanter, vertekser, bufferstørrelser, LOD-anbefaling |
| `run_qa` | Kjør omfattende QA-sjekker på debug-eksporter |
| `quick_health_check` | Rask helsesjekk - returnerer true hvis eksportert data passerer grunnleggende QA |

MCP kan ikke kjøre kommandoer, bla gjennom andre mapper, hente WMS eller
endre modeller. Velg en pålitelig lokal eksportmappe ved oppstart.

## Eksportkontrakt (FORGE R8-formatet)

Programmet tar inn tre filer med faste navn og forutsetter EPSG:25832 /
NN2000. Det er en forbruker, ikke en erstatning for FORGE-kompilatoren.

- `manifest.json`: `version`, `origin` [øst, nord, høyde], `bounds`
  [vest, sør, øst, nord], `width`, `stride` i meter, `coverage` [0–1],
  `terrainSha`, `buildingsSha`, `buildings` [{id, site, faces, voids, plySha}].
- `terrain.bin`: kvadratisk raster med little-endian float32, én verdi
  per cellesenter, rad 0 i nord, NaN ved manglende dekning.
- `buildings.glb`: selvforsynt GLB; lokale x/y/z er henholdsvis
  øst, høyde og sør relativt til manifestets origin. Mesh-navn matcher bygg-ID.

Nettvisningen støtter bare det avtalte eksportformatet, ikke rå LAZ. LAZ
kan analyseres med egne MCP-verktøy; serveren tilbyr ikke katalognavigering. Visuell plassering og et lukket
diagnostisk volum er ikke produksjonsgodkjenning eller landmåling.

### Lag en ny pakke fra FORGE-resultater

Kjør med FORGE sitt Python-miljø med NumPy, rasterio og trimesh:

```sh
python export_bundle.py --dtm /sti/dtm.tif --version 'FORGE <git-sha>' \
  --output /sti/ny-debugmappe /sti/rapport-1.json /sti/rapport-2.json
```

Eksportøren kontrollerer PLY-kontrollsummer og trekantantall, bruker
rapportenes målte origo og nekter å overskrive en eksisterende eksport.
DTM må allerede være nordvendt, kvadratisk og ha høyder i NN2000.

## Utvikling

```sh
npm test          # Kjør tester (krever TMPDIR workaround på noen systemer)
npm run build     # Bygg nettvisning (Vite)
npm run mcp       # Start MCP-server manuelt
```

### Filstruktur

```
tools/spatial-debugger/
├── main.mjs              # Enkelvisning (3D + FKB)
├── compare.mjs           # A/B sammenligningsvisning
├── serve.mjs             # HTTP-server for data og dist/
├── mcp.mjs               # MCP-server (stdio)
├── dataset.mjs           # Datalasting og verifisering
├── analysis.mjs          # Avanserte analysefunksjoner
├── performance.mjs       # Ytelsesprofileringsverktøy
├── qa.mjs                # QA-validering
├── laz-analysis.mjs      # LAZ punkt-sky analyse
├── fkb-review.mjs        # FKB WMS sammenligningspanel
├── fkb-review-geometry.mjs # FKB geometrihjelpere
├── fkb-themes.json       # FKB lagtemaer
├── export_bundle.py      # Python-eksportør fra FORGE
├── package.json
├── vite.config.js
├── index.html            # Enkelvisning HTML
├── compare.html          # A/B sammenligning HTML
└── dist/                 # Byggede assets (generert)
```

## Begrensninger

- Kun lesbar visning og analyse; ingen redigering av data.
- Terreng og bygg er diagnostiske, ikke landmålt.
- FKB WMS er kartbilde, ikke vektordata; tomme felt ≠ manglende objekter.
- LAZ-analyse bruker utvalg (default 100k punkter) for hurtig respons.
- Ytelsesestimater er grove anslag, ikke målte verdier.
- QA-sjekker validerer struktur og konsistens, ikke geografisk nøyaktighet.
## Lokal standard for Nannestad

På utviklingsmaskinen bruker nettleseren på http://127.0.0.1:7871/ og Codex-tjeneren
`nwe-spatial` katalogen `~/.config/nwe-spatial/current`. Lokalvisningen starter ved
innlogging som `nwe-spatial-debugger-local.service`. Den eksisterende A/B-tjenesten
på 7872 har egne data og en egen bygget versjon. For å oppdatere kun den lokale
visningen fra denne katalogen, kjør `npm test`, deretter
`npm run build -- --outDir "$HOME/nwe91-data/local-dist"` og
`systemctl --user restart nwe-spatial-debugger-local`. Bytt current-lenken og
start lokaltjenesten på nytt ved bytte av eksport. Gamle visninger kan lastes på nytt.

- Trykk / for å søke etter ID eller bygningstype. Bruk pilknappene for å gå mellom treff.
- En direktelenke som `/#osm:way:1006510363` åpner ett bygg. Velg **Høydeprofil**
  for et tverrsnitt. Den hvite linjen er modellens tak. Trykk på en kilde for å
  skjule eller vise serien. Tomme intervaller mangler observasjoner.
- **Vis bygget i FKB** åpner samme utsnitt i kartet. Kartlagene ligger under Kartlag.
  `?fkb=0` deaktiverer kartpanelet. De fire 3D-lagene byttes i minnet.
- **Kildeavvik ≥ 2 m** betyr at minst én DOM-, laser- eller fotoserie har et
  medianavvik på minst to meter i absoluttverdi fra modellen med minst fem
  sammenlignbare intervaller. Opptaksår, vegetasjon og flere taknivåer kan forklare avvik.
- MCP med `NWE_DEBUG_COMPACT=1` gir seks lesende verktøy. Bruk
  `inspect_buildings` med `filter=deviation`, `filter=estimate` eller
  `query=1006510363`. Fem treff er standard. Ingen filstier er nødvendig.
  Positive avvik betyr at datakilden ligger over modellen.
- `NWE_DEBUG_DIST` kan angi en egen ferdigbygget nettvisning.
  `node offline.mjs /sti/til/eksport` lager en selvstendig spatial.html der.
  Eksisterende fil overskrives ikke. FKB-kart krever fortsatt nett.

Manifestets valgfrie inspection-felt beskriver visningsmodellen.
face_ends er kumulative trekantgrenser for tak, vegger og detaljer i én indeksert mesh.
Uten disse grensene vises geometrien samlet. Profiler, funksjoner og høydekilder er
diagnostikk. De er ikke en landmålings- eller bildegodkjenning.

### PBR-kandidater fra FORGE

En modell med flere materialer kan ha flere glTF-primitiver under samme bygnings-ID.
For v6 er extras.nweLayer 0 for tak, 1 for vegger og 2 for detaljer. Lagvalgene
skjuler tilhørende primitiver uten å laste inn geometrien på nytt. Objekter med
ruhetskart beholder materialets ruhet og metallfaktor. Kledning og takmateriale
er visningsvalg, også når de vises i resultatet fra inspect_buildings.
