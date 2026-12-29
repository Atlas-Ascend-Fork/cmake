#!/usr/bin/env python3
# -*- coding: UTF-8 -*-
# -----------------------------------------------------------------------------------------------------------
# Copyright (c) 2025 Huawei Technologies Co., Ltd.
# This program is free software, you can redistribute it and/or modify it under the terms and conditions of
# CANN Open Software License Agreement Version 2.0 (the "License").
# Please refer to the License for details. You may not use this file except in compliance with the License.
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND, EITHER EXPRESS OR IMPLIED,
# INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT, MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE.
# See LICENSE in the root of the software repository for the full text of the License.
# -----------------------------------------------------------------------------------------------------------

"""filelist相关类。"""

import itertools
import os
from enum import IntEnum
from collections import Counter
from functools import partial
from itertools import chain, repeat
from operator import and_, attrgetter, contains, itemgetter, lt, methodcaller, ne, not_
from typing import Callable, Iterator, List, NamedTuple, Set, Tuple

from utils.pkg_utils import (
    FilelistError,
    GenerateFilelistError,
    conditional_apply,
    is_subdirectory,
    pairwise,
    swap_args,
    config_feature_to_string,
)
from utils.funcbase import (
    any_,
    constant,
    dispatch,
    identity,
    invoke,
    pipe,
    side_effect,
    star_apply,
)
from utils.comm_log import CommLog


class FileItem(NamedTuple):
    """文件条目"""

    module: str
    operation: str
    relative_path_in_pkg: str
    relative_install_path: str
    is_in_docker: str
    permission: str
    owner_group: str
    install_type: str
    softlink: List[str]
    feature: Set[str]
    is_common_path: str
    configurable: str
    hash_value: str
    block: str
    pkg_inner_softlink: List[str]
    chip: Set[str]
    is_dir: bool


def create_file_item(*args, **kwargs) -> FileItem:
    """创建文件条目。"""
    file_item = FileItem(*args, **kwargs)

    if not isinstance(file_item.feature, set):
        raise TypeError("The feature parameter should be a set.")
    if not isinstance(file_item.chip, set):
        raise TypeError("The chip parameter should be a set.")
    if not isinstance(file_item.softlink, list):
        raise TypeError("The softlink parameter should be a list.")
    if not isinstance(file_item.pkg_inner_softlink, list):
        raise TypeError("The pkg_inner_softlink parameter should be a list.")

    return file_item


# 文件列表
FileList = List[FileItem]


def soft_links_to_string(soft_links: List[str]) -> str:
    """软链接转换为字符串。"""
    if not soft_links:
        return "NA"
    return ";".join(soft_links)


def file_item_to_string(item: FileItem) -> str:
    """文件条目转换为字符串。"""
    return ",".join(
        [
            item.module,
            item.operation,
            item.relative_path_in_pkg,
            item.relative_install_path,
            item.is_in_docker,
            item.permission,
            item.owner_group,
            item.install_type,
            soft_links_to_string(item.softlink),
            config_feature_to_string(item.feature),
            item.is_common_path,
            item.configurable,
            item.hash_value,
            item.block,
            soft_links_to_string(item.pkg_inner_softlink),
            config_feature_to_string(item.chip),
        ]
    )


def get_filelist_header_string() -> str:
    """获取文件列表表头。"""
    return ",".join(
        [
            "module",
            "operation",
            "relative_path_in_pkg",
            "relative_install_path",
            "is_in_docker",
            "permission",
            "owner:group",
            "install_type",
            "softlink",
            "feature",
            "is_common_path",
            "configurable",
            "hash",
            "block",
            "pkg_inner_softlink",
            "chip",
        ]
    )


def get_soft_links_not_in_common_paths(
    filelist: FileList, target_env: str
) -> Iterator[List[str]]:
    for file_item_t in filelist:
        if is_subdirectory(target_env, file_item_t.relative_install_path):
            for softlink in file_item_t.softlink:
                if not is_subdirectory(target_env, softlink):
                    yield softlink


def fill_is_common_path(filelist: FileList, target_env: str) -> Iterator[FileItem]:
    """填充文件条目中是否为公共目录字段。"""
    soft_links = set(get_soft_links_not_in_common_paths(filelist, target_env))
    for file_item in filelist:
        if is_subdirectory(target_env, file_item.relative_install_path):
            yield file_item._replace(is_common_path="Y")
        else:
            is_soft_links_prefix = map(
                methodcaller("startswith", f"{file_item.relative_install_path}/"),
                soft_links,
            )
            if any(is_soft_links_prefix):
                yield file_item._replace(is_common_path="YY")
            else:
                yield file_item


def is_relative_install_path(path: str) -> bool:
    """是否为相对路径。"""
    if path.startswith("/"):
        return False
    return True


def is_specific_operations(file_item: FileItem, operations: List[str]) -> bool:
    """是否为特定的操作类型。"""
    if file_item.operation in operations:
        return True
    return False


def is_specific_install_type(file_item: FileItem, install_types: Set[str]) -> bool:
    """是否为特定的安装类型。"""
    item_install_types = set(file_item.install_type.split(";"))
    if "all" in item_install_types:
        return True
    if item_install_types & install_types:
        return True
    return False


def get_install_path_dirs(install_path: str) -> Iterator[str]:
    """获取安装路径父目录。"""
    install_path = os.path.dirname(install_path)
    while install_path not in ("", "/"):
        yield install_path
        install_path = os.path.dirname(install_path)


def get_missing_dir_set(filelist: FileList) -> Set[str]:
    """获取缺失目录集合。

    文件列表可能出现某一级目录缺失情况。
    如配置了file_info:aaa/bbb/ccc.txt，但只配置了dir_info:aaa，
    那么缺失dir_info:aaa/bbb
    """
    parent_dirs: Set[str] = invoke(
        pipe(
            dispatch(
                pipe(
                    partial(
                        filter,
                        partial(
                            is_specific_operations, operations={"copy", "copy_entity"}
                        ),
                    ),
                    partial(map, attrgetter("relative_install_path")),
                    partial(filter, is_relative_install_path),
                    set,
                    partial(map, get_install_path_dirs),
                    chain.from_iterable,
                ),
                pipe(
                    partial(map, attrgetter("softlink")),
                    chain.from_iterable,
                    partial(
                        filter,
                        pipe(
                            dispatch(
                                bool,
                                is_relative_install_path,
                                partial(ne, "NA"),
                            ),
                            all,
                        ),
                    ),
                    set,
                    partial(map, get_install_path_dirs),
                    chain.from_iterable,
                ),
                pipe(
                    partial(map, attrgetter("pkg_inner_softlink")),
                    chain.from_iterable,
                    partial(
                        filter,
                        pipe(
                            dispatch(
                                bool,
                                partial(ne, "NA"),
                            ),
                            all,
                        ),
                    ),
                    set,
                    partial(map, get_install_path_dirs),
                    chain.from_iterable,
                ),
            ),
            chain.from_iterable,
            set,
        ),
        filelist,
    )
    mkdir_installs: Set[str] = {
        file_item.relative_install_path
        for file_item in filter(
            partial(is_specific_operations, operations={"mkdir"}), filelist
        )
        if is_relative_install_path(file_item.relative_install_path)
    }

    mkdir_parent_dirs: Set[str] = set(
        itertools.chain.from_iterable(map(get_install_path_dirs, mkdir_installs))
    )

    missing_dir_set = sorted((parent_dirs | mkdir_parent_dirs) - mkdir_installs)
    return set(missing_dir_set)


def print_missing_dir_set(missing_dir_set: Set[str], in_msg: str = None) -> Set[str]:
    """打印缺失目录集合。"""
    if in_msg:
        tail_msg = f" {in_msg}"
    else:
        tail_msg = ""
    for path in sorted(missing_dir_set):
        CommLog.cilog_error(f'missing dir info path "{path}"{tail_msg}')
    return missing_dir_set


def print_unsafe_paths(unsafe_paths: Tuple[str, ...]) -> Tuple[str, ...]:
    """打印非安全路径。"""
    for path in unsafe_paths:
        CommLog.cilog_error(f'unsafe path "{path}" in move scene.')
    return unsafe_paths


# 获取filelist中所有的特性集合
get_features_in_filelist = pipe(
    partial(map, attrgetter("feature")),
    chain.from_iterable,  # 展开集合序列为元素序列
    set,  # 去重
    partial(filter, partial(ne, "comm")),  # 排除comm特性
    set,
)

# 获取filelist中所有的芯片集合
get_chips_in_filelist = pipe(
    partial(map, attrgetter("chip")),
    chain.from_iterable,  # 展开集合序列为元素序列
    set,  # 去重
)


def check_features_in_filelist(features: Set[str], filelist: FileList) -> Set[str]:
    """检查文件列表中特性配置目录规范。"""
    return invoke(
        pipe(
            # 过滤指定features的file_item
            partial(filter, pipe(attrgetter("feature"), partial(and_, features), bool)),
            list,
            get_missing_dir_set,
            partial(print_missing_dir_set, in_msg=f"in features {features}"),
        ),
        filelist,
    )


def check_chip_in_filelist(chip: str, filelist: FileList) -> Set[str]:
    """检查文件列表中芯片配置目录规范。"""
    return invoke(
        pipe(
            # 过滤指定chip的file_item
            partial(
                filter,
                any_(
                    pipe(attrgetter("chip"), not_),  # 没有配置chip
                    pipe(
                        attrgetter("chip"), partial(swap_args(contains), chip), bool
                    ),  # 配置了指定chip
                ),
            ),
            list,
            get_missing_dir_set,
            partial(print_missing_dir_set, in_msg=f"in chip {chip}"),
        ),
        filelist,
    )


check_filelist_features = any_(
    pipe(
        dispatch(
            pipe(
                get_features_in_filelist,
                # 对于每个feature，与comm组成一个set
                partial(map, lambda x: {x, "comm"}),
                # 此时为feature集合序列
            ),
            repeat,  # 重复filelist
        ),
        tuple,
        star_apply(zip),
        # 此时为元组序列，元组的第1个元素是过滤的feature集合，第2个元素是filelist
        partial(itertools.starmap, check_features_in_filelist),
        # 此时为集合序列；合并为一个集合
        chain.from_iterable,
        set,
    ),
    pipe(
        dispatch(
            get_chips_in_filelist,
            repeat,  # 重复filelist
        ),
        tuple,
        star_apply(zip),
        # 此时为元组序列，元组的第1个元素是chip集合，第2个元素是filelist
        partial(itertools.starmap, check_chip_in_filelist),
        # 此时为集合序列；合并为一个集合
        chain.from_iterable,
        set,
    ),
)


# 检查move是否安全，是否存在同一个源路径被mv多次
check_move_safe = pipe(
    partial(
        filter,
        partial(is_specific_operations, operations={"copy", "copy_entity", "move"}),
    ),
    partial(map, attrgetter("relative_path_in_pkg")),
    Counter,
    methodcaller("items"),
    partial(filter, pipe(itemgetter(1), partial(lt, 1))),
    partial(map, itemgetter(0)),
    tuple,
    print_unsafe_paths,
)


def check_filelist(filelist: FileList, check_features: bool, check_move: bool):
    """检查文件列表是否符合规范。"""
    if check_features:
        check_features_func = check_filelist_features
    else:
        check_features_func = constant(set())

    if check_move:
        check_move_func = check_move_safe
    else:
        check_move_func = constant(tuple())

    # 此处使用any_，短路部分报错
    check_func = any_(
        pipe(
            get_missing_dir_set,
            print_missing_dir_set,
        ),
        pipe(
            partial(filter, partial(is_specific_install_type, install_types={"run"})),
            list,
            get_missing_dir_set,
            partial(print_missing_dir_set, in_msg="in run install type"),
        ),
        check_features_func,
        check_move_func,
    )
    missing = check_func(filelist)

    if missing:
        raise FilelistError()


class FileItemRelation(IntEnum):
    """文件条目之间的关系。"""

    NOT_NESTED = 0  # 不是嵌套文件
    NESTED = 1  # 嵌套文件
    SAME = 2  # 相同文件


def is_nested_file_item(item: FileItem, base_item: FileItem) -> FileItemRelation:
    """是否为嵌套的文件。"""
    if base_item is None:
        return FileItemRelation.NOT_NESTED

    if item == base_item:
        return FileItemRelation.SAME

    install_path = item.relative_install_path
    base_install_path = base_item.relative_install_path

    if not is_subdirectory(base_install_path, install_path):
        return FileItemRelation.NOT_NESTED

    pkg_path = item.relative_path_in_pkg
    base_pkg_path = base_item.relative_path_in_pkg

    install_rel_path = os.path.relpath(install_path, base_install_path)
    pkg_rel_path = os.path.relpath(pkg_path, base_pkg_path)
    if install_rel_path != pkg_rel_path:
        # 确保打包与安装相对路径一致
        raise FilelistError(f"nested paths {item} and {base_item} are illegal.")
    return FileItemRelation.NESTED


def found_nested_file_item(item: FileItem, base_item: FileItem):
    """发现嵌套元素。"""
    raise FilelistError(f"found nested paths {item} and {base_item}!")


def convert_nested_path_in_filelist(filelist: FileList):
    """filelist中嵌套路径元素转为del。"""
    pre_item = None
    for item in filelist:
        ret = is_nested_file_item(item, pre_item)
        if ret == FileItemRelation.NESTED:
            yield item._replace(operation="del")
        elif any(
            (
                ret == FileItemRelation.NOT_NESTED,
                (ret == FileItemRelation.SAME and not item.is_dir),
            )
        ):
            yield item
            pre_item = item


def _install_path_sort_key(item: FileItem) -> Tuple[str, ...]:
    """按路径分段排序，避免 '-'、'.' 等字符插在父目录与子路径之间。"""
    return tuple(os.path.normpath(item.relative_install_path).split(os.sep))


# 检查文件列表中的嵌套路径。入参: filelist
check_nested_path_in_filelist = pipe(
    partial(
        filter, partial(is_specific_operations, operations={"copy", "copy_entity"})
    ),
    partial(sorted, key=_install_path_sort_key),
    pairwise,
    partial(
        map,
        conditional_apply(
            star_apply(swap_args(is_nested_file_item)),
            star_apply(swap_args(found_nested_file_item)),
        ),
    ),
    list,
)


# 变换文件列表中嵌套路径。入参: filelist
transform_nested_path_in_filelist = pipe(
    dispatch(
        partial(
            itertools.filterfalse, partial(is_specific_operations, operations={"copy"})
        ),
        pipe(
            partial(filter, partial(is_specific_operations, operations={"copy"})),
            partial(sorted, key=_install_path_sort_key),
            convert_nested_path_in_filelist,
        ),
    ),
    chain.from_iterable,
    list,
    side_effect(check_nested_path_in_filelist),
)


def generate_filelist(filelist: FileList, filepath: str):
    """生成文件列表文件。"""
    build_dir = os.path.dirname(filepath)

    if build_dir:
        os.makedirs(build_dir, exist_ok=True)

    content_list = list(
        itertools.chain(
            [get_filelist_header_string()],
            [file_item_to_string(item) for item in filelist],
        )
    )
    content = "\n".join(content_list)

    if os.path.exists(filepath):
        os.chmod(filepath, 0o640)

    try:
        with open(filepath, "w", encoding="utf-8") as file:
            file.write(content)
            # filelist.csv文件末尾补充一个换行符
            file.write("\n")
    except OSError as ex:
        raise GenerateFilelistError(filepath) from ex

    os.chmod(filepath, 0o640)


def get_transform_nested_path_func(parallel: bool) -> Callable[[FileList], FileList]:
    """获取转换嵌套路径函数。"""
    if parallel:
        return transform_nested_path_in_filelist
    return identity


RECORD_FILE_NAME = "RECORD"
RECORD_FILE_OPERATIONS = ("copy", "copy_entity", "move", "del")


def get_record_file_relative_path(share_info_name: str) -> str:
    """获取RECORD文件的相对安装路径(与script目录平级)。"""
    return os.path.join("share", "info", share_info_name, RECORD_FILE_NAME)


def is_record_file_item(file_item: FileItem) -> bool:
    """是否为需要记录到RECORD的文件(所有打进包的文件操作，不含mkdir)。"""
    return file_item.operation in RECORD_FILE_OPERATIONS


def get_record_install_paths(filelist: FileList) -> List[str]:
    """获取需要记录到RECORD的文件安装路径列表(去重保序)。

    记录所有打进包的文件(copy/copy_entity/move/del操作)的具体文件主路径，
    以及所有条目(含mkdir)关联的软连接路径(softlink和pkg_inner_softlink)，
    完整体现包内目录结构。
    """
    seen = set()
    paths = []
    for file_item in filelist:
        record_main = is_record_file_item(file_item)
        for path in (
            ([file_item.relative_install_path] if record_main else [])
            + file_item.softlink
            + file_item.pkg_inner_softlink
        ):
            if path and path not in seen:
                seen.add(path)
                paths.append(path)
    return paths


def create_record_file_item(share_info_name: str) -> FileItem:
    """创建RECORD文件在filelist中的copy条目。"""
    relative_path = get_record_file_relative_path(share_info_name)
    return create_file_item(
        "NA",
        "copy",
        relative_path,
        relative_path,
        "FALSE",
        "550",
        "\\\\$username:\\\\$usergroup",
        "all",
        [],
        set(),
        "N",
        "FALSE",
        "NA",
        share_info_name,
        [],
        set(),
        False,
    )


def generate_record_file(records: List[str], filepath: str):
    """生成RECORD文件。"""
    record_dir = os.path.dirname(filepath)
    if record_dir:
        os.makedirs(record_dir, exist_ok=True)

    if os.path.exists(filepath):
        os.chmod(filepath, 0o640)

    content = "\n".join(records)
    with open(filepath, "w", encoding="utf-8") as file:
        file.write(content)
        if content:
            file.write("\n")
    os.chmod(filepath, 0o640)


def generate_record_file_by_filelist(
    filelist: FileList, delivery_dir: str, share_info_name: str
) -> FileItem:
    """生成share/info/{share_info_name}/RECORD文件并返回其filelist条目。

    将filelist中具体文件(copy/copy_entity操作)及其软连接的安装路径写入
    share/info/{share_info_name}/RECORD(与script目录平级)，
    并将RECORD作为copy条目返回以便加入filelist.csv。
    """
    record_paths = get_record_install_paths(filelist)
    record_filepath = os.path.join(
        delivery_dir, "share", "info", share_info_name, RECORD_FILE_NAME
    )
    generate_record_file(record_paths, record_filepath)

    CommLog.cilog_info(
        "generate record file %s with %d entries", record_filepath, len(record_paths)
    )
    return create_record_file_item(share_info_name)


def parse_filelist_content(lines: Iterator[str]) -> Iterator[FileItem]:
    """解析filelist文件内容。"""

    def trans_to_list(parts, idx):
        value = parts[idx]
        if value == "NA":
            parts[idx] = []
        else:
            parts[idx] = value.split(";")

    def trans_to_set(parts, idx):
        value = parts[idx]
        if value == "all":
            parts[idx] = set()
        else:
            parts[idx] = set(value.split(";"))

    line_iter = enumerate(lines, start=1)
    if next(line_iter, None) is None:
        raise FilelistError("Parse filelist failed: missing header.")
    for lineno, line in line_iter:
        line = line.strip()
        parts = line.split(",")

        if len(parts) < 16:
            msg = f"Parse filelist failed at line {lineno}, insufficient number of parameters."
            raise FilelistError(msg)

        if len(parts) > 16:
            raise FilelistError(
                f"Parse filelist failed at line {lineno}, too many parameters."
            )

        trans_to_list(parts, 8)  # softlink
        trans_to_list(parts, 14)  # pkg_inner_softlink

        trans_to_set(parts, 9)  # feature
        trans_to_set(parts, 15)  # chip

        parts += [False]
        yield FileItem(*parts)


def parse_filelist(filepath: str) -> Iterator[FileItem]:
    """解析filelist文件。"""
    with open(filepath, encoding="utf-8") as file:
        try:
            yield from parse_filelist_content(file)
        except FilelistError as ex:
            CommLog.cilog_error(f"{ex} Filelist: {filepath}")
            raise


def parse_records(filepath: str) -> Iterator[str]:
    """解析RECORD文件。"""
    with open(filepath, encoding="utf-8") as file:
        for line in file:
            yield line.strip()
