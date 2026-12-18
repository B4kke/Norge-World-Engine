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
`NWE_DEBUG_PORT`. Tjenesten lytter bare på loopback. Åpne FKB-panelet for
sammenligning; da hentes valgte kartlag fra Kartverket. Terreng, GLB og rapport
er lokale. FKB-oppslag sender kartutsnittet til Kartverket, ikke modellfiler.
Bruk `?fkb=0` for kun 3D. Et tomt kart er ikke dokumentasjon på at et objekt mangler.

- Drei, panorer, velg et delområde eller vis hele terrengområdet med 250 m fliser.
- Sammenlign kart og 3D side om side eller legg dem over hverandre.
- Velg en referanse og et tilsvarende punkt i 3D for fortegnet øst-/nordavvik.
- Eksporter JSON-bevis med visningsinnstillinger, måling, status og kontrollsummer.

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

| MCP-verktøy | Funksjon |
|---|---|
| `dataset_info` | Kildeversjon, koordinatsystem, avgrensning, høydegrunnlag og antall bygg |
| `verify_dataset` | Beregner SHA-256 fra filene, kontrollerer GLB og teller trekanter uavhengig |
| `list_buildings` | Bla i eller filtrer diagnostiske bygg og PLY-kontrollsummer |
| `terrain_coverage` | Tell faktiske rasterprøver og vis dekning per flis |
| `measure_offset` | Beregn signert øst/nord og avstand mellom to punkter |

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

Én eksportmappe lastes om gangen. Rå LAZ, katalognavigering og andre
FORGE-utdata er ikke støttet direkte. Visuell plassering og et lukket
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
