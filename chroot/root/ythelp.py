# Runs inside Arch: finds videos and their stream addresses. Reads "search words" / "get id" lines, answers in JSON.
import json, sys; sys.path.insert(0, "/root/yt-dlp")
from yt_dlp import YoutubeDL
y = YoutubeDL({'quiet': True, 'no_warnings': True, 'logtostderr': True, 'extract_flat': 'in_playlist',
               'js_runtimes': {'node': {}, 'deno': {}}, 'remote_components': ['ejs:github'],
               'format': '18/bv*[height<=360][vcodec^=avc1]+ba[ext=m4a]/b[height<=360]/bv*[height<=360]+ba/w'})
for line in sys.stdin:
    op, arg = line.strip().split(' ', 1)
    try:
        if op == 'search':
            keys = 'id', 'title', 'channel', 'duration', 'view_count', 'live_status'
            out = [{k: v.get(k) for k in keys} for v in y.extract_info('ytsearch20:' + arg, download=False)['entries']]
        else:
            v = y.extract_info('https://www.youtube.com/watch?v=' + arg, download=False)
            out = {'id': arg, 'urls': [f['url'] for f in v.get('requested_formats') or [v]]}
        print(json.dumps([op, out]), flush=True)
    except Exception as e: print(json.dumps(['error', str(e)[:300]]), flush=True)
