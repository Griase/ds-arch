#!/usr/bin/env python3
# Shared by term.py and desk.py: both screens, drawing and the touch keyboard.
import ctypes as C, os, struct, sys
D = os.path.dirname(os.path.abspath(__file__))

S, T, P = C.CDLL('libSDL2-2.0.so.0'), C.CDLL('libSDL2_ttf-2.0.so.0'), C.c_void_p
class Rect(C.Structure): _fields_ = [(n, C.c_int) for n in 'xywh']
class Color(C.Structure): _fields_ = [(n, C.c_uint8) for n in 'rgba']
for f in ('SDL_CreateWindow', 'SDL_CreateRenderer', 'SDL_CreateTexture', 'SDL_CreateRGBSurfaceWithFormatFrom'): getattr(S, f).restype = P
S.SDL_GetDisplayName.restype = S.SDL_GetError.restype = C.c_char_p
S.SDL_UpdateTexture.argtypes = [P, P, P, C.c_int]
S.SDL_FillRect.argtypes = [P, C.POINTER(Rect), C.c_uint32]
S.SDL_UpperBlit.argtypes = [P, P, P, C.POINTER(Rect)]
S.SDL_FreeSurface.argtypes = [P]
T.TTF_OpenFont.restype = T.TTF_RenderUTF8_Shaded.restype = P
T.TTF_RenderUTF8_Shaded.argtypes = [P, C.c_char_p, Color, Color]
T.TTF_SizeUTF8.argtypes = [P, C.c_char_p, P, P]
T.TTF_CloseFont.argtypes = T.TTF_FontHeight.argtypes = [P]

FG, BG, KEY, HOT = (220, 220, 220), (12, 12, 16), (48, 50, 60), (60, 110, 200)
osd = [0.0, '', 0.0]  # when, label, 0-1: the volume/brightness bar that pops up for 2 seconds
SHIFT = dict(zip("`1234567890-=[]\\;',./", '~!@#$%^&*()_+{}|:"<>?'))

def check(ok):
    if not ok: sys.exit('SDL: ' + S.SDL_GetError().decode())
check(S.SDL_Init(0x4220) == 0 and T.TTF_Init() == 0)  # video, joystick, events
S.SDL_ShowCursor(0)
names = {(S.SDL_GetDisplayName(i) or b'').decode().split(' ')[0]: i for i in range(S.SDL_GetNumVideoDisplays())}
print('displays', names, flush=True)

class Panel:
    def __init__(self, i, name, size=None):
        i, r, fmt = names.get(name, i), Rect(), 0x16161804  # XRGB8888
        check(S.SDL_GetDisplayBounds(i, C.byref(r)) == 0)
        self.w, self.h, self.pos = r.w, r.h, 0x2FFF0000 | i
        self.win = win = P(S.SDL_CreateWindow(b'Arch ' + name.encode(), self.pos, self.pos, r.w, r.h, 0x1001)); check(win)
        self.r = P(S.SDL_CreateRenderer(win, -1, 0)); check(self.r)
        tw, th = size or (r.w, r.h); self.pitch = tw * 4
        self.t = P(S.SDL_CreateTexture(self.r, fmt, 1, tw, th)); check(self.t)
        self.px = C.create_string_buffer(max(r.w * r.h, tw * th) * 4)
        self.s = P(S.SDL_CreateRGBSurfaceWithFormatFrom(self.px, r.w, r.h, 32, r.w * 4, fmt)); check(self.s)
        self.fill(0, 0, r.w, r.h, BG)
        # volume/brightness bar on the main (top) screen: its own small picture drawn over the screen
        self.bar, self.bw, self.bh, self.bfont = name == 'DSI-1', 460, 96, None
        if self.bar:
            self.bbuf = C.create_string_buffer(self.bw * self.bh * 4)
            self.bsurf = P(S.SDL_CreateRGBSurfaceWithFormatFrom(self.bbuf, self.bw, self.bh, 32, self.bw * 4, 0x16362004)); check(self.bsurf)
            self.btex = P(S.SDL_CreateTexture(self.r, 0x16362004, 1, self.bw, self.bh)); check(self.btex)
            S.SDL_SetTextureBlendMode(self.btex, 1)
    def fill(self, x, y, w, h, c): S.SDL_FillRect(self.s, Rect(x, y, w, h), 0xFF000000 | c[0] << 16 | c[1] << 8 | c[2])
    def text(self, font, x, y, s, fg, bg):
        t = T.TTF_RenderUTF8_Shaded(font, s.encode(), Color(*fg, 255), Color(*bg, 255))
        if t: S.SDL_UpperBlit(t, None, self.s, Rect(x, y)); S.SDL_FreeSurface(t)
    def draw_bar(self):
        if not self.bfont: self.bfont = load(30)[0]
        box = lambda x, y, w, h, c: S.SDL_FillRect(self.bsurf, Rect(x, y, w, h), 0xFF000000 | c[0] << 16 | c[1] << 8 | c[2])
        c = (22, 24, 34); box(0, 0, self.bw, self.bh, c); box(0, self.bh - 4, self.bw, 4, HOT)
        t = T.TTF_RenderUTF8_Shaded(self.bfont, f'{osd[1]}  {round(osd[2] * 100)}%'.encode(), Color(*FG, 255), Color(*c, 255))
        if t: S.SDL_UpperBlit(t, None, self.bsurf, Rect(24, 12)); S.SDL_FreeSurface(t)
        box(24, 56, self.bw - 48, 18, KEY); box(24, 56, int((self.bw - 48) * osd[2]), 18, HOT)
        S.SDL_UpdateTexture(self.btex, None, self.bbuf, self.bw * 4)
        S.SDL_RenderCopy(self.r, self.btex, None, C.byref(Rect(self.w - self.bw - 24, 24, self.bw, self.bh)))
    def show(self):
        S.SDL_UpdateTexture(self.t, None, self.px, self.pitch); S.SDL_RenderCopy(self.r, self.t, None, None)
        if self.bar and time.time() - osd[0] <= 2: self.draw_bar()
        S.SDL_RenderPresent(self.r)

def to_front(top, bot):
    # Opening one window can push the other behind the menu: re-enter fullscreen so both end up in front
    for again in (True, False):
        for _ in range(8): S.SDL_PumpEvents(); top.show(); bot.show(); S.SDL_Delay(16)
        for p in (top, bot) if again else ():
            S.SDL_SetWindowFullscreen(p.win, 0); S.SDL_SetWindowPosition(p.win, p.pos, p.pos); S.SDL_SetWindowFullscreen(p.win, 0x1001)

def load(size):
    f, w = P(T.TTF_OpenFont((D + '/font.ttf').encode(), size)), C.c_int(); check(f)
    T.TTF_SizeUTF8(f, b'M' * 100, C.byref(w), None)
    return f, w.value // 100, T.TTF_FontHeight(f)

class Keyboard:
    def __init__(self, p, rows, wide, y=0):
        self.p, self.keys, self.mods, (self.font, self.cw, self.ch) = p, [], set(), load(26 if y else 30)
        h = (p.h - y) // len(rows)
        for r, row in enumerate(rows):
            row = row.split(); unit, x = p.w / sum(wide.get(k, 1) for k in row), 0
            for k in row:
                w = unit * wide.get(k, 1); self.keys.append((k, int(x), y + r * h, int(w), h)); x += w
    def label(self, k): return SHIFT.get(k, k.upper() if len(k) == 1 else k) if 'Shift' in self.mods else k
    def at(self, x, y): return next((k for k, a, b, w, h in self.keys if a <= x < a + w and b <= y < b + h), None)
    def draw(self, down=()):
        for k, x, y, w, h in self.keys:
            c, s = HOT if k in down or k in self.mods else KEY, self.label(k)
            self.p.fill(x, y, w, h, BG); self.p.fill(x + 3, y + 3, w - 6, h - 6, c)
            self.p.text(self.font, x + (w - self.cw * len(s)) // 2, y + (h - self.ch) // 2, s, FG, c)
        osd_draw(self.p, self.font, self.cw, self.ch); self.p.show()

def osd_draw(p, font, cw, ch):
    if time.time() - osd[0] > 2: return
    c, h = (22, 24, 34), 96
    p.fill(0, 0, p.w, h, c); p.fill(0, h - 4, p.w, 4, HOT)
    s = f'{osd[1]}' + (f'  {round(osd[2] * 100)}%' if osd[2] >= 0 else ''); p.text(font, 28, 12, s, FG, c)
    if osd[2] >= 0: p.fill(28, 56, p.w - 56, 18, KEY); p.fill(28, 56, int((p.w - 56) * osd[2]), 18, HOT)

# Direct input: the power button (or Start+Select) always closes the app, and if the
# compositor passes on no touches, read the touchscreen ourselves and feed them to SDL.
import fcntl, glob, select, subprocess, threading, time
OURS = 0x4453

def osd_set(label, frac):
    osd[:] = [time.time(), label, frac if frac < 0 else min(1, frac)]; _push(0x200)   # frac below 0: text only, no bar
    threading.Timer(2.1, lambda: _push(0x200)).start()  # redraw once more so the bar goes away
def _run(*a): subprocess.run(a, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
def volume(step):  # DS speaker volume, 0-100 in steps of 5 (the menu is not running, so nothing else handles the buttons)
    def go():
        try:
            out = subprocess.run(['pactl', 'get-sink-volume', '@DEFAULT_SINK@'], capture_output=True, text=True, timeout=5).stdout
            now = int(out.split('%')[0].split()[-1])
            new = max(0, min(100, now // 5 * 5 + step)); _run('pactl', 'set-sink-volume', '@DEFAULT_SINK@', f'{new}%'); osd_set('Volume', new / 100)
        except Exception as e: print('volume:', e, flush=True)
    threading.Thread(target=go, daemon=True).start()
def brightness(step):  # both screens, 5 (very dim) to 255
    for b in ('backlight', 'backlight1'):
        try:
            f = f'/sys/class/backlight/{b}/brightness'; now = int(open(f).read())
            new = round(now * 1.35) if step > 0 else round(now / 1.35)
            new = max(5, min(255, new)); open(f, 'w').write(str(new))
        except OSError as e: print('brightness:', e, flush=True)
    osd_set('Brightness', new / 255)
DEBUG, dropped = os.path.exists(D + '/debug'), [0]  # touch the file "debug" next to ds.py to log presses and dropped touches
@C.CFUNCTYPE(C.c_int, P, P)
def _only_ours(_, e):
    # Touches come from our own reader of the touchscreen below. The DS's compositor (weston) sends a second copy
    # of every touch to SDL; letting both through made every key arrive twice, so its copy is dropped here.
    if C.cast(e, C.POINTER(C.c_uint32))[0] in (0x700, 0x701, 0x702) and C.cast(e + 8, C.POINTER(C.c_int64))[0] != OURS:
        dropped[0] += 1
        if DEBUG and dropped[0] % 10 == 1: print('dropped weston touches:', dropped[0], flush=True)
        return 0
    return 1
S.SDL_SetEventFilter(_only_ours, None)
def _push(kind, who=0, *xy):
    S.SDL_PushEvent(C.create_string_buffer(struct.pack('IIqqffffI', kind, 0, OURS, who, *(xy or (0, 0, 0, 0)), 0), 64))
def _absinfo(f, code):
    b = bytearray(24); fcntl.ioctl(f, 0x80184540 + code, b); return struct.unpack('6i', b)[1:3]
def _input():
    files, rng = {}, None
    for n in sorted(glob.glob(os.environ.get('DS_INPUT', '/dev/input/event*'))):
        try: f = open(n, 'rb', buffering=0)
        except OSError: continue
        files[f] = False
        try:
            (x0, x1), (y0, y1) = _absinfo(f, 0x35), _absinfo(f, 0x36)
            if x1 > x0 and y1 > y0: files[f], rng = True, (x0, x1 - x0, y0, y1 - y0); print('touchscreen', n, rng, flush=True)
        except OSError:
            if 'DS_INPUT' in os.environ: files[f], rng = True, (0, 1024, 0, 768)
    keys, slots, slot, frame, cur, old = set(), {}, 0, [], {}, {}
    while True:
        for f in select.select(list(files), [], [])[0]:
            try: data = f.read(24 * 64)
            except OSError: files.pop(f); continue
            if not data: files.pop(f); continue
            for i in range(0, len(data) - 23, 24):
                t, code, v = struct.unpack_from('HHi', data, i + 16)
                if t == 1:
                    (keys.add if v else keys.discard)(code)
                    if v and code in (114, 115): volume(5 if code == 115 else -5)
                    if (code == 116 and v == 1) or {310, 311} <= keys:   # power button, or Select + Start
                        print('quit button', flush=True); _push(0x100); time.sleep(3); os._exit(0)
                    if files[f] and code == 0x14a and not v: cur.clear(); [p.pop(0x39, 0) for p in slots.values()]
                if not files[f]: continue
                if t == 3:
                    if code == 0x2f: slot = v
                    elif code == 0x39 and v < 0: slots.get(slot, {}).pop(0x39, 0)  # position stays: unchanged values are not sent again
                    elif code in (0x35, 0x36, 0x39): cur[code] = slots.setdefault(slot, {})[code] = v
                elif t == 0 and code == 2: frame.append(dict(cur)); cur.clear()  # one finger, no slots
                elif t == 0 and code == 0:
                    if frame: slots = {p.setdefault(0x39, n): p for n, p in enumerate(frame) if 0x35 in p}; frame = []; slot = 0
                    new = {k: ((p[0x35] - rng[0]) / rng[1], (p[0x36] - rng[2]) / rng[3]) for k, p in slots.items() if {0x35, 0x36, 0x39} <= p.keys()}
                    cur.clear()
                    for k in old.keys() - new.keys(): _push(0x701, k, *old[k], 0, 0)
                    for k, (x, y) in new.items():
                        if k not in old: _push(0x700, k, x, y, 0, 0)
                        elif old[k] != (x, y): _push(0x702, k, x, y, x - old[k][0], y - old[k][1])
                    old = new
threading.Thread(target=_input, daemon=True).start()
