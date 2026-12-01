# Finding Planets

An 18 × 24 in poster on how planets around other stars are found, the twin
of the observatory's exoplanet kiosk. It asks one question, "How do we find a
planet we cannot see?", in three bands: Detect (six methods, each with a
guess by eye, its answer, and a drawing of what is observed), Confirm (a
planet's dip among three look-alikes, and how often a flagged signal is a
planet), and Census (every planet with a measured size and year, with
Earth's place marked, and what has been measured so far).

Build:

```bash
python3 make_exoplanet_poster.py build --version v01
python3 -m pytest .
```

Every number comes from `exoplanets-<date>.json`, the kiosk's data export: a
dated snapshot of the NASA Exoplanet Archive, refreshed once a year. To
refresh the poster, add the new export beside the old one and rebuild; the
newest file is used, and the tests show that no count is typed into the
words. `build` writes a print PDF with embedded fonts, a 300 dpi PNG, and a
small preview into `output/`.

Sources: NASA Exoplanet Archive (Planetary Systems, Composite Parameters,
Kepler and TESS candidate, and spectra tables); NASA planetary fact sheets;
International Astronomical Union constants. The drawings of each signal are
schematic, not data.
