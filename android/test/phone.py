"""What the emulator tests share: taps, screenshots, windows, made-up clips.

python android/test/<test>.py app.apk outdir      (needs adb, ffmpeg, Pillow; API 31+)
"""
import os, re, subprocess, sys, time
import xml.etree.ElementTree as ET
from PIL import Image

APK, OUT = sys.argv[1], sys.argv[2]
CLASS = 'io.github.kingganreal.fancamstage'
PKG = CLASS + ('.debug' if 'debug' in APK else '')
os.makedirs(OUT, exist_ok=True)
failed = []


def sh(*a, check=True):
    r = subprocess.run(['adb', 'shell', *a], capture_output=True, text=True, encoding='utf-8', errors='replace')
    if check and r.returncode:
        raise RuntimeError(f'{a}: {r.stdout}{r.stderr}')
    return r.stdout


def adb(*a): subprocess.run(['adb', *a], check=True)


def check(name, ok, detail=''):
    print(('PASS ' if ok else 'FAIL ') + name, detail, flush=True)
    if not ok: failed.append(name)


def shot(name):
    p = f'{OUT}/{name}.png'
    with open(p, 'wb') as f: subprocess.run(['adb', 'exec-out', 'screencap', '-p'], stdout=f, check=True)
    return Image.open(p).convert('RGB')


def nodes():
    for _ in range(5):
        sh('uiautomator', 'dump', '--windows', '/sdcard/ui.xml', check=False)
        try:
            root = ET.fromstring(sh('cat', '/sdcard/ui.xml'))
            return list(root.iter('node'))
        except (ET.ParseError, RuntimeError): time.sleep(1)
    return []


def find(text, wait=12):
    end = time.time() + wait
    while time.time() < end:
        said = lambda n: (n.get('text') or '', n.get('content-desc') or '')
        ui = nodes()
        for n in [n for n in ui if text in said(n)] + [n for n in ui if any(text in t for t in said(n))]:  # the exact words first
            x0, y0, x1, y1 = map(int, re.findall(r'-?\d+', n.get('bounds')))
            return x0, y0, x1, y1
        time.sleep(0.5)
    shot('missing')
    raise RuntimeError(f'not on screen: {text}')


def tap(text):
    b = find(text)
    sh('input', 'tap', str((b[0] + b[2]) // 2), str((b[1] + b[3]) // 2))
    time.sleep(1)


def window(name):
    """(x, y, w, h, flags+alpha line) of a window, or None."""
    d = sh('dumpsys', 'window', 'windows')
    for part in re.split(r'\n  Window #', d):
        if name not in part.split('\n')[0]: continue
        f = re.search(r'\bm?[fF]rame=\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]', part)
        x0, y0, x1, y1 = map(int, f.groups())
        return x0, y0, x1 - x0, y1 - y0, part
    return None


def near(p, c, tol=45): return all(abs(a - b) <= tol for a, b in zip(p, c))


def clip_file(name, kind):
    """Left half red, right half blue, white on the shown part: a disc for sbs/tb."""
    w, h = 360, 480
    if kind == 'circle': w = h = 480
    col = f"color=red:s={w}x{h}:r=30:d=4,drawbox=x=iw/2:w=iw/2:h=ih:color=blue:t=fill,format=yuv420p"
    disc = f"color=black:s={w}x{h}:r=30:d=4,format=gray,geq=lum='if(lt(hypot(X-W/2,Y-H/2),150),255,0)',format=yuv420p"
    strip = "color=white:s=480x16:r=30:d=4,format=yuv420p"
    other, stack = {'sbs': (disc, 'hstack'), 'tb': (disc, 'vstack'), 'circle': (strip, 'vstack')}[kind]
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i', col, '-f', 'lavfi', '-i', other,
                    '-f', 'lavfi', '-i', 'sine=440:d=4', '-filter_complex', f'[0][1]{stack}[v]', '-map', '[v]', '-map', '2:a',
                    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', f'{OUT}/{name}'], check=True)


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


def give(name):
    """Hand the file to the app the way a file manager does."""
    adb('push', f'{OUT}/{name}', f'/sdcard/Movies/{name}')
    sh('content', 'call', '--uri', 'content://media', '--method', 'scan_file', '--arg', f'/sdcard/Movies/{name}', check=False)
    for _ in range(10):
        m = re.findall(r'_id=(\d+), _display_name=(\S+)', sh('content', 'query', '--uri', 'content://media/external/video/media', '--projection', '_id:_display_name'))
        i = [a for a, b in m if b == name]
        if i: break
        time.sleep(1)
    sh('am', 'start', '-W', '-a', 'android.intent.action.VIEW', '-d', f'content://media/external/video/media/{i[0]}', '-t', 'video/mp4',
       '--grant-read-uri-permission', '-n', f'{PKG}/{CLASS}.MainActivity')
    time.sleep(3)


def start():
    sh('am', 'start', '-W', '-n', f'{PKG}/{CLASS}.MainActivity')


def install():
    sh('settings', 'put', 'system', 'screen_off_timeout', '1800000')
    sh('settings', 'put', 'global', 'hide_error_dialogs', '1')  # the emulator's own launcher can hang while it boots
    adb('install', '-r', APK)
    sh('pm', 'grant', PKG, 'android.permission.POST_NOTIFICATIONS', check=False)


def main(run):
    adb('logcat', '-c')
    try:
        run()
    except Exception as e:
        shot('error')
        check('ran to the end', False, repr(e))
    log = subprocess.run(['adb', 'logcat', '-d'], capture_output=True, text=True, encoding='utf-8', errors='replace').stdout
    open(f'{OUT}/logcat.txt', 'w', encoding='utf-8').write(log)
    crash = [l for l in log.splitlines() if 'FATAL EXCEPTION' in l or ' E FancamStage' in l]
    check('no crashes', not crash, crash[:5])
    print('\n'.join(l for l in log.splitlines() if 'AndroidRuntime' in l or 'FancamStage' in l)[:4000])
    sys.exit(1 if failed else 0)
