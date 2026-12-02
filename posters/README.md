# Posters

Print posters for the Heide Observatory. Each poster has its own folder with
a generator script, its tests, and a short README; the script fetches any
source images into the folder's `data/` and writes the print files to
`output/`. Neither folder is committed.

Shared material:

- `fonts/eb-garamond/`: EB Garamond (SIL Open Font License, `OFL.txt`), the
  observatory's institutional serif under the Heide Observatory Style Guide.
- `assets/heide-observatory-logo-2026-black-on-white.png`: the approved logo.
  Do not stretch, recolor, or redraw it.
- `assets/heide-observatory-logo-2026-white-on-transparent.png`: the same seal
  in white, from the observatory Drive (August 2026), for dark backgrounds. The
  style guide does not list it yet; the Clavius poster uses it pending Chad's
  agreement, and `--logo tile` puts the approved mark on a white square instead.

House conventions for posters: 18 × 24 in portrait with 0.125 in bleed; midnight
blue `#0B1734` ground with white text and light gray `#E2E6F0` and light indigo
`#80879F` for secondary text; no red ink, so the poster reads under the
observatory's red lights; and a note on every simulated image saying what it
was built from.

| Poster | Folder |
| :---- | :---- |
| Looking back from the Moon | `clavius/` |
| Finding Planets | `exoplanets/` |
| The Geminids | `geminids/` |
