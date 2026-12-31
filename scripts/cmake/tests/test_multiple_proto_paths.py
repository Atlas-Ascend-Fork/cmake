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

"""Regression tests for multiple --proto_path options in generate_cann_protobuf."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]


def _make_fake_protoc(tmp_path: Path, args_log: Path) -> Path:
    script = tmp_path / "fake_protoc.py"
    script.write_text(
        "import pathlib, sys\n"
        f"log = pathlib.Path({str(args_log)!r})\n"
        "log.write_text('\\n'.join(sys.argv[1:]) + '\\n', encoding='utf-8')\n"
        "out_dir = None\n"
        "proto = None\n"
        "for arg in sys.argv[1:]:\n"
        "    if arg.startswith('--cpp_out='):\n"
        "        out_dir = pathlib.Path(arg.split('=', 1)[1])\n"
        "    elif arg.endswith('.proto'):\n"
        "        proto = pathlib.Path(arg)\n"
        "assert out_dir is not None and proto is not None\n"
        "(out_dir / f'{proto.stem}.pb.cc').write_text('', encoding='utf-8')\n"
        "(out_dir / f'{proto.stem}.pb.h').write_text('', encoding='utf-8')\n",
        encoding="utf-8",
    )
    if sys.platform == "win32":
        wrapper = tmp_path / "fake_protoc.cmd"
        wrapper.write_text(f'@"{sys.executable}" "{script}" %*\r\n', encoding="utf-8")
        return wrapper
    wrapper = tmp_path / "fake_protoc.sh"
    wrapper.write_text(
        f'#!/bin/sh\nexec "{sys.executable}" "{script}" "$@"\n',
        encoding="utf-8",
    )
    wrapper.chmod(0o755)
    return wrapper


@pytest.mark.parametrize("swap", [False, True])
def test_multiple_proto_paths_preserved(tmp_path: Path, swap: bool) -> None:
    cmake = shutil.which("cmake") or pytest.skip("cmake is required")
    inc1 = tmp_path / "inc1"
    inc2 = tmp_path / "inc2"
    proto_dir = tmp_path / "proto"
    inc1.mkdir()
    inc2.mkdir()
    proto_dir.mkdir()
    (inc1 / "one.proto").write_text('syntax = "proto3";\n', encoding="utf-8")
    (inc2 / "two.proto").write_text('syntax = "proto3";\n', encoding="utf-8")
    (proto_dir / "main.proto").write_text('syntax = "proto3";\n', encoding="utf-8")

    args_log = tmp_path / "protoc_args.txt"
    fake_protoc = _make_fake_protoc(tmp_path, args_log)

    opt1 = f"--proto_path={inc1.as_posix()}"
    opt2 = f"--proto_path={inc2.as_posix()}"
    opts = [opt2, opt1] if swap else [opt1, opt2]

    (tmp_path / "CMakeLists.txt").write_text(
        f"""cmake_minimum_required(VERSION 3.16)
project(probe NONE)
include("{ROOT.as_posix()}/function/prepare.cmake")
add_executable(host_protoc IMPORTED)
set_target_properties(host_protoc PROPERTIES IMPORTED_LOCATION "{fake_protoc.as_posix()}")
generate_cann_protobuf(api sources headers TARGET "{opts[0]}" "{opts[1]}" proto/main.proto)
""",
        encoding="utf-8",
    )

    build = tmp_path / "build"
    subprocess.run(
        [cmake, "-S", str(tmp_path), "-B", str(build)],
        check=True,
        timeout=30,
    )
    subprocess.run(
        [cmake, "--build", str(build), "--target", "api"],
        check=True,
        timeout=30,
    )

    recorded = args_log.read_text(encoding="utf-8").splitlines()
    assert opt1 in recorded, f"Missing {opt1} in {recorded}"
    assert opt2 in recorded, f"Missing {opt2} in {recorded}"
    msg = f"Unexpected --proto_path order in {recorded}"
    assert recorded.index(opts[0]) < recorded.index(opts[1]), msg
