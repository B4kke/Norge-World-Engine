# Smedstuvegen — alle hovedbygg (Blender-pakke)

Status: 23 hovedbygg langs Smedstuvegen i Nannestad sentrum bygget i Blender
4.5.17 (headless) fra ett reproduserbart skript, 2026-12-13. Pakken er
registrert på eksisterende og nye `studies.json`-nøkler. `[R]` registrert ·
`[A]` avledet · `[U]` ikke registrert · `[anslag]` visuelt anslag.

Dette er **ikke** en oppmålt eller fotorealistisk gjengivelse. Fotavtrykk er
registrerte OSM-polygoner, høyder og takflater er avledet fra Kartverket NHM
DOM−DTM på 1 m rutenett, og fasadedetaljene er familiebaserte anslag guidet av
gatebilder. Se «Usikkert» nedenfor.

## Omfang

«Alle hovedbygg langs Smedstuvegen» er avgrenset til bygg hvis fotavtrykk har
senter innenfor ca. 42 m fra en OSM-veg med navn `Smedstuvegen`, pluss de fire
blokkene på østsiden som vender mot gaten fra parkeringsplassen. Garasjer,
uthus, boder og takoverbygg er utelatt. Bygg som allerede har egne detaljerte
modeller (Nannestad videregående skole, KIWI/Teie Gården, Nannestad Torg,
Nannestadhallen, Teiegården, bygdemuseet og Teiealleen 8/10/12/14) er ikke
bygget på nytt.

## Kilder og metode

| Datasett | Rolle | Lisens |
|---|---|---|
| OSM API 0.6-uttrekk, bbox 11.000,60.212,11.030,60.228 (hentet 2026-12-13) | fotavtrykk, bygningstyper, `building:levels`, adressenoder | ODbL 1.0 |
| Kompilert bygningsartefakt `678c5960…` (`apps/world-viewer/public/nannestad-preview-1`) | kanoniske fotavtrykk i EPSG:25832 | ODbL 1.0 |
| Kartverket NHM DTM og DOM, 1 m, EPSG:25832/NN2000 (DTM fra kompilert terrengrutenett; DOM hentet via WCS `wcs.hoyde-dom-nhm-25832`) | høyder og takflater | Kartverket vilkår |
| Poly Haven `grey_roof_01` og `weathered_plank_siding` (lokalt, se `polyhaven/ASSET.md` og `manifest.json`) | taktegl og trepanel | CC0 1.0 |
| Google Street View og Google Maps-oversikt | visuell referanse for etasjetall, takkarakter og fasadeinntrykk | kun referanse, ikke distribuert |

### Laserskanning

NHM DOM/DTM er Kartverkets laserbaserte overflate- og terrengmodell på 1 m
rutenett, og er den høyoppløselige laserscanningen som er åpent tilgjengelig for
flisen. Rå LAZ-punktdata for Nannestad finnes (`NDH Akershus 5pkt 2015`,
`LACH0002`, 5 punkt/m², nominelt 0,25 m), men Høydedata sin eksporttjeneste
krever operatørinnlogging/e-postlevering og Potree-lagringen svarer HTTP 401.
Repoets egen beslutningslogg behandler dette som en åpen operatørproblemstilling
(`docs/proofs/2026-11-01-nannestad-lidar-source-admission.md`), så ingen
credentials er oppfunnet og ingen LAZ er hentet i denne runden.

### Høyder og takflater

Høyder er målt som kvantiler av `DOM − DTM` inne i hvert fotavtrykk, med 1 m
erosjon fra kanten (samme metode som `tools/geo/compile_nhm_dom_building_surface.py`
forbereder for). For bygg med saltak er takflaten tilpasset modellen

```
z(r,s) = zr − a·|s − s0|
```

der `(r,s)` er koordinater langs og på tvers av mønet. For hver kandidatretning
(2° steg) binnes høydene på tvers av mønet, mønelinjen `s0` legges i høyeste
bånd, og `a` og `zr` løses med minstekvadraters. Retningen med best `R²`
beholdes, men tvinges til byggets langakse når avviket er over 10°. Deretter
gjøres en ny tilpasning i den endelige retningen, og `s0`, `a`, `zr`, `R²` og
en hip-indikator lagres. Akseptert møneforskyvning krever `R² ≥ 0,80`,
`|s0| ≤ 0,30 × byggets bredde`, helning 0,12–1,2 og en gesims innenfor
`p25−0,7 … p50+0,5`. Avviste forskyvninger settes til 0 og bruker sentrert møne.

Resultat for de 13 saltakene: `R²` 0,64–0,99, helning 0,33–0,99, møneforskyvning
−1,7 … +1,4 m (kun aksepterte verdier), alle klassifisert som gavl. Flate tak får
gesims = p95 − 0,5 m, slik at parapet og tekniske bokser ender på målt p95.
Dette er **avledede mål**, ikke oppmåling.

## Matriser og koordinatkjeder

Hvert bygg har to 4×4-matriser i `smedstuvegen.json`, under `matrices`:

```
world_to_local : EPSG:25832 (E,N) meter -> lokalt (u,v)
                 [ sin(az)  cos(az)  0  -(sin(az)·E0 + cos(az)·N0) ]
                 [ -cos(az) sin(az)  0   (cos(az)·E0 - sin(az)·N0) ]
                 [ 0 0 1 0 ; 0 0 0 1 ]
local_to_gltf  : Blender Z-opp -> glTF Y-opp  (x,y,z) -> (x,z,-y)
datum_m        : NN2000-bakkekote ved fotavtrykket, brukt som +Z-translasjon
```

`(E0,N0)` er ankeret (fotavtrykkets sentroid), og `az` er asimutet til lokal +X.
Nettvisningen plasserer modellen på `anchor` med rotasjon
`x_axis_en = [sin(az), cos(az)]` og `datum` som høyde. Matrisene er skrevet ut
med 6 desimaler i spec-en, så de er reproduserbare og kan brukes til å
projisere punkter mellom kart og modell.

## Materialer

Taktegl og trepanel bruker lokale Poly Haven-sett med navngitte kart:

| Materiale | Sett | Kart | Skala |
|---|---|---|---|
| `RoofTiles` (saltak) | `grey_roof_01` | diffuse + OpenGL normal | 2,2 m |
| `TimberCladding` / `TimberAccent` | `weathered_plank_siding` | diffuse + OpenGL normal | 1,1 m |

Begge er CC0 1.0. Kildene er lastet ned til 512 px JPEG før innbaking i GLB
(`asset-workspace/.tex-cache/`), slik at hver bygning holder seg under ca.
0,6 MB. SHA-256 for de brukte 1k-kildene:

```
grey_roof_01_diff_1k.jpg              d988fc8e8dcf3d817d15d84e1cb1d9131095184c74c5f7b18b6491103489c2bd
grey_roof_01_nor_gl_1k.jpg            2d37930361e93495706b43b9406744c43c9c86eb1b813562e787f9ead2c429cd
weathered_plank_siding_diff_1k.jpg    dad0442114f1efd9a25195f2e2ac480693c2a6199f3987f4cfac4002b2820fbd
weathered_plank_siding_nor_gl_1k.jpg  229440bb21992d7f97bbbe03f6488e21cc061119ab3774ad0c30e352c9690a74
```

Øvrige materialer (plaster, glass, betong, metall, teglsokkel) er fargede PBR-flater
uten tekstur. Glassmaterialene heter `Glass*` slik nettvisningens glassbehandling
finner dem.

## Byggene

Alle 23 er bygget med `tools/visual-data/build_smedstuvegen_housing.py` fra
`engine/world/nannestad/smedstuvegen.json`. Etasjetallet er fasaderytmen brukt
i modellen (ikke registrert sannhet unntatt der OSM har `building:levels`).

| OSM way | type | stil | etg | gesims | møne | datum | az | fotavtrykk | nærmeste adresse | GLB | SHA-256 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 617695500 | apartments | apt4_flat | 4 | 12.25 | 12.25 | 196.21 | 211.0 | 493 m² | 5 | 621 kB | `4ef2b9dfa65600147666d16f9962ce7080355fe2880cc03bb65ae5e1adfa8d28` |
| 617695501 | apartments | apt4_flat | 4 | 12.20 | 12.20 | 196.17 | 121.0 | 484 m² | 1, 3 | 621 kB | `eed50560325f252a73136c60bebdce11bdaafa727f1164bec42f9499ec50c4a9` |
| 1006510363 | apartments | apt4_flat | 4 | 11.80 | 11.80 | 196.18 | 211.0 | 480 m² | 3, 1 | 621 kB | `125ebf330ff16b520792c1ee3ce7e48566087e448763388d25c83b0c99a64b93` |
| 617695502 | commercial | commercial | 2 | 8.22 | 8.22 | 195.21 | 120.4 | 450 m² | – | 228 kB | `be130776db382154b1b81324a94564459891819672171229719e946f2b6e861c` |
| 1006509397 | apartments | apt_gable | 3 | 6.46 | 8.66 | 194.11 | 330.1 | 261 m² | 14A, 14B | 569 kB | `79cdd510ed1292642a111f0f56cdf04e7a75dc9fc0126ab3cf1ed20ba2259398` |
| 1006508307 | apartments | apt_gable | 2 | 6.15 | 8.04 | 194.15 | 340.6 | 164 m² | 46A, 46B | 441 kB | `e4c5e05f01c448636fe4f6ff1a24415dbd80045f8378d08319a53a92f96f2a63` |
| 1006508308 | apartments | apt_gable | 2 | 6.14 | 8.07 | 194.13 | 160.6 | 163 m² | 48A, 48B | 441 kB | `a8a22e6c1aef5d5f1c803958104a60206cfc4216ffc51abeaca697e4880254ba` |
| 1006508309 | apartments | apt_flat | 2 | 7.17 | 7.17 | 194.22 | 339.8 | 238 m² | 52A, 52B | 126 kB | `47dad82108a898d5613989f21d386304237ff9f2ead3f8c5b8144acfa5f6592d` |
| 1006508310 | apartments | apt_flat | 2 | 7.13 | 7.13 | 194.14 | 340.4 | 234 m² | 50A, 50B | 118 kB | `4132132e5efb5ecf12f106fbefbddc12e59837dfbe85609a76c4663b0ad88b92` |
| 1006507884 | apartments | apt_gable | 3 | 6.74 | 8.72 | 194.43 | 159.1 | 383 m² | 18A, 18B | 603 kB | `1440283b53833ffb1691a0ff474fc0d75de62174809edc551cc50bf2d09ed3ad` |
| 1006507733 | apartments | apt_gable | 3 | 6.74 | 8.70 | 194.16 | 158.9 | 383 m² | 26A, 26B | 579 kB | `c15ad9b301bef41ebb90debb638df1ec184393a42550b1026e4f39c182eed6e4` |
| 1006509815 | apartments | apt_flat | 3 | 9.18 | 9.18 | 194.82 | 30.4 | 611 m² | 62, 60 | 320 kB | `62c4cbfa47ee8d27ccea3e9e17ade87de094e9a8a6a5f5f72c1dbec9f3b3d24e` |
| 1006509816 | apartments | apt_gable | 2 | 6.02 | 7.77 | 194.50 | 300.2 | 249 m² | 60, 62 | 496 kB | `36443a3072fdda42766ccbe4ab18539c5f96ed202a1fcab76c54bf59a48e8820` |
| 1006508016 | terrace | terrace_gable | 2 | 6.13 | 8.11 | 193.80 | 102.0 | 165 m² | 34A, 34B | 465 kB | `152b398b7ea346c44fa332a7ccaa546bf09353efe042c3d34d1e414d961b5c4c` |
| 1006508017 | terrace | terrace_gable | 2 | 6.27 | 8.16 | 193.78 | 102.4 | 161 m² | 36A, 36B | 465 kB | `ca308aa2575537f561cb9be74202dfc877cae9a239d294e5e3c8a68d445a019f` |
| 1006508018 | terrace | terrace_gable | 2 | 6.09 | 8.02 | 193.90 | 329.4 | 164 m² | 44A, 44B | 465 kB | `4581aea4f5375e8eaa0b84d25cf642e1b8da9515e0cbc1c6528a0d8707c64e39` |
| 1006508019 | terrace | terrace_gable | 2 | 6.25 | 8.09 | 193.81 | 149.6 | 162 m² | 42A, 42B | 463 kB | `ba7fcaaa16407b4c0e38c0d33c63c072ec03e9021b9127d31902ac21597c6e05` |
| 1006508120 | terrace | terrace_flat | 2 | 8.40 | 8.40 | 193.22 | 250.2 | 237 m² | 40A, 40B | 281 kB | `f875fc45f7153c7050693fe5743f12e010b803b746c77f08a62e9d1f283646ea` |
| 1006508122 | terrace | terrace_flat | 2 | 8.46 | 8.46 | 193.21 | 250.0 | 237 m² | 38A, 38B | 318 kB | `460ef82f5438e8a8b3470ebfe32729391828a593bd57d65297ca47398bfb0171` |
| 1006505738 | house | house_gable | 2 | 3.87 | 6.54 | 194.08 | 256.3 | 111 m² | 54A, 54B | 285 kB | `40b6ee4b52c4ecb6d543d30e139d03fc62b9aed5ee78c92ddda5a1cf35b70805` |
| 1006505741 | house | house_gable | 2 | 4.14 | 5.21 | 193.52 | 253.0 | 139 m² | 56, 44B | 276 kB | `f59bf878164910ebf28d59e44515294b0445a544f154be39eac232c17a999472` |
| 1006506005 | house | house_gable | 2 | 2.70 | 7.24 | 196.12 | 205.5 | 164 m² | – | 295 kB | `527d5444881d4f2f19c22cc4ac723b0a26973c5db1320dd0f8574b2b28f98083` |
| 1006505754 | yes | utility | 1 | 2.60 | 2.60 | 194.24 | 64.3 | 228 m² | 8 | 70 kB | `95ac71ce9b0a7f07691adc153b72cfaf6fe1359b98cb29c86f3744fec6dd8059` |

### Adresser

OSM har adressenoder i gaten, ikke på byggenes omriss. Tabellen over viser de to
nærmeste `addr:street=Smedstuvegen`-nodene med avstand under 30 m til
fotavtrykket `[A]`. Det er en pekepinn, ikke en matrikkelverifisert kobling.
Ingen bygg er merket med husnummer i modellen. Merk at 1006508307 og 1006508308
får 46A/B og 48A/B, mens terrassene får 34A/B, 36A/B osv. Det er den samme
rekkefølgen som adressenodene ligger i gaten, men den må bekreftes i matrikkelen.

## Modellen

- Skript: `tools/visual-data/build_smedstuvegen_housing.py`
  ```bash
  blender -b --factory-startup -P tools/visual-data/build_smedstuvegen_housing.py -- --overwrite
  blender -b --factory-startup -P tools/visual-data/build_smedstuvegen_housing.py -- --overwrite --only 1006508016
  ```
- Spec: `engine/world/nannestad/smedstuvegen.json` (fotavtrykk i EPSG:25832,
  anker, datum, asimut, høyder, takmodell, adresser, matriser og stil per bygg).
- Mastere: `asset-workspace/Nannestad-Smedstuvegen-<way>.blend` (én per bygg).
- GLB: `apps/world-viewer/public/assets/landmarks/smedstuvegen_<way>.glb`.
- Akser: origo = spec-ankeret ved z = 0 (datum = NN2000 bakke), +X = u langs
  spec-asimutet, +Y = v = az−90 (rett-hendt), +Z opp. Ingen verdensrotasjon er
  bakt inn; nettvisningen roterer med `x_axis_en = [sin az, cos az]` per bygg.
  Samme konvensjon som Teiealleen-pakken.
- Innhold per bygg: fotavtrykksprisme til gesims, gesimsbånd/etasjebånd,
  vinduer med karm, glass, såle og midtpost der bredden krever det, inngangsdør
  med karm, glass, håndtak, trapp og tak over inngangen, balkonger eller
  terrasseporcher, gavl/takflater fra den tilpassede takmodellen med tykkelse,
  mønekappe, takrenne, nedløp, pipe på enkelte bygg, tekniske takbokser på flate
  tak, sokkel og grasrand. Sokkelen strekker seg ned til laveste DTM-kote rundt
  fotavtrykket (opptil 4 m), slik at bygget ikke flyter på skråning. Saltaket er bygget som to plane flater på hver side
  av mønelinjen `s0`, klippet mot eave-linjene `s0 ± (zr−eave)/a`, med gavlvegg
  over gesims i endene og takrenne langs begge eave-linjene.
- Nettvisningsregistrering: `engine/world/nannestad/studies.json` (23 nøkler:
  `file`, `sha256`, `anchor`, `datum`, `x_axis_en`). Seks eksisterende nøkler
  ble oppdatert, 17 nye lagt til.

GLB-eksport er ikke byte-deterministisk: enhver rebuild gir nye SHA-er, og
`studies.json` og tabellen over må oppdateres samtidig.

## Kontrollert

- **Bygging:** alle 23 ble bygget headless i Blender 4.5.17 med
  `--factory-startup` (brukerens åpne Blender-scene er ikke rørt). Skriptet har
  `--overwrite`-vakt og `--only <way>`.
- **GLB-inspeksjon (programmatisk):** alle 23 har 4–8 noder, alle primitiver har
  `TEXCOORD_0`, ingen NaN, og samlede grenser ligger innenfor fotavtrykk +
  takoverheng/inngangssone og høyde ≤ møne + 2,5 m (tekniske takbokser).
  Glassmaterialer eksporteres med `alphaMode: BLEND`, og teksturene er innebygd
  som JPEG.
- **Takmodell:** hvert saltak er tilpasset den målte DOM-flaten med møneretning,
  møneforskyvning, helning og mønehøyde; `R²` og rå retning er lagret i spec-en.
- **Nettvisning:** `npm run build:world-viewer` PASS etter registreringen.
  Chrome (WebGPU, høy grafikk) på `?place=smedstuvegen` ga ingen konsollfeil.
  Et stillbilde beviser at scenen rendrer, ikke at hvert bygg ligner referansen.
- **Blender-QA:** utvalgte bygg er rendret i egen factory-scene
  (`asset-workspace/qa-smedstuvegen/`), ikke i brukerens scene.

## Usikkert / neste

- **Fasader:** vindusrytme, balkongmønster, materialvalg og inngangsplassering
  er familiebaserte anslag, ikke fotogrammetri. Street View ble brukt til å
  bekrefte etasjetall og takkarakter; detaljer utover det er ikke målt.
- **Rå lasersky:** ikke hentet. LAZ for Nannestad krever Høydedata-eksport med
  operatørtilgang; Potree-lagringen er passordbeskyttet (401). Med rå sky kunne
  takplan, pipe, dormer og gesims vært rekonstruert langt skarpere enn 1 m DOM.
- **Høyder:** DOM−DTM er 1 m rutenett og kan inneholde trær som henger over tak.
  p95 kan derfor være for høy på enkelte bygg. Gesims er avledet, ikke registrert.
- **Takform:** tent-tilpasningen er en tolkning av høydeflaten, ikke en
  registrert møneretning. `R²` er 0,64–0,99; lave verdier betyr at flaten ikke er
  en ren gavl (armer, kvister eller trær). Hip-deteksjon er implementert i
  modellen, men ingen bygg ble klassifisert som hip i denne runden.
- **Datum:** median DTM + 0,12 m er et gulvanslag. Bygg på skråning kan flyte
  eller synke i kantene; det er ikke kontrollert mot virkelig oppmålt gulv.
- **Adresser og etasjetall:** ikke verifisert i matrikkelen for de fleste bygg.
- **617695502 og 1006510363** ligger lenger fra gaten enn de øvrige og er tatt
  med fordi de vender mot Smedstuvegen over parkeringsplassen.
- **1006505754** har ingen målbar høyde i DOM og er svært usikker.
- Neste steg er en visuell gjennomgang mot Street View fra samme kamerapunkter,
  og eventuelt en matrikkelkobling for adresser og etasjetall.
