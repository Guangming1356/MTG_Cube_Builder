"""Start a Windows JRE even when its installation path is outside the ANSI code page.

Some Windows Java launchers resolve java.dll using the system ANSI code page.
An ASCII-compatible junction to the existing JRE avoids copying or modifying it.
"""
import atexit
import os
from pathlib import Path
import subprocess
import tempfile
import threading

_lock=threading.Lock()
_aliases={}


def _representable(value):
    try:
        raw=str(value).encode('mbcs')
        return raw.decode('mbcs')==str(value)
    except (UnicodeError,LookupError):return False


def _short_path(path):
    import ctypes
    fn=ctypes.windll.kernel32.GetShortPathNameW
    fn.argtypes=[ctypes.c_wchar_p,ctypes.c_wchar_p,ctypes.c_ulong];fn.restype=ctypes.c_ulong
    size=fn(str(path),None,0)
    if not size:return None
    result=ctypes.create_unicode_buffer(size)
    if not fn(str(path),result,size):return None
    return result.value


def _remove_alias(junction,container):
    # rmdir removes a Windows junction itself, never its target. Do not recurse.
    for path in (junction,container):
        try:os.rmdir(path)
        except OSError:pass


def _create_junction(target,junction):
    try:
        import _winapi
        _winapi.CreateJunction(str(target),str(junction))
    except (ImportError,AttributeError):
        env=dict(os.environ,CUBE_JAVA_LINK=str(junction),CUBE_JAVA_TARGET=str(target))
        command=["powershell.exe","-NoProfile","-NonInteractive","-Command",
                 "$ErrorActionPreference='Stop'; New-Item -ItemType Junction -Path $env:CUBE_JAVA_LINK -Target $env:CUBE_JAVA_TARGET | Out-Null"]
        try:subprocess.run(command,env=env,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                           timeout=15,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        except (subprocess.SubprocessError,OSError) as error:raise OSError('Java junction creation failed') from error


def launcher(path):
    """Return the same executable through a compatible path, if needed."""
    original=Path(path).absolute()
    if os.name!='nt' or _representable(original):return str(original)
    short=_short_path(original)
    if short and _representable(short):return short
    if original.name.lower()!='java.exe' or original.parent.name.lower()!='bin':
        raise ValueError('Java 路径无法适配当前 Windows 编码，请选择标准 Java 运行环境')
    return str(Path(directory(original.parent.parent))/original.parent.name/original.name)


def argument(path):
    """Keep ordinary command arguments intact and alias lossy Windows paths."""
    if os.name!='nt' or _representable(path):return str(path)
    original=Path(path)
    if original.is_dir():return directory(original)
    return str(Path(directory(original.parent))/original.name)


def directory(path):
    original=Path(path).absolute()
    if os.name!='nt' or _representable(original):return str(original)
    short=_short_path(original)
    if short and _representable(short):return short
    target=original.resolve()
    with _lock:
        cached=_aliases.get(str(target))
        if cached and Path(cached).is_dir():return cached
        roots=[tempfile.gettempdir(),os.environ.get('LOCALAPPDATA'),os.environ.get('PUBLIC')]
        for root in dict.fromkeys(r for r in roots if r):
            candidate=Path(root)
            if not candidate.is_dir():continue
            if not _representable(candidate):
                candidate=Path(_short_path(candidate) or candidate)
            if not _representable(candidate):continue
            container=None;junction=None
            try:
                container=Path(tempfile.mkdtemp(prefix='mtgcube-java-',dir=str(candidate)))
                junction=container/'dir'
                _create_junction(target,junction)
                if not junction.is_dir():raise OSError('Java directory missing from junction')
                value=str(junction);_aliases[str(target)]=value
                atexit.register(_remove_alias,str(junction),str(container))
                return value
            except OSError:
                if junction is not None and container is not None:_remove_alias(junction,container)
        raise ValueError('无法创建兼容当前 Windows 编码的 Java 临时路径')
