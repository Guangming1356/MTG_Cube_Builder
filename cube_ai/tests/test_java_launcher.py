import os
from pathlib import Path

import pytest

from cube_ai import java_launcher


def test_representable_launcher_path_is_not_changed(tmp_path):
    java=tmp_path/'jre'/'bin'/'java.exe';java.parent.mkdir(parents=True);java.write_bytes(b'fixture')
    if os.name!='nt' or java_launcher._representable(java):
        assert java_launcher.launcher(java)==str(java.absolute())


@pytest.mark.skipif(os.name!='nt',reason='Windows junction compatibility')
def test_unrepresentable_path_uses_a_temporary_junction(tmp_path,monkeypatch):
    java=tmp_path/('jre-'+chr(0x1f600))/'bin'/'java.exe';java.parent.mkdir(parents=True);java.write_bytes(b'fixture')
    if java_launcher._representable(java):
        assert java_launcher.launcher(java)==str(java.absolute())
        return
    # Reproduce installations on volumes without 8.3 aliases.
    monkeypatch.setattr(java_launcher,'_short_path',lambda _:None)
    alias=Path(java_launcher.launcher(java))
    try:
        assert java_launcher._representable(alias) and alias.read_bytes()==b'fixture'
        assert java_launcher.launcher(java)==str(alias)
    finally:
        java_launcher._remove_alias(str(alias.parent.parent),str(alias.parent.parent.parent))
    assert not alias.exists() and java.read_bytes()==b'fixture'


def test_profile_escapes_non_bmp_paths_as_utf16_pairs():
    from cube_ai.forge_setup import escaped
    assert escaped(Path('Cube助手')/chr(0x1f600))==r'Cube\u52a9\u624b/\ud83d\ude00'


@pytest.mark.skipif(os.name!='nt',reason='Windows junction compatibility')
def test_jar_classes_and_deck_directory_arguments(tmp_path,monkeypatch):
    root=tmp_path/('Cube-'+chr(0x1f600))
    root.mkdir()
    jar=root/'forge.jar'
    jar.write_bytes(b'fixture')
    # Exercise the fallback on UTF-8 Windows as well.
    representable=java_launcher._representable
    monkeypatch.setattr(java_launcher,'_representable',lambda path:chr(0x1f600) not in str(path) and representable(path))
    monkeypatch.setattr(java_launcher,'_short_path',lambda path:None)
    alias=Path(java_launcher.argument(root))
    try:
        assert alias.samefile(root) and java_launcher._representable(alias)
        assert Path(java_launcher.argument(jar))==alias/jar.name
        assert (alias/jar.name).read_bytes()==b'fixture'
    finally:
        java_launcher._remove_alias(alias,alias.parent)
    assert not alias.exists() and jar.is_file()
