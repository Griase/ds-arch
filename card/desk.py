#!/usr/bin/env python3
# Two-screen desktop: Arch's desktop on the top screen, trackpad and touch keyboard on the bottom.
import json, mmap, subprocess, time, zlib
from ds import *
def mark(what): print(f"{what} up={open('/proc/uptime').read().split()[0]}", flush=True)  # boot timing, read it in desk.log
mark('desk.py')

PAD, ROWS = 300, ['Click Right Menu A- A+ Vol- Vol+ Bri- Bri+ Quit', 'Esc ` 1 2 3 4 5 6 7 8 9 0 - =', 'Tab q w e r t y u i o p [ ] \\',
                  "Ctrl a s d f g h j k l ; ' Enter", 'Shift z x c v b n m , . / Bksp', 'Alt Space ← ↓ ↑ → PgUp PgDn']
WIDE = {'Click': 3, 'Right': 2, 'Quit': 1.3, 'Tab': 1.3, 'Ctrl': 1.4, 'Shift': 1.8, 'Enter': 1.8, 'Bksp': 1.8, 'Space': 4}
SEND = {'Esc': 'Escape', 'Enter': 'Return', 'Bksp': 'BackSpace', 'Space': 'space', 'Tab': 'Tab', '←': 'Left', '↓': 'Down', '↑': 'Up',
        '→': 'Right', 'PgUp': 'Prior', 'PgDn': 'Next', 'Menu': 'Super_L', 'A-': 'ctrl+minus', 'A+': 'ctrl+plus'}
MOUSE = {'Click': 1, 'Right': 3}
WHEEL = {'WheelUp': 4, 'WheelDown': 5}
# DS buttons by SDL number (A=0 B=1 Y=2 X=3 L1=4 R1=5 Select=6 Start=7 stick press=9 L2=10 R2=11)
PADKEY = {0: 'Enter', 1: 'Esc', 2: 'Tab', 3: 'Bksp', 4: 'Click', 5: 'Right', 7: 'Menu', 9: 'Click', 10: 'WheelUp', 11: 'WheelDown'}
# Game mode (Select switches): the buttons send these keys instead, held for as long as the button is held.
# Edit by copying pad.example.json to pad.json next to this file. Names are xdotool key names; mouse1 = left, mouse2 = middle, mouse3 = right.
GAME = {'name': 'Path of Exile',
        'buttons': {'0': 'q', '1': 'w', '2': 'r', '3': 'e', '4': 'mouse1', '5': 'mouse3', '7': 'Escape', '9': '5', '10': 'shift', '11': 't'},
        'hat': {'up': '1', 'right': '2', 'down': '3', 'left': '4'}}
try: GAME.update(json.load(open(os.path.join(D, 'pad.json'))))
except (OSError, ValueError): pass
STICK_SPEED, STICK_DEAD = 700, .15   # pointer speed at full push (pixels per second) and the dead zone around the middle

# Xvfb keeps its picture in a file in RAM: show that file directly
fb = sys.argv[1]
for _ in range(200):
    if os.path.exists(fb) and os.path.getsize(fb) > 3232: break
    time.sleep(.1)
f = open(fb, 'r+b'); mm = mmap.mmap(f.fileno(), 0); head = struct.unpack('>25I', mm[:100])
size, off = (head[4], head[5]), head[0] + head[19] * 12
view = memoryview(mm)[off:]
do = subprocess.Popen(sys.argv[2:], stdin=subprocess.PIPE, text=True, bufsize=1).stdin.write  # xdotool

top, bot = Panel(0, 'DSI-1', size), Panel(1, 'DSI-2'); mark('windows')
S.SDL_SetTextureScaleMode(top.t, 1); top.px = C.byref(C.c_char.from_buffer(mm, off))
to_front(top, bot); mark('in front')
kb = Keyboard(bot, ROWS, WIDE, PAD); mods = kb.mods
def sh(*a):
    try: return subprocess.run(a, capture_output=True, text=True, timeout=3).stdout.strip()
    except Exception: return ''
def status():  # clock, battery, Wi-Fi and volume for the top of the trackpad (Arch has no tray for them)
    bat = lambda n: sh('cat', '/sys/class/power_supply/battery/' + n)
    vol = sh('pactl', 'get-sink-volume', '@DEFAULT_SINK@').split('/')
    wifi = sh('nmcli', '-t', '-f', 'ACTIVE,SSID', 'dev', 'wifi').splitlines()
    ssid = next((l[4:] for l in wifi if l.startswith('yes:')), 'no Wi-Fi')
    return f"{time.strftime('%H:%M')}   battery {bat('capacity')}% {'(charging)' if bat('status') == 'Charging' else ''}   {ssid}   volume {vol[1].strip() if len(vol) > 1 else '?'}"
info, info_at = '', 0
def draw():
    global info, info_at
    if time.time() - info_at > 10: info, info_at = status(), time.time()
    bot.fill(0, 0, bot.w, PAD, BG); bot.fill(3, 3, bot.w - 6, PAD - 6, (26, 28, 36))
    bot.text(kb.font, 14, 10, info, (110, 116, 140), (26, 28, 36))
    s = f"game: {GAME['name']}" if game else 'trackpad'; bot.text(kb.font, (bot.w - kb.cw * len(s)) // 2, (PAD - kb.ch) // 2, s, (80, 84, 100), (26, 28, 36))
    kb.draw(fingers.values())

game, held, hatnow = False, set(), 0
def act(name, down):  # one game action: a key held down or released, or a mouse button
    if name in held and down: return
    (held.add if down else held.discard)(name)
    if DEBUG: print('game', name, 'down' if down else 'up', flush=True)
    if name.startswith('mouse'): do(f"mouse{'down' if down else 'up'} {name[5:]}\n")
    elif name in ('wheelup', 'wheeldown'):
        if down: do(f"click {4 if name == 'wheelup' else 5}\n")
    else: do(f"key{'down' if down else 'up'} {name}\n")
def game_mode(on):
    global game
    for n in list(held): act(n, False)
    game = on; osd_set(f"Game mode: {GAME['name']}" if on else 'Desktop mode', -1); draw()

def press(k):
    if DEBUG: print('press', k, flush=True)
    if k == 'Quit': raise SystemExit
    if k in ('Vol-', 'Vol+'): volume(5 if k == 'Vol+' else -5); return
    if k in ('Bri-', 'Bri+'): brightness(1 if k == 'Bri+' else -1); return
    if k in ('Ctrl', 'Alt', 'Shift'): mods.symmetric_difference_update({k}); return
    if k in MOUSE: do(f'mousedown {MOUSE[k]}\n'); return
    if k in WHEEL: do(f'click {WHEEL[k]}\n'); return
    do('key ' + ''.join(m.lower() + '+' for m in ('Ctrl', 'Alt') if m in mods)
       + ('shift+' if 'Shift' in mods and k in SEND else '') + (SEND.get(k) or f'U{ord(kb.label(k)):04X}') + '\n'); mods.clear()

for _i in range(S.SDL_NumJoysticks()): S.SDL_JoystickOpen(_i)
HAT = {1: '↑', 2: '→', 4: '↓', 8: '←'}
stick, sfrac, slast = [0, 0], [0., 0.], time.time()  # left stick (axes 0 and 1), leftover fractions of a pixel, time of the last move
def push(a):  # -32768..32767 to -1..1, dead zone cut out, gentle near the middle
    v = abs(a) / 32767
    return 0. if v < STICK_DEAD else (1 if a > 0 else -1) * min(1, (v - STICK_DEAD) / (1 - STICK_DEAD)) ** 2
ev, get = C.create_string_buffer(64), lambda f, o: struct.unpack_from(f, ev, o)
fingers, pads, scroll, again, seen, active = {}, {}, 0, 0, None, 0  # finger -> key, finger -> [time, distance]
draw(); mark('first draw')
frst = 0
try:
    while True:
        now = time.time(); wait = 30 if now - active < 2 else 120  # slow down when nothing moves
        if stick[0] or stick[1]: wait = 12
        while S.SDL_WaitEventTimeout(ev, wait):
            wait, t, now = 0, get('I', 0)[0], time.time(); active = now
            if t == 0x100: raise SystemExit
            if t == 0x200: seen = None; info_at = 0; draw()  # exposed, or the volume bar came or went: redraw
            if t in (0x603, 0x604, 0x602):  # DS buttons and D-pad: Select switches mode, in Game mode the profile takes over
                b = get('B', 12)[0]
                if t != 0x602 and b == 6:
                    if t == 0x603: game_mode(not game)
                    continue
                if game:
                    if t == 0x602:
                        for bit, d in ((1, 'up'), (2, 'right'), (4, 'down'), (8, 'left')):
                            nm = GAME['hat'].get(d)
                            if nm and (get('B', 13)[0] & bit) != (hatnow & bit): act(nm, bool(get('B', 13)[0] & bit))
                        hatnow = get('B', 13)[0]
                    elif GAME['buttons'].get(str(b)): act(GAME['buttons'][str(b)], t == 0x603)
                    continue
            if t == 0x600:
                ax = get('B', 12)[0]
                if ax < 2: stick[ax] = get('h', 16)[0]
            if t in (0x700, 0x702, 0x701):
                who, (x, y, dx, dy) = get('q', 16)[0], [v * n for v, n in zip(get('4f', 24), (bot.w, bot.h) * 2)]
            elif t in (0x603, 0x604): who, k = -1 - get('B', 12)[0], PADKEY.get(get('B', 12)[0])
            elif t == 0x602: who, k = -99, HAT.get(get('B', 13)[0])
            if t == 0x700 and y < PAD: pads[who] = [now, 0]
            elif t == 0x702 and who in pads:
                pads[who][1] += abs(dx) + abs(dy)
                if len(pads) > 1:  # two fingers scroll
                    scroll += dy
                    while abs(scroll) > 30: do(f'click {4 if scroll > 0 else 5}\n'); scroll -= 30 if scroll > 0 else -30
                else: do(f'mousemove_relative -- {round(dx * 1.4)} {round(dy * 1.4)}\n')
            elif t in (0x700, 0x603) or (t == 0x602 and k):
                if t == 0x700: k = kb.at(x, y)
                if k: press(k); fingers[who], again = k, now + .4; draw()
            elif t in (0x701, 0x604, 0x602):
                if who in pads:
                    start, moved = pads.pop(who)
                    if now - start < .25 and moved < 12: do('click 1\n')
                elif who in fingers:
                    k = fingers.pop(who); draw()
                    if k in MOUSE: do(f'mouseup {MOUSE[k]}\n')
        px, py = push(stick[0]), push(stick[1])
        if px or py:  # the stick moves the pointer for as long as it is held
            sfrac[0] += px * STICK_SPEED * min(now - slast, .1); sfrac[1] += py * STICK_SPEED * min(now - slast, .1)
            mx, my = int(sfrac[0]), int(sfrac[1])
            if mx or my: do(f'mousemove_relative -- {mx} {my}\n'); sfrac[0] -= mx; sfrac[1] -= my; active = now
        else: sfrac[:] = [0., 0.]
        slast = now
        if fingers and now > again:
            for k in fingers.values():
                if (k in SEND or k in WHEEL) and k != 'Menu': press(k)
            again = now + .05
        if time.time() - info_at > 10 and not fingers: draw()  # keep the clock and battery fresh
        if (sum_ := zlib.adler32(view)) != seen:
            seen = sum_; active = now; top.show()
            if frst < 6: frst += 1; mark(f'picture {frst}')
except BrokenPipeError: pass  # desktop closed
finally: S.SDL_Quit()
