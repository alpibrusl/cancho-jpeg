# cancho-jpeg, as a product

Decisions only. **Status: a draft for the board** (2026-12-07). The brief is cancho-forge `docs/always-on.md` section 7.1,
which the board accepted (decision D2); the intents' order below is proposed.

## What it is for

A JPEG decoder written in cancho: pure modules, no capability, that turn a baseline sequential JPEG into pixels, the same
pixels as a second decoder gives. It is the second product of Forge's always-on design: Forge starts it from a brief,
builds it, and maintains it.

## Whom it serves first

cancho-os. Its cameras send MJPEG, and today the kernel only checks a picture's markers (`uvc_check`). With this decoder
it could read a picture's pixels on the board, without Linux.

## What it will not do

- **Only baseline sequential JPEG (SOF0).** No progressive or arithmetic coding, and no encoder; each would be a new intent
  for the board.
- **No capability:** no file, clock, network or memory outside what the caller passes. Every module stays pure and nothing
  traps on any bytes.
- **No picture taken by a camera as test data:** a camera's picture shows a home. Every test picture is generated for the
  purpose (synthetic patterns, encoded by Pillow or `cjpeg`), and its script is kept beside the tests.
- **No claim beyond the families measured:** "decodes JPEG" is said only of the families in the table of
  `features/baseline-decoder/in/brief.md` that pass.

## Intents, in the board's order *(proposed)*

1. **The baseline decoder** (`features/baseline-decoder`), milestone by milestone as its brief cuts it.
2. **The camera's frames:** the decoder used by cancho-os on a UVC MJPEG frame. The work there is cancho-os's, so it is a
   `draft` in `siblings.tsv`.
3. **Speed:** decoding 320 x 240 inside the camera's frame time on a Pi 4, measured on the board.

## What Forge needs to know to work here

- The compiler is the release Forge's pipeline pins (edition 12 today, cancho-forge `.cancho-rev`), until both move on.
- The gate, once there is code: `cancho fmt --check`, `cancho test`, no file over 2,000 lines. The tests' expected pixels
  are Pillow's, with the inverse DCT method the brief states.
