# The Perseids

An 18 × 24 in poster on the Perseid meteor shower, the twin of the
observatory's Perseid kiosk. It asks one question, "Where do the Perseids
come from, and when should I look?", in three bands: a comet's trail
(109P/Swift-Tuttle, and how far out it goes beside the planets), five weeks
of meteors (the shower's rate through the season), and when to look from
here (the radiant's height through an August night at the observatory, and
what the Moon does to the count).

Build:

```bash
python3 make_perseid_poster.py build --version v01
python3 -m pytest .
```

Every number comes from `perseids.json`, the pair's shared data file,
written by the kiosk workspace's export. Nothing on the poster belongs to
one year (a test checks this); the kiosk carries each year's peak time and
Moon. The logo defaults to the white mark on transparent; `--logo tile` puts
the black-on-white mark on a white tile.

Sources: International Meteor Organization, Meteor Shower Calendar 2027;
Jenniskens 1994, A&A 287, 990 (shape of the season); NASA JPL Small-Body
Database (109P/Swift-Tuttle); NASA Planetary Fact Sheet (distances);
Krisciunas and Schaefer 1991, PASP 103, 1033, and Crumey 2014, MNRAS 442,
2600 (moonlight). The drawings are not photographs.
