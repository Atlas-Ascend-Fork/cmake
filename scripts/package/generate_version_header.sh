#!/bin/bash
# -----------------------------------------------------------------------------------------------------------
# Copyright (c) 2026 Huawei Technologies Co., Ltd.
# This program is free software, you can redistribute it and/or modify it under the terms and conditions of
# CANN Open Software License Agreement Version 2.0 (the "License").
# Please refer to the License for details. You may not use this file except in compliance with the License.
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND, EITHER EXPRESS OR IMPLIED,
# INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT, MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE.
# See LICENSE in the root of the software repository for the full text of the License.
# -----------------------------------------------------------------------------------------------------------

# 生成版本号头文件

set -e

parse_version() {
    local _outvar1="$1"
    local _outvar2="$2"
    local _version="$3"

    if [[ "$_version" == *-* ]]; then
        IFS="." read -ra "$_outvar1" <<< "${_version%%-*}"
        read -r "$_outvar2" <<< "${_version#*-}"
    else
        # 如果没有 '-' 但通过 '.' 分隔后超过3段（如：1.2.3.rc1）
        # 将其拆分为数组处理
        IFS="." read -ra "$_outvar1" <<< "$(cut -d. -f-3 <<< "$_version")"
        read -r "$_outvar2" <<< "$(cut -d. -f4- <<< "$_version")"
    fi
}

calc_pre_release_expr() {
    local _outvar="$1"
    local _pre_release="$2"
    local _pre_type_weight _pre_release_digits _num_value

    case "$_pre_release" in
    rc*)
        _pre_type_weight=100
        ;;
    beta*)
        _pre_type_weight=200
        ;;
    alpha*)
        _pre_type_weight=300
        ;;
    *)
        _pre_type_weight=400
        ;;
    esac
    _pre_release_digits="$(sed 's/[^0-9]//g' <<< "$_pre_release")"
    if [[ -z "$_pre_release_digits" ]]; then
        echo "Error: pre-release requires a sequence number: ${_pre_release}" >&2
        return 1
    fi
    _num_value="$(( 10#${_pre_release_digits} ))"
    read -r "$_outvar" <<< "- ${_pre_type_weight} + ${_num_value}"
}

gen_timestamp() {
    local package_name="$1"
    local timestamp

    if [[ "$TIMESTAMP" == "1" ]]; then
        if [[ -n "$SOURCE_DATE_EPOCH" ]]; then
            timestamp="$(date -u +%Y%m --date=@$SOURCE_DATE_EPOCH)"
        else
            timestamp="$(date -u +%Y%m)"
        fi
        echo "#define ${package_name}_TIMESTAMP ${timestamp}"
    fi
}

gen_version_header() {
    local package_name="$1"
    local version="$2"
    local -a release_part
    local pre_release base_expr pre_release_expr year timestamp

    if ! grep -Eq "^[0-9]+\.[0-9]+\.[0-9]+" <<< "$version"; then
        echo "error: Invalid version number: $version! (package_name=${package_name})" >&2
        return 1
    fi

    package_name="$(tr "-" "_" <<< "${package_name^^}")"
    version="${version%%+*}"

    parse_version "release_part" "pre_release" "$version"

    if [[ -n "$SOURCE_DATE_EPOCH" ]]; then
        # date -u兼容性较好，date --utc不在POSIX标准中
        year="$(date -u +%Y --date=@$SOURCE_DATE_EPOCH)"
    else
        year="$(date -u +%Y)"
    fi

    cat <<EOF
/**
* Copyright (c) ${year} Huawei Technologies Co., Ltd.
* This program is free software, you can redistribute it and/or modify it under the terms and conditions of
* CANN Open Software License Agreement Version 2.0 (the "License").
* Please refer to the License for details. You may not use this file except in compliance with the License.
* THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND, EITHER EXPRESS OR IMPLIED,
* INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT, MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE.
* See LICENSE in the root of the software repository for the full text of the License.
*/
EOF
    echo ""
    echo "#ifndef ${package_name}_VERSION_H"
    echo "#define ${package_name}_VERSION_H"
    echo ""
    echo "#define ${package_name}_VERSION_STR \"${version}\""
    echo "#define ${package_name}_MAJOR ${release_part[0]}"
    echo "#define ${package_name}_MINOR ${release_part[1]}"
    echo "#define ${package_name}_PATCH ${release_part[2]}"
    echo "#define ${package_name}_PRERELEASE \"${pre_release}\""

    base_expr="(${release_part[0]} * 10000000) + (${release_part[1]} * 100000) + (${release_part[2]} * 1000)"
    if [[ -z "$pre_release" ]]; then
        echo "#define ${package_name}_VERSION_NUM (${base_expr})"
        gen_timestamp "${package_name}"
        echo ""
        echo "#endif /* ${package_name}_VERSION_H */"
        return 0
    fi

    calc_pre_release_expr "pre_release_expr" "$pre_release"
    echo "#define ${package_name}_VERSION_NUM (${base_expr} ${pre_release_expr})"
    gen_timestamp "${package_name}"
    echo ""
    echo "#endif /* ${package_name}_VERSION_H */"
    return 0
}

parse_args() {
    parsed_args=$(getopt -n "$BASH_SOURCE" -a -o "" -l "output:,timestamp" -- "$@") || {
        return 1
    }
    eval set -- "$parsed_args"

    while true; do
        case "$1" in
        --output)
            output=$2
            shift 2
            ;;
        --timestamp)
            TIMESTAMP="1"
            shift 1
            ;;
        --)
            shift
            break
            ;;
        *)
            echo "Undefined option: $1"
            return 1
            ;;
        esac
    done
    package_name="$1"
    version="$2"

    if [[ -z "$package_name" ]]; then
        echo "error: package_name is empty!"
        return 1
    fi

    if [[ -z "$version" ]]; then
        echo "error: version is empty!"
        return 1
    fi
}

main() {
    local output="" TIMESTAMP="0" output_dir package_name version
    local -a cmd

    parse_args "$@"
    cmd=("gen_version_header" "$package_name" "$version")
    if [[ -z "$output" ]]; then
        "${cmd[@]}"
    else
        output_dir="$(dirname "$output")"
        if [[ ! -d "$output_dir" ]]; then
            mkdir -p "$output_dir"
        fi
        local generated_header
        generated_header=$(set -e; "${cmd[@]}")
        printf '%s\n' "$generated_header" > "$output"
    fi
}

main "$@"
