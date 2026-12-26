#!/usr/bin/env python3
# App Store for the DS: installs Arch packages and small GitHub scripts from a catalog kept on GitHub.
# Runs inside Arch on the DS desktop. The catalog comes from the GitHub repo; a copy is kept for offline use.
import io, json, os, shutil, ssl, subprocess, sys, tarfile, tempfile, threading, time, urllib.request
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import GLib, Gtk, Pango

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
    if online:
        try:
            data = get(RAW + 'store/catalog.json'); json.loads(data)
            os.makedirs(os.path.dirname(SAVED), exist_ok=True); open(SAVED, 'wb').write(data); return json.loads(data), 'GitHub ' + REPO
        except Exception as e: where = f'saved list ({type(e).__name__})'
    for p in (SAVED, SHARE):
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
    for name in os.listdir(f'{src}/card'): put(f'{src}/card/{name}', f'{CARD}/{name}')
    for root, _, files in os.walk(f'{src}/chroot'):
        for f in files: put(os.path.join(root, f), '/' + os.path.relpath(os.path.join(root, f), f'{src}/chroot').replace(os.sep, '/'), keep=(f == 'Choices'))
    put(f'{src}/store/dsapps.py', '/usr/local/bin/dsapps'); os.chmod('/usr/local/bin/dsapps', 0o755)
    put(f'{src}/store/catalog.json', '/usr/local/share/dsapps/catalog.json')
    for f in os.listdir(f'{src}/apps'): put(f'{src}/apps/{f}', f'/proc/1/root/mnt/sdcard/Roms/APPS/{f}')
    shutil.rmtree(tmp, ignore_errors=True)
    print(f'Updated {n} files. The old ones are in backup/update-{stamp} on the card. Quit and open the desktop again to use them.', flush=True)

class Store(Gtk.Window):
    def __init__(self):
        super().__init__(title='App Store'); self.maximize(); self.have = set(); self.rows = []
        css = Gtk.CssProvider(); css.load_from_data(b'button { min-height: 44px; min-width: 120px; padding: 4px 12px; } .cat { font-weight: bold; color: #7aa2f7; padding: 14px 6px 4px 6px; } .dim { color: #888; }')
        Gtk.StyleContext.add_provider_for_screen(self.get_screen(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6); box.set_border_width(8); self.add(box)
        top = Gtk.Box(spacing=8); box.pack_start(top, False, False, 0)
        self.src = Gtk.Label(xalign=0); self.src.get_style_context().add_class('dim'); top.pack_start(self.src, True, True, 0)
        for text, fn in (('Refresh', lambda *_: self.refresh()), ('Update DS software', lambda *_: self.run('Updating DS software', None, update_software))):
            b = Gtk.Button(label=text); b.connect('clicked', fn); top.pack_start(b, False, False, 0)
        sc = Gtk.ScrolledWindow(); sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.ALWAYS); box.pack_start(sc, True, True, 0)
        self.list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4); sc.add(self.list)
        self.show_all(); self.refresh()

    def refresh(self):
        self.src.set_text('Loading the app list...')
        def work():
            cat, where = load_catalog(); have = installed_pkgs()
            state = {a['id']: is_installed(a, have) for a in cat['apps']}
            GLib.idle_add(self.build, cat, where, state)
        threading.Thread(target=work, daemon=True).start()

    def build(self, cat, where, state):
        for c in self.list.get_children(): c.destroy()
        self.src.set_text('App list from ' + where); last = None
        for a in sorted(cat['apps'], key=lambda a: (a.get('cat', ''), a['name'])):
            if a.get('cat') != last:
                last = a.get('cat'); l = Gtk.Label(label=last or 'Other', xalign=0); l.get_style_context().add_class('cat'); self.list.pack_start(l, False, False, 0)
            row = Gtk.Box(spacing=10); row.set_border_width(4)
            text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); row.pack_start(text, True, True, 0)
            n = Gtk.Label(xalign=0); n.set_markup(f'<b>{GLib.markup_escape_text(a["name"])}</b>'); text.pack_start(n, False, False, 0)
            d = Gtk.Label(label=a.get('desc', ''), xalign=0, wrap=True); d.get_style_context().add_class('dim'); text.pack_start(d, False, False, 0)
            if state[a['id']]:
                if a.get('launch'):
                    b = Gtk.Button(label='Open'); b.connect('clicked', lambda _, a=a: subprocess.Popen(a['launch'], shell=True, start_new_session=True)); row.pack_start(b, False, False, 0)
                if remove_cmd(a):
                    b = Gtk.Button(label='Remove'); b.connect('clicked', lambda _, a=a: self.run('Removing ' + a['name'], remove_cmd(a))); row.pack_start(b, False, False, 0)
            else:
                b = Gtk.Button(label='Install'); b.connect('clicked', lambda _, a=a: self.run('Installing ' + a['name'], install_cmd(a))); row.pack_start(b, False, False, 0)
            self.list.pack_start(row, False, False, 0); self.list.pack_start(Gtk.Separator(), False, False, 0)
        self.list.show_all()

    def run(self, title, cmd, fn=None):
        dlg = Gtk.Dialog(title=title, transient_for=self, modal=True); dlg.set_default_size(700, 420)
        view = Gtk.TextView(editable=False, monospace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR); sc = Gtk.ScrolledWindow(); sc.add(view)
        dlg.get_content_area().pack_start(sc, True, True, 0); close = dlg.add_button('Working...', Gtk.ResponseType.CLOSE); close.set_sensitive(False); dlg.show_all()
        buf = view.get_buffer()
        def add(s):
            buf.insert(buf.get_end_iter(), s); view.scroll_to_mark(buf.create_mark(None, buf.get_end_iter(), False), 0, False, 0, 0)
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
            add('\nDone.\n' if code == 0 else f'\nFailed (code {code}). Check the Wi-Fi and try again.\n')
            close.set_label('Close'); close.set_sensitive(True); dlg.connect('response', lambda *_: (dlg.destroy(), self.refresh()))
        threading.Thread(target=work, daemon=True).start(); dlg.show()

if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'update': update_software(); sys.exit()
    if len(sys.argv) > 1 and sys.argv[1] == 'list':
        cat, where = load_catalog(); have = installed_pkgs(); print(where)
        for a in cat['apps']: print(('[x] ' if is_installed(a, have) else '[ ] ') + a['id'], '-', a['name'])
        sys.exit()
    Store(); Gtk.main()
