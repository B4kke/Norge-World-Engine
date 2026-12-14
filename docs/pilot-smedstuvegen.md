# Smedstuvegen gjennom sentrum til jordene

13. desember 2026 · nettleserpilot

Ruten følger 1 812,21 m av senterlinjene i prosjektets veidata. Den starter i Smedstuvegen og passerer ca. 5,5 m fra **kamerapunktet** for KIWI ved 153 m. Den går videre langs Teiealleen og ut i åpent landskap med trær. Slutten er ikke tett skog. Fotgjengere, parkering og bevegelse er simulert. Se [grunnlaget for husrekken](teiealleen-8-10-12-14.md).

Velg `?place=smedstuvegen&route=smedstuvegen&graphics=high&res=1&renderer=webgl2`. «Kjør selv» setter bilen på nærmeste vei med vanlig kjørefysikk. Automatisk visning følger en kamerabane med nominelt 14 m/s, uten fysisk styring eller vikeplikt. Stopp på ruten med `&metres=220&view=street`. Andre faste kameraer bruker `view=car` og `view=drone`. Legg til `&light=dusk&wet=86&rain=0` for våt blåtime eller `&pilot=0` for forrige lys og terrengvisning med samme lokale modeller. Bryteren tilbakestiller ikke kartdata.

## Hva som er lastet

* Kartkoordinater i ETRS89 / UTM 32N (EPSG:25832), vertikalt NN2000. Scenen bruker meter fra (611500, 6677500, 194), X øst, Y opp, Z sør. Ruten lagrer X og Z fra samme opphav. Begge veifilene kontrolleres mot SHA-256 før kompilering. Skjøter over 5 cm avvises. Endret veiindeksering krever ny kontroll av ruten.
* Den detaljerte kjernen dekker 1 × 1 km innenfor kartet på 3 × 3 km. Også kjernen har forenklede bygg. Grunnkart, kollisjoner, bygningsvolumer og teksturer ligger fortsatt i minnet. Terreng og ytre veier deler hjørner og normaler, men bruker separate indekslister for å utelate usynlig geometri.
* 126 underfliser på 250 m har ekstra vinduer og trestammer i ytre ring. Plasseringer er beregnet fra lokale omriss og trekroner. Filene bygger på eksisterende ring.json og arver dets kildegrunnlag. Manifestet inneholder kontrollsummer per fil. Skjermhøyde og synsvinkel styrer avstanden, med 60 m forskyvning forover. Maksimalt tre forespørsler, 16 aktive fliser, 256 KiB inaktivt budsjett målt i kodede JSON-byte. Én ny gruppe per bilde. Grunnlaget blir stående ved feil. Instanser, materialer og geometri frigjøres ved deaktivering.
* TSL styrer ruhet og normalstyrke på våt asfalt, kledning, terreng og bidrag fra det eksisterende diffuse lyskartet. Sol, HDR-miljø og himmel varierer med lysvalg og vær. Refleksjonene bruker miljølys og eksisterende vannpass. Ingen sanntids strålesporing. Ingen ny nattmodell, lokal refleksjonsprobe eller temporal kantutjevning. Høy beholder 4 prøver MSAA. Ultra er uendret som eget valg.
* Fjerne trekroner beholder matriser og farger fra første oppbygging. Når et tre får nærmodell, kopieres sammenhengende intervaller av de gjenværende trekronene. Testen sammenligner rekkefølge, farger og transformasjoner. Planter i mellomsjiktet og gress bruker synssektor med margin. Nærmodellene har fortsatt skygger. Artsfordeling og vind er estimert.
* Det gjenstår å strømme selve grunnkartet, kollisjoner og teksturer, flytte lokal origo, verifisere sømmer og høyder over større avstander og få tilsvarende visning i Unreal. 100 km² er bare en syntetisk test av flisvalg og kollisjoner.

## Gjenta

Fra roten med avhengigheter installert, Node 22.12 eller nyere og lokal Chrome. Opptaksverktøyet bruker playwright-core som må være tilgjengelig for Node, eventuelt via NODE_PATH. Sett CHROME til nettleserens filsti ved behov. Testene brukte Chrome uten vindu, Vulkan gjennom ANGLE og NVIDIA ICD på Linux. For sammenligning må samme kart og modellfiler brukes i begge løp.

```sh
npm run build:world-viewer
cd apps/world-viewer
node compile_pilot.mjs
node compile_pilot_tiles.mjs
node test_pilot.mjs
python3 -m http.server 4198 --bind 127.0.0.1 --directory dist
```

Ved endring i kartet, kjør kompileringen før ny bygging. I et annet skall fra apps/world-viewer kan du kjøre

```sh
node run_pilot.mjs http://127.0.0.1:4198 resultater bench webgl2
node run_pilot.mjs http://127.0.0.1:4198 resultater shots webgl2
node run_pilot.mjs http://127.0.0.1:4198 resultater film webgl2
node run_pilot.mjs http://127.0.0.1:4198 resultater fault auto
node run_pilot.mjs http://127.0.0.1:4198 resultater drive webgl2
node run_pilot.mjs http://127.0.0.1:4198 resultater check webgpu
```

## Målinger på ruten

Google Chrome 159.0.8154.58 uten vindu, NVIDIA GeForce RTX 2080 Super, ANGLE Vulkan, WebGL2, 1920 × 1080, Høy, res=1. Dagslys, tørr vei og ingen nedbør. Før og etter brukte samme låste versjon av KIWI-modellen (SHA-256 begynner med da86a08f). Arbeidsmappen fikk en nyere modell under testen. Demoen på 4198 bruker den nye lokale versjonen (b9cfc98b). KIWI-filene ble ikke overskrevet. Sammenligningen gjelder selve piloten, etter at husrekken var på plass.

Hver rad er ett løp med to turer ut og tilbake, 521 målepunkter etter åtte innledende bilder. Omtrent 14 m per bilde med umiddelbar vending. Det er en stresstest med kameraet langs veien. Den tilsvarer ikke vanlig bilfart. Ingen treff ved separat kontroll av senterlinjen med radius 1 m hver halve meter. Ingen JavaScript-feil i de oppførte løpene. Variasjon i bakgrunnsbelastning, trafikk og hurtigbuffer gir usikkerhet.

| Løp | Bildetid p50 / p95 / p99 i ms | JS-veggtid i ms | GPU i ms | GPU-prøver | >50 / >100 ms |
|---|---|---|---|---:|---:|
| Før, kald | 61.2 / 97.7 / 118.8 | 60.6 / 97.3 / 117.5 | 15.2 / 24.2 / 43.7 | 521 | 438 / 23 |
| Før, varm | 71.1 / 107.8 / 143.5 | 70.4 / 106.7 / 142.0 | 19.0 / 30.3 / 55.7 | 521 | 493 / 38 |
| Uten kronebuffer, kald | 63.6 / 94.9 / 120.0 | 62.7 / 93.4 / 118.9 | 8.4 / 21.9 / 43.8 | 521 | 459 / 18 |
| Uten kronebuffer, varm | 81.5 / 125.4 / 186.1 | 80.3 / 123.5 / 183.9 | 6.9 / 13.5 / 47.9 | 521 | 511 / 89 |
| Etter, kald | 52.1 / 84.3 / 117.3 | 51.2 / 83.2 / 114.8 | 9.0 / 23.2 / 54.9 | 521 | 292 / 11 |
| Etter, varm | 48.3 / 74.8 / 112.6 | 47.4 / 74.3 / 111.9 | 9.4 / 22.5 / 38.5 | 521 | 227 / 8 |

JS-veggtid dekker oppdatering og innsending med eventuell venting på driver. Det er ikke isolert CPU-tid. GPU er målt med EXT_disjoint_timer_query_webgl2. Tallene skal ikke summeres. Bildetid er tid mellom starten av to påfølgende bilder.

| Løp | Første bilde sendt / app klar i ms | Overført, byte | Tegnekall p50 | Trekanter p50 | JS-heap ved retur 1 / 2 i MiB | Geometrier / teksturer ved siste retur |
|---|---:|---:|---:|---:|---:|---:|
| Før, kald | 15323 / 15721 | 169369878 | 1190 | 12244081 | 565 / 568 | 1304 / 411 |
| Før, varm | 14314 / 14829 | 167834102 | 1193 | 12276743 | 491 / 544 | 1304 / 411 |
| Uten kronebuffer, kald | 15852 / 16386 | 169452849 | 1230 | 9075235 | 505 / 499 | 1403 / 411 |
| Uten kronebuffer, varm | 15621 / 16114 | 153203626 | 1228 | 9110781 | 871 / 591 | 1403 / 413 |
| Etter, kald | 16827 / 17357 | 169453991 | 1236 | 9067499 | 616 / 543 | 1403 / 412 |
| Etter, varm | 15588 / 16071 | 151015937 | 1207 | 9100227 | 819 / 652 | 1403 / 411 |

Etter, kald hadde opptil 13 aktive detaljgrupper. Ved retur var antall aktive grupper 0 og 0. Totalt ble 74 grupper frigjort. Høyeste observerte JS-heap var 670 MiB.

Etter, varm hadde opptil 13 aktive detaljgrupper. Ved retur var antall aktive grupper 0 og 0. Totalt ble 74 grupper frigjort. Høyeste observerte JS-heap var 943 MiB.

Kald betyr ny Chrome-profil og varm betyr ny navigering i samme nettleser. OS-bufferen ble ikke tømt. Nettverk er summen fra CDP Network.loadingFinished gjennom hele løpet. Det ble fortsatt overført mye ved ny navigering. Første bilde betyr første innsending til rendereren. App klar er tidspunktet testen observerte markøren for fullført oppstart. Ingen av disse måler fotoner på skjermen eller forsinkelse fra første tastetrykk. Geometritall er innsendte trekanter, inkludert flere pass og skygger. Det finnes ingen egen måling av unike synlige trekanter. JS-heap og antall ressursobjekter måler ikke VRAM. To returer med samme antall aktive grupper er ikke bevis for stabil minnebruk over tid.

Kald p95 gikk fra 97,7 til 84,3 ms. Varm p95 gikk fra 107,8 til 74,8 ms. Det er fortsatt langt til 16,7 ms. Kald oppstart til klar app ble 1,64 s langsommere, og antall tegnekall økte. Både GPU og arbeidet rundt innsending må ned. Videre profilering bør isolere spredning av gress, skyggekall og ressursopplasting. Forskjellen mellom JS-veggtid og GPU-tid er ikke et estimat på ren CPU-belastning.

## Kontroller og begrensninger

* Bygging og testpakken for nettleseren, inkludert fysikk, lyd, detaljnivå og grafikkvalg, ble kjørt med `npm run build:world-viewer`. Fire tester i `engine/streaming/test_tile_scheduler*.mjs` dekker til sammen 24 tilfeller. `test_pilot.mjs` simulerer 40 × 40 fliser, to runder langs en 9,6 km akse og 39 separate kollisjonsprøver ved grensene. Maksimalt 14 fliser var aktive samtidig. Dette er ikke en GPU-måling av 100 km².
* Et mellomløp med en nettleserfeil ble forkastet. En person som reiste seg etter fall, manglet gangposisjon i overgangsbildet. Den nye testen CROWD_RECOVERY_PASS gjenskaper fallet og kontrollerer tilbakegang til vanlig gange. Alle målingene merket «Etter» er tatt etter denne rettelsen.
* Tvunget WebGPU på SwiftShader ved 680 × 464 ga hvitt bilde og meldinger om «Instance dropped». Automatisk valg ble deretter verifisert med fungerende WebGL2 på samme maskin. Maskinvarebasert WebGPU og fysisk Android er ikke testet. Android-målet på 33,3 ms er uavklart.
* Feiltesten avbryter henting av smedhagen.glb, bruker «Prøv på nytt», forsinker detaljfliser med 350 ms og returnerer én 404. Den tester også overgang til bil, gange og drone uten WebGPU. Den simulerer ikke begrenset båndbredde på hele oppstarten.
* De fem bildeparene er gjengitt med samme kamerastasjoner og lysvalg, før siste optimalisering av trekronene. Opptaket er 17 sekunder fra starten av kameraruten, 1280 × 720 uten lyd. Filmen viser en brå sving ved krysset. Variasjoner i løv, ujevne kanter og fjerne trær er fortsatt synlige. Ingen fullført kontroll av alle overganger, spøkelsesbilder, veikantmål, trær eller hver enkelt fasade.

Bruk `PILOT=0 node run_pilot.mjs http://127.0.0.1:4198 kontroll shots webgl2` for en lokal kontroll med bryteren av. Dette beholder nyere felles feilrettinger. Rådataene bruker feltene bildetid, JS-veggtid, tegnekall, trekanter, JS-byte, geometrier, teksturer og flisstatus i den rekkefølgen. Flisstatus viser aktive grupper, ventende grupper, forespørsler, frigjorte grupper og feil.

I sluttbygget med den lokale KIWI-modellen viste rutetelleren 13 m før kontrollen ble overtatt. W ga 38 km/t på speedometeret etter 1,8 sekunder. Tast 3 ga gangmodus, V byttet til tredjeperson og tilbake til førsteperson. Dette er en kontroll av overtakelsen, ikke en måling av akselerasjonen.
