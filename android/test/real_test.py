"""Clips in the formats the web app and Colab really make (4K circle at 60 fps, full-range video with
Opus sound and a crop), on the newest Android, drawn both ways. See phone.py."""
import re, subprocess, time
from phone import *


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
        for way in ['texture', 'surface', 'direct']:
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
