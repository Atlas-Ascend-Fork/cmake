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

"""install_common_parser.sh 非多版本安装与拷贝路径必须依据全局 INSTALL_FOR_ALL 设置文件权限。"""

import os
import shutil
import stat
import subprocess
from pathlib import Path
from typing import Optional

import pytest

PARSER_PATH = Path(__file__).resolve().parents[1] / "install_common_parser.sh"

FILELIST_CONTENT = (
    "NA,mkdir,NA,lib,FALSE,750,NA,all,NA,all,N,FALSE,NA,demo,NA,all\n"
    "NA,copy,lib/libdemo.so,lib/libdemo.so,FALSE,640,NA,all,NA,all,N,FALSE,NA,demo,NA,all\n"
    "NA,mkdir,NA,bin,FALSE,750,NA,all,NA,all,N,FALSE,NA,demo,NA,all\n"
    "NA,copy,bin/run.sh,bin/run.sh,FALSE,750,NA,all,NA,all,N,FALSE,NA,demo,NA,all\n"
    "NA,mkdir,NA,tools/bin,FALSE,750,NA,all,NA,all,N,FALSE,NA,demo,NA,all\n"
    "NA,copy,tools/bin/mytool,tools/bin/mytool,FALSE,750,NA,all,NA,all,N,FALSE,NA,demo,NA,all\n"
    "NA,mkdir,NA,x86_64-linux/bin,FALSE,750,NA,all,NA,all,N,FALSE,NA,demo,NA,all\n"
    "NA,copy,x86_64-linux/bin/app,x86_64-linux/bin/app,FALSE,750,NA,all,NA,all,N,FALSE,NA,demo,NA,all\n"
)


def _prepare_fixture(tmp_path: Path) -> tuple[Path, Path, Path]:
    src = tmp_path / "src"
    dst = tmp_path / "dst"
    for subdir in ("lib", "bin", "tools/bin", "x86_64-linux/bin"):
        (src / subdir).mkdir(parents=True, exist_ok=True)
    dst.mkdir()

    (src / "lib" / "libdemo.so").write_text("dummy", encoding="utf-8", newline="\n")
    (src / "bin" / "run.sh").write_text(
        "#!/bin/sh\necho ok\n", encoding="utf-8", newline="\n"
    )
    (src / "tools" / "bin" / "mytool").write_text(
        "#!/bin/sh\necho tool\n", encoding="utf-8", newline="\n"
    )
    (src / "x86_64-linux" / "bin" / "app").write_text(
        "#!/bin/sh\necho app\n", encoding="utf-8", newline="\n"
    )

    filelist = tmp_path / "filelist.csv"
    filelist.write_text(FILELIST_CONTENT, encoding="utf-8", newline="\n")
    return src, dst, filelist


def _create_chmod_spy(tmp_path: Path) -> tuple[Path, Path]:
    real_chmod = shutil.which("chmod")
    if real_chmod is None:
        pytest.skip("chmod is required")

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    log_path = tmp_path / "chmod.log"
    wrapper = bin_dir / "chmod"
    wrapper.write_text(
        "#!/bin/sh\n"
        'mode=""\n'
        'for arg in "$@"; do\n'
        '    case "${arg}" in\n'
        "        -*) continue ;;\n"
        "    esac\n"
        '    if [ -z "${mode}" ]; then\n'
        '        mode="${arg}"\n'
        "    else\n"
        f'        printf "%s\\t%s\\n" "${{mode}}" "${{arg}}" >> "{log_path.as_posix()}"\n'
        "    fi\n"
        "done\n"
        f'exec "{Path(real_chmod).as_posix()}" "$@"\n',
        encoding="utf-8",
        newline="\n",
    )
    wrapper.chmod(0o755)
    return bin_dir, log_path


def _build_env(spy_dir: Path, env_lowercase: Optional[str]) -> dict[str, str]:
    env = {
        **os.environ,
        "PATH": f"{spy_dir}{os.pathsep}{os.environ.get('PATH', '')}",
    }
    if env_lowercase is None:
        env.pop("install_for_all", None)
    else:
        env["install_for_all"] = env_lowercase
    return env


def _parse_chmod_log(log_path: Path) -> dict[str, str]:
    modes: dict[str, str] = {}
    if not log_path.is_file():
        return modes
    for line in log_path.read_text(encoding="utf-8").splitlines():
        parts = line.split("\t", 1)
        if len(parts) == 2:
            modes[parts[1]] = parts[0]
    return modes


def _supports_posix_file_modes(tmp_path: Path) -> bool:
    probe = tmp_path / ".posix_mode_probe"
    probe.write_text("", encoding="utf-8")
    os.chmod(probe, 0o640)
    return stat.S_IMODE(probe.stat().st_mode) == 0o640


def _assert_file_modes(
    dst: Path,
    log_path: Path,
    expected_pair: tuple[str, str],
    check_stat: bool,
) -> None:
    file_mod, exec_mod = expected_pair
    expected = {
        "lib/libdemo.so": file_mod,
        "bin/run.sh": exec_mod,
        "tools/bin/mytool": exec_mod,
        "x86_64-linux/bin/app": exec_mod,
    }
    recorded = _parse_chmod_log(log_path)
    for rel_path, expected_mode in expected.items():
        installed = dst / rel_path
        assert installed.is_file(), rel_path
        assert recorded.get(f"./{rel_path}") == expected_mode, (rel_path, recorded)
        if check_stat:
            actual_mode = f"{stat.S_IMODE(installed.stat().st_mode):o}"
            assert actual_mode == expected_mode, rel_path


def _run_sourced_bash(
    tmp_path: Path,
    install_for_all_global: str,
    env_lowercase: Optional[str],
    call_stmt: str,
) -> tuple[Path, Path]:
    bash = shutil.which("bash")
    if bash is None:
        pytest.skip("bash is required")

    src, dst, filelist = _prepare_fixture(tmp_path)
    spy_dir, log_path = _create_chmod_spy(tmp_path)
    env = _build_env(spy_dir, env_lowercase)
    script = (
        "umask 022\n"
        f'source "{PARSER_PATH.as_posix()}" source\n'
        'PKG_ARCH="x86_64"\n'
        f'INSTALL_FOR_ALL="{install_for_all_global}"\n'
        + call_stmt.format(dst=dst.as_posix(), filelist=filelist.as_posix())
        + "\n"
    )
    completed = subprocess.run(
        [bash, "-c", script],
        cwd=src,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
    return dst, log_path


@pytest.mark.parametrize(
    ("install_for_all_global", "env_lowercase", "expected_pair"),
    [
        ("y", None, ("644", "755")),
        ("", "y", ("640", "750")),
    ],
)
def test_do_copy_files_uses_global_install_for_all(
    tmp_path: Path,
    install_for_all_global: str,
    env_lowercase: Optional[str],
    expected_pair: tuple[str, str],
) -> None:
    """do_copy_files 必须读取全局 INSTALL_FOR_ALL，不受未定义或外部小写 install_for_all 影响。"""
    dst, log_path = _run_sourced_bash(
        tmp_path,
        install_for_all_global,
        env_lowercase,
        'do_copy_files "full" "{dst}" "{filelist}" "demo" "all n all"',
    )
    _assert_file_modes(
        dst,
        log_path,
        expected_pair,
        _supports_posix_file_modes(tmp_path),
    )


@pytest.mark.parametrize(
    ("install_for_all_global", "env_lowercase", "expected_pair"),
    [
        ("y", None, ("644", "755")),
        ("", "y", ("640", "750")),
    ],
)
def test_version_install_respects_install_for_all(
    tmp_path: Path,
    install_for_all_global: str,
    env_lowercase: Optional[str],
    expected_pair: tuple[str, str],
) -> None:
    """非多版本 version_install 在 --install_for_all 下应为常规文件与可执行文件赋予 644/755。"""
    dst, log_path = _run_sourced_bash(
        tmp_path,
        install_for_all_global,
        env_lowercase,
        'version_install "full" "{dst}" "{filelist}" '
        '"demo" "all n all" "" "" "" "" "" "" "" "n"',
    )
    _assert_file_modes(
        dst,
        log_path,
        expected_pair,
        _supports_posix_file_modes(tmp_path),
    )


@pytest.mark.parametrize(
    ("shell_name", "mode_flag", "with_flag", "expected_pair"),
    [
        ("sh", "--install", True, ("644", "755")),
        ("dash", "--install", True, ("644", "755")),
        ("bash", "--install", True, ("644", "755")),
        ("sh", "--simple-install", True, ("644", "755")),
        ("sh", "--copy", True, ("644", "755")),
        ("sh", "--install", False, ("640", "750")),
    ],
)
def test_cli_non_multiversion_install_for_all_permissions(
    tmp_path: Path,
    shell_name: str,
    mode_flag: str,
    with_flag: bool,
    expected_pair: tuple[str, str],
) -> None:
    """CLI 非多版本 --install/--simple-install/--copy 组合 --install_for_all 必须正确赋权。"""
    if shutil.which("flock") is None:
        pytest.skip("flock is required")
    shell = shutil.which(shell_name)
    if shell is None:
        pytest.skip(f"{shell_name} is required")

    src, dst, filelist = _prepare_fixture(tmp_path)
    spy_dir, log_path = _create_chmod_spy(tmp_path)
    env = _build_env(spy_dir, None if with_flag else "y")

    args = [
        shell,
        "-c",
        'umask 022 && exec "$0" "$@"',
        Path(shell).as_posix(),
        PARSER_PATH.as_posix(),
        mode_flag,
        "--arch=x86_64",
        "--package=demo",
    ]
    if with_flag:
        args.append("--install_for_all")
    args.extend(["full", dst.as_posix(), filelist.as_posix()])

    completed = subprocess.run(
        args,
        cwd=src,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )

    assert completed.returncode == 0, completed.stdout + completed.stderr
    _assert_file_modes(
        dst,
        log_path,
        expected_pair,
        _supports_posix_file_modes(tmp_path),
    )
