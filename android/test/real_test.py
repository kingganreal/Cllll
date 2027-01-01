"""Clips in the formats the web app and Colab really make (4K circle at 60 fps, full-range video with
Opus sound and a crop), on the newest Android, drawn both ways. See phone.py."""
import re, subprocess, time
from phone import *


def make(name, kind, w, h, fps, sound, extra=()):
    """A red picture with a white bar moving across it; the shown part is the whole circle or a disc."""
    col = f"color=red:s={w}x{h}:r={fps}:d=3,drawbox=x='mod(t*{w}/2,{w})':w=iw/8:h=ih:color=white:t=fill"
    if kind == 'circle': other = f"color=white:s={w}x16:r={fps}:d=3"
    else: other = f"color=black:s={w}x{h}:r={fps}:d=3,format=gray,geq=lum='if(lt(hypot(X-W/2,Y-H/2),H*0.45),255,0)'"
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i', col, '-f', 'lavfi', '-i', other, '-f', 'lavfi', '-i', 'sine=440:d=3',
                    '-filter_complex', f'[0]format=yuv420p[a];[1]format=yuv420p[b];[a][b]vstack[v]', '-map', '[v]', '-map', '2:a',
                    '-c:v', 'libx264', '-preset', 'ultrafast', '-profile:v', 'high', '-pix_fmt', 'yuv420p', '-c:a', sound, '-ar', '48000', *extra,
                    '-shortest', f'{OUT}/{name}'], check=True)


def red(im, x, y, w, h):
    """How much of the middle is the clip (red or its white bar), from a grid of points."""
    n = hit = 0
    for i in range(3, 8):
        for j in range(3, 8):
            p = (x + w * i // 10, y + h * j // 10)
            if 0 <= p[0] < im.width and 0 <= p[1] < im.height:
                n += 1
                hit += near(im.getpixel(p), (254, 0, 0), 70) or near(im.getpixel(p), (254, 254, 254), 40)
    return hit / max(1, n)


def run():
    make('four.stage-circle.mp4', 'circle', 2160, 2160, 60, 'aac', ['-level', '5.2'])
    make('full.stage-tb.mp4', 'tb', 960, 506, 30, 'libopus', ['-color_range', 'pc', '-strict', '-2'])
    install()
    sh('appops', 'set', PKG, 'SYSTEM_ALERT_WINDOW', 'allow')
    print('Android', sh('getprop', 'ro.build.version.release').strip(), sh('getprop', 'ro.build.version.sdk').strip())
    sh('input', 'keyevent', 'HOME'); time.sleep(2)
    start()
    for f, n in [('four.stage-circle.mp4', 'four'), ('full.stage-tb.mp4', 'full')]:
        give(f)
        tap('띄우기'); time.sleep(4)
        x, y, w, h, _ = window('fancam-' + n)  # aside, off the buttons
        sh('input', 'swipe', str(x + w // 2), str(y + h // 2), '60', str(y + h // 2), '500'); time.sleep(1)
        for way in ['texture', 'surface']:
            sh('input', 'keyevent', 'HOME'); time.sleep(2)
            x, y, w, h, _ = window('fancam-' + n)
            a = shot(f'{n}-{way}-1')
            check(f'{n} {way}: seen', red(a, x, y, w, h) > 0.9, red(a, x, y, w, h))
            start(); time.sleep(1)
            tap('띄웠는데 안 보여요?')
            print(next((t.get('text') for t in nodes() if '받은 장면' in (t.get('text') or '')), 'no report'))
            im = shot(f'{n}-{way}-report')
            x, y, w, h, _ = window('fancam-' + n)
            check(f'{n} {way}: pink frame', any(near(im.getpixel((x + w - k, y + 20)), (255, 158, 181), 30) for k in range(1, 12)), im.getpixel((x + w - 4, y + 20)))
            tap('다른 방식으로'); time.sleep(3)
        tap('내리기')


main(run)
