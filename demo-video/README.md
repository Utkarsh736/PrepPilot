# Prep Pilot demo video

A 32.4-second social demo for Prep Pilot, built with
[fframes](https://github.com/dmtrKovalenko/fframes) and rendered on the Skia
Vulkan backend. 1920x1080 at 30 fps, seven scenes, hard cuts, no music or
voice-over. The rendered file carries a silent audio track.

The visual system follows the app's "quiet cockpit": warm paper, ink, one
clearance green, Fraunces for display type, Geist for copy and Geist Mono for
instrument labels. Fonts are embedded from `media/`.

## Scenes

| # | Scene | Time | What it shows |
|---|---|---|---|
| 1 | `HookScene` | 0.00–3.70s | Brand mark, product line, attitude indicator |
| 2 | `ContextScene` | 3.70–8.40s | Resume and JD scanned into a private knowledge base |
| 3 | `CoachesScene` | 8.40–13.60s | Four specialist rounds, one live HR question |
| 4 | `ScoreScene` | 13.60–18.40s | 8.4/10 scorecard, rubric bars, STAR chips, one fix |
| 5 | `TailorScene` | 18.40–23.80s | Rewritten resume bullet and 11/14 ATS coverage |
| 6 | `TraceScene` | 23.80–28.00s | Router → retrieval → HR coach with grounded context |
| 7 | `CloseScene` | 28.00–32.40s | End card, stamp, flight path |

## Files

- `src/lib.rs` — video definition and scene order
- `src/theme.rs` — palette, type, brand mark, ring, plane, reveal helpers
- `src/scenes/` — one file per scene
- `src/main.rs` — fframes CLI and Skia renderer setup
- `media/` — embedded font files

## Build and render

Requires Rust and ffmpeg development libraries. On Debian or Ubuntu:

```sh
sudo apt-get install -y yasm nasm ffmpeg libx264-dev libx265-dev libopus-dev \
  libvpx-dev libclang-dev clang ninja-build
```

`libasound2-dev` is only needed for the native preview player's audio. This
crate builds the player without its audio feature, so use `preview --mute`.

```sh
cd demo-video
cargo build --release

./target/release/preppilot-demo timeline
./target/release/preppilot-demo inspect --pops
./target/release/preppilot-demo strip TailorScene -n 12
./target/release/preppilot-demo render -o out.mp4
```

If the bundled ffmpeg links against a different libx264 ABI than the system
provides, point `LIBRARY_PATH` and `LD_LIBRARY_PATH` at a matching libx264
build before compiling and running.

The final file is written to `out.mp4`. Check it with:

```sh
ffprobe -v error -show_entries stream=codec_type,width,height,nb_frames,duration out.mp4
```
