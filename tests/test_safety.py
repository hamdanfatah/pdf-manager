"""The guarantees users rely on: originals are never touched, outputs never clobbered."""
import hashlib

import pytest

from pdfm import api, ops, safeio


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_publish_never_overwrites(tmp_path):
    final = tmp_path / "hasil.pdf"
    final.write_bytes(b"ASLI")
    tmp = safeio.temp_sibling(final)
    tmp.write_bytes(b"BARU")
    out = safeio.publish(tmp, final)
    assert final.read_bytes() == b"ASLI"
    assert out.name == "hasil (2).pdf" and out.read_bytes() == b"BARU"
    assert not tmp.exists()


def test_clean_stem_strips_reserved_characters():
    assert safeio.clean_stem('a<b>:c"/d\\e|f?g*') == "a_b__c__d_e_f_g_"
    assert safeio.clean_stem("  ...  ") == "dokumen"


def test_operations_leave_source_untouched(digital_pdf, out_dir):
    before = sha(digital_pdf)
    ops.rotate(digital_pdf, 90, out_dir=out_dir)
    ops.watermark(digital_pdf, "UJI", out_dir=out_dir)
    ops.sanitize(digital_pdf, out_dir=out_dir)
    assert sha(digital_pdf) == before
    assert not list(out_dir.glob(".~pdfm-*")), "temporary files must not be left behind"


def test_failed_operation_leaves_no_output(digital_pdf, out_dir):
    with pytest.raises(ops.OpError):
        ops.delete_pages(digital_pdf, "1-3", out_dir=out_dir)  # cannot delete every page
    assert not list(out_dir.iterdir())


def test_secrets_are_redacted():
    r = api.redact({"src": "a.pdf", "password": "x", "user_password": "y", "passwords": {"a": "b"}, "mode": "max"})
    assert r == {"src": "a.pdf", "password": "***", "user_password": "***", "passwords": "***", "mode": "max"}


def test_dispatch_rejects_unknown_parameters(digital_pdf):
    with pytest.raises(api.ParamError):
        api.dispatch("rotate", {"src": str(digital_pdf), "degrees": 90, "bogus": 1})
    with pytest.raises(api.ParamError):
        api.dispatch("rotate", {"src": "C:/tidak/ada.pdf", "degrees": 90})
    with pytest.raises(api.ParamError):
        api.dispatch("format_disk", {})
