#!/usr/bin/env python3
import os, sys, time, subprocess
from Xlib import X, display, XK, error
from Xlib.ext import shape
from PIL import Image

# Проверка X11
if os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland":
    print("ОШИБКА: у вас Wayland. Нужен сеанс X11.")
    sys.exit(1)

d = display.Display()
s = d.screen()
root = s.root
w, h = s.width_in_pixels, s.height_in_pixels
depth = s.root_depth

print("Через 5 секунд экран будет заморожен.")
print("Успейте открыть нужное окно (например, пустой рабочий стол)...")
time.sleep(5)

img = None

# Пробуем сделать снимок через Xlib
try:
    raw = root.get_image(0, 0, w, h, X.ZPixmap, 0xffffffff)
    if len(raw.data) == w * h * 4:
        img = Image.frombytes("RGB", (w, h), raw.data, "raw", "BGRX")
    elif len(raw.data) == w * h * 3:
        img = Image.frombytes("RGB", (w, h), raw.data, "raw", "BGR")
except Exception as e:
    print("Xlib get_image не сработал:", e)

# Если Xlib не смог — пробуем spectacle (KDE)
if img is None:
    try:
        subprocess.run(["spectacle", "-b", "-n", "-f", "-o", "/tmp/freeze_shot.png"], check=True)
        img = Image.open("/tmp/freeze_shot.png").convert("RGB").resize((w, h))
    except Exception as e:
        print("Не удалось сделать скриншот автоматически:", e)
        sys.exit(1)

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

# Прозрачность для ввода (клики и клавиатура идут под картинку)
win.shape_rectangles(shape.SO.SET, shape.SK.INPUT, X.Unsorted, 0, 0, [])

# Рисуем картинку
data = img.tobytes("raw", "BGRX")
gc = win.create_gc()
win.put_image(gc, 0, 0, w, h, X.ZPixmap, depth, data, 0)
gc.free()
d.sync()

# Выход по F12
keycode = d.keysym_to_keycode(XK.XK_F12)
try:
    root.grab_key(keycode, X.AnyModifier, False, X.GrabModeAsync, X.GrabModeAsync)
    d.sync()
except Exception as e:
    print("F12 не перехвачена:", e)

print("ГОТОВО! Экран заморожен. Работайте под картинкой.")
print("Чтобы снять заморозку — нажмите F12.")

try:
    while True:
        while d.pending_events():
            ev = d.next_event()
            if ev.type == X.KeyPress and ev.detail == keycode:
                raise KeyboardInterrupt
        win.configure(stack_mode=X.Above)
        d.sync()
        time.sleep(0.05)
except KeyboardInterrupt:
    pass
finally:
    try:
        root.ungrab_key(keycode, X.AnyModifier)
    except Exception:
        pass
    win.destroy()
    d.close()
    print("Оверлей снят.")