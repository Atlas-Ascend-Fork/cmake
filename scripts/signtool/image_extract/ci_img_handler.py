#!/usr/bin/env python3
# -*- coding: utf-8 -*-

# Copyright (c) 2025 Huawei Technologies Co., Ltd.
# This program is free software, you can redistribute it and/or modify it under the terms and conditions of
# CANN Open Software License Agreement Version 2.0 (the "License").
# Please refer to the License for details. You may not use this file except in compliance with the License.
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND, EITHER EXPRESS OR IMPLIED,
# INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT, MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE.
# See LICENSE in the root of the software repository for the full text of the License.

# ----------------------------------------------------------------------------
# Purpose:
# Copyright Huawei Technologies Co., Ltd. 2010-2025. All rights reserved.
# ----------------------------------------------------------------------------
import argparse
import textwrap
import shutil
import os
import struct
import sys


def get_args():
    parser = argparse.ArgumentParser(
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=textwrap.dedent(""" A tool to recover raw img"""),
    )
    parser.add_argument(
        "-img",
        required=True,
        dest="img",
        help="INPUT: img with header, Parse N/E from it",
    )
    parser.add_argument(
        "-raw", required=False, dest="raw", help="INPUT: recovered raw img"
    )
    parser.add_argument(
        "--rcvr", help="recover the raw img without header", action="store_true"
    )

    args = parser.parse_args()
    if args.rcvr and args.raw is None:
        parser.error("argument -raw is required when --rcvr is specified")

    return args


def __write_raw_img(raw, img, code_len, max_copy_size):
    raw.seek(0)
    img.seek(0x2100)
    # 限制拷贝长度：取min(声明长度-0x100, 剩余文件大小)
    rsv_len = min(code_len - 0x100, max_copy_size)
    while rsv_len > 0:
        chunk_size = 4096 if rsv_len > 4096 else rsv_len
        read_buf = img.read(chunk_size)
        if not read_buf:  # 遇到 EOF 立即 break
            break
        raw.write(read_buf)
        rsv_len -= len(read_buf)  # 按实际读取量递减


HEADER_SIZE = 0x2100


def check_image_headered(file_path):
    with open(file_path, "rb") as f:
        # 读取前4个字节
        data = f.read(4)
        if len(data) < 4:
            return False
        # 将字节转换为小端序的32位整数
        word = int.from_bytes(data, byteorder="little")
        return word == 0x55AA55AA


def main():
    args = get_args()
    if not args.rcvr:
        raise Exception("No operation found, do nothing")

    tmp_file = args.raw + ".tmp"  # 中间暂存文件
    try:
        extract(args.img, args.raw, tmp_file)
    except (ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
    finally:
        if os.path.exists(tmp_file):
            os.remove(tmp_file)


def extract(img_path, raw_path, tmp_file):
    if not check_image_headered(img_path):  # 无头场景，直接将原镜像拷到tmp
        shutil.copyfile(img_path, tmp_file)
    else:
        with open(img_path, "rb") as img:  # 有头场景，将原镜像实际镜像长度拷出到tmp
            file_size = os.path.getsize(img_path)
            if file_size < HEADER_SIZE:
                raise ValueError(
                    f"Headered image is too short: {file_size} bytes, "
                    f"need at least 0x{HEADER_SIZE:x}"
                )
            img.seek(0x478)
            code_len = struct.unpack("<I", img.read(4))[0]
            # 检验二进制头字段：code_len必须合法范围且与文件大小一致
            if code_len < 0x100:
                raise ValueError(
                    f"Invalid code_len: (0x{code_len:x}), must be >= 0x100"
                )
            if code_len > file_size:
                raise ValueError(
                    f"Invalid code_len: (0x{code_len:x}), must be <= file size: (0x{file_size:x})"
                )
            max_copy_size = file_size - HEADER_SIZE
            if max_copy_size < code_len - 0x100:
                raise ValueError("Image payload is shorter than code_len")
            with open(tmp_file, "wb+") as raw:
                __write_raw_img(raw, img, code_len, max_copy_size)
    shutil.copyfile(tmp_file, raw_path)


if __name__ == "__main__":
    main()
