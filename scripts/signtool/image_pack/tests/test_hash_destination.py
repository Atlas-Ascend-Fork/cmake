# -----------------------------------------------------------------------------------------------------------
# Copyright (c) 2026 Huawei Technologies Co., Ltd.
# This program is free software, you can redistribute it and/or modify it under the terms and conditions of
# CANN Open Software License Agreement Version 2.0 (the "License").
# Please refer to the License for details. You may not use this file except in compliance with the License.
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND, EITHER EXPRESS OR IMPLIED,
# INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT, MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE.
# See LICENSE in the root of the software repository for the full text of the License.
# -----------------------------------------------------------------------------------------------------------
import importlib.util
from pathlib import Path
import sys
import pytest

spec = importlib.util.spec_from_file_location(
    "ini_gen", Path(__file__).parents[1] / "ini_gen.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


@pytest.mark.parametrize(
    "xml_content",
    [
        "<wrong/>",
        "<broken",
    ],
)
def test_get_args_rejects_invalid_in_xml(tmp_path, monkeypatch, xml_content):
    xml = tmp_path / "bad.xml"
    xml.write_text(xml_content)
    monkeypatch.setattr(sys, "argv", ["ini_gen.py", "-in_xml", str(xml)])
    with pytest.raises(SystemExit) as exc:
        module.get_args()
    assert exc.value.code == 2


def test_get_args_rejects_missing_in_xml_file(tmp_path, monkeypatch):
    monkeypatch.setattr(
        sys, "argv", ["ini_gen.py", "-in_xml", str(tmp_path / "missing.xml")]
    )
    with pytest.raises(SystemExit) as exc:
        module.get_args()
    assert exc.value.code == 2


@pytest.mark.parametrize(
    "extra_args",
    [
        ["--hash_list"],
        ["--hash_update", "data"],
    ],
)
def test_get_args_requires_paired_hash_arguments(tmp_path, monkeypatch, extra_args):
    xml = tmp_path / "images.xml"
    xml.write_text("<image_info/>")
    monkeypatch.setattr(sys, "argv", ["ini_gen.py", "-in_xml", str(xml), *extra_args])
    with pytest.raises(SystemExit) as exc:
        module.get_args()
    assert exc.value.code == 2
