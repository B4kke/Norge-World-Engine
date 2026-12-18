# NWE-landingsside

Prosjektets landingsside: én selvstendig statisk side uten byggesteg og uten
eksterne avhengigheter.

## Kjøre

```bash
npm run dev:landing
```

eller direkte:

```bash
cd apps/landing
python3 -m http.server 4173
```

Åpne <http://localhost:4173>.

Lenkene til Nannestad-visningen peker på `http://localhost:5173` og krever at
world-viewer kjører lokalt:

```bash
npm run dev:world-viewer   # fra prosjektroten
```

## Filer

- `index.html` – innhold og semantisk struktur
- `styles.css` – design, layout og bevegelse
- `main.js` – generativt terreng med stjerner, stjerneskudd og lysbobler,
  scroll-reveal, tellere, markør og pekerstyrt lyspunkt
- `assets/nannestad-oversikt.png` – render av Nannestad-utsnittet hentet fra
  world-viewerens bygde `dist` (`cover`-bildet). Det er et render, ikke et
  fotografi, og presenteres som det.
- `assets/contours.svg` – dekorativt konturvannmerke (ikke geodata)

Magien er holdt innenfor noen få regler: alt er deterministisk, alle
animasjoner respekterer `prefers-reduced-motion`, canvas pauser når heroen
ikke er synlig, og ingenting lastes fra nettet.

Siden bruker systemfonter og lokale filer; ingen nettverkskall, ingen
sporing og ingen eksterne bildetjenester.
