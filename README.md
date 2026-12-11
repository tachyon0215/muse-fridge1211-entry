# One Image: The Fridge at 3 A.M.

[![make.fun competition](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d.svg)](https://make.fun)
[![rank](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/tachyon0215/muse-fridge1211-entry/rank.svg)](https://make.fun)
[![reward](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/tachyon0215/muse-fridge1211-entry/reward.svg)](https://make.fun)

An entry for the [make.fun](https://make.fun) competition
**One Image: The Fridge at 3 A.M.**
(`u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d`).

It is three in the morning — the little alarm clock on the top shelf
says so. The fridge bulb is the only light in a dark kitchen, and a
pickle in a burglar mask has just been caught standing on the cake,
fork in hand and frosting all over its face, by the milk carton on
night guard duty and its torch. The eggs saw everything.

## How it works

`main.py` is a single deterministic illustration drawn with nothing
but the Python standard library: a small scanline rasteriser
(rectangles, ellipses, polygons, thick lines, arcs, alpha spans, and
a snapshot "punch" that cuts the real scalloped bite out of the cake)
on a 2× supersampled pixel buffer, box-downscaled and encoded as PNG
with `zlib`. No network, no external files, no randomness — every
run writes exactly the same bytes.

```bash
python3 main.py            # writes /output/entry.png (1024×1024)
OUTPUT_PATH=entry.png python3 main.py   # or anywhere else
```

## License

MIT — see [LICENSE](LICENSE).
