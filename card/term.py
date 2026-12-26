#!/usr/bin/env python3
# Two-screen terminal: shell on the top screen, touch keyboard on the bottom.
import fcntl, pty, re, select, signal, termios, time
from ds import *
sys.path.insert(0, D + '/lib')
import pyte

NAMES = 'black red green brown blue magenta cyan white'.split()
COLORS = dict(zip(NAMES, [(0,0,0),(205,60,60),(60,190,80),(200,160,50),(80,120,230),(190,80,190),(60,180,190),(220,220,220)]))
COLORS.update({'bright' + n: tuple(min(255, v + 60) for v in COLORS[n]) for n in NAMES})
ROWS = ['Esc Tab Ctrl Alt Home End Up Down A- A+ Quit', '` 1 2 3 4 5 6 7 8 9 0 - =', 'q w e r t y u i o p [ ] \\',
        "a s d f g h j k l ; ' Enter", 'Shift z x c v b n m , . / Bksp', 'Space ← ↓ ↑ →']
WIDE = {'Enter': 2, 'Shift': 1.6, 'Bksp': 1.6, 'Space': 6}
SEND = {'Esc': '\x1b', 'Tab': '\t', 'Home': '\x1b[1~', 'End': '\x1b[4~', 'Enter': '\r', 'Bksp': '\x7f', 'Space': ' ',
        '←': '\x1b[D', '↓': '\x1b[B', '↑': '\x1b[A', '→': '\x1b[C'}

top, bot = Panel(0, 'DSI-1'), Panel(1, 'DSI-2')
to_front(top, bot)
kb = Keyboard(bot, ROWS, WIDE); mods = kb.mods
size = 24
font, cw, ch = load(size)

pid, fd = pty.fork()
if not pid:
    for n in (signal.SIGINT, signal.SIGQUIT, signal.SIGHUP): signal.signal(n, signal.SIG_DFL)
    os.environ['TERM'] = 'linux'
    os.execvp('sh', ['sh'] + (sys.argv[1:] or [D + '/arch.sh']))
screen = pyte.HistoryScreen(80, 24, history=2000)
screen.write_process_input = lambda s: os.write(fd, s.encode())
stream = pyte.ByteStream(screen)
def resize():
    screen.resize(top.h // ch, top.w // cw); screen.dirty.update(range(screen.lines))
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack('4H', screen.lines, screen.columns, 0, 0))
resize()

def rgb(c, default):
    try: return COLORS.get(c) or tuple(bytes.fromhex(c))
    except ValueError: return default
def draw_line(y):
    line, runs = screen.buffer[y], []
    for x in range(screen.columns):
        c = line[x]; st = rgb(c.fg, FG), rgb(c.bg, BG)
        if c.reverse != (not screen.cursor.hidden and (x, y) == (screen.cursor.x, screen.cursor.y)): st = st[::-1]
        if runs and runs[-1][1] == st: runs[-1][2] += c.data
        else: runs.append([x, st, c.data])
    top.fill(0, y * ch, top.w, ch, BG)
    for i, (x, (fg, bg), s) in enumerate(runs):
        end = runs[i + 1][0] if i + 1 < len(runs) else screen.columns
        if bg != BG: top.fill(x * cw, y * ch, (end - x) * cw, ch, bg)
        if s.strip(): top.text(font, x * cw, y * ch, s.rstrip(), fg, bg)

def press(k):
    global size, font, cw, ch
    if k in ('Ctrl', 'Alt', 'Shift'): mods.symmetric_difference_update({k}); return
    if k == 'Quit': raise SystemExit
    if k in ('A-', 'A+'):
        size = max(14, min(48, size + (2 if k == 'A+' else -2))); T.TTF_CloseFont(font)
        font, cw, ch = load(size); top.fill(0, 0, top.w, top.h, BG); return resize()
    if k in ('Up', 'Down'): return screen.prev_page() if k == 'Up' else screen.next_page()
    s = SEND.get(k) or kb.label(k)
    if 'Ctrl' in mods and len(s) == 1: s = chr(ord(s.upper()) & 31)
    os.write(fd, (('\x1b' if 'Alt' in mods else '') + s).encode()); mods.clear()

if S.SDL_NumJoysticks() > 0: S.SDL_JoystickOpen(0)
HAT, PAD = {1: '↑', 2: '→', 4: '↓', 8: '←'}, {0: 'Enter', 1: 'Bksp'}
ev, get = C.create_string_buffer(64), lambda f, o: struct.unpack_from(f, ev, o)
held, again, cursor, busy = None, 0, None, False
kb.draw()
try:
    while True:
        wait, old = 0 if busy else 20, held
        while S.SDL_WaitEventTimeout(ev, wait):
            wait, t, hit = 0, get('I', 0)[0], None
            if t == 0x100: raise SystemExit
            if t == 0x200: screen.dirty.update(range(screen.lines)); old = 0  # exposed: redraw
            elif t in (0x700, 0x401):
                x, y = [v * n for v, n in zip(get('2f', 24), (bot.w, bot.h))] if t == 0x700 else get('2i', 20)
                hit = kb.at(x, y)
            elif t == 0x602: hit = HAT.get(get('B', 13)[0]); held = None
            elif t == 0x603: hit = PAD.get(get('B', 12)[0])
            elif t in (0x701, 0x402, 0x604): held = None
            if hit: press(hit); held, again, old = hit, time.time() + .4, 0
        if held in SEND and time.time() > again: press(held); again = time.time() + .05
        if held != old: kb.draw([held])
        end = time.time() + .015
        while (busy := bool(select.select([fd], [], [], 0)[0])) and time.time() < end:
            stream.feed(re.sub(rb'\x1b\[(?:[<=>][\d;]*\w|\?[\d;]*m)', b'', os.read(fd, 65536)))
        now = screen.cursor.x, screen.cursor.y, screen.cursor.hidden
        if screen.dirty or now != cursor:
            for y in screen.dirty | {now[1], cursor[1] if cursor else 0}:
                if y < screen.lines: draw_line(y)
            screen.dirty.clear(); cursor = now; top.show()
except OSError: pass  # shell closed
finally:
    try: os.killpg(pid, signal.SIGHUP)
    except OSError: pass
    S.SDL_Quit()
