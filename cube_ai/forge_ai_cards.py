"""Opt-in Forge AI permissions. Never edit the installed card scripts."""
from functools import lru_cache
import hashlib
import os
from pathlib import Path
import tempfile
import threading
import zipfile

from .forge_setup import RUNTIME

SOURCE_SHA = 'ac26ccbe2a9c015bad4851db61d57d421777e10bf96c32d72add618b258bec07'
RESULT_SHA = '4524ca5f8e1b59a2362ae6701106c57422dddfb32b1069bcb9156d36fea007df'
NAMES = frozenset((
    'Altar of the Wretched', 'Beast Within', 'Daretti, Scrap Savant',
    'Faithless Looting', 'Guild Globe', "Paleontologist's Pick-Axe",
    'Prophetic Prism', 'Sylvan Library', 'Trading Post', 'Vish Kal, Blood Arbiter',
))
_FLAG = b'AI:RemoveDeck:All'
_LOCK = threading.Lock()


def _rewrite(raw, seen):
    if _FLAG not in raw:
        return raw
    lines = raw.splitlines(keepends=True)
    if not lines[0].startswith(b'Name:'):
        return raw
    name = lines[0][5:].strip().decode('utf8')
    if name not in NAMES:
        return raw
    flags = [i for i, line in enumerate(lines) if line.strip() == _FLAG]
    types = next((line.split() for line in lines if line.startswith(b'Types:')), [])
    if (name in seen or len(flags) != 1 or not types or
            any(token.split(b':')[-1] == b'Land' for token in types)):
        raise ValueError('Unexpected Forge card script')
    seen.add(name)
    del lines[flags[0]]
    return b''.join(lines)


def _build(source, target):
    # Fixed ZIP metadata and uncompressed entries give the same bytes across
    # Python runtimes. Only one 28 MiB copy is shared by all workers.
    seen = set()
    with zipfile.ZipFile(source) as src, zipfile.ZipFile(target, 'w') as out:
        for entry in src.infolist():
            raw = src.read(entry)
            copy = zipfile.ZipInfo(entry.filename)
            copy.create_system = 0
            if entry.is_dir():
                copy.external_attr = 0x10
            out.writestr(copy, _rewrite(raw, seen))
    if seen != NAMES:
        raise ValueError('Missing Forge card scripts')


def _digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def _archive(home):
    folder = home/'res'/'cardsfolder'
    source = folder/'cardsfolder.zip'
    if set(folder.iterdir()) != {source} or source.resolve().parent != folder:
        raise ValueError('Custom Forge card folder')
    return source


def _valid(path, digest):
    from .forge import _file_hash
    if not path.is_file() or path.is_symlink() or path.parent.resolve() != path.parent.absolute():
        return False
    stat = path.stat()
    return _file_hash(str(path.resolve()), stat.st_size, stat.st_mtime_ns) == digest


def _prepare(source):
    import sqlite3
    folder = RUNTIME/'cache'/'ai-cards'/RESULT_SHA
    target = folder/'cardsfolder.zip'
    with _LOCK:
        if _valid(target, RESULT_SHA):
            return target
        if not folder.resolve().is_relative_to(RUNTIME.resolve()):
            raise ValueError('Unexpected Forge cache path')
        folder.mkdir(parents=True, exist_ok=True)
        # Locks are released by the OS after an interrupted startup.
        lock = sqlite3.connect(folder.parent/'build.sqlite', timeout=25)
        try:
            lock.execute('BEGIN IMMEDIATE')
            if _valid(target, RESULT_SHA):
                return target
            with tempfile.NamedTemporaryFile(dir=folder.parent, delete=False) as stream:
                temp = Path(stream.name)
            try:
                _build(source, temp)
                if _digest(temp) != RESULT_SHA:
                    raise ValueError('Unexpected Forge AI archive')
                os.replace(temp, target)
            finally:
                temp.unlink(missing_ok=True)
        finally:
            lock.close()
    return target


def configure(config):
    """Only the separate AI option with the exact managed build is eligible."""
    import sqlite3
    value = dict(config)
    value.pop('ai_archive', None)
    compat = value.get('compatibility') or {}
    requested = compat.get('mode') == 'ai'
    info = value['ai_cards'] = dict(requested=requested, active=False, count=0)
    if not requested or not compat.get('active') or value.get('version') == 'external' or not value.get('home'):
        return value
    try:
        home = Path(value['home']).resolve()
        if not home.is_relative_to(RUNTIME.resolve()):
            return value
        source = _archive(home)
        if not _valid(source, SOURCE_SHA):
            return value
        target = _prepare(source)
        if set(target.parent.iterdir()) != {target}:
            return value
        value['ai_archive'] = str(target)
        info.update(active=True, count=len(NAMES), sha256=RESULT_SHA)
    except (OSError, ValueError, sqlite3.Error, zipfile.BadZipFile):
        pass
    return value


@lru_cache(maxsize=2)
def _restricted(path, digest):
    result = set()
    with zipfile.ZipFile(path) as src:
        for entry in src.infolist():
            raw = src.read(entry)
            if _FLAG not in raw:
                continue
            lines = raw.splitlines()
            if _FLAG in lines and lines[0].startswith(b'Name:'):
                types = next((s[6:].split() for s in lines if s.startswith(b'Types:')), [])
                if types and b'Land' not in types:
                    result.add(lines[0][5:].decode('utf8').strip())
    return frozenset(result)


def review(config, names):
    """Report Cube-level coverage, including cards that were not drafted."""
    if not config.get('home') or config.get('version') == 'external':
        return None
    try:
        path = _archive(Path(config['home']).resolve())
        if not _valid(path, SOURCE_SHA):
            return None
        affected = _restricted(path, SOURCE_SHA)
    except (OSError, ValueError, zipfile.BadZipFile):
        return None
    enabled = NAMES if config.get('ai_cards', {}).get('active') else ()
    matched = {n for n in names if n.split(' // ')[0] in affected}
    adapted = {n for n in matched if n.split(' // ')[0] in enabled}
    return dict(adapted=sorted(adapted), restricted=sorted(matched-adapted))


def worker_resources(source, dest, config, link):
    """Share only the reviewed card archive and the original non-card assets."""
    from shutil import copyfile
    archive = Path(config['ai_archive'])
    if (not config.get('ai_cards', {}).get('active') or not _valid(archive, RESULT_SHA)
            or set(archive.parent.iterdir()) != {archive}
            or not _valid(_archive(source.parent), SOURCE_SHA)):
        raise ValueError('Forge 牌张资源已变化，请重新开始任务。')
    dest.mkdir()
    for item in source.iterdir():
        if item.name == 'cardsfolder':
            link(archive.parent, dest/item.name)
        elif item.is_dir():
            link(item, dest/item.name)
        else:
            copyfile(item, dest/item.name)


def report_lines(result, english=True):
    info = result.get('engine', {}).get('ai_cards')
    if not info:
        return []
    coverage = result.get('coverage', {}).get('ai_cards')

    def label(zh):
        from .localization import translate_text
        return translate_text(zh) if english else zh

    mode = ('实验模式已启用。仅在独立副本中允许 AI 尝试使用十张非地牌，不改变牌面异能。' if info['active']
            else '实验模式未能启用。本次使用原有牌张脚本。' if info['requested']
            else '本次使用原有牌张脚本。')
    lines = ['## '+label('Forge 试打用牌'), '', label(mode), '']
    if coverage:
        for key, title in [('adapted', '本套 Cube 中已适配的牌'), ('restricted', '仍有 AI 使用限制的非地牌')]:
            if coverage[key]:
                lines.extend(['### '+label(title), '', *('- '+n for n in coverage[key]), ''])
        if coverage['restricted']:
            lines.extend([label('这些牌的施放次数可能偏低。请结合牌面和实际配合判断强度。'), ''])
    return lines
