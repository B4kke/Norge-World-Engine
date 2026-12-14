---
name: nwe-model-pipeline
description: Styrer modellarbeid i Norge World Engine fra geodata og oppmåling til Blender, uavhengig bilde-QA og eksport.
---
# Modellflyt for Norge World Engine

Bruk eksisterende assetstruktur. Hold funn og kandidater per objekt i en egen underkatalog, for eksempel `asset-workspace/model-qa/<asset-id>/`. Lag en kort `status.md` med kilde-ID, aktiv revisjon, ansvarlig rolle, manglende områder og neste sjekk. Bevar ID-er i alle overleveringer. Ingen endring av live scene, aktiv asset eller manifest før eksportporten.

| Trinn | Rolle | Obligatorisk leveranse |
| --- | --- | --- |
| 1. Kilder | `nwe-geospatial-research` | `references.md`: kilde-ID, original, datasett/prosjekt, opptaks- eller måledato, dekning, tillatelse og faktisk tilgjengelige bilder. |
| 2. Geometri | `nwe-geometry-reconstruction` | `geometry.md`: felles anker, horisontalt CRS, vertikalt datum, aksene i begge systemer, målt/avledet/estimert per dimensjon, avvik, toleranser og faste kameraposer. |
| 3. Blender | `nwe-blender-modelling` | Versjonert .blend eller repeterbart byggeskript, material- og LOD-notat, candidate-render fra faste kameraer og liste over endringer. |
| 4. Bilde-QA | `nwe-super-vl-review` | `visual-review.md`: faktisk modell og kjøringsreferanse, A/B-bilde-ID og SHA-256, revisjon, avvik per område, usikkerhet og status. |
| 5. Eksport | Hovedagenten | `export-check.md`: målekontroll, GLB-validering og gjenimport, korrekt manifest/hash, målmotortest og eventuelle begrensninger. |

## Beslutningsregler
- Opprett roller som separate OpenCode-oppgaver når oppgaveverktøyet er tilgjengelig. Overlever bare relevante filer og dokumenterte premisser. Ikke gi visuelt review modellørens konklusjon før første vurdering; reviewer skal ikke redigere modellen. Hvis delegering mangler: gjør de tre første trinnene sekvensielt og bruk en egen økt med direkte NVIDIA-modell og faktiske vedlegg for review. Uten en slik kjøring er det **IKKE KJØRT**, ikke selv-godkjent.
- **IKKE GODKJENT**: gå tilbake til Blender med presise avvik. Ved feil plass, skala, geodata eller referanse: gå tilbake til trinn 1 eller 2. Ny render fra de samme kameraene, deretter ny uavhengig kontroll. Fortsett med kildebelagte deler ved et hull; logg blokkeringen og ikke gjenta identiske feilkall.
- **IKKE SAMMENLIGNBAR**: feil motiv/vinkel, manglende dekning eller for svak bildekvalitet. Rett kilde/kamera først. **IKKE KJØRT**: modellen, bildevedleggene eller brukstillatelsen mangler. Ingen av dem åpner eksportporten. Midlertidig kandidat og QA-render kan finnes isolert, men ingen release-GLB eller manifestendring.
- **GODKJENT**: bare for eksplisitt omfang på eksakt ferdig revisjon. Hvis kandidatens geometri, materialer, LOD som benyttes i review, eller relevante renderfiler endres, er gammel godkjenning ugyldig. En udokumentert bakside kan ikke arve status fra en godkjent front.
- Etter GODKJENT: kontroller deterministisk skala i meter, bounds/fotavtrykk/høyder mot avtalte toleranser, anker, akser, terrengkontakt, normals/UV, PBR-teksturlenker, LOD-budsjett og kollisjon der relevant. Valider GLB, gjenimporter den, sjekk at mål og materialer beholdes, og last i målviseren fra riktig anker. Oppdater bare godkjent asset og tilhørende kontrollsummer når lokal integrasjon inngår i oppdraget. Ved geometrifeil eller mislykket målmotortest: ikke meld ferdig. Publisering og merge er egne beslutninger.

Referanse- og kildeinstruksene `nannestad-referanse-browse`, `nannestad-referanse-kilder` og `nannestad-referanse-super-vl` gjelder fortsatt. `nwe-model-pipeline` styrer trinn og sluttstatus hvis eldre tekster avviker.
