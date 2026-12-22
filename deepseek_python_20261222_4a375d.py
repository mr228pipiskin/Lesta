#!/usr/bin/env python3
import os
import sys
import time
import subprocess
from Xlib import X, display, XK, error
from Xlib.ext import shape
from PIL import Image

# Проверка, что сессия X11, а не Wayland
if os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland":
    print("ОШИБКА: у вас Wayland. Нужен сеанс X11.")
    sys.exit(1)

d = display.Display()
s = d.screen()
root = s.root
w, h = s.width_in_pixels, s.height_in_pixels
depth = s.root_depth

if not d.has_extension("SHAPE"):
    print("ОШИБКА: расширение XShape не поддерживается.")
    sys.exit(1)

img = None

# Если передан путь к готовому PNG/JPG — используем его
if len(sys.argv) > 1 and os.path.exists(sys.argv[1]):
    print(f"Загрузка готового изображения: {sys.argv[1]}")
    img = Image.open(sys.argv[1]).convert("RGB").resize((w, h))
else:
    print("Через 5 секунд экран будет заморожен.")
    print("Успейте открыть нужное окно (например, пустой рабочий стол)...")
    time.sleep(5)

    # Пытаемся снять экран средствами Xlib
    try:
        raw = root.get_image(0, 0, w, h, X.ZPixmap, 0xffffffff)
        if len(raw.data) == w * h * 4:
            img = Image.frombytes("RGB", (w, h), raw.data, "raw", "BGRX")
        elif len(raw.data) == w * h * 3:
            img = Image.frombytes("RGB", (w, h), raw.data, "raw", "BGR")
    except Exception as e:
        print("Не удалось сделать снимок через Xlib:", e)

    # Запасной вариант — через spectacle (KDE)
    if img is None:
        try:
            subprocess.run(
                ["spectacle", "-b", "-n", "-f", "-o", "/tmp/freeze_shot.png"],
                check=True
            )
            img = Image.open("/tmp/freeze_shot.png").convert("RGB").resize((w, h))
        except Exception as e:
            print("Не удалось сделать скриншот автоматически:", e)
            sys.exit(1)

# Создаём полноэкранное окно поверх всех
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

# Делаем окно прозрачным для ввода (клики и клавиши проходят сквозь него)
try:
    win.shape_rectangles(shape.SO.Set, shape.SK.Input, X.Unsorted, 0, 0, [])
except Exception as e:
    print("Предупреждение: не удалось включить прозрачность ввода:", e)

# Рисуем картинку частями, чтобы не превысить лимит длины запроса X11 (ushort)
data = img.tobytes("raw", "BGRX")
row_size = w * 4
# Безопасный лимит на один запрос — около 200 КБ
max_rows = max(1, 200000 // row_size)

gc = win.create_gc()
for y in range(0, h, max_rows):
    chunk_h = min(max_rows, h - y)
    chunk_data = data[y * row_size : (y + chunk_h) * row_size]
    win.put_image(gc, 0, y, w, chunk_h, X.ZPixmap, depth, 0, chunk_data)
gc.free()
d.sync()

# Перехват F12 для выхода
keycode = d.keysym_to_keycode(XK.XK_F12)
try:
    root.grab_key(keycode, X.AnyModifier, False, X.GrabModeAsync, X.GrabModeAsync)
    d.sync()
except Exception as e:
    print("Предупреждение: F12 не перехвачена:", e)

print("=========================================")
print("Экран заморожен. Можно работать под картинкой.")
print("Для выхода нажмите F12 (или Ctrl+C в терминале).")
print("=========================================")

try:
    while True:
        while d.pending_events():
            ev = d.next_event()
            if ev.type == X.KeyPress and ev.detail == keycode:
                raise KeyboardInterrupt
        # Периодически возвращаем окно наверх
        win.configure(stack_mode=X.Above)
        d.sync()
        time.sleep(0.1)
except KeyboardInterrupt:
    pass
finally:
    try:
        root.ungrab_key(keycode, X.AnyModifier)
    except Exception:
        pass
    win.destroy()
    d.close()
    print("\nОверлей снят.")