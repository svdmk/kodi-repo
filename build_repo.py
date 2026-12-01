#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import hashlib
import html
import os
import re
import shutil
import sys
import zipfile

ROOT = os.path.dirname(os.path.abspath(__file__))
# The repository add-on id/name. Change via env vars if you prefer another name.
REPO_ID = os.environ.get('REPO_ADDON_ID', 'repository.station')
REPO_NAME = os.environ.get('REPO_NAME', 'Station Repository')
REPO_VERSION = os.environ.get('REPO_VERSION', '1.0.1')
REPO_SRC = os.path.join(ROOT, REPO_ID)
DOCS = os.path.join(ROOT, 'docs')

GITHUB_USER = sys.argv[1] if len(sys.argv) > 1 else os.environ.get('GITHUB_USER', 'USER')
GITHUB_REPO = sys.argv[2] if len(sys.argv) > 2 else os.environ.get('GITHUB_REPO', 'kodi-repo')
BASE_URL = "https://{}.github.io/{}/".format(GITHUB_USER, GITHUB_REPO)

REPO_ADDON_XML = u'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<addon id="{repo_id}" name="{repo_name}" version="{repo_version}" provider-name="station">
  <requires>
    <import addon="xbmc.addon" version="12.0.0"/>
  </requires>
  <extension point="xbmc.addon.repository" name="{repo_name}">
    <dir>
      <info compressed="false">{base}addons.xml</info>
      <checksum>{base}addons.xml.md5</checksum>
      <datadir zip="true">{base}</datadir>
    </dir>
  </extension>
  <extension point="xbmc.addon.metadata">
    <summary lang="en_GB">{repo_name}</summary>
    <summary lang="bg_BG">{repo_name}</summary>
    <description lang="en_GB">Kodi add-on repository hosted on GitHub Pages.</description>
    <description lang="bg_BG">Kodi хранилище за add-on-и, хоствано в GitHub Pages.</description>
    <platform>all</platform>
    <license>GPL-2.0-only</license>
  </extension>
</addon>
'''


def addon_attr(path, attr):
    text = open(path, encoding='utf-8').read()
    m = re.search(r'<addon\b[^>]*\b{0}="([^"]+)"'.format(attr), text)
    if not m:
        raise RuntimeError("cannot find {} in {}".format(attr, path))
    return m.group(1)


def addon_version(path):
    return addon_attr(path, 'version')


def addon_id(path):
    return addon_attr(path, 'id')


def discover_addon_sources():
    """Every top-level folder with an addon.xml is treated as an add-on.

    The repository source, docs/ and hidden folders are skipped, so you can
    drop new add-ons (plugins, skins, scripts, ...) next to kodi/ and rebuild.
    """
    sources = []
    for name in sorted(os.listdir(ROOT)):
        if name in ('docs', 'build_repo.py') or name.startswith(('.', 'repository.')):
            continue
        path = os.path.join(ROOT, name)
        if os.path.isdir(path) and os.path.isfile(os.path.join(path, 'addon.xml')):
            sources.append(path)
    return sources


def addon_body(path):
    text = open(path, encoding='utf-8').read()
    return re.sub(r'^\s*<\?xml[^>]*\?>\s*', '', text).strip()


def zip_addon(src_dir, addon_id, out_zip):
    os.makedirs(os.path.dirname(out_zip), exist_ok=True)
    if os.path.exists(out_zip):
        os.remove(out_zip)
    with zipfile.ZipFile(out_zip, 'w', zipfile.ZIP_DEFLATED) as z:
        for root, dirs, files in os.walk(src_dir):
            dirs[:] = [d for d in dirs if d != '__pycache__']
            for fn in sorted(files):
                if fn.endswith(('.pyc', '.pyo')) or fn.startswith('.'):
                    continue
                full = os.path.join(root, fn)
                rel = os.path.relpath(full, src_dir)
                z.write(full, os.path.join(addon_id, rel))
    return out_zip


def write_index(docs_dir, title):
    entries = []
    for root, dirs, files in os.walk(docs_dir):
        for fn in files:
            if fn == 'index.html':
                continue
            full = os.path.join(root, fn)
            rel = os.path.relpath(full, docs_dir).replace(os.sep, '/')
            entries.append(rel)
    entries.sort()
    lines = [
        '<!DOCTYPE html>',
        '<html><head><meta charset="utf-8"><title>{}</title></head><body>'.format(html.escape(title)),
        '<h1>{}</h1>'.format(html.escape(title)),
        '<ul>',
    ]
    for rel in entries:
        lines.append('<li><a href="{0}">{0}</a></li>'.format(html.escape(rel, quote=True)))
    lines += ['</ul>', '</body></html>', '']
    with open(os.path.join(docs_dir, 'index.html'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))


def main():
    addon_sources = discover_addon_sources()
    if not addon_sources:
        sys.exit("no add-on folders with addon.xml found in {}".format(ROOT))

    if os.path.isdir(DOCS):
        shutil.rmtree(DOCS)
    os.makedirs(DOCS)

    os.makedirs(REPO_SRC, exist_ok=True)
    with open(os.path.join(REPO_SRC, 'addon.xml'), 'w', encoding='utf-8') as f:
        f.write(REPO_ADDON_XML.format(repo_id=REPO_ID, repo_name=REPO_NAME,
                                      repo_version=REPO_VERSION, base=BASE_URL))
    first_icon = os.path.join(addon_sources[0], 'icon.png')
    if os.path.isfile(first_icon):
        shutil.copyfile(first_icon, os.path.join(REPO_SRC, 'icon.png'))

    repo_ver = addon_version(os.path.join(REPO_SRC, 'addon.xml'))
    repo_zip = os.path.join(DOCS, REPO_ID, "{}-{}.zip".format(REPO_ID, repo_ver))
    zip_addon(REPO_SRC, REPO_ID, repo_zip)
    # Also put the repository zip at the root so it is easy to install from the
    # file manager source (like standard GitHub-hosted Kodi repositories).
    shutil.copyfile(repo_zip, os.path.join(DOCS, "{}-{}.zip".format(REPO_ID, repo_ver)))

    bodies = [addon_body(os.path.join(REPO_SRC, 'addon.xml'))]
    print("Base URL : {}".format(BASE_URL))
    print("Repo zip : {}".format(os.path.relpath(repo_zip, ROOT)))
    for src in addon_sources:
        xml_path = os.path.join(src, 'addon.xml')
        aid = addon_id(xml_path)
        ver = addon_version(xml_path)
        out_zip = os.path.join(DOCS, aid, "{}-{}.zip".format(aid, ver))
        zip_addon(src, aid, out_zip)
        bodies.append(addon_body(xml_path))
        print("Addon zip: {} ({})".format(os.path.relpath(out_zip, ROOT), os.path.basename(src)))

    addons_xml = (
        u'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        u'<addons>\n' + u'\n'.join(bodies) + u'\n</addons>\n'
    )
    addons_path = os.path.join(DOCS, 'addons.xml')
    with open(addons_path, 'w', encoding='utf-8') as f:
        f.write(addons_xml)
    md5 = hashlib.md5(addons_xml.encode('utf-8')).hexdigest()
    with open(os.path.join(DOCS, 'addons.xml.md5'), 'w', encoding='utf-8') as f:
        f.write(md5 + '\n')

    write_index(DOCS, REPO_NAME)

    print("addons.xml md5: {}".format(md5))
    print("Files in docs/:")
    for root, dirs, files in os.walk(DOCS):
        for fn in sorted(files):
            print("  " + os.path.relpath(os.path.join(root, fn), ROOT))


if __name__ == '__main__':
    main()
