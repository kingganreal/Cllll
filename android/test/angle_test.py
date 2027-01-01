"""The same clips with Android's own OpenGL (ANGLE on Vulkan), which Galaxy S24-class phones use.
Also shows what 0.2.1, which drew nothing on an S24+, does there. See phone.py."""
import time
from phone import *

OLD = 'https://github.com/kingganreal/Cllll/releases/download/android-v0.2.1/FancamStage-0.2.1.apk'


def report(name):
    start(); time.sleep(1)
    tap('띄웠는데 안 보여요?')
    r = next((t.get('text') for t in nodes() if '받은 장면' in (t.get('text') or '')), 'no report')
    shot(name)
    tap('닫기')
    print(name, r.split('\n\n', 1)[-1])
    return r


def run():
    make('four.stage-circle.mp4', 'circle', 2160, 2160, 60, 'aac', ['-level', '5.2'])
    make('full.stage-tb.mp4', 'tb', 960, 506, 30, 'libopus', ['-color_range', 'pc', '-strict', '-2'])
    for k, v in [('angle_gl_driver_selection_pkgs', PKG), ('angle_gl_driver_selection_values', 'angle')]: sh('settings', 'put', 'global', k, v)
    subprocess.run(['curl', '-sLo', f'{OUT}/old.apk', OLD], check=True)
    adb('install', '-r', f'{OUT}/old.apk')
    sh('appops', 'set', PKG, 'SYSTEM_ALERT_WINDOW', 'allow')
    sh('pm', 'grant', PKG, 'android.permission.POST_NOTIFICATIONS', check=False)
    start()
    give('four.stage-circle.mp4'); give('full.stage-tb.mp4')
    for n in ['full', 'four']:
        tap('띄우기'); time.sleep(3)
        x, y, w, h, _ = window('fancam-' + n)
        sh('input', 'swipe', str(x + w // 2), str(y + h // 2), '60', str(y + h // 2 if n == 'full' else y + h + 300), '500'); time.sleep(1)
    report('old')
    sh('am', 'force-stop', PKG)
    install()
    start()
    for n in ['full', 'four']:
        if not window('fancam-' + n): tap('띄우기'); time.sleep(3)
    r = report('new')
    print('ANGLE in use:', 'ANGLE' in r)
    sh('input', 'keyevent', 'HOME'); time.sleep(2)
    im = shot('new-home')
    for n in ['full', 'four']:
        x, y, w, h, _ = window('fancam-' + n)
        check(f'{n}: seen', red(im, x, y, w, h) > 0.9, red(im, x, y, w, h))


main(run)
