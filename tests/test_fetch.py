import pytest

from oib.fetch import VerifyError, expected_hash, parse_checksums

H = "a" * 64


def test_gnu_formats():
    t = f"{H}  debian.qcow2\n{'b'*64} *ubuntu.img\n"
    s = parse_checksums(t, "sha256")
    assert s == {"debian.qcow2": H, "ubuntu.img": "b" * 64}


def test_bsd_format_ignores_pgp_armour():
    t = f"-----BEGIN PGP SIGNED MESSAGE-----\nHash: SHA256\n\nSHA256 (rocky.qcow2) = {H.upper()}\n"
    assert parse_checksums(t, "sha256") == {"rocky.qcow2": H}


def test_single_entry_fallback_and_miss():
    assert expected_hash({"x": H}, "other") == H
    with pytest.raises(VerifyError):
        expected_hash({"x": H, "y": H}, "other")
