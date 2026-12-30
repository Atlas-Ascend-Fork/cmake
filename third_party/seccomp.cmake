# -----------------------------------------------------------------------------------------------------------
# Copyright (c) 2025 Huawei Technologies Co., Ltd.
# This program is free software, you can redistribute it and/or modify it under the terms and conditions of
# CANN Open Software License Agreement Version 2.0 (the "License").
# Please refer to the License for details. You may not use this file except in compliance with the License.
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND, EITHER EXPRESS OR IMPLIED,
# INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT, MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE.
# See LICENSE in the root of the software repository for the full text of the License.
# -----------------------------------------------------------------------------------------------------------
include_guard(GLOBAL)

set(seccomp_download_dependent FALSE)
if(IS_DIRECTORY "${CANN_3RD_LIB_PATH}/../tools/minios/arm64/include/libseccomp")
    message(STATUS "[ThirdParty][seccomp] use tools cache.")
    set(LIB_SECCOMP_INCLUDE_PATH "${CANN_3RD_LIB_PATH}/../tools/minios/arm64/include/libseccomp")
elseif (EXISTS "${CANN_3RD_LIB_PATH}/lib_cache/libseccomp-2.5.4/include/seccomp.h")
    message(STATUS "[ThirdParty][seccomp] use opensource cache.")
    set(LIB_SECCOMP_INCLUDE_PATH "${CANN_3RD_LIB_PATH}/lib_cache/libseccomp-2.5.4/include")
else()
    if(EXISTS "${CANN_3RD_LIB_PATH}/libseccomp-2.5.4.tar.gz")
        set(REQ_URL "${CANN_3RD_LIB_PATH}/libseccomp-2.5.4.tar.gz")
    elseif(NOT EXISTS "${CANN_3RD_LIB_PATH}/libseccomp-2.5.4/")
        message(STATUS "[ThirdParty][seccomp] not use cache in ${CANN_3RD_LIB_PATH}, download seccomp.")
        set(REQ_URL "https://cann-3rd.obs.cn-north-4.myhuaweicloud.com/libseccomp/libseccomp-2.5.4.tar.gz")
    else()
        set(REQ_URL "${CANN_3RD_LIB_PATH}/libseccomp-2.5.4/")
    endif()
    if(EXISTS "${REQ_URL}")
        message(STATUS "[ThirdParty][seccomp] use cache.")
    endif()
    include(ExternalProject)
    ExternalProject_Add(external_seccomp
        URL ${REQ_URL}
        URL_HASH SHA256=96bbadb4384716272a6d2be82801dc564f7aab345febfe9b698b70fc606e3f75
        TIMEOUT 300
        DOWNLOAD_DIR download/seccomp
        PREFIX third_party
        CONFIGURE_COMMAND cd <SOURCE_DIR> && ./autogen.sh && ./configure --prefix=<INSTALL_DIR>
        INSTALL_COMMAND   ""
        BUILD_COMMAND     ""
        EXCLUDE_FROM_ALL TRUE
    )

    ExternalProject_Get_Property(external_seccomp SOURCE_DIR)
    set(LIB_SECCOMP_INCLUDE_PATH ${SOURCE_DIR}/include)
    set(seccomp_download_dependent TRUE)
endif()

add_library(seccomp_headers INTERFACE)
target_include_directories(seccomp_headers SYSTEM INTERFACE "${LIB_SECCOMP_INCLUDE_PATH}")
if(seccomp_download_dependent)
    add_dependencies(seccomp_headers external_seccomp)
endif()
