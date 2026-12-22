cat << 'EOF' > ~/freeze.py
#!/usr/bin/env python3
import sys, time
from Xlib import X, display, XK, error
from Xlib.ext import shape
from PIL import Image

d = display.Display()
s = d.screen()
root = s.root
w, h = s.width_in_pixels, s.height_in_pixels
depth = s.root_depth

if not d.has_extension('SHAPE'):
    print("Ошибка: XShape не поддерживается.")
    sys.exit(1)

if len(sys.argv) > 1:
    img = Image.open(sys.argv[1]).convert("RGB").resize((w, h))
else:
    print("Через 5 секунд будет сделан снимок экрана.")
    print("Сверните терминал (Super+D) или откройте нужный экран...")
    time.sleep(5)
    raw = root.get_image(0, 0, w, h, X.ZPixmap, 0xffffffff)
    img = Image.frombytes("RGB", (w, h), raw.data, "raw", "BGRX")

win = root.create_window(
    0, 0, w, h, 0, depth,
    X.InputOutput, X.CopyFromParent,
    background_pixel=s.black_pixel,
    override_redirect=True,
    event_mask=X.ExposureMask
)
win.set_wm_name("FreezeOverlay")
win.map()
d.sync()

win.shape_rectangles(shape.SO.SET, shape.SK.INPUT, X.YXBanded, 0, 0, [])

data = img.tobytes("raw", "BGRX")
gc = win.create_gc()
win.put_image(gc, 0, 0, w, h, X.ZPixmap, depth, data, 0)
gc.free()
d.sync()

keycode = d.keysym_to_keycode(XK.XK_F12)
try:
    for extra in (0, X.LockMask, X.Mod2Mask, X.LockMask | X.Mod2Mask):
        root.grab_key(keycode, extra, False, X.GrabModeAsync, X.GrabModeAsync)
    d.sync()
except error.BadAccess:
    pass

print("Оверлей включён. Нажмите F12, чтобы выйти.")
try:
    while True:
        ev = d.next_event()
        if ev.type == X.KeyPress and ev.detail == keycode:
            break
except KeyboardInterrupt:
    pass
finally:
    win.destroy()
    d.close()
EOF