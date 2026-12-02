# The Geminids

An 18 × 24 in poster on the Geminid meteor shower, the twin of the
observatory's Geminid kiosk. It asks one question, "Where do the Geminids
come from, and when should I look?", in three bands: a streak of light (what
makes a meteor, with the grains drawn at actual size), a rock that sheds
(3200 Phaethon's orbit crossing Earth's), and when to look from here (the
radiant's height through a December night at the observatory).

Build:

```bash
python3 make_geminid_poster.py build --version v01
python3 -m pytest .
```

Every shower, orbit and sky number comes from `geminids.json`, the pair's
shared data file (the 1 mm and 8 mm grains in the drawing are set in the
generator),
written by the kiosk workspace's export from the IMO Meteor Shower Calendar
2026, the JPL Small-Body Database, and altitudes worked with astropy.
Nothing on the poster belongs to one year (a test checks this); the kiosk
carries each year's peak time and Moon. The logo defaults to the white mark
on transparent (William, 2026-12-02); `--logo tile` puts the black-on-white
mark on a white tile.

Sources: International Meteor Organization, Meteor Shower Calendar 2026;
NASA JPL Small-Body Database (3200 Phaethon); Hui 2023, AJ 165, 94,
doi:10.3847/1538-3881/acae9c; NASA, Meteors and Meteorites: Facts
(grain size); NASA Planetary Fact Sheet (orbits). The streak and grains are
drawings, not photographs.
