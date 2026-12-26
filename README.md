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

## Credits and distribution

Independent renderer, not affiliated with Chess.com. No Chess.com artwork or recordings are included.

- Piece SVGs by Colin M. L. Burnett via [python-chess](https://github.com/niklasf/python-chess/blob/master/chess/svg.py), rendered with minor color adjustments. See [Cburnett licensing](https://github.com/lichess-org/lila/blob/master/COPYING.md) (GPL-2.0-or-later option).
- Kenney, rockHit2.wav, extracted from arcade 2.6.17 arcade/resources/sounds, [CC0](https://creativecommons.org/publicdomain/zero/1.0/). Played at varying speeds and volumes.
- Dependencies are installed separately. Review python-chess (GPL), PyMuPDF (AGPL or commercial), Pillow and the FFmpeg build's terms before redistribution. This repository does not grant a separate license to the project code.
