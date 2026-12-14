# Nannestad i målestokk 1:1

Kjør `npm run dev:world-viewer` fra prosjektroten etter installasjon av pakkene. Åpne [Teievegen](http://localhost:5173/?place=teievegen), [sykehjemmet i regnvær](http://localhost:5173/?place=holdeplass&rain=70) eller [oversikten fra sør](http://localhost:5173/?place=oversikt). Bruk porten Vite skriver ut hvis 5173 er opptatt. Første oppstart henter eventuelle manglende sentrumsdata fra den låste Git-versjonen og kontrollerer SHA-256. Selve visningen bruker lokale filer.

Velg drone, bil eller gange med 1, 2 og 3. Bruk WASD for å flytte deg og dra med musen for å se rundt. Q og E styrer høyden. Shift øker farten i lufta og til fots. Mellomrom bremser bilen og F veksler styrehjelp. R tilbakestiller kameraet. Bruk stedsmenyen for å hoppe mellom utsnitt. URL-en kan ta `mode=walk`, `mode=car`, `graphics=high`, `renderer=webgl2` eller `renderer=webgpu`.

Menyen øverst samler grafikk, lyd, kart, hjelp og kameravinkel. På mobil styrer du til fots med joysticken nede til venstre: figuren snur seg etter gangretningen, men kameraet beholder retningen du ser i.

## Smedstuvegen til jordene

[Kjør pilotruta](http://localhost:5173/?place=smedstuvegen&route=smedstuvegen&graphics=high&res=1&renderer=webgl2). Trykk «Kjør selv» for å overta bilen, eller bruk 1, 2 og 3. `&pilot=0` slår av de nye materialene, lysjusteringen, synlighetsutvalget og detaljstrømmingen. [Målinger, datakilder og testoppsett](docs/pilot-smedstuvegen.md).

## Bevegelse til fots

Trykk **3** og bruk **V** for tredjeperson. Figuren vender seg mot bevegelsesretningen når du går sidelengs eller bakover. Hold **Shift** mens du går for å løpe. Trykk **G** for å snuble i tredjeperson og **G** igjen for å reise deg. En tidlig forespørsel om å reise seg venter til fallet har roet seg eller det har gått 2,4 sekunder. Bytte av reisemåte avbryter fallet.

Fallmodellen bruker 17 punkter i meter, terrenghøyden og eksisterende hindringer i gangmodusen. Beregningen bruker 240 delsteg per simulert sekund. Fallhastigheten arves fra gange og løping med et lite dytt fremover ved lav fart. Oppreisningen er en animert overgang på 1,25 sekunder. Leddgrenser, kontakt mellom kroppsdelene og håndstøtte er forenklet. Spilleren utløser selv fallet med G.

Eirik bruker terrenghøyden ved hæl, tå og på begge sider av foten. Under støttefasen justeres støvelvinkel, kne og hofte med toleddet invers kinematikk. Korreksjonen tones ned når foten svinger. Dette påvirker bare skjelettet i visningen. Under oppreisning blandes den lagrede landingsstillingen med en hukstilling før beina strekkes. Andre fotgjengere har enklere fotkontakt.

Prinsippene er hentet fra [beinjustering i Unreal](https://dev.epicgames.com/community/learning/tutorials/KJ2BY/how-to-build-a-procedural-leg-ik-in-control-rig-in-unreal-engine-5-6), [Unitys toleddsmodell](https://docs.unity3d.com/Packages/com.unity.animation.rigging@1.2/manual/constraints/TwoBoneIKConstraint.html) og [lagring av positur i Unreal](https://dev.epicgames.com/documentation/unreal-engine/animation-pose-snapshot-in-unreal-engine). Testen i `test_explore_pedestrians.mjs` måler laveste sålepunkt i 32 faser per gangart på planet y = 0,18x − 0,12z. Den måler ikke horisontal glidning.

## Hva tallene betyr

- Kartet dekker 3 000 × 3 000 meter, øst 610000–613000 og nord 6676000–6679000 i EUREF89 UTM 32, EPSG 25832. Høydereferansen er NN2000. Sentrumsruten har én kilometer side. Ytterkantene har en liten sikkerhetsmargin ved navigasjon. Bakgrunnen utenfor rammen er kun horisont.
- [Kartverket](https://www.kartverket.no/api-og-data/vilkar-for-bruk) leverer NHM DTM og DOM. Grunnlaget har én meters ruter. Utenfor sentrum bruker terrengnettet fire meters avstand mellom punktene. I sentrum styres avstanden av grafikkvalget. De 14 897 mulige trekronene er lokale topper i forskjellen mellom overflate og terreng. Bygg, stolper og andre objekter kan gi falske treff. Treslag, stammer, busker, gress og blomstring er usikre.
- Inneholder data under norsk lisens for offentlige data (NLOD) tilgjengeliggjort av Statens vegvesen. NVDB gir veilinjer, bredder der de finnes, skilt og andre veiobjekter. Referanser til veimidten kan kreve avledet sideplassering. Veibredde uten måling, tekstur, slitasje, deler av veimerkingen, skiltgrafikk og beplantning er visualiseringsvalg.
- © [OpenStreetMap-bidragsytere](https://www.openstreetmap.org/copyright), ODbL 1.0. De 135 bygningsomrissene i sentrum og 1 244 utenfor er fra kartuttrekk. Ti ekstra takflater i sentrum er estimater. Hus som krysser yttergrensen eller sømmen kan mangle. Høyder utenfor sentrum bruker typisk median DOM minus DTM over et lite område eller 4,5 meter der utvalget er svakt. Sentrumsvisningen inneholder modifiserte Copernicus Sentinel-data fra 2026.
- Blender-modellene har egne ankere i `landmarks.json` og `studies.json`. Skolen har ti takdeler. Torget, ungdomsskolen, KIWI og 15 bygg ved Teiealleen bruker de lokale studiemodellene. 23 hovedbygg langs Smedstuvegen er modellert fra registrerte fotavtrykk og NHM DOM−DTM-høyder med familiebaserte fasader — se [docs/smedstuvegen-byggene.md](docs/smedstuvegen-byggene.md). REMA-blokka ved Ekervegen 2A og bussholdeplass-bygget ved Nannestad Torg er også studiemodeller bygget fra Street View-fotografier — se [docs/bussholdeplass-nannestad-torg.md](docs/bussholdeplass-nannestad-torg.md). Vindusrytme, takavslutninger og farger er tolkninger. Modeller med laveste grafikkvalg er forenklet.
- To regionbusser og 26 biler følger fire simulerte ruter langs utvalgte NVDB-strekninger. Rutene starter på nytt ved endepunktene. Bussene stopper ved sykehjemmet. Holdeplassene er avledet fra OSM-punktene 1357053129 og 2862170219 (boarding-punkt på gangvegen; skursenter ca. 3,4 m bak), og skurformen er lest av Google Street View (aug. 2026) på Preståsvegen — se [docs/bussholdeplass-sykehjemmet.md](docs/bussholdeplass-sykehjemmet.md) for pano-ID-er, kamerapunkter og hva som er anslag. 256 simulerte personer fordeles på 208 gangstrekninger fra fem riggede modeller. Trafikkregler, vikeplikt, kollisjoner, rutetider og fotgjengere er ikke fullstendig simulert.
- [Poly Haven](https://polyhaven.com/license) brukes til asfalt, grus, vegetasjon, mur, miljølys og andre flater. Se `apps/world-viewer/public/assets/materials/polyhaven/ASSET.md`. Himmelen er [Kloofendal 48d Partly Cloudy (Pure Sky)](https://polyhaven.com/a/kloofendal_48d_partly_cloudy_puresky) av Greg Zaal og Jarod Guest. Blender bruker bladteksturen fra Tree Small 02 på nye grener. Asfalten har også lokale materialkart fra patches-settet for reparasjoner og sprekker. Vær, vind og solstilling er simulert.

## Kjøretøy og vegetasjon

[Teievegen fra veikanten](http://localhost:5173/?place=buss&graphics=high) viser busstrafikken. [Kjør SUV](http://localhost:5173/?place=buss&mode=car&vehicle=luxury-suv&graphics=high) eller sett `vehicle` til `electric-fastback`, `executive-sedan` eller `hot-hatchback`. Skilt, destinasjon og lakk er simulert.

[Biler](https://vinish.dev/free-3d-models/realistic-cars), [busser](https://vinish.dev/free-3d-models/buses) og [vegetasjon](https://vinish.dev/free-3d-models/trees) er bearbeidet fra vinish.dev under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). [Modelloversikt og endringer](apps/world-viewer/public/assets/fleet/CREDITS.md). De seks forenklede kjøretøyene er eksportert med `tools/visual-data/vehicle_lods.py`. Blender-skriptene `bake_verge.py` og `bake_tree_views.py` i samme mappe lager vegetasjonsteksturene i den rekkefølgen. Ved ny eksport må kontrollsummene i `modelProofs.mjs` og `foliageMaps.mjs` oppdateres etter kontroll.

Gresset har faste røtter i seksmetersruter. Kameraavstanden bestemmer hvor mye av hvert strå som vises. På høy kvalitet er maksimal avstand 48 m for strå og 108 m for gresstuer. Detaljnivået varierer gradvis innenfor radiene. På avstand erstattes trærne av Blender-bilder av samme treslag. Laveste vegetasjonsvalg bruker disse på alle avstander.

## Oppbygging og kontroll

`npm run build:world-viewer` tester og bygger nettvisningen. `apps/world-viewer/test_explore_district.mjs` kontrollerer blant annet filidentitet, lokale koordinater, ruter, skolemodell og kameragrenser. Dette bekrefter samsvar mellom filene. Absolutt nøyaktighet i felten må vurderes separat.

```bash
python3 tools/geo/compile_road_field.py apps/world-viewer/public/nannestad-preview-1 engine/world/nannestad
mkdir -p /tmp/nwe-ring
cp engine/world/nannestad/district.json /tmp/nwe-ring/
PYTHONPATH=engine/compiler/src:tools/geo python3 tools/geo/compile_neighbourhood.py /tmp/nwe-input /tmp/nwe-ring --fetch
blender -b --factory-startup -P tools/visual-data/build_regional_bus.py
```

For ny kompilering av de åtte ytre rutene må målmappen også inneholde sentrumsfilen `district.json`. Bruk NumPy, SciPy, Rasterio, pyproj og Shapely med støtte for constrained Delaunay. Behold råfilene for senere kjøringer uten `--fetch`. Nye uttrekk kan ha andre versjoner. Kontroller endringer i geometri, rettigheter, kontrollsummer og samsvar med sentrumsruten før utskifting. `ring.sha256.json` identifiserer filene for nettvisningen. Unreal-verktøyet har egne låste identiteter.

```bash
python3 apps/unreal-runtime/Tools/nwe_unreal_pipeline.py fetch --snapshot-dir /tmp/nwe-ue
python3 apps/unreal-runtime/Tools/nwe_unreal_pipeline.py fetch-building-surface --snapshot-dir /tmp/nwe-ue
python3 apps/unreal-runtime/Tools/nwe_unreal_pipeline.py build --snapshot-dir /tmp/nwe-ue --district-dir engine/world/nannestad
```

Unreal-pakken har sentrumslandskap og en ytre ring av terrengnett, veier, bygningsvolumer, førerposisjoner og vegetasjonsinstanser. Nettvisningen har de detaljerte Blender-byggene, den dynamiske trafikken og værmaterialene. Pakkevalideringen omfatter ikke C++-kompilering eller kjøring i Unreal Editor.

## Gatebilder og fotoreferanser

Bildene ble brukt til visuell kontroll og er ikke distribuert som teksturer.

- [Bevervegen](https://commons.wikimedia.org/wiki/File:Bevervegen,_Nannestad.jpg) og [Ekornvegen](https://commons.wikimedia.org/wiki/File:Ekornvegen,_Nannestad.jpg), Ssu, CC BY-SA 4.0
- [Smedstuvegen 1, Nannestad kommune.jpg](https://commons.wikimedia.org/wiki/File:Smedstuvegen_1,_Nannestad_kommune.jpg), Ssu, CC BY-SA 4.0
- [Teiealleen 6, Nannestad kommune.jpg](https://commons.wikimedia.org/wiki/File:Teiealleen_6,_Nannestad_kommune.jpg), Ssu, CC BY-SA 4.0
- [Nannestad torg.JPG](https://commons.wikimedia.org/wiki/File:Nannestad_torg.JPG), Tommy Gildseth, CC BY-SA 4.0
- [Nannestad videregående skole.JPG](https://commons.wikimedia.org/wiki/File:Nannestad_videreg%C3%A5ende_skole.JPG), Tommy Gildseth, CC BY-SA 4.0
- [Nannestadhallen.jpg](https://commons.wikimedia.org/wiki/File:Nannestadhallen.jpg), Wussey, CC BY-SA 4.0
- [Elgvegen sett fra Engelsrudhagan, Nannestad kommune.jpg](https://commons.wikimedia.org/wiki/File:Elgvegen_sett_fra_Engelsrudhagan,_Nannestad_kommune.jpg), Ssu, CC BY-SA 4.0
- [Teiealleen 9, Nannestad kommune.jpg](https://commons.wikimedia.org/wiki/File:Teiealleen_9,_Nannestad_kommune.jpg), Ssu, CC BY-SA 4.0
- [Nannestad bygdemuseum2.JPG](https://commons.wikimedia.org/wiki/File:Nannestad_bygdemuseum2.JPG), Tommy Gildseth, CC BY-SA 4.0
- [Nannestad ungdomsskole 2021.jpg](https://commons.wikimedia.org/wiki/File:Nannestad_ungdomsskole_2021.jpg), Ssu, CC BY-SA 4.0
- [Teiealleen, Nannestad kommune.jpg](https://commons.wikimedia.org/wiki/File:Teiealleen,_Nannestad_kommune.jpg), Ssu, CC BY-SA 4.0
- Google Street View, Preståsvegen ved sykehjemmet (aug. 2026), panoene `EP9DWb5EikVJnxduIetn_Q` og `KFQT9hX3XbCFGrlzN1AAfA` m.fl. — direkte foto av begge leskurene med kamerapunkt og heading i [docs/bussholdeplass-sykehjemmet.md](docs/bussholdeplass-sykehjemmet.md). Kun referanse, ikke distribuert.

## Lys, beplantning og gaterom i nettvisningen

[Skolegården](http://localhost:5173/?place=vgs&graphics=high), [Torget](http://localhost:5173/?place=torg&graphics=high) og [Teievegen i regn](http://localhost:5173/?place=buss&rain=70&graphics=high) har faste kameraer. Bildene i kildelisten brukes til visuell sammenligning. De er ikke limt inn i scenen.

- **Dagslys**. `tools/visual-data/bake_district_light.py` tar kontrollert NHM DOM som argument. Bruk samme Python-miljø som for distriktsdata med NumPy, SciPy, Rasterio og Shapely. Himmelsikt og to ledd av diffust reflektert lys beregnes i 24 retninger ut til 48 m. Kartet dekker bakken i den sentrale kvadratkilometeren og tones ut mot randen. Det kan ikke gjengi vegger under overheng eller lys fra bevegelige objekter. Høy og ultra har skjermbasert kontaktskygge og lysglød. Bruk `contact=0` for å sammenligne. [Afterlight-utviklerens beskrivelse](https://x.com/Dimillian/status/2131676822584844724) var inspirasjon ved valg av lysmetode.
- **Gater**. [Materialkildene](apps/world-viewer/public/assets/materials/nannestad/CREDITS.md) omfatter både grovt og fint tilslag. Hjulspor, reparasjoner, markslitasje og flekker er anslag. `tools/visual-data/parking.py` avleder 370 mulige plasser i registrerte parkeringsarealer og fordeler 197 biler med fast tilfeldig startverdi. Det er ingen telling av parkerte biler. Gange og kjøring bruker de samme statiske hindrene. Høyst seks biler i nærheten bruker full detalj på høy grafikk.
- **Bygg**. Skolefotoet fra Smedstuvegen viser et høyere glassfelt, lavere fløyer med tredelte vinduer og et tilbaketrukket inngangsparti. [Blender-studien](asset-workspace/Nannestad-vgs-fasade.blend) bygger på `school_wings.py`. Gangforbindelse, busker, skap og lampe ved skolen er anslått. Fasadefarger, belegg og plantekasser ved Torget er tolket fra oversiktsfoto og [inngangsfoto](https://images.finncdn.no/dynamic/960w/2024/7/vertical-7/28/8/363/075/698_4a129156-72dc-40bd-831a-d3cdfc26185e.jpg). Vinduene bruker 16 Blender-renderinger fra `bake_shop_windows.py`. Inventaret er illustrativt. `terrace_roofs.py` leverer 44 takanslag i `roofFits.json`.
- **Vegetasjon**. [Smedstuvegen 1](https://commons.wikimedia.org/wiki/File:Smedstuvegen_1,_Nannestad_kommune.jpg) viser lav beplantning ved rundkjøringen. Visningen utelater usikre tretopper innenfor sju meter fra senter og bruker busker. Rådata er uendret. Kjør Blender i bakgrunnen med `-P tools/visual-data/build_spruce.py` og deretter `-P tools/visual-data/bake_tree_views.py -- spruce`. Den nye grana er et visuelt artsanslag. Se [kilder](apps/world-viewer/public/assets/nature/CREDITS.md).
- **Personer**. [Figurene](apps/world-viewer/public/assets/pedestrians/ASSET.md) har individuelle materialer og bevegelse for gange, løp og sittestilling. Førere og fotgjengere er simulerte. De gjengir ingen bestemt person i Nannestad.

## Smedstuvegen 2 etter regn

[Åpne fotovinkelen](http://localhost:5173/?place=skolefoto&light=cloudy&rain=0&wet=72&graphics=high). Velg «Smedstuvegen 2 · fotovinkel» i stedslisten for å se inngangen fra nordvest. Bruk bildeformat 640 × 427 eller tilsvarende for å sammenligne med [Tommy Gildseths skolefoto](https://commons.wikimedia.org/wiki/File:Nannestad_videreg%C3%A5ende_skole.JPG). Det opprinnelige skolekameraet heter fremdeles «Videregående skole».

`tools/visual-data/school_camera.py` tilpasser perspektivet i Blender-koordinater med NumPy og SciPy. På 13 håndplukkede punkter i referansebildet er gjennomsnittlig avstand i bildeplanet 2,86 piksler. Punktene ble brukt i selve tilpasningen. Målet beskriver verken uavhengig kontroll eller nøyaktighet i meter. Det vertikale synsfeltet er 73,683 grader i fotovinkelen og 59 grader i normal visning. Terrenghøyden i nettleseren kan variere med detaljnivået.

[Oppdatert Blender-fil](asset-workspace/Nannestad-vgs-smedstuvegen.blend) omfatter også teknisk etasje på høyre fløy. Plassering av skap, granittkant, sluk, busker og lampe er anslått fra bildet og beregnede asfaltkanter. Sluket er modellert i `tools/visual-data/build_gully.py`. Ingen registrerte veiløp eller høyder ble flyttet.

I grafikkinnstillingene styrer «Våt veibane» vannmengden separat fra nedbøren. `wet=72&rain=0` gir våt asfalt i oppholdsvær, også for veigrep. Endre «Regn» for å gå tilbake til automatisk fuktighet. [Overskyet himmel](apps/world-viewer/public/assets/nature/CREDITS.md) er et eksternt lysopptak. Pyttene er simulerte. Refleksjonene bygger på ett lokalt plan og er forenklet på skrå partier.

### Nannestad Torg og vestre gangfelt · 13. desember 2026

[Hovedinngangen](http://localhost:5173/?place=torget&graphics=high) ligger på nordøstfasaden av OSM 617877896. Lokalstudien i `nwe-buildings2-2026-12-13` bruker en siktelinje fra Street View og oppgir omtrent ±2 m usikkerhet. Fasadepunktet i EPSG:25832 er E 611666,03 N 6677645,94. Høyden følger terrenget ved terskelen. Verken terskel, belegningsmønster eller bredder er oppmålt. Referansen `refs/torg_entrance_ne.png` viser rød vegg over grå baldakin, lys skrift rundt en gul ring, glassdør og blomster ved gangsonen. Opptaksdato er ukjent. Småskilt, utstilling og lys bak glasset er illustrative. Dørene er statiske.

[Blender-modellen](asset-workspace/Nannestad-Torg-inngang.blend) og GLB-filen genereres av `blender -b --factory-startup --python-exit-code 1 -P tools/visual-data/build_torg_entry.py` med Liberation Sans Bold installert. Ved ny eksport må SHA-256 kontrolleres mot `apps/world-viewer/src/explore/torg.mjs`. Laveste grafikkvalg hopper over studien.

[Vestre gangfelt](http://localhost:5173/?place=rundkjoring&graphics=high) følger det estimerte gangfeltet i visningen. NVDB 909908662 har midtre sideposisjon og trafikkøy 909908661 som forelder. Åpningen følger de to nærmeste stripene med 23 cm tillegg på hver side. Kort kant 179233657 på rundkjøringens referanselinje er tolket som avslutning mot kjørebanen. Ingen av disse anslagene endrer veidataene. Buskene bygger på sommerbildet fra Smedstuvegen 1. Art og tetthet er anslått.
