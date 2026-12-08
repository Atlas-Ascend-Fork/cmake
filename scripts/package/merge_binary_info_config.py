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

"""合并算子binary_info_config.json。"""

import argparse
import json
from pathlib import Path
import re
import sys
from typing import List


# ASC 也使用 simplifiedKeyMode 2。OpKit Device key 以 SHA-256 摘要结尾。
_DSL_DEVICE_KEY = re.compile(r"[A-Za-z][A-Za-z0-9]*/d=[0-9]+,p=[0-9]+/[0-9a-f]{64}")


def load_json_file(json_file: str):
    """读取单份配置，交由合并逻辑处理算子字段。"""
    try:
        content = json.loads(Path(json_file).read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError(f"{json_file}: {error}") from error
    if not isinstance(content, dict):
        raise ValueError(
            f"{json_file}: top-level JSON value must be an object, "
            f"got {type(content).__name__}"
        )
    return content


def save_json_file(output_file: str, content):
    """写入结果，支持当前目录文件和多层输出目录。"""
    destination = Path(output_file)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(content, ensure_ascii=True, indent=2), encoding="utf-8"
    )


def update_config(base_content, update_content):
    """按输入顺序合并算子；普通字段取update，binaryList保持拼接语义。"""
    for role, content in (("base", base_content), ("update", update_content)):
        if not isinstance(content, dict):
            raise ValueError(
                f"{role} content must be an object, got {type(content).__name__}"
            )
    result = {}
    for operator in dict.fromkeys((*base_content, *update_content)):
        previous = base_content.get(operator, {})
        incoming = update_content.get(operator, {})
        if isinstance(previous, dict) and isinstance(incoming, dict):
            result[operator] = _merge_operator_config(previous, incoming)
        else:
            result[operator] = update_content.get(operator, base_content.get(operator))
    return result


def _merge_operator_config(base_op, update_op):
    """字典合并保留首见字段顺序，binaryList单独处理。"""
    merged = {**base_op, **update_op}
    if "binaryList" in merged:
        merged["binaryList"] = _merge_binary_list(base_op, update_op)
    return merged


def _merge_binary_list(base_op, update_op):
    """非列表值沿用空列表约定，返回不共享输入列表的新结果。"""
    sequences = (base_op.get("binaryList"), update_op.get("binaryList"))
    return [
        item
        for sequence in sequences
        if isinstance(sequence, list)
        for item in sequence
    ]


def _unique_dsl_records(operator, rows):
    """仅去除相同的 DSL Device 记录，拒绝同 key 对应的不同记录。"""
    seen = {}
    unique = []
    for row in rows:
        keys = row.get("simplifiedKey") if isinstance(row, dict) else None
        if isinstance(keys, list):
            matching = {
                key
                for key in keys
                if isinstance(key, str) and _DSL_DEVICE_KEY.fullmatch(key)
            }
            if matching:
                identity = json.dumps(row, sort_keys=True)
                for key in matching & seen.keys():
                    if seen[key] != identity:
                        raise ValueError(
                            f"{operator}: conflicting DSL device key {key}"
                        )
                if matching <= seen.keys():
                    continue
                seen.update(dict.fromkeys(matching, identity))
        unique.append(row)
    return unique


def merge_files(files: List[str], priority: str = "last"):
    """顺序合并配置，然后校验并去除重复的 DSL Device 记录。"""
    if not files:
        return {}
    first, *remaining = files
    merged = load_json_file(first)
    for filename in remaining:
        incoming = load_json_file(filename)
        pair = (incoming, merged) if priority == "first" else (merged, incoming)
        merged = update_config(*pair)
    for operator, config in merged.items():
        if isinstance(config, dict) and isinstance(config.get("binaryList"), list):
            config["binaryList"] = _unique_dsl_records(operator, config["binaryList"])
    return merged


def parse_args(argv: List[str]):
    """解析双文件/批量模式，并在读写文件前检查成对参数。"""
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_argument_group("Input binary config files")
    for role in ("base", "update"):
        inputs.add_argument(
            f"--{role}-file", help=f"the {role} binary_info_config file"
        )
    inputs.add_argument("--input-files", nargs="+", help="batch merge multiple files")
    parser.add_argument(
        "--output-file",
        required=True,
        type=lambda path: str(Path(path).resolve()),
        help="the output binary_info_config file",
    )
    parser.add_argument(
        "--priority", choices=["first", "last"], default="last", help="merge priority"
    )
    args = parser.parse_args(argv)
    if args.input_files:
        if args.base_file or args.update_file:
            parser.error(
                "--input-files cannot be combined with --base-file/--update-file"
            )
    elif not args.base_file or not args.update_file:
        parser.error("provide --input-files or both --base-file and --update-file")
    return args


def main(argv: List[str]) -> bool:
    """两种输入模式共享同一优先级处理路径。"""
    args = parse_args(argv)
    sources = args.input_files or [args.base_file, args.update_file]
    try:
        result = merge_files(sources, args.priority)
    except ValueError as error:
        print(error, file=sys.stderr)
        return False
    save_json_file(args.output_file, result)
    return True


if __name__ == "__main__":
    if not main(sys.argv[1:]):  # pragma: no cover
        sys.exit(1)  # pragma: no cover
