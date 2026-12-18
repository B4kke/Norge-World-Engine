# Modellarbeid i OpenCode

Velg **nannestad-referanse** i en ny økt i Norge World Engine. Dette er koordinatoren. Velg selv hovedmodell for økten. **nwe-super-vl-review** er bundet til NVIDIA Nemotron Super VL for uavhengig visuell kontroll.

1. **Geospatial Research** (`nwe-geospatial-research`): Street View, FKB, LiDAR, ortofoto og byggesaker. Tar vare på nyeste brukbare dokumentasjon, opprinnelse og rettigheter.
2. **Geometry Reconstruction** (`nwe-geometry-reconstruction`): oppmåling, georeferering, dokumenterte toleranser og faste sammenligningskameraer.
3. **Blender Modelling** (`nwe-blender-modelling`): versjonert geometri, PBR, detaljer, LOD og faktiske renders.
4. **Super VL** (`nwe-super-vl-review`): uavhengig kontroll med faktiske, tillatte bildepar. Ikke godkjent går tilbake til riktig steg. Manglende referanse eller mislykket modellkjøring blokkerer release-eksport.
5. **Geometrisk kvalitetssikring og eksport**: hovedagenten verifiserer godkjent revisjon, mål, GLB, gjenimport og målvisning. Ingen publisering uten separat instruks.

Overlevering og godkjenningskrav er beskrevet i [nwe-model-pipeline](../../.opencode/skills/nwe-model-pipeline/SKILL.md). Google Street View er en visningsreferanse med dato og kildelenke, ikke en filkilde eller et bilde som sendes til AI. Eksempel:

    opencode run --agent nannestad-referanse "Kjør full modellflyt for KIWI Nannestad. Avgrens til bygg, parkeringsplass, kantstein og tilstøtende vei. Lever lokale kandidater, dokumentasjon og uavhengig bilde-QA. Ikke publiser."
