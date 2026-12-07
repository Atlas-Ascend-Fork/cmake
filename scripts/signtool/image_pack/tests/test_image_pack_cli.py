# -----------------------------------------------------------------------------------------------------------
# Copyright (c) 2026 Huawei Technologies Co., Ltd.
# This program is free software, you can redistribute it and/or modify it under the terms and conditions of
# CANN Open Software License Agreement Version 2.0 (the "License").
# Please refer to the License for details. You may not use this file except in compliance with the License.
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND, EITHER EXPRESS OR IMPLIED,
# INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT, MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE.
# See LICENSE in the root of the software repository for the full text of the License.
# -----------------------------------------------------------------------------------------------------------

import runpy
import sys
from pathlib import Path

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "image_pack.py"


@pytest.fixture
def parse_args(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPT.parent))
    parser = runpy.run_path(str(SCRIPT))["get_args"]

    def parse(args):
        monkeypatch.setattr(sys, "argv", [str(SCRIPT), *args])
        return parser()

    return parse


def test_certtype_help_shows_supported_decimal_values(parse_args, capsys):
    with pytest.raises(SystemExit) as error:
        parse_args(["--help"])

    assert error.value.code == 0
    help_text = " ".join(capsys.readouterr().out.split())
    assert "1 = community, 2 = client, 4294967295 = hardware (default)" in help_text


@pytest.mark.parametrize("value", [1, 2, 4294967295])
def test_certtype_accepts_decimal_values(parse_args, value):
    assert parse_args(["-certtype", str(value)]).certtype == value


def test_certtype_default_is_hardware(parse_args):
    assert parse_args([]).certtype == 4294967295
