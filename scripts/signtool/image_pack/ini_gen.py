#!/usr/bin/env python3
# -*- coding: UTF-8 -*-

# Copyright (c) 2025 Huawei Technologies Co., Ltd.
# This program is free software, you can redistribute it and/or modify it under the terms and conditions of
# CANN Open Software License Agreement Version 2.0 (the "License").
# Please refer to the License for details. You may not use this file except in compliance with the License.
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND, EITHER EXPRESS OR IMPLIED,
# INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT, MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE.
# See LICENSE in the root of the software repository for the full text of the License.

import xml.etree.ElementTree as ET
import hashlib
import argparse
import textwrap
import os
import sys

# fmt: off

def _validate_in_xml(parser, in_file_path):
    if not os.path.isfile(in_file_path):
        parser.error(f"invalid -in_xml file: {in_file_path}")
    try:
        tree = ET.ElementTree(file=in_file_path)
    except ET.ParseError as exc:
        parser.error(f"failed to parse -in_xml {in_file_path}: {exc}")
    root = tree.getroot()
    if root is None or root.tag != 'image_info':
        parser.error("error in input xml file: root tag must be 'image_info'")


def get_args():
    parser = argparse.ArgumentParser(formatter_class=argparse.RawDescriptionHelpFormatter,
                                     description=textwrap.dedent('''
                                     A tool to generate a image ini file'''))
    parser.add_argument('-in_xml', required=True, dest='inFilePath', help='The xml for get image list')
    args = parser.parse_args()
    _validate_in_xml(parser, args.inFilePath)
    return args


def cal_image_hash(filepath):
    sha256_hash = hashlib.sha256()
    with open(filepath, "rb") as f:
        # Read and update hash string value in blocks of 4K
        for byte_block in iter(lambda: f.read(4096), b""):
            sha256_hash.update(byte_block)
    return sha256_hash.hexdigest()


def gen_ini() -> int:
    args = get_args()
    tree = ET.ElementTree(file=args.inFilePath)
    for elem in tree.iter(tag='image'):
        hashVal = cal_image_hash(elem.attrib['path'])
        if hashVal == "":
            return -1
        if 'ini_name' in elem.attrib:
            file_name = os.path.join(elem.attrib['out'], f'{elem.attrib["ini_name"]}.ini')
        else:
            file_name = os.path.join(elem.attrib['out'], ('{}.ini'.format(elem.attrib['tag'])))

        with open(file_name, 'w+') as f:
            line_elem = [elem.attrib['tag'], hashVal]
            line = '{};\n'.format(',   '.join(line_elem))
            f.write(line)
    return 0


def main() -> int:
    try:
        return gen_ini()
    except (ValueError, OSError) as ex:
        print(f"error: {ex}")
        return 1


if __name__ == '__main__':
    sys.exit(main())
