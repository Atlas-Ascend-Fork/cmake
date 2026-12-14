# -----------------------------------------------------------------------------------------------------------
# Copyright (c) 2026 Huawei Technologies Co., Ltd.
# This program is free software, you can redistribute it and/or modify it under the terms and conditions of
# CANN Open Software License Agreement Version 2.0 (the "License").
# Please refer to the License for details. You may not use this file except in compliance with the License.
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND, EITHER EXPRESS OR IMPLIED,
# INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT, MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE.
# See LICENSE in the root of the software repository for the full text of the License.
# -----------------------------------------------------------------------------------------------------------

import hashlib
import importlib.util
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "ini_gen.py"
SPEC = importlib.util.spec_from_file_location("ini_gen", SCRIPT)
ini_gen = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ini_gen)


@pytest.fixture(name="out_dir")
def make_out_dir(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    return out


def write_xml(tmp_path, *images):
    root = ET.Element("image_info")
    for attrib in images:
        ET.SubElement(root, "image", attrib=attrib)
    xml = tmp_path / "images.xml"
    ET.ElementTree(root).write(xml)
    return xml


def run_gen_ini(monkeypatch, xml):
    monkeypatch.setattr(sys, "argv", ["ini_gen.py", "-in_xml", str(xml)])
    return ini_gen.gen_ini()


def expected_ini(tag, content):
    return f"{tag},   {hashlib.sha256(content).hexdigest()};\n"


def test_gen_ini_writes_tag_named_ini_with_sha256(tmp_path, monkeypatch, out_dir):
    image = tmp_path / "boot.bin"
    image.write_bytes(b"boot")
    xml = write_xml(tmp_path, {"path": str(image), "out": str(out_dir), "tag": "boot"})

    assert run_gen_ini(monkeypatch, xml) == 0
    assert (out_dir / "boot.ini").read_text() == expected_ini("boot", b"boot")


def test_gen_ini_hashes_image_larger_than_one_read_block(
    tmp_path, monkeypatch, out_dir
):
    content = b"\x00" * 4096 + b"\xff" * 4096 + b"tail"
    image = tmp_path / "boot.bin"
    image.write_bytes(content)
    xml = write_xml(tmp_path, {"path": str(image), "out": str(out_dir), "tag": "boot"})

    assert run_gen_ini(monkeypatch, xml) == 0
    assert (out_dir / "boot.ini").read_text() == expected_ini("boot", content)


def test_gen_ini_uses_ini_name_for_file_and_tag_for_content(
    tmp_path, monkeypatch, out_dir
):
    image = tmp_path / "boot.bin"
    image.write_bytes(b"boot")
    xml = write_xml(
        tmp_path,
        {"path": str(image), "out": str(out_dir), "tag": "boot", "ini_name": "custom"},
    )

    assert run_gen_ini(monkeypatch, xml) == 0
    assert [p.name for p in out_dir.iterdir()] == ["custom.ini"]
    assert (out_dir / "custom.ini").read_text() == expected_ini("boot", b"boot")


def test_gen_ini_writes_one_ini_per_image(tmp_path, monkeypatch, out_dir):
    images = {"boot": b"boot-image", "kernel": b"kernel-image"}
    for tag, content in images.items():
        (tmp_path / f"{tag}.bin").write_bytes(content)
    xml = write_xml(
        tmp_path,
        *(
            {"path": str(tmp_path / f"{tag}.bin"), "out": str(out_dir), "tag": tag}
            for tag in images
        ),
    )

    assert run_gen_ini(monkeypatch, xml) == 0
    assert sorted(p.name for p in out_dir.iterdir()) == ["boot.ini", "kernel.ini"]
    for tag, content in images.items():
        assert (out_dir / f"{tag}.ini").read_text() == expected_ini(tag, content)


def test_gen_ini_without_images_writes_nothing(tmp_path, monkeypatch, out_dir):
    xml = write_xml(tmp_path)

    assert run_gen_ini(monkeypatch, xml) == 0
    assert list(out_dir.iterdir()) == []


def test_gen_ini_returns_minus_one_when_hash_is_empty(tmp_path, monkeypatch, out_dir):
    image = tmp_path / "boot.bin"
    image.write_bytes(b"boot")
    xml = write_xml(tmp_path, {"path": str(image), "out": str(out_dir), "tag": "boot"})
    monkeypatch.setattr(ini_gen, "cal_image_hash", lambda _: "")

    assert run_gen_ini(monkeypatch, xml) == -1
    assert list(out_dir.iterdir()) == []


def test_gen_ini_missing_image_file_raises(tmp_path, monkeypatch, out_dir):
    xml = write_xml(
        tmp_path,
        {"path": str(tmp_path / "missing.bin"), "out": str(out_dir), "tag": "boot"},
    )

    with pytest.raises(FileNotFoundError):
        run_gen_ini(monkeypatch, xml)


@pytest.mark.parametrize("missing", ["path", "out", "tag"])
def test_gen_ini_missing_required_attribute_raises_key_error(
    tmp_path, monkeypatch, out_dir, missing
):
    image = tmp_path / "boot.bin"
    image.write_bytes(b"boot")
    attrib = {"path": str(image), "out": str(out_dir), "tag": "boot"}
    del attrib[missing]
    xml = write_xml(tmp_path, attrib)

    with pytest.raises(KeyError, match=missing):
        run_gen_ini(monkeypatch, xml)
