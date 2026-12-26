import json
import argparse, subprocess, tempfile, wave
from pathlib import Path
from array import array
import chess.pgn
import chess.svg
import pymupdf
from PIL import Image, ImageDraw, ImageFont, ImageOps
from imageio_ffmpeg import get_ffmpeg_exe
from importlib.resources import files


EVENTS = ('checkmate', 'promotion', 'check', 'castle', 'capture', 'move')
PIECES = 'KQRBNPkqrbnp'


def load_pack(assets):
    if assets is None:
        return {}
    root = Path(assets)
    if not root.is_dir():
        raise ValueError(f'Not an asset directory: {root}')
    pack = {}
    names = ['board', 'light', 'dark']
    names += ['pieces/' + color + kind for color in 'wb' for kind in 'KQRBNP']
    names += ['sounds/' + event for event in EVENTS]
    for name in names:
        matches = [p for p in root.glob(name + '.*') if p.is_file()]
        if len(matches) > 1:
            raise ValueError(f'Multiple assets for {name}')
        if matches:
            pack[name] = matches[0]
    if not pack:
        raise ValueError('No recognized asset names in pack')
    return pack


def artwork(path, size, sprite=False):
    if path.suffix.lower() == '.svg':
        with pymupdf.open(stream=path.read_bytes(), filetype='svg') as doc:
            page = doc[0]
            zoom = size * 2 / max(page.rect.width, page.rect.height)
            pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=True)
            image = Image.frombytes('RGBa', (pix.width, pix.height), pix.samples).convert('RGBA')
    else:
        with Image.open(path) as src:
            image = ImageOps.exif_transpose(src).convert('RGBA')
    resize = ImageOps.pad if sprite else ImageOps.fit
    return resize(image, (size, size), method=Image.Resampling.LANCZOS)


def piece(symbol, size):
    svg = chess.svg.piece(chess.Piece.from_symbol(symbol))
    svg = svg.replace('#000"', '#272722"').replace('#fff"', '#fffef7"')
    with pymupdf.open(stream=svg.encode(), filetype="svg") as doc:
        scale = size * 3 / doc[0].rect.width
        pix = doc[0].get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=True)
        return Image.frombytes('RGBa', (pix.width,pix.height), pix.samples).convert('RGBA').resize(
            (size,size), Image.Resampling.LANCZOS)


def decode(path):
    args = [get_ffmpeg_exe(), '-nostdin', '-loglevel', 'error', '-protocol_whitelist',
            'file,pipe', '-i', str(path.resolve()), '-t', '5', '-map', '0:a:0',
            '-ac', '1', '-ar', '44100', '-f', 's16le', 'pipe:1']
    return array('h', subprocess.check_output(args))


def sound(path,events,duration,pack,volume):
    rate = 44100
    samples = array('h',[0])*round(rate*duration)
    with files('pgn_audio').joinpath('rockHit2.wav').open('rb') as source, wave.open(source) as w:
        default = array('h', w.readframes(w.getnframes()))[::2]
    clips = {key: decode(pack['sounds/'+key]) for key in EVENTS if 'sounds/'+key in pack}
    for time,cap,check,mate,castle,promotion in events:
        flags = (mate, promotion, check, castle, cap, True)
        clip = next((clips[k] for k, active in zip(EVENTS, flags) if active and k in clips), default)
        def hit(delay, speed, gain):
            start = round((time+delay)*rate)
            for i in range(min(len(samples)-start,int(len(clip)/speed))):
                v = samples[start+i]+volume*gain*clip[int(i*speed)]
                samples[start+i] = max(-32767,min(32767,int(v)))
        if clip is not default:
            hit(0, 1, 1)
            continue
        hit(0,1.42 if cap else 1.95, .94 if cap else .76)
        if cap or castle:
            hit(.064 if cap else .11,2.12,.57)
        if check:
            hit(.155,2.65,.64)
    with wave.open(str(path),'wb') as w:
        w.setparams((1,2,rate,0,'NONE','not compressed'))
        w.writeframes(samples.tobytes())


def render(pgn,output,resolution=1080,fps=60,move_interval=1.0,orientation='white',sounds=True,
           *, assets=None, volume=1., light='#ebecd0', dark='#739552',
           highlight_light='#f6f680', highlight_dark='#b9ca43', highlight_alpha=1.,
           coordinates=True, piece_scale=1., animation=.18, easing='smooth',
           intro=1.5, outro=3., check_factor=1.2, crf=16):
    if not (0 < piece_scale <= 1 and 0 <= highlight_alpha <= 1 and 0 <= volume <= 10
            and animation >= 0 and intro >= 0 and outro > 0 and check_factor > 0
            and 0 <= crf <= 51 and easing in ('smooth','linear','out')):
        raise ValueError('Invalid style, timing or quality setting')
    pack = load_pack(assets)
    if resolution%8 or resolution<128 or fps<1 or move_interval<=0 or orientation not in ('white','black'):
        raise ValueError('Check resolution (multiple of 8), fps, interval and orientation')
    with open(pgn,encoding='utf-8-sig') as stream:
        game=chess.pgn.read_game(stream)
    if not game or game.errors or game.board().chess960:raise ValueError('Expected valid standard chess PGN')
    b=game.board()
    n=resolution//8
    pieces = {}
    size = max(1, round(n * piece_scale))
    for s in PIECES:
        key = 'pieces/' + ('w' if s.isupper() else 'b') + s.upper()
        icon = artwork(pack[key], size, True) if key in pack else piece(s, size)
        pieces[s] = Image.new('RGBA',(n,n))
        pieces[s].paste(icon, ((n-size)//2,)*2)
    colors = (light,dark)
    base = Image.new('RGB',(resolution,resolution))
    tiles = [artwork(pack[k], n) if k in pack else None for k in ('light','dark')]
    for i in range(64):
        x,y = i%8*n,i//8*n
        j = (i%8+i//8)%2
        base.paste(colors[j],(x,y,x+n,y+n))
        if tiles[j]:
            base.paste(tiles[j],(x,y),tiles[j])
    if 'board' in pack:
        board = artwork(pack['board'],resolution)
        if orientation == 'black':
            board = board.transpose(Image.Transpose.ROTATE_180)
        base.paste(board,(0,0),board)
    try:font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial Bold.ttf',round(n*.16))
    except OSError:font=ImageFont.load_default(size=round(n*.16))
    def xy(q):
        if orientation=='black':q=63-q
        return (q%8*n,(7-q//8)*n)
    def frame(last,skip=()):
        im=base.copy()
        d=ImageDraw.Draw(im,"RGBA")
        for q in range(64):
            x,y=xy(q)
            dark=(x//n+y//n)%2
            if q in last:
                color = (highlight_light,highlight_dark)[dark]
                rgb = Image.new('RGB',(1,1),color).getpixel((0,0))
                d.rectangle((x,y,x+n-1,y+n-1),rgb+(round(255*highlight_alpha),))
            if coordinates and not x:d.text((4,y+3),chess.square_name(q)[1],colors[1-dark],font,anchor='lt')
            if coordinates and y==7*n:d.text((x+n-4,y+n-4),chess.square_name(q)[0],colors[1-dark],font,anchor='rb')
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
        emit(frame([]),max(1,round(intro*fps)))
        for i,m in enumerate(moves):
            a,z=m.from_square,m.to_square
            castle=b.is_castling(m)
            cap=b.is_capture(m)
            pairs=[(a,z)]
            if castle:pairs.append((a+3,a+1) if z>a else (a-4,a-1))
            bg=frame([a,z],[p for p,q in pairs])
            steps=min(round(animation*fps), max(0,round(move_interval*fps)-1))
            for k in range(steps):
                im=bg.copy()
                u=k/steps
                if easing=='smooth':u=u*u*(3-2*u)
                elif easing=='out':u=1-(1-u)**3
                for p,q in pairs:
                    sprite=pieces[b.piece_at(p).symbol()]
                    pos=tuple(round(x+(y-x)*u) for x,y in zip(xy(p),xy(q)))
                    im.paste(sprite,pos,sprite)
                emit(im)
            b.push(m)
            events.append((total/fps,cap,b.is_check(),b.is_checkmate(),castle,m.promotion))
            secs=outro if i==len(moves)-1 else move_interval*(check_factor if b.is_check() else 1)
            emit(frame([a,z]),max(1,round(secs*fps)-steps))
        (folder/'frames.txt').write_text(''.join(listing)+listing[-1])
        args=[get_ffmpeg_exe(),'-loglevel','error','-y','-f','concat','-safe','0','-i',str(folder/'frames.txt')]
        if sounds:
            sound(folder/'sound.wav',events,total/fps,pack,volume)
            args+=['-i',str(folder/'sound.wav'),'-c:a','aac','-b:a','160k']
        subprocess.run(args+['-vf',f'fps={fps}','-t',str(total/fps),'-pix_fmt','yuv420p','-c:v','libx264','-preset','veryfast','-crf',str(crf),'-movflags','+faststart',str(output)],check=True)
    return b.fen()

def main():
    p=argparse.ArgumentParser()
    p.add_argument('pgn')
    p.add_argument('-o','--output',required=True)
    p.add_argument('--preset',type=Path,help='JSON render options')
    opts = p.add_argument_group('render overrides')
    def option(*args, **kwargs):
        opts.add_argument(*args, default=argparse.SUPPRESS, **kwargs)
    option('--assets',help='local pack directory')
    option('--interval',dest='move_interval',type=float)
    option('--black',dest='orientation',action='store_const',const='black')
    option('--orientation',choices=['white','black'])
    option('--silent',dest='sounds',action='store_false')
    for key in ('sounds','coordinates'):
        option('--'+key,action=argparse.BooleanOptionalAction)
    option('--easing',choices=['linear','smooth','out'])
    for key in ('resolution','fps','crf'):
        option('--'+key,type=int)
    for key in ('volume','piece-scale','animation','intro','outro','check-factor','highlight-alpha'):
        option('--'+key,type=float)
    for key in ('light','dark','highlight-light','highlight-dark'):
        option('--'+key)
    args = vars(p.parse_args())
    preset = args.pop('preset')
    source, target = args.pop('pgn'), args.pop('output')
    settings = {}
    if preset:
        settings = json.loads(preset.read_text(encoding='utf8'))
        if settings.get('assets'):
            settings['assets'] = preset.parent / settings['assets']
    settings.update(args)
    print(render(source,target,**settings))


if __name__=='__main__':main()
