# Brief: a baseline JPEG decoder

In the owner's words (2026-12-07): "lets do both tools and jpeg, so one maintains and evolves something that exists and
the other starts a new repo." The scope was accepted as cancho-forge `docs/always-on.md` section 7.1 (decision D2).

## What is asked

Pure cancho modules (edition 12, no capability) that decode baseline sequential JPEG (SOF0) to pixels:

| milestone | what | done when |
|---|---|---|
| 1 | markers and segments: SOI, APPn skipped, DQT, SOF0, DHT, SOS, DRI, EOI; every other marker refused with a tag | every segment of the generated pictures read as Pillow's parser reads it |
| 2 | Huffman decoding, with the default tables of the standard's annex K for MJPEG (a UVC camera's frames carry no DHT) | every coefficient of the generated pictures equal to the judge's own reference decoder's, whose pixels match Pillow's |
| 3 | dequantization and an integer inverse DCT, its method stated so the second decoder can be held to bit-exact | greyscale pictures bit-exact against Pillow with that method |
| 4 | colour: YCbCr at 4:4:4, 4:2:2 and 4:2:0, to RGB | colour pictures bit-exact against Pillow |
| 5 | restart intervals | pictures with DRI bit-exact |

## The judge

Pillow (libjpeg underneath) is the second decoder. The pictures are generated for the purpose: synthetic patterns at each
size, quality and subsampling, encoded by Pillow or `cjpeg`, by a script kept beside the tests. A camera's picture is
never one of them.

## Out

Progressive and arithmetic coding, 12-bit samples, an encoder, and any file or device access.
