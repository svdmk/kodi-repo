# -*- coding: utf-8 -*-

import os

import xbmc
import xbmcaddon
import xbmcgui

from resources.lib import acestream

ADDON = xbmcaddon.Addon()
ADDON_ID = ADDON.getAddonInfo('id')
ADDON_NAME = ADDON.getAddonInfo('name')


def log(msg, level=xbmc.LOGINFO):
    xbmc.log("[{}] {}".format(ADDON_ID, msg), level)


def notify(msg, icon=xbmcgui.NOTIFICATION_INFO):
    xbmcgui.Dialog().notification(ADDON_NAME, msg, icon, 5000)


def _setting(key, default):
    value = ADDON.getSetting(key)
    return value.strip() if value and value.strip() else default


def main():
    out_dir = _setting('output_dir', '/storage/videos')
    basename = _setting('basename', '0925')
    aceserver = _setting('aceserver', '127.0.0.1:6878')

    try:
        prev_hours = float(_setting('prev_hours', '24'))
    except ValueError:
        prev_hours = 24.0

    try:
        os.makedirs(out_dir, exist_ok=True)
    except OSError as e:
        log("cannot create output folder {}: {}".format(out_dir, e), xbmc.LOGERROR)
        notify("Cannot create folder: {}".format(out_dir), xbmcgui.NOTIFICATION_ERROR)
        return

    prev_path = os.path.join(out_dir, "{}.prev.json".format(basename))

    progress = xbmcgui.DialogProgress()
    progress.create(ADDON_NAME, "Downloading channel list...")
    progress.update(10, "Downloading channel list...")

    try:
        chns = acestream.get_channel_list(prev_path, int(prev_hours * 3600), log)
    finally:
        progress.update(70, "Writing playlists...")

    if not chns:
        progress.close()
        notify("Failed to download channel list", xbmcgui.NOTIFICATION_ERROR)
        return

    try:
        written = acestream.write_files(chns, out_dir, basename, aceserver, log)
    except Exception as e:
        progress.close()
        log("write failed: {}".format(e), xbmc.LOGERROR)
        notify("Failed to write playlist: {}".format(e), xbmcgui.NOTIFICATION_ERROR)
        return

    progress.close()
    log("generated {} ({} channels)".format(written[0], len(chns)))
    notify("Saved {} channels to {}".format(len(chns), os.path.basename(written[0])))


if __name__ == '__main__':
    main()
