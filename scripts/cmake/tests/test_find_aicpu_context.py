#!/usr/bin/env python3
# -*- coding: UTF-8 -*-
# -----------------------------------------------------------------------------------------------------------
# Copyright (c) 2026 Huawei Technologies Co., Ltd.
# This program is free software, you can redistribute it and/or modify it under the terms and conditions of
# CANN Open Software License Agreement Version 2.0 (the "License").
# Please refer to the License for details. You may not use this file except in compliance with the License.
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND, EITHER EXPRESS OR IMPLIED,
# INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT, MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE.
# See LICENSE in the root of the software repository for the full text of the License.
# -----------------------------------------------------------------------------------------------------------

"""Check standalone aicpu_context lookup without a Toolkit installation."""

import subprocess
import tempfile
import unittest
from pathlib import Path

CMAKE_ROOT = Path(__file__).resolve().parents[3]


class TestFindAicpuContext(unittest.TestCase):
    def test_standalone_lookup(self):
        for available, mode in (
            (True, "REQUIRED"),
            (False, "QUIET"),
            (False, "REQUIRED"),
        ):
            with (
                self.subTest(available=available, mode=mode),
                tempfile.TemporaryDirectory() as directory,
            ):
                project = Path(directory)
                prefix = project / "prefix"
                library = prefix / "lib64" / "libaicpu_context.a"
                if available:
                    library.parent.mkdir(parents=True)
                    library.touch()

                expected = "TRUE" if available else "FALSE"
                (project / "CMakeLists.txt").write_text(
                    "cmake_minimum_required(VERSION 3.16)\n"
                    "project(AicpuContextLookup NONE)\n"
                    f'list(PREPEND CMAKE_MODULE_PATH "{CMAKE_ROOT.as_posix()}/modules")\n'
                    f'set(CMAKE_PREFIX_PATH "{prefix.as_posix()}")\n'
                    "set(CMAKE_FIND_USE_CMAKE_ENVIRONMENT_PATH FALSE)\n"
                    "set(CMAKE_FIND_USE_SYSTEM_ENVIRONMENT_PATH FALSE)\n"
                    f"find_package(aicpu_context {mode} MODULE)\n"
                    f"if({expected})\n"
                    "  if(NOT aicpu_context_FOUND OR NOT TARGET aicpu_context)\n"
                    '    message(FATAL_ERROR "aicpu_context lookup should succeed")\n'
                    "  endif()\n"
                    "  get_target_property(location aicpu_context IMPORTED_LOCATION)\n"
                    f'  if(NOT location STREQUAL "{library.as_posix()}")\n'
                    '    message(FATAL_ERROR "Unexpected aicpu_context location")\n'
                    "  endif()\n"
                    "elseif(aicpu_context_FOUND OR TARGET aicpu_context)\n"
                    '  message(FATAL_ERROR "Missing aicpu_context must not create a target")\n'
                    "endif()\n",
                    encoding="utf-8",
                )
                result = subprocess.run(
                    [
                        "cmake",
                        "-S",
                        str(project),
                        "-B",
                        str(project / "build"),
                        "-G",
                        "Unix Makefiles",
                    ],
                    capture_output=True,
                    text=True,
                    check=False,
                    timeout=30,
                )
                output = result.stdout + result.stderr
                if available or mode == "QUIET":
                    self.assertEqual(result.returncode, 0, output)
                else:
                    self.assertNotEqual(result.returncode, 0, output)
                    self.assertIn("Could NOT find aicpu_context", output)
