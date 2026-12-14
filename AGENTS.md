# Norge World Engine

Bygg en verden i målestokk 1:1 som tåler at man går tett på, kjører gjennom den og flyr over den. Start i Nannestad sentrum. Bruk én meter per verdensenhet. [NANNESTAD.md](NANNESTAD.md) beskriver kjøring, kartgrunnlag og kjente forenklinger.

## Arbeidsmåte

- Følg siste oppgave fra brukeren. Se på det som faktisk kjører og sjekk lokale endringer før du redigerer. Bevar andres arbeid. Tidligere rolleinstrukser, oppgavekøer, agentfiler og historiske arbeidslogger er arkivmateriale.
- Ved nye eller vesentlig endrede georefererte modeller: bruk [gjeldende NWE-modellflyt](.opencode/skills/nwe-model-pipeline/SKILL.md) og [OpenCode-rollene](docs/nannestad-references/README.md). Behold kandidatfiler isolert til uavhengig bilde-QA og geometrikontroll er bestått.
- Finn stedet i kart og bilder før du endrer et landemerke. Noter sted, synsretning, dato når kjent og hvilke detaljer referansen viser. Bruk lovlige, lokale ressurser i produktet. Oppgi kilde, lisens, bearbeiding og kontrollsum for nye eksterne ressurser.
- Skill registrert geometri, avledede mål, visuelle anslag og simulering. En vellykket rendering bekrefter ikke beliggenhet. Rett feil i det laget de oppstod i. Ikke flytt kartobjekter for å pynte på ett kamera.
- Bevar felles verdensdata for nettleser og Unreal. Angi koordinatsystem, høydegrunnlag, akser og opphav. La kompileringen være repeterbar. Verifiser integritet før innlasting. Hold motorobjekter og lokale visningskorreksjoner i adapteren.
- Bygg videre på eksisterende verktøy der de fungerer. Lag nye modeller eller materialer i Blender når de gir en synlig forbedring. Ta vare på kilden eller et kjørbart produksjonsskript.
- Kontroller effekten i målmotoren. Undersøk et nytt avvik, rett det og ta et nytt bilde fra samme sted. Oppgi hva du endret, hva du faktisk testet og hva som fortsatt er usikkert. Ikke kall en scene fotorealistisk eller identisk uten sammenlignbart belegg.

Se [visuell kontroll av nettleseren](apps/world-viewer/AGENTS.md) for opptak og tester. Dokumenter nye valg i den nærmeste relevante filen. Ikke publiser eller slå sammen arbeid uten avtale.
