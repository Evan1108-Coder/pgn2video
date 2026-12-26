import subprocess
import tempfile
import unittest
from pathlib import Path
import pgn2video as v


class PackTest(unittest.TestCase):
    def test_pack(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'pieces').mkdir()
            (root/'sounds').mkdir()
            v.Image.new('RGB',(64,64),'red').save(root/'board.jpg')
            (root/'pieces/wK.svg').write_text(v.chess.svg.piece(v.chess.Piece.from_symbol('K')))
            source = v.files('pgn_audio').joinpath('rockHit2.wav')
            subprocess.run([v.get_ffmpeg_exe(), '-loglevel','error','-i',str(source),
                            str(root/'sounds/move.flac')], check=True)
            game = root/'game.pgn'
            game.write_text('1. e4 e5 2. Nf3 *')
            out = root/'test.mp4'
            for gain in (0, 1):
                v.render(game,out,assets=root,resolution=160,fps=20,volume=gain,
                         orientation='black',coordinates=False,animation=0,move_interval=.3)
                self.assertEqual(any(v.decode(out)), bool(gain))
            pixels = subprocess.check_output([v.get_ffmpeg_exe(),'-loglevel','error',
                '-i',str(out),'-frames:v','1','-pix_fmt','rgb24','-f','rawvideo','-'])
            self.assertGreater(pixels[3*(80*160+80)],240)
