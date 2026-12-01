# -*- coding: utf-8 -*-

import io
import json
import os
import re
import time
from urllib.request import Request, urlopen

AS_JSON_URL = "https://api.acestream.me/all?api_version=1.0&api_key=test_api_key"
AVAIL_THRESHOLD = 8 * 86400
USER_AGENT = "okhttp/2.5.0"
TIMEOUT = 15


def _as_text(value):
    if isinstance(value, bytes):
        return value.decode('utf-8', 'ignore')
    if not isinstance(value, str):
        return str(value)
    return value


def _fix_chan_name(name):
    name = _as_text(name)
    return re.sub(r'[\x00-\x1F]', '', name)


def _fix_filename(fname):
    fname = _as_text(fname)
    for char in [u'"', u'\\', u'/', u':', u'|', u'?', u'*', u'<', u'>']:
        fname = fname.replace(char, u'_')
    return fname.strip()


def _write_m3u_entry(f, cat, name, infohash, aceserver):
    cat = _as_text(cat)
    name = _as_text(name)
    f.write(u'#EXTINF:-1 group-title="{}",{}\n'.format(cat, name))
    f.write(u'http://{}/ace/getstream?infohash={}\n'.format(aceserver, infohash))


def write_files(chns, out_dir, basename, aceserver, log=None):
    written = []
    main_fn = os.path.join(out_dir, u"{}.m3u".format(basename))
    with io.open(main_fn, "wt", encoding="utf-8") as f:
        f.write(u"#EXTM3U\n")
        sorted_names = sorted(chns.keys(), key=lambda s: s.upper())
        categories = set()
        for name in sorted_names:
            c = chns[name]
            _write_m3u_entry(f, c['cat'], c['name'], c['infohash'], aceserver)
            categories.add(c['cat'])
    written.append(main_fn)

    for cat in categories:
        cat_fix = _fix_filename(cat)
        if not cat_fix:
            continue
        cat_fn = os.path.join(out_dir, u"{}.{}.m3u".format(basename, cat_fix))
        with io.open(cat_fn, "wt", encoding="utf-8") as f:
            f.write(u"#EXTM3U\n")
            for name in sorted_names:
                c = chns[name]
                if c['cat'] == cat:
                    _write_m3u_entry(f, c['cat'], c['name'], c['infohash'], aceserver)
        written.append(cat_fn)

    if log:
        log("wrote {} playlist files to {}".format(len(written), out_dir))
    return written


def get_channel_list(prev_path, chn_exp_time, log=None):
    try:
        req = Request(AS_JSON_URL)
        req.add_header('User-Agent', USER_AGENT)
        response = urlopen(req, timeout=TIMEOUT)
        data = response.read()
        resp_code = response.getcode()
    except Exception as e:
        if log:
            log("json download failed: {}".format(e))
        return None

    if resp_code != 200:
        if log:
            log("json download failed with code {}".format(resp_code))
        return None

    try:
        if isinstance(data, bytes):
            data = data.decode('utf-8')
        channels_data = json.loads(data)
    except Exception:
        if log:
            log("bad json")
        return None

    if len(channels_data) < 100:
        if log:
            log("too few records in array, response may be bad")
        return None

    prev = {}
    if os.path.exists(prev_path):
        try:
            with io.open(prev_path, 'r', encoding='utf-8') as f:
                prev = json.load(f)
        except Exception:
            prev = {}

    tnow = int(time.time())
    chns = {}

    for c in channels_data:
        avail = c.get('availability', 0)
        upd = c.get('availability_updated_at', 0)
        if avail < 0.8 or (tnow - upd) > AVAIL_THRESHOLD:
            continue

        name = _fix_chan_name(c.get('name', ''))
        infohash = c.get('infohash', '')
        if name not in chns or chns[name]['upd'] < upd:
            categories = c.get('categories', [])
            cat = categories[0] if categories and categories[0] else "none"
            chns[name] = {
                'name': name,
                'avail': avail,
                'upd': upd,
                'cat': cat,
                'infohash': infohash,
                't': tnow,
            }

    for name, c in prev.items():
        upd = c.get('upd', 0)
        age = tnow - c.get('t', 0)
        if age < chn_exp_time and (tnow - upd) < AVAIL_THRESHOLD:
            if name not in chns:
                chns[name] = c
            elif chns[name]['upd'] < upd:
                chns[name] = c

    try:
        with io.open(prev_path, 'w', encoding='utf-8') as f:
            f.write(_as_text(json.dumps(chns, ensure_ascii=False)))
    except Exception as e:
        if log:
            log("failed to save cache: {}".format(e))

    if log:
        log("channel list contains {} channels".format(len(chns)))
    return chns
