import argparse, subprocess, tempfile, wave
from pathlib import Path
from array import array
import chess.pgn
import chess.svg
import pymupdf
from PIL import Image, ImageDraw, ImageFont
from imageio_ffmpeg import get_ffmpeg_exe
from importlib.resources import files


def piece(symbol, size):
    svg = chess.svg.piece(chess.Piece.from_symbol(symbol))
    svg = svg.replace('#000"', '#272722"').replace('#fff"', '#fffef7"')
    with pymupdf.open(stream=svg.encode(), filetype="svg") as doc:
        scale = size * 3 / doc[0].rect.width
        pix = doc[0].get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=True)
        return Image.frombytes('RGBa', (pix.width,pix.height), pix.samples).convert('RGBA').resize(
            (size,size), Image.Resampling.LANCZOS)


def sound(path,events,duration):
    rate = 44100
    samples = array('h',[0])*round(rate*duration)
    with files('pgn_audio').joinpath('rockHit2.wav').open('rb') as source, wave.open(source) as w:
        clip = array('h', w.readframes(w.getnframes()))[::2]
    for time,cap,check,mate,castle in events:
        def hit(delay, speed, gain):
            start = round((time+delay)*rate)
            for i in range(min(len(samples)-start,int(len(clip)/speed))):
                v = samples[start+i]+gain*clip[int(i*speed)]
                samples[start+i] = max(-32767,min(32767,int(v)))
        hit(0,1.42 if cap else 1.95, .94 if cap else .76)
        if cap or castle:
            hit(.064 if cap else .11,2.12,.57)
        if check:
            hit(.155,2.65,.64)
    with wave.open(str(path),'wb') as w:
        w.setparams((1,2,rate,0,'NONE','not compressed'))
        w.writeframes(samples.tobytes())


def render(pgn,output,resolution=1080,fps=60,move_interval=1.0,orientation='white',sounds=True):
    if resolution%8 or resolution<128 or fps<1 or move_interval<=0 or orientation not in ('white','black'):
        raise ValueError('Check resolution (multiple of 8), fps, interval and orientation')
    with open(pgn,encoding='utf-8-sig') as stream:
        game=chess.pgn.read_game(stream)
    if not game or game.errors or game.board().chess960:raise ValueError('Expected valid standard chess PGN')
    b=game.board()
    n=resolution//8
    pieces={s:piece(s,n) for s in 'KQRBNPkqrbnp'}
    try:font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial Bold.ttf',round(n*.16))
    except OSError:font=ImageFont.load_default(size=round(n*.16))
    def xy(q):
        if orientation=='black':q=63-q
        return (q%8*n,(7-q//8)*n)
    def frame(last,skip=()):
        im=Image.new('RGB',(resolution,resolution))
        d=ImageDraw.Draw(im)
        for q in range(64):
            x,y=xy(q)
            dark=(x//n+y//n)%2
            colors=('#ebecd0','#739552')
            fill=('#f6f680','#b9ca43')[dark] if q in last else colors[dark]
            d.rectangle((x,y,x+n-1,y+n-1),fill)
            if not x:d.text((4,y+3),chess.square_name(q)[1],colors[1-dark],font,anchor='lt')
            if y==7*n:d.text((x+n-4,y+n-4),chess.square_name(q)[0],colors[1-dark],font,anchor='rb')
            if q not in skip and b.piece_at(q):
                sprite=pieces[b.piece_at(q).symbol()]
                im.paste(sprite,(x,y),sprite)
        return im
    moves=list(game.mainline_moves())
    events=[]
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        listing=[]
        total=0
        def emit(im,count=1):
            nonlocal total
            if count<=0:return
            name=f'{len(listing)}.png'
            im.save(folder/name,compress_level=1)
            listing.append(f"file '{name}'\noption framerate {fps}\nduration {count/fps:.9f}\n")
            total+=count
        emit(frame([]),round(1.5*fps))
        for i,m in enumerate(moves):
            a,z=m.from_square,m.to_square
            castle=b.is_castling(m)
            cap=b.is_capture(m)
            pairs=[(a,z)]
            if castle:pairs.append((a+3,a+1) if z>a else (a-4,a-1))
            bg=frame([a,z],[p for p,q in pairs])
            steps=max(1,round(min(.18,move_interval*.6)*fps))
            for k in range(steps):
                im=bg.copy()
                u=k/steps
                u=u*u*(3-2*u)
                for p,q in pairs:
                    sprite=pieces[b.piece_at(p).symbol()]
                    pos=tuple(round(x+(y-x)*u) for x,y in zip(xy(p),xy(q)))
                    im.paste(sprite,pos,sprite)
                emit(im)
            b.push(m)
            events.append((total/fps,cap,b.is_check(),b.is_checkmate(),castle))
            secs=3 if i==len(moves)-1 else move_interval*(1.2 if b.is_check() else 1)
            emit(frame([a,z]),max(1,round(secs*fps)-steps))
        (folder/'frames.txt').write_text(''.join(listing)+listing[-1])
        args=[get_ffmpeg_exe(),'-loglevel','error','-y','-f','concat','-safe','0','-i',str(folder/'frames.txt')]
        if sounds:
            sound(folder/'sound.wav',events,total/fps)
            args+=['-i',str(folder/'sound.wav'),'-c:a','aac','-b:a','160k']
        subprocess.run(args+['-vf',f'fps={fps}','-t',str(total/fps),'-pix_fmt','yuv420p','-c:v','libx264','-preset','veryfast','-crf','16','-movflags','+faststart',str(output)],check=True)
    return b.fen()

def main():
    p=argparse.ArgumentParser()
    p.add_argument('pgn')
    p.add_argument('-o','--output',required=True)
    p.add_argument('--interval',type=float,default=1)
    p.add_argument('--black',action='store_true')
    p.add_argument('--silent',action='store_true')
    a=p.parse_args()
    print(render(a.pgn,a.output,move_interval=a.interval,orientation='black' if a.black else 'white',sounds=not a.silent))

if __name__=='__main__':main()
