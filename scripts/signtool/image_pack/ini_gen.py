#!/usr/bin/env python3
# -*- coding: UTF-8 -*-

# Copyright (c) 2025 Huawei Technologies Co., Ltd.
# This program is free software, you can redistribute it and/or modify it under the terms and conditions of
# CANN Open Software License Agreement Version 2.0 (the "License").
# Please refer to the License for details. You may not use this file except in compliance with the License.
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND, EITHER EXPRESS OR IMPLIED,
# INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT, MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE.
# See LICENSE in the root of the software repository for the full text of the License.

# ----------------------------------------------------------------------------
# Purpose:
# Copyright Huawei Technologies Co., Ltd. 2010-2022. All rights reserved.
# Author: fanwenyue
# ----------------------------------------------------------------------------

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
    for elem in tree.iter(tag='image'):
        if (
            elem.get('position', 'after_header') == 'before_header'
            and not elem.get('roothash')
        ):
            tag = elem.get('tag', '')
            parser.error(f"missing roothash attribute for image {tag}".strip())


def get_args():
    parser = argparse.ArgumentParser(formatter_class=argparse.RawDescriptionHelpFormatter,
                                     description=textwrap.dedent('''
                                     A tool to generate a image ini file'''))
    parser.add_argument('-in_xml', required=True, dest='inFilePath', help='The xml for get image list')
    parser.add_argument('--hash_list', required=False, help="gen cms image hash_list file", action="store_true")
    parser.add_argument('-hash_dest', required=False, dest='hash_list_path', help='hash_list file dest address')
    parser.add_argument('--hash_update', required=False, dest='new_image_name', help="update image hash to hashlist")
    parser.add_argument('-hash_list_img', required=False, dest='hash_list_img_path', help='hash_list img file path to add new hash')
    args = parser.parse_args()
    if args.hash_list and not args.hash_list_path:
        parser.error("argument -hash_dest is required when --hash_list is enabled")
    if args.new_image_name and not args.hash_list_img_path:
        parser.error("argument -hash_list_img is required when --hash_update is enabled")
    _validate_in_xml(parser, args.inFilePath)
    return args


def cal_image_hash(filepath):
    sha256_hash = hashlib.sha256()
    with open(filepath, "rb") as f:
        # Read and update hash string value in blocks of 4K
        for byte_block in iter(lambda: f.read(4096), b""):
            sha256_hash.update(byte_block)
    return sha256_hash.hexdigest()


def cal_fs_image_hash(filepath, roothash):
    sha256_hash = hashlib.sha256()
    with open(filepath, "rb") as f:
        # Read and update hash string value in blocks of 4K
        for byte_block in iter(lambda: f.read(4096), b""):
            sha256_hash.update(byte_block)
    hash_val = sha256_hash.hexdigest() + ";dm-roothash," + roothash
    print(hash_val)
    return hash_val


def gen_ini():
    args = get_args()
    tree = ET.ElementTree(file=args.inFilePath)
    if tree.getroot().tag != 'image_info':
        print("error in input xml file")
    if args.hash_list:
        # 防止路径遍历攻击：归一化路径并校验位于预期目录下
        hash_dest = os.path.realpath(args.hash_list_path)
        base_dir = os.path.dirname(os.path.realpath(args.inFilePath))
        if os.path.commonpath([hash_dest, base_dir]) != base_dir:
            raise ValueError(f"hash_dest must be within base directory: {base_dir}")
        hash_list_path = os.path.join(hash_dest, ('{}.img'.format('hash-list')))
        if (os.path.exists(hash_list_path)) :
            os.remove(hash_list_path)
        for elem in tree.iter(tag='image'):
            if elem.attrib['tag'] == 'hashlist':
                continue
            position = elem.get('position', 'after_header')
            if position == 'before_header':
                roothash = elem.get('roothash')
                hashVal = cal_fs_image_hash(elem.attrib['path'], roothash)
            else:
                hashVal = cal_image_hash(elem.attrib['path'])
            with open(hash_list_path, 'a+') as f:
                line_elem = [elem.attrib['tag'], hashVal]
                line = '{};'.format(','.join(line_elem))
                f.write(line)
    else:
        for elem in tree.iter(tag='image'):
            position = elem.get('position', 'after_header')
            if position == 'before_header':
                roothash = elem.get('roothash')
                hashVal = cal_fs_image_hash(elem.attrib['path'], roothash)
            else:
                hashVal = cal_image_hash(elem.attrib['path'])
            if hashVal == "":
                return -1
            if 'ini_name' in elem.attrib:
                file_name = os.path.join(elem.attrib['out'], f'{elem.attrib["ini_name"]}.ini')
            else:
                file_name = os.path.join(elem.attrib['out'], ('{}.ini'.format(elem.attrib['tag'])))
            # print(file_name)
            with open(file_name, 'w+') as f:
                line_elem = [elem.attrib['tag'], hashVal]
                line = '{};\n'.format(',   '.join(line_elem))
                f.write(line)
    return 0


def update_hash():
    args = get_args()
    tree = ET.ElementTree(file=args.inFilePath)
    print("update_hash")
    if tree.getroot().tag != 'image_info':
        print("error in input xml file")
    if args.new_image_name:
        hash_list_path = args.hash_list_img_path
        if (os.path.exists(hash_list_path)) :
            for elem in tree.iter(tag='image'):
                if elem.attrib['tag'] == args.new_image_name:
                    hashVal = cal_image_hash(elem.attrib['path'])
                    with open(hash_list_path, 'a+') as f:
                        line_elem = [elem.attrib['tag'], hashVal]
                        line = '{};'.format(','.join(line_elem))
                        f.write(line)
                        print('add',args.new_image_name,'hash val',hashVal,'to',hash_list_path)
        else:
            print("input hashlist file not exist")
            return 1
    return 0


def main():
    args = get_args()
    if args.new_image_name:
        return update_hash()
    else:
        return gen_ini()


if __name__ == '__main__':
    sys.exit(main())
# fmt: on
