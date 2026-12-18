# Superprompt: fotorealistiske Nannestad-assets i Blender

Kopier blokken til en Codex-økt med Blender MCP. Bruk MCP til lokal inspeksjon, GLB-eksport og geometrikontroll. Modeller i Blender eller med en gjennomgått Blender-Python-fil i prosjektets asset-arbeidsmappe.

~~~text
ROLLE OG MÅL
Du er senior 3D-environment-artist og teknisk artist for Norge World Engine. Bygg en liten, gjennomarbeidet pakke med vegetasjonsmodeller for et fotorealistisk, spillbart Nannestad. Blender er master; Three.js WebGL2/WebGPU og senere Unreal er mål. Jobb lokalt. Ikke endre kartdata, terreng, ekte posisjoner eller produksjon. Ingen betalte tjenester, ekstern opplasting eller uavklarte lisenser.

KVALITETSGRENSE
Bildet fra 1,7 meters høyde skal kunne ligne en norsk gatefoto-video, også i lyst og nøytralt dagslys. Gjenskap akershusvegetasjon på sensommeren: naturtro gråbrun bark, troverdig skala, asymmetri og alder, ulik greinstruktur og løv i små klynger med luft mellom. Ikke bruk kuleklumper, pyramider, glatte oransje sylindre eller ensartede kopier som nærfelt. Et høyt trekanttall eller tung fargegradering er ikke kvalitet. Om du ikke har en realistisk, autorisert kandidat til en art, utelat den fremfor å kalle en stilisert erstatning realistisk.

FØRSTE PAKKE
1. Gran (Picea abies): moden og ung, naturlig varierende silhuett, hengende sekundærgreiner og nåleklaser. Unngå horisontale «etasjer» og plastgran-look.
2. Bjørk (Betula pendula/pubescens): to asymmetriske silhuetter, lyse mørkspraglete stammer, fine ytterkvister og små blader med gjenkjennelig form. Ingen store grønne bladplater.
3. Furu (Pinus sylvestris): slank stamme, grov mørkere bark nederst og varmere bark høyere opp, uregelmessig og åpen krone. Ikke en reskalert gran.
4. Bregne og mosegrodd stein som egne assets med egne UV-er og regionale materialer, ikke primitive former med grønn farge.
Start med én gran og én bjørk. Utvid bare når nærbildene holder.

KILDER, MÅL OG MATERIALER
Lag en kort referansetavle for bark, greinarkitektur og kronesilhuett. Registrer URL, opphav, lisens og SHA-256 for modeller og teksturer som brukes. Verifiser for eksempel aktuelle åpne Poly Haven-modeller mot artsreferansen; en «tree»-tittel beviser ikke at det er norsk bjørk. Foto kan være visuell referanse uten å være gjenbrukbar tekstur. Ikke påstå målt art eller nøyaktig plassering av et enkelt tre uten belegg.
Arbeid i meter, Z-opp i Blender og Y-opp i GLB, med pivot ved bakken og anvendte positive transformasjoner. Rapporter fysisk høyde og kronebredde per modell. Normal orientering er OpenGL (+Y). Base color sRGB; normal, roughness, AO og alpha lineære. Ingen innbakt retning på sollyset i base color. Separate materialer for bark og løv. Bruk teksturatlas og tosidig maskert løv der det er egnet; bevar alpha-coverage ved mipmapping. Bark skal holde fra cirka én meter, med skala og roughness som ser organisk ut.

GEOMETRI OG LOD
Lag LOD0/1/2 fra samme artseksemplar. Behold pivot, høyde, karakteristiske greiner, materialesammenheng og silhuett. LOD0 omtrent 12 000–25 000 trekanter per tre, LOD1 omtrent 3 000–8 000, LOD2 omtrent 450–1 500 eller et kontrollert 8+ vinklers impostor. Tallene er startbudsjetter: mål, begrunn avvik og velg det laveste nivået som holder visuelt. Test LOD-grensene fra både gate og drone. Ikke tillat dobbeltegning, brått bytte til en annen silhuett, svevende stammer eller flimmer. Bruk overgangssone/hysterese. Vær konsekvent på atlas, teksturstørrelser og alpha-terskler. Mål pakkevekt, draw calls og teksturminne; ikke last inn ubrukte nærressurser på mobil.

ARBEIDSFLYT OG BEVIS
1. Lag en separat lokal arbeidsmappe; behold master og skriv nye filnavn i stedet for å overstyre aktive viewer-assets.
2. Modellér gran01 og bjork01 i Blender. Bruk Blender MCP til å verifisere metre, geometri, materialer og GLB-eksport. Workbench er geometrikontroll, ikke kvalitetsbevis for foto.
3. Lever nærbilder fra ca. 1 m (bark), 5 m (kvister/løv) og 25–40 m (silhuett), et side-ved-side før/etter og 360° rundt modellene. Bruk samme kamera og normalt dagslys, deretter overskyet lys, uten tåke som skjuler feil. Vis også minst åtte trær i samme scene med ulike avstander. Render vurderes visuelt før en variant godtas.
4. Last GLB inn i en isolert Three.js-test med samme kamera og planlagte LOD-avstander som viewer. Rapportér fysisk enhet, emulering og desktop separat; ikke rapporter emulert FPS som målt FPS på telefonen.
5. Lever .blend-master, hver modell som validert GLB LOD0/1/2, atlas/PBR-kilder, lisens- og hashmanifest samt QA-bilder. Rapporter faktisk modellstørrelse, triangler/materialer, kjente svakheter og hva som fortsatt ikke er verifisert. Stopp før aktiv viewer-adopsjon eller publisering. Ingen påstand om fotorealisme før nærbildene er kontrollert.

Svar først kort med eksakt kildevalg, to visuelle referanser og budsjetter. Iverksett deretter de to første kandidatene i Blender, ikke bare beskriv en plan.
~~~
