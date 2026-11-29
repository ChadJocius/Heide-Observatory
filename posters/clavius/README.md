# Looking back from the Moon

An 18 × 24 in poster that turns the observatory's 17-inch telescope around:
Clavius as we see it from Kenosha, Kenosha as the same telescope would see it
from Clavius, Clavius laid over the lakeshore at the same scale, and the
whole Moon in the observatory's camera. The answer to the poster's question is
that the telescope could not see the observatory from the Moon: its finest
detail at that distance is about half a kilometer.

Build:

```bash
python3 make_clavius_poster.py fetch
python3 make_clavius_poster.py build --version v01
python3 -m pytest .
```

`fetch` downloads three public-domain images (about 50 MB) from the LROC and
NASA GIBS map servers into `data/`. `build` writes a print PDF with embedded
fonts, a 300 dpi PNG, and a small preview into `output/`.

Sources: Moon, LROC WAC global mosaic (NASA/GSFC/Arizona State University);
Earth, Landsat WELD true-color annual composite for 2000 (NASA GIBS);
telescope figures from PlaneWave's CDK17 specifications.
