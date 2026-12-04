# -----------------------------------------------------------------------------------------------------------
# Copyright (c) 2026 Huawei Technologies Co., Ltd.
# This program is free software, you can redistribute it and/or modify it under the terms and conditions of
# CANN Open Software License Agreement Version 2.0 (the "License").
# Please refer to the License for details. You may not use this file except in compliance with the License.
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND, EITHER EXPRESS OR IMPLIED,
# INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT, MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE.
# See LICENSE in the root of the software repository for the full text of the License.
# -----------------------------------------------------------------------------------------------------------

from argparse import Namespace
from unittest.mock import Mock

from mix_multi_arch_run_pkgs import Logger, MixCommand, Prepare, SceneInfo


def test_mix_rejects_arch_filter_matching_neither_package(monkeypatch):
    command = MixCommand(Namespace(arch=["riscv64"], makeself="makeself", clean=False))
    command.logger = Logger(Mock(), Mock(), Mock())
    monkeypatch.setattr(Prepare, "decompress_run", lambda self: None)
    monkeypatch.setattr(
        Prepare,
        "get_scene_info",
        lambda self: SceneInfo(self.filepath[:-4], "scene.info"),
    )
    mix = Mock()
    monkeypatch.setattr("mix_multi_arch_run_pkgs.Mix", mix)

    assert not command.mix_process("aarch64.run", "x86_64.run")
    command.logger.error.assert_called_once()
    mix.assert_not_called()
