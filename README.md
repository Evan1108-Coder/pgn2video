# pgn2video

Local, board-only PGN replay. Cburnett pieces, green board and sampled impact sounds. No account or online analysis. Reads the first standard game and follows its main line. Does not use clock tags.

After cloning, run from the repository root:

    python3 -m venv .venv
    .venv/bin/python -m pip install .

    .venv/bin/pgn2video "game.pgn" -o "replay.mp4"

Add --interval 0.75, --black or --silent as desired. Output files are overwritten.
To install in another environment: python -m pip install .

    from pgn2video import render
    final_fen = render("game.pgn", "replay.mp4", resolution=1080, fps=60,
                       move_interval=1, orientation="white", sounds=True)

The starting board holds for 1.5 seconds. Each half-move includes a smooth slide; checks get 20% extra time. The last move takes three seconds including the hold. Temporary image files require free disk space proportional to game length. FFmpeg is supplied by imageio-ffmpeg on supported platforms.

## Local asset packs

Use your own or licensed files. Nothing is uploaded to a server. Supply any subset:

    my-pack/
      board.png
      light.jpg
      dark.webp
      pieces/wK.svg
      pieces/bN.png
      sounds/move.mp3
      sounds/capture.flac

Use one extension per name. Use a square, borderless board with White at the bottom (rotates for Black). It covers the individual tile textures. Images are center-cropped for boards/tiles and padded for pieces. Piece filenames: wK wQ wR wB wN wP bK bQ bR bB bN bP. Use transparent backgrounds. Supports SVG and Pillow formats including PNG, JPEG, WebP, BMP, TIFF, GIF (first frame); additional formats depend on installed codecs.

Sounds: first available matching event wins, in order **checkmate → promotion → check → castle → capture → move**. Otherwise uses the bundled sound. Use short trusted local files (first five seconds, mono). FFmpeg formats include WAV, MP3, FLAC, OGG, AAC, M4A, Opus, AIFF and audio from MP4/WebM where supported.

    pgn2video game.pgn -o demo.mp4 --assets my-pack --volume 0.7 --highlight-alpha 0.45
    pgn2video game.pgn -o fast.mp4 --preset style.json --fps 30 --no-coordinates
    pgn2video --help

Example style.json (Python render keyword names; asset paths relative to JSON; command-line flags override JSON):

    {
      "assets": "my-pack", "resolution": 720, "fps": 60, "crf": 16,
      "orientation": "black", "coordinates": false, "piece_scale": 0.92,
      "light": "#eeeedd", "dark": "#668899",
      "highlight_light": "#ffff00", "highlight_dark": "#ffcc00",
      "highlight_alpha": 0.5, "sounds": true, "volume": 0.8,
      "move_interval": 0.85, "animation": 0.15, "easing": "out",
      "intro": 1, "outro": 2, "check_factor": 1
    }

Python: `render("game.pgn", "demo.mp4", assets="my-pack", animation=0, volume=0.5)`. Timing in seconds; zero animation cuts instantly. Easing: smooth, linear or out. Resolution is square, multiple of 8, minimum 128. CRF 0–51 (lower means higher quality); scale (0,1], highlight opacity 0–1, volume 0–10 (above 1 can clip). Use --interval for move_interval and hyphens for underscores in other flags.

## Credits and distribution

Independent renderer, not affiliated with Chess.com. No Chess.com artwork or recordings are included.

- Piece SVGs by Colin M. L. Burnett via [python-chess](https://github.com/niklasf/python-chess/blob/master/chess/svg.py), rendered with minor color adjustments. See [Cburnett licensing](https://github.com/lichess-org/lila/blob/master/COPYING.md) (GPL-2.0-or-later option).
- Kenney, rockHit2.wav, extracted from arcade 2.6.17 arcade/resources/sounds, [CC0](https://creativecommons.org/publicdomain/zero/1.0/). Played at varying speeds and volumes.
- Dependencies are installed separately. Review python-chess (GPL), PyMuPDF (AGPL or commercial), Pillow and the FFmpeg build's terms before redistribution. This repository does not grant a separate license to the project code.
