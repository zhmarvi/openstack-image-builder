import xml.etree.ElementTree as ET
from pathlib import Path

from oib import catalog, windows

ROOT = catalog.ROOT
NS = {"u": "urn:schemas-microsoft-com:unattend"}


def test_windows_entries_load():
    for name in ("windows-server-2022", "windows-server-2025"):
        assert catalog.load(name)["build"]["method"] == "packer"


def test_unattend_renders_valid_xml_and_escapes_password():
    entry = catalog.load("windows-server-2022")
    xml = windows.render_unattend(entry, ROOT, "p<&>w")
    root = ET.fromstring(xml)  # fails if the password broke the XML
    values = [v.text for v in root.iterfind(".//u:AdministratorPassword/u:Value", NS)]
    assert values == ["p<&>w"]
    idx = root.find(".//u:MetaData/u:Value", NS).text
    assert idx == str(entry["build"]["image_index"])


def test_password_complexity():
    pw = windows.admin_password()
    assert len(pw) >= 14
    assert any(c.islower() for c in pw) and any(c.isupper() for c in pw)
    assert any(c.isdigit() for c in pw) and any(not c.isalnum() for c in pw)


def test_packer_vars_never_contain_password():
    entry = catalog.load("windows-server-2025")
    args = windows.packer_vars(entry, Path("x.iso"), "ab", Path("cd"), Path("out"), "tcg")
    assert not any("password" in a for a in args)
    assert "accelerator=tcg" in args and "timeout=24h" in args


def test_remove_handles_read_only_tree(tmp_path):
    d = tmp_path / "cd" / "virtio" / "viostor"
    d.mkdir(parents=True)
    (d / "Autounattend.xml").write_text("secret")
    (d / "Autounattend.xml").chmod(0o400)
    d.chmod(0o500)
    d.parent.chmod(0o500)
    windows._remove(tmp_path / "cd")
    assert not (tmp_path / "cd").exists()
