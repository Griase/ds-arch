#!/usr/bin/env python3
# App Store for the DS: installs Arch packages and small GitHub scripts from a catalog kept on GitHub.
# Runs inside Arch on the DS desktop. The catalog comes from the GitHub repo; a copy is kept for offline use.
import io, json, os, shutil, ssl, subprocess, sys, tarfile, tempfile, threading, time, urllib.request
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')   # GTK 4 is installed too (GNOME games): never let Gdk default to 4.0
from gi.repository import Gdk, GLib, Gtk

REPO, BRANCH = 'Griase/ds-arch', 'main'   # where the catalog and updates come from; override in /root/.config/dsapps.json
CFG, SAVED = '/root/.config/dsapps.json', '/root/.config/dsapps-catalog.json'
SHARE = '/usr/local/share/dsapps/catalog.json'
CARD = '/proc/1/root/tmp/card'           # the card's folder, seen from inside Arch
try: REPO, BRANCH = (lambda c: (c.get('repo', REPO), c.get('branch', BRANCH)))(json.load(open(CFG)))
except (OSError, ValueError): pass
RAW = f'https://raw.githubusercontent.com/{REPO}/{BRANCH}/'

def get(url, timeout=20):
    ctx = ssl.create_default_context(cafile='/etc/ssl/certs/ca-certificates.crt')
    return urllib.request.urlopen(url, timeout=timeout, context=ctx).read()
def sh(cmd): return subprocess.run(['sh', '-c', cmd], capture_output=True, text=True).returncode == 0
def installed_pkgs(): return set(subprocess.run(['pacman', '-Qq'], capture_output=True, text=True).stdout.split())

def load_catalog(online=True):
    where = 'bundled list'
    offline = bool(os.environ.get('DSAPPS_OFFLINE'))   # for testing: use the list that is installed on the DS
    online = online and not offline
    if online:
        try:
            data = get(RAW + 'store/catalog.json'); json.loads(data)
            os.makedirs(os.path.dirname(SAVED), exist_ok=True); open(SAVED, 'wb').write(data); return json.loads(data), 'GitHub ' + REPO
        except Exception as e: where = f'saved list ({type(e).__name__})'
    for p in ((SHARE,) if offline else (SAVED, SHARE)):
        try: return json.load(open(p)), where
        except (OSError, ValueError): pass
    return {'apps': []}, 'no list'

def is_installed(a, have):
    if a.get('pkgs'): return all(p in have for p in a['pkgs'])
    return sh(a['check']) if a.get('check') else False

def install_cmd(a):
    parts = []
    if a.get('pkgs'): parts.append('n=0; until pacman -Syu --noconfirm --needed ' + ' '.join(a['pkgs']) + '; do n=$((n+1)); [ $n -ge 3 ] && exit 1; echo "Trying again..."; sleep 5; done')
    if a.get('script'): parts.append(f'curl -fsSL --retry 5 {RAW}{a["script"]} | sh')
    return ' && '.join(parts)
def remove_cmd(a): return 'pacman -Rns --noconfirm ' + ' '.join(a['pkgs']) if a.get('pkgs') else a.get('remove', '')

def update_software():
    """Replace the DS software with the newest from GitHub. Old versions are saved in backup/ on the card first."""
    print('Downloading the newest software from GitHub...', flush=True)
    data = get(f'https://codeload.github.com/{REPO}/tar.gz/refs/heads/{BRANCH}', 120)
    tmp = tempfile.mkdtemp()
    with tarfile.open(fileobj=io.BytesIO(data)) as t: t.extractall(tmp, filter='data')
    src = os.path.join(tmp, os.listdir(tmp)[0]); stamp = time.strftime('%Y%m%d-%H%M%S'); bak = f'{CARD}/backup/update-{stamp}'
    os.makedirs(bak, exist_ok=True); n = 0
    def put(s, d, keep=False):
        nonlocal n
        if keep and os.path.exists(d): return
        if os.path.exists(d): os.makedirs(os.path.dirname(os.path.join(bak, d.lstrip('/'))), exist_ok=True); shutil.copy2(d, os.path.join(bak, d.lstrip('/')))
        os.makedirs(os.path.dirname(d), exist_ok=True); shutil.copy2(s, d); n += 1
        if d.startswith('/usr/local/bin/') or d.endswith('/.icewm/startup'): os.chmod(d, 0o755)   # IceWM skips a startup file that is not executable
    for name in os.listdir(f'{src}/card'): put(f'{src}/card/{name}', f'{CARD}/{name}')
    for root, _, files in os.walk(f'{src}/chroot'):
        for f in files: put(os.path.join(root, f), '/' + os.path.relpath(os.path.join(root, f), f'{src}/chroot').replace(os.sep, '/'), keep=(f == 'Choices'))
    put(f'{src}/store/dsapps.py', '/usr/local/bin/dsapps'); os.chmod('/usr/local/bin/dsapps', 0o755)
    put(f'{src}/store/catalog.json', '/usr/local/share/dsapps/catalog.json')
    for f in os.listdir(f'{src}/apps'): put(f'{src}/apps/{f}', f'/proc/1/root/mnt/sdcard/Roms/APPS/{f}')
    shutil.rmtree(tmp, ignore_errors=True)
    print(f'Updated {n} files. The old ones are in backup/update-{stamp} on the card. Quit and open the desktop again to use them.', flush=True)

CSS = b"""
window, dialog { background-color: #16181f; }
label { color: #c8cbd6; }
.title { font-size: 22px; font-weight: bold; color: #ffffff; }
.sub, .meta { color: #6d7388; font-size: 11px; }
.ok { color: #7fc77f; font-size: 11px; font-weight: bold; }
.cat { font-weight: bold; font-size: 12px; color: #8ea6e8; padding: 12px 4px 2px 4px; }
.card { background-color: #21242e; border-radius: 6px; }
.name { font-size: 15px; font-weight: bold; color: #ffffff; }
.desc { color: #a3a8ba; }
button { background-image: none; box-shadow: none; text-shadow: none; border: none; border-radius: 6px; min-height: 40px; padding: 2px 14px;
         background-color: #323646; color: #e4e6ee; }
button:hover { background-color: #3b4054; }
button.chip { min-height: 34px; padding: 0 12px; background-color: #21242e; color: #a3a8ba; }
button.chip.on { background-color: #5b7fd6; color: #ffffff; font-weight: bold; }
button.install { background-color: #5b7fd6; color: #ffffff; font-weight: bold; min-width: 112px; }
button.install:hover { background-color: #6c8ce0; }
button.remove { background-color: #3a2a30; color: #f08a8a; }
button.scroll { min-width: 52px; font-size: 18px; padding: 0; }
entry { background-image: none; background-color: #21242e; color: #ffffff; border: none; border-radius: 6px; min-height: 36px; box-shadow: none; }
progressbar trough { background-color: #21242e; min-height: 10px; border-radius: 5px; }
progressbar progress { background-image: none; background-color: #5b7fd6; min-height: 10px; border-radius: 5px; }
*:focus { outline-style: none; }
button:focus { outline: 3px solid #ffc857; outline-offset: -3px; }
button.install:focus, button.chip.on:focus { outline-color: #ffffff; }
entry:focus { box-shadow: inset 0 0 0 2px #ffc857; }
textview, textview text { background-color: #101218; color: #b4b9c9; }
"""
ORDER = ['Internet', 'Media', 'Graphics', 'Office', 'Games', 'Develop', 'System', 'Fun']
CAT_ICON = {'Internet': 'applications-internet', 'Media': 'applications-multimedia', 'Graphics': 'applications-graphics', 'Office': 'applications-office',
            'Games': 'applications-games', 'Develop': 'applications-development', 'System': 'applications-system', 'Fun': 'applications-games'}

def icon_for(a):
    theme = Gtk.IconTheme.get_default()
    for n in (a.get('icon'), a['id'], *(a.get('pkgs') or [])[:1], CAT_ICON.get(a.get('cat')), 'application-x-executable'):
        if n and theme.has_icon(n): return n
    return 'application-x-executable'

def label(text, cls, **kw):
    l = Gtk.Label(label=text, xalign=0, **kw); l.get_style_context().add_class(cls); return l
def button(text, cls, fn):
    b = Gtk.Button(label=text); b.get_style_context().add_class(cls); b.connect('clicked', fn); return b

class Store(Gtk.Window):
    def __init__(self):
        super().__init__(title='App Store'); self.set_decorated(False); self.set_default_size(800, 562); self.move(0, 0)
        self.cat, self.query, self.apps, self.state, self.source = 'All', '', [], {}, ''
        css = Gtk.CssProvider(); css.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_USER)
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8); root.set_border_width(10); self.add(root)
        head = Gtk.Box(spacing=8); root.pack_start(head, False, False, 0)
        t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); head.pack_start(t, True, True, 0)
        t.pack_start(label('App Store', 'title'), False, False, 0); self.src = label('', 'sub'); t.pack_start(self.src, False, False, 0)
        self.search = Gtk.SearchEntry(placeholder_text='Search apps'); self.search.set_size_request(230, -1); self.search.connect('search-changed', self.on_search)
        head.pack_start(self.search, False, False, 0)
        head.pack_start(button('Refresh', 'neutral', lambda *_: self.refresh()), False, False, 0)
        head.pack_start(button('Update DS', 'neutral', lambda *_: self.run('Updating the DS software', None, update_software)), False, False, 0)
        head.pack_start(button('\u2715', 'remove', lambda *_: Gtk.main_quit()), False, False, 0)
        self.chips = Gtk.Box(spacing=6); root.pack_start(self.chips, False, False, 0)
        mid = Gtk.Box(spacing=8); root.pack_start(mid, True, True, 0)
        self.sc = Gtk.ScrolledWindow(); self.sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC); mid.pack_start(self.sc, True, True, 0)
        self.list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6); self.sc.add(self.list)
        side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8); mid.pack_start(side, False, False, 0)
        for glyph, d in (('\u25b2', -1), ('\u25bc', 1)):
            b = button(glyph, 'scroll', lambda _, d=d: self.page(d)); b.set_can_focus(False); side.pack_start(b, True, True, 0)
        self.show_all(); self.refresh()

    def page(self, d):  # the touchscreen cannot drag-scroll, so these move one screenful
        a = self.sc.get_vadjustment(); a.set_value(max(0, min(a.get_upper() - a.get_page_size(), a.get_value() + d * a.get_page_size() * .85)))
    def focus_first(self):  # keyboard / d-pad focus starts on the first app's button, not on the page buttons
        def find(w):
            if isinstance(w, Gtk.Button) and w.get_sensitive() and w.get_can_focus(): return w
            for c in (w.get_children() if isinstance(w, Gtk.Container) else []):
                r = find(c)
                if r: return r
        b = find(self.list)
        if b: b.grab_focus()
    def on_search(self, e):
        self.query = e.get_text().strip().lower()
        if self.query and self.cat != 'All': self.cat = 'All'; self.build_chips()   # a search looks in every category
        self.build()
    def pick(self, c): self.cat = c; self.build_chips(); self.build()

    def refresh(self):
        self.src.set_text('Loading the app list...')
        def work():
            cat, where = load_catalog(); have = installed_pkgs()
            state = {a['id']: is_installed(a, have) for a in cat['apps']}
            GLib.idle_add(self.loaded, cat['apps'], where, state)
        threading.Thread(target=work, daemon=True).start()
    def loaded(self, apps, where, state):
        self.apps, self.state, self.source = apps, state, where
        n = sum(state.values()); self.src.set_text(f'{len(apps)} apps from {where}  \u00b7  {n} installed')
        self.build_chips(); self.build(); self.focus_first()

    def build_chips(self):
        for c in self.chips.get_children(): c.destroy()
        cats = [c for c in ORDER if any(a.get('cat') == c for a in self.apps)] + sorted({a.get('cat') for a in self.apps if a.get('cat') and a.get('cat') not in ORDER})
        for c in ['All'] + cats:
            b = button(c, 'chip', lambda _, c=c: self.pick(c))
            if c == self.cat: b.get_style_context().add_class('on')
            self.chips.pack_start(b, False, False, 0)
        self.chips.show_all()

    def build(self):
        adj = self.sc.get_vadjustment(); keep = adj.get_value()
        for c in self.list.get_children(): c.destroy()
        shown, last = 0, None
        key = lambda a: (ORDER.index(a['cat']) if a.get('cat') in ORDER else 99, a['name'].lower())
        for a in sorted(self.apps, key=key):
            if not self.query and self.cat != 'All' and a.get('cat') != self.cat: continue   # a search looks in every category
            if self.query and self.query not in (a['name'] + ' ' + a.get('desc', '') + ' ' + a['id']).lower(): continue
            if (self.cat == 'All' or self.query) and a.get('cat') != last:
                last = a.get('cat'); self.list.pack_start(label(last or 'Other', 'cat'), False, False, 0)
            self.list.pack_start(self.card(a), False, False, 0); shown += 1
        if not shown: self.list.pack_start(label('Nothing found.', 'desc'), False, False, 12)
        self.list.show_all(); GLib.idle_add(lambda: adj.set_value(keep) and False)


    def card(self, a):
        have = self.state.get(a['id'], False)
        card = Gtk.Box(spacing=12); card.get_style_context().add_class('card'); card.set_border_width(0)
        inner = Gtk.Box(spacing=12); inner.set_border_width(10); card.pack_start(inner, True, True, 0)
        img = Gtk.Image.new_from_icon_name(icon_for(a), Gtk.IconSize.DIALOG); img.set_pixel_size(48); inner.pack_start(img, False, False, 0)
        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2); inner.pack_start(text, True, True, 0)
        top = Gtk.Box(spacing=8); text.pack_start(top, False, False, 0)
        top.pack_start(label(a['name'], 'name'), False, False, 0)
        if have: top.pack_start(label('\u2713 Installed', 'ok'), False, False, 0)
        desc = a.get('desc', '')
        if have and not (a.get('launch') or a.get('run') or a.get('script')):
            desc += '  Open a Terminal and type: ' + a.get('cmd', (a.get('pkgs') or [a['id']])[0])
        d = label(desc, 'desc', wrap=True); d.set_max_width_chars(48); text.pack_start(d, False, False, 0)
        meta = '  \u00b7  '.join(x for x in (a.get('size'), a.get('note')) if x)
        if meta: text.pack_start(label(meta, 'meta'), False, False, 0)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6); inner.pack_start(box, False, False, 0)
        if have:
            if a.get('launch'): box.pack_start(button('Open', 'neutral', lambda _, a=a: subprocess.Popen(a['launch'], shell=True, start_new_session=True)), False, False, 0)
            elif a.get('run'): box.pack_start(button('Run', 'neutral', lambda _, a=a: subprocess.Popen(['lxterminal', '-e', 'sh', '-c', a['run'] + '; echo; printf "Press Enter to close "; read x'], start_new_session=True)), False, False, 0)
            if a.get('script'): box.pack_start(button('Update', 'neutral', lambda _, a=a: self.run('Updating ' + a['name'], install_cmd(a))), False, False, 0)
            if remove_cmd(a): box.pack_start(button('Remove', 'remove', lambda _, a=a: self.run('Removing ' + a['name'], remove_cmd(a))), False, False, 0)
        else:
            box.pack_start(button('Install', 'install', lambda _, a=a: self.run('Installing ' + a['name'], install_cmd(a))), False, False, 0)
        return card

    def run(self, title, cmd, fn=None):
        dlg = Gtk.Dialog(title=title, transient_for=self, modal=True); dlg.set_default_size(720, 440); box = dlg.get_content_area(); box.set_spacing(8); box.set_border_width(12)
        head = label(title + '...', 'name'); box.pack_start(head, False, False, 0)
        bar = Gtk.ProgressBar(); box.pack_start(bar, False, False, 0)
        view = Gtk.TextView(editable=False, monospace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR); sc = Gtk.ScrolledWindow(); sc.add(view); box.pack_start(sc, True, True, 0)
        close = dlg.add_button('Working...', Gtk.ResponseType.CLOSE); close.set_sensitive(False); dlg.show_all()
        buf, busy = view.get_buffer(), [True]
        def pulse():
            if busy[0]: bar.pulse()
            return busy[0]
        GLib.timeout_add(90, pulse)
        def add(s): buf.insert(buf.get_end_iter(), s); view.scroll_to_mark(buf.create_mark(None, buf.get_end_iter(), False), 0, False, 0, 0)
        def work():
            code = 0
            if fn:
                class W:
                    def write(_, s): GLib.idle_add(add, s)
                    def flush(_): pass
                old = sys.stdout; sys.stdout = W()
                try: fn()
                except Exception as e: print('Failed:', e); code = 1
                finally: sys.stdout = old
            else:
                p = subprocess.Popen(['sh', '-c', cmd], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
                for line in p.stdout: GLib.idle_add(add, line.rstrip().replace('\r', '\n')[-300:] + '\n')
                code = p.wait()
            GLib.idle_add(done, code)
        def done(code):
            busy[0] = False; bar.set_fraction(1.0 if code == 0 else 0.0)
            head.set_text(title + (' \u2014 done' if code == 0 else ' \u2014 failed. Check the Wi-Fi and try again'))
            close.set_label('Close'); close.set_sensitive(True); close.get_style_context().add_class('install')
            dlg.connect('response', lambda *_: (dlg.destroy(), self.refresh()))
        threading.Thread(target=work, daemon=True).start(); dlg.show()

if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'update': update_software(); sys.exit()
    if len(sys.argv) > 1 and sys.argv[1] == 'list':
        cat, where = load_catalog(); have = installed_pkgs(); print(where)
        for a in cat['apps']: print(('[x] ' if is_installed(a, have) else '[ ] ') + a['id'], '-', a['name'])
        sys.exit()
    Store(); Gtk.main()
