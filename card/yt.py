#!/usr/bin/env python3
# YouTube for the DS: video on the top screen, search, results and controls on the bottom.
import json, mmap, queue, select, socket, ssl, subprocess, textwrap, threading, time, urllib.request, zlib
from ds import *

SHM, THUMB = sys.argv[1], os.environ.get('YT_THUMB', 'https://i.ytimg.com/vi/%s/mqdefault.jpg')
RED, DIM, CARD, PICK = (230, 50, 50), (140, 145, 160), (26, 28, 36), (50, 34, 40)
I = C.CDLL('libSDL2_image-2.0.so.0')
S.SDL_RWFromConstMem.restype = I.IMG_Load_RW.restype = P
S.SDL_RWFromConstMem.argtypes, I.IMG_Load_RW.argtypes = [C.c_char_p, C.c_int], [P, C.c_int]
S.SDL_UpperBlitScaled.argtypes = [P, P, P, C.POINTER(Rect)]
T.TTF_GlyphIsProvided.argtypes = [P, C.c_uint16]

def wait_for(ok):
    for _ in range(300):
        try:
            if r := ok(): return r
        except OSError: pass
        time.sleep(.1)
    sys.exit('video player did not start')
# mpv draws into a hidden 640x480 screen whose picture is a file in RAM: show that file on the top screen
fb = SHM + '/Xvfb_screen0'
wait_for(lambda: os.path.getsize(fb) > 3232)
f = open(fb, 'r+b'); mm = mmap.mmap(f.fileno(), 0); head = struct.unpack('>25I', mm[:100]); off = head[0] + head[19] * 12
view = memoryview(mm)[off:]
def connect(): s = socket.socket(socket.AF_UNIX); s.connect(SHM + '/mpv'); return s
mpv = wait_for(connect)
def tell(**c): mpv.sendall(json.dumps({'command': c} if 'name' in c else c).encode() + b'\n')
def cmd(*a): tell(command=a)
for n in ('time-pos', 'duration', 'pause'): cmd('observe_property', 1, n)
helper = subprocess.Popen(sys.argv[2:], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)

top, bot = Panel(0, 'DSI-1', (head[4], head[5])), Panel(1, 'DSI-2')
S.SDL_SetTextureScaleMode(top.t, 1); top.px = C.byref(C.c_char.from_buffer(mm, off))
to_front(top, bot)
big, small = load(30), load(22)
typing = Keyboard(bot, ['1 2 3 4 5 6 7 8 9 0 Bksp', 'q w e r t y u i o p', "a s d f g h j k l '", 'z x c v b n m , . -', 'Quit Clear Space Search'],
                  {'Bksp': 1.5, 'Space': 3, 'Search': 2}, 150)
listing = Keyboard(bot, ['Search Prev Next Player Quit'], {}, 680)
player = Keyboard(bot, ['-10s Pause +10s', 'Vol- Vol+ Results Quit'], {}, 340)
kb, query, results, page, now, state, note, held = typing, '', [], 0, None, {}, '', None
thumbs, todo, got = {}, queue.Queue(), queue.Queue()

def fetch():
    try: ctx = ssl.create_default_context(cafile=os.environ.get('YT_CA'))
    except OSError: ctx = None
    while True:
        v = todo.get()
        try: got.put((v, urllib.request.urlopen(THUMB % v, timeout=10, **({'context': ctx} if ctx else {})).read()))
        except Exception as e: print('thumb', v, e, flush=True)
threading.Thread(target=fetch, daemon=True).start()

def clock(s): s = int(s or 0); return f'{s // 3600}:{s // 60 % 60:02}:{s % 60:02}' if s >= 3600 else f'{s // 60}:{s % 60:02}'
def write(f, x, y, s, fg, bg, lines=1, w=None):
    s = ''.join(c for c in s or '' if ord(c) < 65536 and T.TTF_GlyphIsProvided(f[0], ord(c)))
    for i, l in enumerate(textwrap.wrap(s, ((w or bot.w - x) - 10) // f[1])[:lines]): bot.text(f[0], x, y + i * f[2], l, fg, bg)
def draw():
    bot.fill(0, 0, bot.w, bot.h, BG)
    if kb is typing:
        bot.fill(12, 20, bot.w - 24, 70, CARD); s = query[-50:]
        write(big, 28, 36, s or 'Search YouTube', FG if s else DIM, CARD); bot.fill(28 + len(s) * big[1], 34, 3, 42, RED)
        write(small, 28, 104, note, DIM, BG)
    elif kb is listing:
        if note: write(small, 28, 30, note, DIM, BG, 4)
        for i, v in enumerate(results[page * 5:page * 5 + 5]):
            y = i * 134; bg = PICK if v is now else CARD; bot.fill(6, y + 4, bot.w - 12, 128, bg)
            t = thumbs.get(v['id'])
            if t: S.SDL_UpperBlitScaled(t, None, bot.s, Rect(12, y + 8, 213, 120))
            else: bot.fill(12, y + 8, 213, 120, KEY)
            write(small, 240, y + 12, v['title'], FG, bg, 2)
            views = f"{v['view_count']:,} views" if v.get('view_count') else ''
            info = '   '.join(x for x in ('LIVE' if v.get('live_status') == 'is_live' else clock(v['duration']), v.get('channel'), views) if x)
            write(small, 240, y + 90, info, DIM, bg)
    else:
        write(big, 28, 24, now['title'], FG, BG, 3); write(small, 28, 150, now.get('channel'), DIM, BG)
        pos, total = state.get('time-pos') or 0, state.get('duration') or 0
        write(small, 28, 200, note or f'{clock(pos)} / {clock(total)}', RED if note else FG, BG)
        bot.fill(28, 256, bot.w - 56, 16, KEY)
        if total: bot.fill(28, 256, int((bot.w - 56) * min(1, pos / total)), 16, RED)
    if kb is player: kb.keys = [(('Play' if state.get('pause') else 'Pause') if k in ('Play', 'Pause') else k, *r) for k, *r in kb.keys]
    kb.draw([held])
def show(k, n=''):
    global kb, note
    kb, note = k, n
    if k is listing:
        for v in results[page * 5:page * 5 + 5]:
            if thumbs.setdefault(v['id'], 0) == 0: thumbs[v['id']] = None; todo.put(v['id'])
def ask(op, arg): helper.stdin.write(f'{op} {arg}\n')
def play(v):
    global now
    now = v; state.clear(); cmd('stop'); cmd('show-text', 'Loading...', 60000); ask('get', v['id']); show(player, 'Loading...')
def press(k):
    global query, page, results
    if k == 'Quit': raise SystemExit
    if kb is typing:
        if k == 'Search':
            if query.strip(): results, page = [], 0; ask('search', query.strip()); show(listing, 'Searching...')
            elif results: show(listing)
        elif k == 'Clear': query = ''
        else: query = query[:-1] if k == 'Bksp' else query + (' ' if k == 'Space' else k)
    elif k == 'Search': show(typing)
    elif k in ('Prev', 'Next'):
        page = max(0, min((len(results) - 1) // 5, page + (1 if k == 'Next' else -1))); show(listing, note)
    elif k == 'Player' and now: show(player, note)
    elif k == 'Results': show(listing)
    elif k in ('Pause', 'Play'): cmd('cycle', 'pause')
    elif k in ('-10s', '+10s'): cmd('seek', int(k[:-1]))
    elif k in ('Vol-', 'Vol+'): volume(5 if k == 'Vol+' else -5)
def touch(x, y):
    global held
    held = kb.at(x, y)
    if held: press(held)
    elif kb is listing and y < 670 and page * 5 + int(y // 134) < len(results): play(results[page * 5 + int(y // 134)])
    elif kb is player and 230 < y < 310 and state.get('duration'):
        cmd('seek', max(0, min(100, (x - 28) / (bot.w - 56) * 100)), 'absolute-percent')

def on_helper(line):
    global results, note
    op, out = json.loads(line)
    if op == 'search':
        results = [v for v in out if v['id']]; thumbs.clear(); show(listing, '' if results else 'Nothing found')
    elif op == 'get' and now and out['id'] == now['id']:
        note = ''; cmd('show-text', ' ', 1)
        tell(command={'name': 'loadfile', 'url': out['urls'][0], 'options': {'audio-file': out['urls'][1]} if len(out['urls']) > 1 else {}})
        cmd('set_property', 'pause', False)
    elif op == 'error': note = out; print('error', out, flush=True); cmd('show-text', 'Error', 3000)
def on_mpv(m):
    global note
    if m.get('event') == 'property-change': state[m['name']] = m.get('data')
    elif m.get('event') == 'end-file' and m.get('reason') == 'eof' and kb is player: show(listing)
    elif m.get('event') == 'end-file' and m.get('reason') == 'error': note = "Can't play this video"

if S.SDL_NumJoysticks() > 0: S.SDL_JoystickOpen(0)
BUTTON, HAT = {0: 'Pause', 1: 'Results'}, {2: '+10s', 8: '-10s'}
ev, get = C.create_string_buffer(64), lambda f, o: struct.unpack_from(f, ev, o)
buf, seen, last, moved = b'', None, None, 0
try:
    while True:
        wait, dirty = 16 if time.time() - moved < 1 else 60, False
        while S.SDL_WaitEventTimeout(ev, wait):
            wait, t = 0, get('I', 0)[0]
            if t == 0x100: raise SystemExit
            if t == 0x200: seen = None; dirty = True  # exposed: redraw
            elif t == 0x700: x, y = get('2f', 24); touch(x * bot.w, y * bot.h); dirty = True
            elif t == 0x701: held = None; dirty = True
            elif t in (0x602, 0x603) and kb is player and (k := (HAT if t == 0x602 else BUTTON).get(get('B', 13 if t == 0x602 else 12)[0])): press(k); dirty = True
        for r in select.select([mpv, helper.stdout], [], [], 0)[0]:
            if r is mpv:
                data = mpv.recv(65536)
                if not data: raise SystemExit
                *lines, buf = (buf + data).split(b'\n')
                for l in lines: on_mpv(json.loads(l))
            else:
                line = r.readline()
                if not line: sys.exit('helper stopped')
                on_helper(line); dirty = True
        while not got.empty():
            v, jpg = got.get(); thumbs[v] = P(I.IMG_Load_RW(S.SDL_RWFromConstMem(jpg, len(jpg)), 1)) or None; dirty = dirty or kb is listing
        tick = kb is player and (int(state.get('time-pos') or 0), state.get('duration'), state.get('pause'), note)
        if dirty or tick != last: last = tick; draw()
        if (s := zlib.adler32(view)) != seen: seen = s; moved = time.time(); top.show()
finally: S.SDL_Quit(); helper.kill()
