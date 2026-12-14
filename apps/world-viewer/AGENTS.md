# Visuell kontroll i Nannestad

Kjør `npm run dev:world-viewer` fra prosjektroten. Bruk samme nettleser, bildeflate, klokkeslett, vær, grafikkvalg og kamera før og etter endringer. Ta bilder fra den faktiske scenen. Ikke retusjer opptakene.

| Utsnitt | Hva du ser etter |
| --- | --- |
| `?place=teievegen&graphics=high` | Skala på tilslag i asfalt, veikant, strå, rotfeste, vind og stammens skygge |
| `?place=rundkjoring&graphics=high` | Skilt mot kjørefelt, kantstein, fotgjengerfelt, vegetasjon og trafikk |
| `?place=torg&graphics=high` | Inngang i bakkehøyde, materialskjøter, innsikt i butikk, parkering og balkonger |
| `?place=holdeplass&rain=70` | Kontakt mellom hjul og vei, personer, regn, refleksjoner og lesbarhet |
| `?place=oversikt` | Overganger mellom sentrum, naboflater og horisont |

Velg relevante utsnitt og kontroller i bevegelse. Gå på tvers av en gressrute, kjør forbi et tre og løft dronen over takene ved endringer i detaljnivå. Se etter innhopp, blafrende markeringer og flytende objekter.

Kjør `npm run build:world-viewer`. Ved endringer i lys eller materialer skal du også prøve `renderer=webgl2` og `renderer=webgpu`. Les faktisk backend fra `#app` og se etter feil i konsollen. Oppgi eventuell programvarerendering. En vellykket bygging sier ingenting om bildefrekvens eller likhet med et gatefoto.

Hold simulert liv reproduserbart ved faste startverdier. Bruk kartfestede arealer, unngå sperrede innganger og hold ganglinjer åpne. Skill alltid estimert bruk av et areal fra registrerte objekter.
