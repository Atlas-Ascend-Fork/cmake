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

"""检查构建依赖。"""

import argparse
import logging
import os
import re
import shutil
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from typing import Iterator, List, NamedTuple, Optional


class Receiver(NamedTuple):
    """消息接收器。"""

    warn_msgs: List[str]
    err_msgs: List[str]


class PkgInfo(NamedTuple):
    """已装包的版本信息。

    version 为 strip 后缀后的主版本号（比较用）；raw_version 保留原始
    Version 串（含 beta.N 等预发布阶段号，仅用于告警文案排障）。
    """

    version: str
    release_channel: Optional[str]
    timestamp: Optional[str]
    raw_version: str


# 渠道容差 = 渠道发布周期（静态表，无用户配置）：weekly 族 7 天、预发布族 30 天。
CHANNEL_AGE_LIMIT_DAYS = {
    "weekly": 7,
    "nightly": 7,
    "daily": 7,
    "dev": 7,
    "beta": 30,
    "rc": 30,
    "alpha": 30,
}
# weekly 族与预发布渠道对所有构建仓生效；release/preview 及缺失/异常值豁免（fail-open）。
WEEKLY_CHANNELS = frozenset({"weekly", "nightly", "daily", "dev"})
PRE_RELEASE_CHANNELS = frozenset({"beta", "rc", "alpha"})
# 回退模式时间锚：与 timestamp 生成端一致（UTC+8）。
_UTC8 = timezone(timedelta(hours=8))
# 时间戳日期：前 8 位数字后接 _ 或结尾（兼容 18 位毫秒、tag 派生 15 位、8 位日期）。
_BUILD_DATE_PATTERN = re.compile(r"^(\d{8})(?:_|$)")
# 构建仓自身版本的预发布后缀（与产出侧 generate_version_info.py 的 _PRERELEASE_PATTERN
# 为同一契约，两侧同步修改并以相同测试向量固化）。
_SELF_PRERELEASE_PATTERN = re.compile(r"-(beta|rc|alpha)(?:[.\-]|\d|$)")
# 主版本号：点分数字（用于校验 self_version 可解析）。
_VERSION_MAIN_PATTERN = re.compile(r"^\d+(?:\.\d+)*$")


def parse_version_line(line: str) -> str:
    """解析版本行。"""
    version = line.strip().split("=", maxsplit=1)[1]
    return version.split("-")[0]


def parse_version_main(version: str) -> Optional[str]:
    """解析版本串的主版本号（'-' 前截断），非点分数字格式返回 None。"""
    main = version.split("-")[0]
    if not _VERSION_MAIN_PATTERN.match(main):
        return None
    return main


def parse_version_suffix(version: str) -> Optional[str]:
    """检测版本串的预发布后缀（beta/rc/alpha），无则返回 None。

    与产出侧 parse_version_prerelease 同一契约：先做小写归一，大写后缀
    （如 9.2.0-BETA.1）同样识别为预发布。
    """
    match = _SELF_PRERELEASE_PATTERN.search(version.lower())
    return match.group(1) if match else None


def parse_build_date(timestamp: Optional[str]) -> Optional[date]:
    """解析时间戳前 8 位为日期，缺失/非法返回 None。"""
    if not timestamp:
        return None
    match = _BUILD_DATE_PATTERN.match(timestamp.strip())
    if not match:
        return None
    try:
        return datetime.strptime(match.group(1), "%Y%m%d").date()
    except ValueError:
        return None


def parse_code_date(code_date: Optional[str]) -> Optional[date]:
    """解析 --code-date（YYYY-MM-DD），空或非法返回 None（走回退模式）。"""
    if not code_date:
        return None
    try:
        return datetime.strptime(code_date.strip(), "%Y-%m-%d").date()
    except ValueError:
        return None


def probe_code_date(project_dir: Optional[str]) -> Optional[date]:
    """从源码目录探测代码日期（git HEAD 提交日，浅克隆可用）。

    git 不可得/非 git 检出/无提交/执行失败均返回 None，调用方走回退模式。
    另要求源码目录即 git 仓根（rev-parse --show-toplevel 一致）：嵌套/父仓
    （如 tarball 解压于某 git 仓内）的 HEAD 与本组件内容无关、锚点不可信，
    同样回退并记 debug 日志。
    """
    if not project_dir or not shutil.which("git"):
        return None
    try:
        result = subprocess.run(
            ["git", "-C", project_dir, "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
            check=True,
            timeout=30,
        )
        if os.path.realpath(result.stdout.strip()) != os.path.realpath(project_dir):
            logging.debug(
                "Skip code date probe for %s: enclosing git repo %s is not the project itself",
                project_dir,
                result.stdout.strip(),
            )
            return None
        result = subprocess.run(
            ["git", "-C", project_dir, "log", "-1", "--format=%cI"],
            capture_output=True,
            text=True,
            check=True,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        logging.debug(
            "Code date probe failed for %s, fall back to wall clock", project_dir
        )
        return None
    return parse_code_date(result.stdout.strip()[:10])


def get_version_info_path(ascend_install_path: str, name: str) -> str:
    """获取version.info文件路径。"""
    return os.path.join(ascend_install_path, "share", "info", name, "version.info")


def _resolve_version_info_path(ascend_install_path: str, name: str) -> str:
    """获取version.info文件路径（兼容 acl-extend/graph-autofusion 目录名映射）。"""
    if name in ["acl-extend", "graph-autofusion"]:
        filepath = get_version_info_path(ascend_install_path, name.replace("-", "_"))
        if not os.path.isfile(filepath):
            filepath = get_version_info_path(ascend_install_path, name)
    else:
        filepath = get_version_info_path(ascend_install_path, name)
    return filepath


def read_pkg_info(
    recv: Receiver, ascend_install_path: str, name: str
) -> Optional[PkgInfo]:
    """读取包的版本、发布渠道与时间戳。"""
    filepath = _resolve_version_info_path(ascend_install_path, name)

    if not os.path.isfile(filepath):
        recv.err_msgs.append(f"{filepath} does not exist in read_pkg_info!")
        return None

    version = None
    raw_version = None
    release_channel = None
    timestamp = None
    with open(filepath, encoding="utf-8") as file:
        for line in file:
            if version is None and line.startswith("Version="):
                raw_version = line.strip().split("=", maxsplit=1)[1]
                version = parse_version_line(line)
            elif line.startswith("release_channel="):
                # 值内空白容忍（strip），防 'release_channel= weekly' 落入白名单外被静默豁免
                release_channel = line.strip().split("=", maxsplit=1)[1].strip().lower()
            elif line.startswith("timestamp="):
                timestamp = line.strip().split("=", maxsplit=1)[1]

    if version is None:
        recv.err_msgs.append(
            f"The version field was not found in {filepath} in read_pkg_info!"
        )
        return None
    return PkgInfo(version, release_channel, timestamp, raw_version)


def read_pkg_version(
    recv: Receiver, ascend_install_path: str, name: str
) -> Optional[str]:
    """读取包版本（read_pkg_info 的薄包装，仅为兼容保留；新代码请用 read_pkg_info）。"""
    info = read_pkg_info(recv, ascend_install_path, name)
    return info.version if info is not None else None


def check_build_dep_item(version: str, dep: str) -> bool:
    """检查构建依赖项。"""

    def split_version(version: str) -> List[int]:
        return [int(num) for num in version.split(".")]

    def check_ge() -> bool:
        for req, rel in zip(dep_parts, version_parts):
            if req > rel:
                return False
            if rel > req:
                return True
        return True

    def check_gt() -> bool:
        for req, rel in zip(dep_parts, version_parts):
            if req > rel:
                return False
            if rel > req:
                return True
        return False

    def check_le() -> bool:
        for req, rel in zip(dep_parts, version_parts):
            if rel > req:
                return False
            if req > rel:
                return True
        return True

    def check_lt() -> bool:
        for req, rel in zip(dep_parts, version_parts):
            if rel > req:
                return False
            if req > rel:
                return True
        return False

    def check_eq() -> bool:
        for req, rel in zip(dep_parts, version_parts):
            if req != rel:
                return False
        return True

    version_parts = split_version(version)

    if dep.startswith(">="):
        dep = dep[2:]
        check_func = check_ge
    elif dep.startswith(">"):
        dep = dep[1:]
        check_func = check_gt
    elif dep.startswith("<="):
        dep = dep[2:]
        check_func = check_le
    elif dep.startswith("<"):
        dep = dep[1:]
        check_func = check_lt
    else:
        check_func = check_eq

    dep_parts = split_version(dep)

    if check_func is check_eq:
        # 短依赖仍按前缀匹配；安装版本缺失的显式组件按 0 比较。
        if len(version_parts) < len(dep_parts):
            version_parts.extend([0] * (len(dep_parts) - len(version_parts)))
        return check_func()

    if len(dep_parts) < len(version_parts):
        dep_parts.extend([0] * (len(version_parts) - len(dep_parts)))
    elif len(dep_parts) > len(version_parts):
        version_parts.extend([0] * (len(dep_parts) - len(version_parts)))

    return check_func()


def check_build_dep(version: str, dep_info: str) -> bool:
    """检查构建依赖。"""

    def check_range(dep: str, deps_iter: Iterator[str]) -> bool:
        result = check_build_dep_item(version, dep)
        for dep in deps_iter:
            if dep.startswith("<") or dep.startswith("<="):
                return result and check_build_dep_item(version, dep)
            result &= check_build_dep_item(version, dep)
        return result

    deps = [dep.strip() for dep in dep_info.split(",")]
    deps_iter = iter(deps)

    for dep in deps_iter:
        if dep.startswith(">=") or dep.startswith(">"):
            result = check_range(dep, deps_iter)
        else:
            result = check_build_dep_item(version, dep)
        if result:
            return True
    return False


def _upgrade_hint(pkg: str, release_channel: str) -> str:
    """按发布渠道给出可执行的升级指引。

    基底包本身是否支持独立升级无法从构建方判定，统一以整体升级为主、
    独立升级仅作可选动作提及，不作断言。
    """
    if release_channel in PRE_RELEASE_CHANNELS:
        return (
            f" install a newer pre-release or weekly build containing {pkg}, "
            "or use the matching formal release"
        )
    return (
        f" upgrade the CANN toolkit to a newer weekly build, or independently "
        f"upgrade {pkg} to its latest build if it provides standalone upgrade "
        "packages, or build the components together from source"
    )


def _same_version_line(left: str, right: str) -> bool:
    """版本线比较：逐段数值比较、短侧截断的前缀语义（与 check_eq 一致）。

    '9.2' 与 '9.2.0'、'9.2.0' 与 '9.2.0.1'（独立升级子包第 4 位）视为同线，
    避免 2 段/4 段形态的跨线误报。
    """
    left_parts = [int(part) for part in left.split(".")]
    right_parts = [int(part) for part in right.split(".")]
    return all(x == y for x, y in zip(left_parts, right_parts))


def check_freshness(
    recv: Receiver,
    pkg: str,
    info: PkgInfo,
    code_date: Optional[date] = None,
    now: Optional[datetime] = None,
    self_version: Optional[str] = None,
) -> None:
    """对开发版/预发布基底执行时效检查（渠道豁免 → 版本线判定 → 日期新鲜度）。

    仅告警不阻断。code_date 为被构建仓代码日期（git HEAD 提交日），缺失时走回退
    模式（墙钟，UTC+8，与 timestamp 生成端同时区）；now 可注入供测试。
    """
    # code_date 支持字符串形态（'YYYY-MM-DD'），便于函数直调方；非法视作未提供
    if isinstance(code_date, str):
        code_date = parse_code_date(code_date)
    # 告警文案用原始版本串（含预发布阶段号），比较仍用 strip 后的 version
    base_version = info.raw_version or info.version
    # ① 渠道豁免：weekly 族与预发布族对所有构建仓生效；其余豁免（fail-open）。
    if info.release_channel in WEEKLY_CHANNELS:
        limit = CHANNEL_AGE_LIMIT_DAYS[info.release_channel]
    elif info.release_channel in PRE_RELEASE_CHANNELS:
        limit = CHANNEL_AGE_LIMIT_DAYS[info.release_channel]
        # ② 版本线判定：self_version 缺失/非法视作同线且无后缀（维持检查，不静默放行）。
        self_line = parse_version_main(self_version) if self_version else None
        if self_line is not None and not _same_version_line(self_line, info.version):
            recv.warn_msgs.append(
                f"Build dependency version line mismatch! {pkg} is a "
                f"{info.release_channel} build of version {base_version} "
                f"(version line {info.version}), but the current source is "
                f"{self_version} (version line {self_line}). Please use a "
                f"{self_line} pre-release or formal base, or the latest "
                f"weekly build."
            )
            return
        if self_line is not None and parse_version_suffix(self_version):
            # 同线且构建仓带预发布后缀：配套自洽（发布后 cherry-pick 不误报），放行。
            return
    else:
        return

    # ③ 日期新鲜度。
    build_date = parse_build_date(info.timestamp)
    if build_date is None:
        recv.warn_msgs.append(
            f"Build dependency freshness cannot be verified! {pkg} is a "
            f"{info.release_channel} build of version {base_version}, but its "
            f"build time cannot be determined from version.info. Please "
            f"reinstall or upgrade {pkg} from an official build whose "
            f"version.info contains a valid timestamp."
        )
        return
    if code_date is not None:
        # 精确模式：基底落后代码超过渠道容差（= 渠道发布周期）才提示。
        lag = (code_date - build_date).days
        if lag > limit:
            recv.warn_msgs.append(
                f"Build dependency is outdated! {pkg} is a {info.release_channel} "
                f"build of version {base_version} created on "
                f"{build_date.isoformat()}, which is {lag} days behind the "
                f"source code date {code_date.isoformat()} and exceeds the "
                f"{limit}-day limit. Please"
                f"{_upgrade_hint(pkg, info.release_channel)}."
            )
        return
    # 回退模式：距今超过渠道容差提示（自然日差值，构建当日算第 0 天）。
    now = now or datetime.now(_UTC8)
    age = (now.date() - build_date).days
    if age > limit:
        recv.warn_msgs.append(
            f"Build dependency is outdated! {pkg} is a {info.release_channel} "
            f"build of version {base_version} created on "
            f"{build_date.isoformat()} ({age} days ago), which exceeds the "
            f"{limit}-day limit. The source code date is unavailable (e.g. not "
            f"a git checkout), so the age is assessed against the current "
            f"time. Please"
            f"{_upgrade_hint(pkg, info.release_channel)}."
        )


def check_build_deps(
    recv: Receiver,
    ascend_install_path: str,
    deps: list,
    code_date: Optional[date] = None,
    self_version: Optional[str] = None,
):
    """检查构建依赖（版本约束比对通过后追加时效检查）。"""
    deps_iter = iter(deps)
    for dep_pkg in deps_iter:
        dep_info = next(deps_iter)
        info = read_pkg_info(recv, ascend_install_path, dep_pkg)
        if info is None or not info.version:
            continue
        try:
            if not check_build_dep(info.version, dep_info):
                warn_msg = (
                    "Check build dependency failed! "
                    f"Required {dep_pkg} version is {dep_info}, but {dep_pkg} version is {info.version}."
                )
                recv.warn_msgs.append(warn_msg)
            else:
                check_freshness(
                    recv,
                    dep_pkg,
                    info,
                    code_date=code_date,
                    self_version=self_version,
                )
        except ValueError:
            err_msg = f"Check build dependency error! version is {info.version}, dep_info is {dep_info}."
            recv.err_msgs.append(err_msg)


def main():
    """主流程。"""
    parser = argparse.ArgumentParser()
    parser.add_argument("ascend_install_path", help="Ascend install path.")
    parser.add_argument("deps", nargs="*", help="Dependency information.")
    parser.add_argument(
        "--code-date",
        default="",
        help="Code date (YYYY-MM-DD); takes precedence over the git probe.",
    )
    parser.add_argument(
        "--project-dir",
        default="",
        help="Project source dir; its git HEAD commit date is probed as the code date when --code-date is absent.",
    )
    parser.add_argument(
        "--self-version",
        default="",
        help="Version of the building repo, used for the pre-release version line check.",
    )
    args = parser.parse_args()

    logging.basicConfig(
        format=f"{os.path.basename(__file__)}: %(levelname)s: %(message)s"
    )
    if len(args.deps) % 2 != 0:
        logging.error("The deps argument must contain an even number of elements!")
        return False

    code_date = parse_code_date(args.code_date)
    if code_date is None:
        # 非空但解析失败：显式告警，防 CI 传参笔误静默换锚点（空串不告警）
        if args.code_date.strip():
            logging.warning(
                "Invalid --code-date %r (expect YYYY-MM-DD), "
                "falling back to the git probe or wall clock",
                args.code_date,
            )
        code_date = probe_code_date(args.project_dir)

    recv = Receiver([], [])
    check_build_deps(
        recv,
        args.ascend_install_path,
        args.deps,
        code_date=code_date,
        self_version=args.self_version or None,
    )

    if recv.warn_msgs:
        for warn_msg in recv.warn_msgs:
            logging.warning(warn_msg)

    if recv.err_msgs:
        for err_msg in recv.err_msgs:
            logging.error(err_msg)
        return False

    return True


if __name__ == "__main__":  # pragma: no cover
    if not main():
        sys.exit(1)
