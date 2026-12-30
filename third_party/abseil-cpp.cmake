# ----------------------------------------------------------------------------
# This program is free software, you can redistribute it and/or modify it.
# Copyright (c) 2025 Huawei Technologies Co., Ltd.
# This file is a part of the CANN Open Software.
# Licensed under CANN Open Software License Agreement Version 2.0 (the "License").
# Please refer to the License for details. You may not use this file except in compliance with the License.
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND, EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT, MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE.
# See LICENSE in the root of the software repository for the full text of the License.
# ----------------------------------------------------------------------------
include_guard(GLOBAL)

unset(abseil-cpp_FOUND CACHE)
unset(ABSL_SOURCE_DIR CACHE)

set(ABSEIL_VERSION_PKG abseil-cpp-20230802.1.tar.gz)

if(PRODUCT_SIDE STREQUAL "device")
    set(ABS_INSTALL_DIR ${CANN_3RD_LIB_PATH}/lib_cache/device/abseil-cpp CACHE INTERNAL "abseil cpp install dir")
    set(ABS_PATCH_PATH ${CANN_3RD_LIB_PATH}/patch/device CACHE INTERNAL "abseil cpp patch dir")
else()
    set(ABS_INSTALL_DIR ${CANN_3RD_LIB_PATH}/lib_cache/abseil-cpp CACHE INTERNAL "abseil cpp install dir")
    set(ABS_PATCH_PATH ${CANN_3RD_LIB_PATH}/patch CACHE INTERNAL "abseil cpp patch dir")
endif()

# use for online pipeline building acceleration
find_path(ABSL_SOURCE_DIR
    NAMES absl/log/absl_log.h
    PATHS ${ABS_INSTALL_DIR}
    NO_DEFAULT_PATH
)

include(FindPackageHandleStandardArgs)
find_package_handle_standard_args(abseil-cpp
    FOUND_VAR
        abseil-cpp_FOUND
    REQUIRED_VARS
        ABSL_SOURCE_DIR
)

if(abseil-cpp_FOUND)
    message(STATUS "[ThirdParty][abseil-cpp] Found abseil-cpp in: ${ABS_INSTALL_DIR}")
    add_custom_target(abseil_build)
else()
    # 检查 abseil-cpp 路径
    if(EXISTS ${CANN_3RD_LIB_PATH}/abseil-cpp/${ABSEIL_VERSION_PKG})
        message(STATUS "[ThirdParty][abseil-cpp] found in ${CANN_3RD_LIB_PATH}/abseil-cpp/${ABSEIL_VERSION_PKG}.")
        set(REQ_URL ${CANN_3RD_LIB_PATH}/abseil-cpp/${ABSEIL_VERSION_PKG})
    elseif(EXISTS ${CANN_3RD_LIB_PATH}/${ABSEIL_VERSION_PKG})
        message(STATUS "[ThirdParty][abseil-cpp] Found abseil-cpp in ${CANN_3RD_LIB_PATH}")
        set(REQ_URL ${CANN_3RD_LIB_PATH}/${ABSEIL_VERSION_PKG})
    else()
        message(STATUS "[ThirdParty][abseil-cpp] not found, need download.")
        set(REQ_URL "https://cann-3rd.obs.cn-north-4.myhuaweicloud.com/abseil-cpp/abseil-cpp-20230802.1.tar.gz")
    endif()

    include(ExternalProject)

    if(EXISTS ${CANN_3RD_LIB_PATH}/abseil-cpp/backport-CVE-2025-0838.patch)
        set(ABSL_CVE_PATCH_FILE ${CANN_3RD_LIB_PATH}/abseil-cpp/backport-CVE-2025-0838.patch)
        add_custom_target(abseil_cve_patch)
    elseif(EXISTS ${ABS_PATCH_PATH}/backport-CVE-2025-0838.patch)
        set(ABSL_CVE_PATCH_FILE ${ABS_PATCH_PATH}/backport-CVE-2025-0838.patch)
        add_custom_target(abseil_cve_patch)
    else()
        # 路径不能与 abseil 源码目录相同,构建时会清理
        set(ABSL_CVE_PATCH_FILE ${ABS_PATCH_PATH}/backport-CVE-2025-0838.patch)
        ExternalProject_Add(abseil_cve_patch
            URL "https://gitcode.com/cann-src-third-party/abseil-cpp/releases/download/20230802.1-h0/backport-CVE-2025-0838.patch"
            URL_HASH SHA256=a4e4ef6fc4f4c1ed871a3472c5e650068aaadaad2adfef2c8ccb00918bb36d8c
            DOWNLOAD_DIR ${ABS_PATCH_PATH}
            DOWNLOAD_NO_EXTRACT TRUE
            DOWNLOAD_NO_PROGRESS TRUE
            TIMEOUT 60
            UPDATE_COMMAND ""
            CONFIGURE_COMMAND ""
            BUILD_COMMAND ""
            INSTALL_COMMAND ""
            EXCLUDE_FROM_ALL TRUE
        )
        message(STATUS "[ThirdParty][abseil-cpp] cve patch need download to: ${ABSL_CVE_PATCH_FILE}")
    endif()
    if(TARGET abseil_cve_patch)
        message(STATUS "[ThirdParty][abseil-cpp] cve patch use cache: ${ABSL_CVE_PATCH_FILE}")
    endif()

    ExternalProject_Add(abseil_build
        URL ${REQ_URL}
        URL_HASH SHA256=987ce98f02eefbaf930d6e38ab16aa05737234d7afbab2d5c4ea7adbe50c28ed
        SOURCE_DIR ${ABS_INSTALL_DIR}
        TIMEOUT 300
        PATCH_COMMAND
            patch --forward --batch --quiet -r - -p1
                < ${CMAKE_CURRENT_LIST_DIR}/patch/protobuf-hide_absl_symbols.patch
            && patch --forward --batch --quiet -r - -p1
                < ${ABSL_CVE_PATCH_FILE}
            && patch --forward --batch --quiet -r - -p1
                < ${CMAKE_CURRENT_LIST_DIR}/patch/fix-gcc15-gcc16-container-memory-cstdint.patch
        CONFIGURE_COMMAND ""
        BUILD_COMMAND ""
        INSTALL_COMMAND ""
        EXCLUDE_FROM_ALL TRUE
        DEPENDS abseil_cve_patch
    )
endif()
