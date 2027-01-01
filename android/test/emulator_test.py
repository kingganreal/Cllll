"""Puts clips in the real APK, floats them, and looks at the screen. See phone.py."""
import re, subprocess, time
from PIL import Image
from phone import *


def run():
    clip_file('one.stage-sbs.mp4', 'sbs')
    clip_file('two.stage-circle.mp4', 'circle')
    clip_file('three.stage-tb.mp4', 'tb')
    clip_file('renamed.mp4', 'circle')
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc=s=640x360:d=2', '-pix_fmt', 'yuv420p', f'{OUT}/plain.mp4'], check=True)
    install()

    start()
    check('asks for the overlay permission first', bool(find('권한 켜러 가기')))
    shot('1-start')
    sh('appops', 'set', PKG, 'SYSTEM_ALERT_WINDOW', 'allow')
    sh('input', 'keyevent', 'HOME'); time.sleep(2)
    home = shot('0-home')

    for n in ['three.stage-tb.mp4', 'two.stage-circle.mp4', 'plain.mp4', 'renamed.mp4', 'one.stage-sbs.mp4']: give(n)
    shot('2-list')
    names = [n.get('text') for n in nodes()]
    check('takes saved clips', all(x in names for x in ['one', 'two', 'three', 'renamed']), names)
    check('refuses an ordinary video', 'plain' not in names)
    check('permission card goes away', '권한 켜러 가기' not in names)

    # newest first, so the first button is "one"
    tap('띄우기')
    time.sleep(2)
    sh('input', 'keyevent', 'HOME'); time.sleep(2)
    x, y, w, h, _ = window('fancam-one')
    im = shot('3-float')
    cx, cy = x + w // 2, y + h // 2
    check('shape kept', abs(w / h - 360 / 480) < 0.01, (w, h))
    check('left red', near(im.getpixel((x + w * 3 // 10, cy)), (254, 0, 0)), im.getpixel((x + w * 3 // 10, cy)))
    check('right blue', near(im.getpixel((x + w * 7 // 10, cy)), (0, 0, 254)), im.getpixel((x + w * 7 // 10, cy)))
    corners = [(x + 8, y + 8), (x + w - 8, y + 8), (x + 8, y + h - 8), (x + w - 8, y + h - 8)]
    check('corners see-through', all(near(im.getpixel(p), home.getpixel(p), 12) for p in corners), [(im.getpixel(p), home.getpixel(p)) for p in corners])

    sh('input', 'swipe', str(cx), str(cy), str(cx - 120), str(cy - 300), '600'); time.sleep(1)
    x2, y2, w2, h2, _ = window('fancam-one')
    check('drag moves her', abs(x2 - x + 120) < 60 and abs(y2 - y + 300) < 60, (x2 - x, y2 - y))
    check('drag keeps her size', (w2, h2) == (w, h), (w2, h2))
    x, y = x2, y2

    # Two fingers, 200 px apart to 400 px apart, through a monkey script.
    mx, my = x + w // 2, y + h // 2
    with open(f'{OUT}/pinch.txt', 'w', newline='\n') as f:
        f.write('type= raw events\ncount= 1\nspeed= 1.0\nstart data >>\n'
                f'PinchZoom({mx - 100},{my},{mx - 200},{my},{mx + 100},{my},{mx + 200},{my},12)\n')
    adb('push', f'{OUT}/pinch.txt', '/sdcard/pinch.txt')
    print(sh('monkey', '-f', '/sdcard/pinch.txt', '1', check=False)[-400:])
    time.sleep(1)
    x3, y3, w3, h3, _ = window('fancam-one')
    shot('4-pinch')
    check('pinch makes her bigger', 1.5 < w3 / w < 2.3, w3 / w)
    check('pinch keeps the shape', abs(w3 / h3 - 360 / 480) < 0.01, (w3, h3))

    def menu():
        a, b, c, d, _ = window('fancam-one')
        s = Image.open(f'{OUT}/0-home.png').size
        px, py = max(5, min(s[0] - 5, a + c // 2)), max(150, min(s[1] - 150, b + d // 2))
        sh('input', 'tap', str(px), str(py)); time.sleep(1)
        return px, py

    menu()
    shot('5-menu')
    check('tap opens the menu', window('fancam-panel') is not None)
    tap('좌우 반전')
    tap('소리 켜기')
    check('sound button changes', bool(find('소리 끄기')))
    tap('속도 1배')
    check('speed changes', bool(find('속도 1.25배')))
    bars = [n for n in nodes() if (n.get('class') or '').endswith('SeekBar')]
    x0, y0, x1, y1 = map(int, re.findall(r'-?\d+', bars[0].get('bounds')))
    sh('input', 'tap', str(x0 + (x1 - x0) * 55 // 100), str((y0 + y1) // 2)); time.sleep(1)
    w4, h4 = window('fancam-one')[2:4]
    check('size slider', w4 != w3 and abs(w4 / h4 - 0.75) < 0.01, (w4, h4))
    tap('닫기')
    x, y, w, h, _ = window('fancam-one')
    sz = home.size
    if 0 <= x + w * 3 // 10 < sz[0]:
        im = shot('6-flipped')
        p = im.getpixel((x + w * 3 // 10, min(sz[1] - 1, max(0, y + h // 2))))
        check('flip swaps sides', near(p, (0, 0, 254)), p)

    # Touch pass-through, over Chrome's icon on the home screen (Settings hides floating windows).
    i = find('Chrome')
    px, py = (i[0] + i[2]) // 2, (i[1] + i[3]) // 2
    sh('input', 'swipe', str(x + w // 2), str(y + h // 2), str(px), str(py), '800'); time.sleep(1)
    sh('input', 'tap', str(px), str(py)); time.sleep(1)
    check('without it she takes the tap', window('fancam-panel') is not None)
    tap('터치 통과')
    w5 = window('fancam-one')
    check('pass-through is on', 'NOT_TOUCHABLE' in w5[4])
    top = lambda: [f for f in re.findall(r'mCurrentFocus=(.*)', sh('dumpsys', 'window')) if 'null' not in f]
    before = top()
    sh('input', 'tap', str(px), str(py)); time.sleep(4)
    shot('7-through')
    check('the tap reaches the app behind', top() != before, (before, top()))
    check('and not her menu', window('fancam-panel') is None)
    start(); time.sleep(1)
    tap('터치 통과 끄기')
    check('pass-through turns off', 'NOT_TOUCHABLE' not in window('fancam-one')[4])

    tap('내리기'); time.sleep(1)
    check('takes her down', window('fancam-one') is None)
    time.sleep(2)
    check('service ends with the last one', 'OverlayService' not in sh('dumpsys', 'activity', 'services', PKG))

    # All four at once, for the other layouts.
    for n in ['one', 'renamed', 'two', 'three']:  # top to bottom; each goes to the left edge, off the buttons
        sh('input', 'swipe', '1000', '1500', '1000', '700', '400'); time.sleep(1)  # the last row can be cut off
        tap('띄우기'); time.sleep(1)
        x, y, w, h, _ = window('fancam-' + n)
        sh('input', 'swipe', str(x + w // 2), str(y + h // 2), '20', str(y + h // 2), '500'); time.sleep(1)
    sh('input', 'keyevent', 'HOME'); time.sleep(2)
    for n in ['one', 'two', 'three', 'renamed']: check(f'{n} floats', window('fancam-' + n) is not None)
    shot('8-all')
    for n in ['one', 'three', 'renamed']:  # leave the circle alone to look at it
        start(); time.sleep(1)
        ui = nodes()  # the name in the list, not the floating window of the same name
        row = next(list(map(int, re.findall(r'-?\d+', d.get('bounds')))) for d in ui if d.get('text') == n)
        down = [d for d in ui if d.get('text') == '내리기']
        best = min(down, key=lambda d: abs(int(re.findall(r'-?\d+', d.get('bounds'))[1]) - row[1]))
        q = list(map(int, re.findall(r'-?\d+', best.get('bounds'))))
        sh('input', 'tap', str((q[0] + q[2]) // 2), str((q[1] + q[3]) // 2)); time.sleep(1)
    sh('input', 'keyevent', 'HOME'); time.sleep(2)
    c = window('fancam-two')
    if c:
        im = shot('9-circle')
        x, y, w, h, _ = c
        cor = [(x + w - 4, y + 4), (x + w - 4, y + h - 4)]  # the left ones are off the screen
        check('circle: square window', w == h, (w, h))
        check('circle: picture', near(im.getpixel((x + w * 7 // 10, y + h // 2)), (0, 0, 254)))
        check('circle: round', all(near(im.getpixel(p), home.getpixel(p), 12) for p in cor), [(im.getpixel(p), home.getpixel(p)) for p in cor])
    sh('input', 'keyevent', 'SLEEP'); time.sleep(2); sh('input', 'keyevent', 'WAKEUP'); sh('wm', 'dismiss-keyguard'); time.sleep(2)
    check('still there after the screen was off', window('fancam-two') is not None)


main(run)
