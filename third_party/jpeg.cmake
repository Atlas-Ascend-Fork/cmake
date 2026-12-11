# ----------------------------------------------------------------------------
# This program is free software, you can redistribute it and/or modify it.
# Copyright (c) 2025 Huawei Technologies Co., Ltd.
# This file is a part of the CANN Open Software.
# Licensed under CANN Open Software License Agreement Version 2.0 (the "License").
# Please refer to the License for details. You may not use this file except in compliance with the License.
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND, EITHER EXPRESS OR IMPLIED, INCLUDING
# BUT NOT LIMITED TO NON-INFRINGEMENT, MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE. See LICENSE in the root of
# the software repository for the full text of the License.
# ----------------------------------------------------------------------------
include_guard(GLOBAL)

set(JPEG_TAR_PKG_PATH ${CANN_3RD_LIB_PATH}/libjpeg-turbo/libjpeg-turbo-3.0.1.tar.gz)
if(EXISTS "${JPEG_TAR_PKG_PATH}")
    set(REQ_URL "${JPEG_TAR_PKG_PATH}")
else()
    set(REQ_URL "https://cann-3rd.obs.cn-north-4.myhuaweicloud.com/libjpeg-turbo/libjpeg-turbo-3.0.1.tar.gz")
endif()
message(STATUS "[ThirdParty][libjpeg-turbo] valued url path: ${REQ_URL}.")

set(JPEG_C_FLAGS "-fPIC -fexceptions -D_FORTIFY_SOURCE=2 -O2 -fvisibility=hidden -DCONFIG_MASK_JWARN")
set(JPEG_INSTALL_PATH ${CMAKE_CURRENT_BINARY_DIR}/libjpeg-turbo)

set(JPEG_TOOLCHAIN_ARGS)
if(CMAKE_TOOLCHAIN_FILE)
    list(APPEND JPEG_TOOLCHAIN_ARGS -DCMAKE_TOOLCHAIN_FILE=${CMAKE_TOOLCHAIN_FILE})
    if(TOOLCHAIN_DIR)
        list(APPEND JPEG_TOOLCHAIN_ARGS -DTOOLCHAIN_DIR=${TOOLCHAIN_DIR})
    endif()
endif()

set(JPEG_DOWNLOAD_ARGS)
if(CMAKE_VERSION VERSION_GREATER_EQUAL "3.24")
    list(APPEND JPEG_DOWNLOAD_ARGS DOWNLOAD_EXTRACT_TIMESTAMP true)
endif()

include(ExternalProject)
ExternalProject_Add(third_party_jpeg
    URL ${REQ_URL}
    ${JPEG_DOWNLOAD_ARGS}
    URL_HASH SHA256=22429507714ae147b3acacd299e82099fce5d9f456882fc28e252e4579ba2a75
    TIMEOUT 300
    CONFIGURE_COMMAND ${CMAKE_COMMAND}
        -G ${CMAKE_GENERATOR}
        -DCMAKE_C_COMPILER_LAUNCHER=${CMAKE_C_COMPILER_LAUNCHER}
        -DCMAKE_C_FLAGS=${JPEG_C_FLAGS}
        -DCMAKE_INSTALL_PREFIX=${JPEG_INSTALL_PATH}
        -DCMAKE_INSTALL_DEFAULT_LIBDIR=lib
        -DCMAKE_POLICY_VERSION_MINIMUM=3.5
        -DENABLE_SHARED=FALSE
        -DWITH_JPEG8=ON
        -DWITH_SIMD=ON
        ${JPEG_TOOLCHAIN_ARGS}
    <SOURCE_DIR>
    BUILD_BYPRODUCTS
        ${JPEG_INSTALL_PATH}/lib/libjpeg.a
        ${JPEG_INSTALL_PATH}/lib/libturbojpeg.a
    EXCLUDE_FROM_ALL TRUE
)

file(MAKE_DIRECTORY ${JPEG_INSTALL_PATH}/include)

add_library(jpeg STATIC IMPORTED)
set_target_properties(jpeg PROPERTIES
    INTERFACE_INCLUDE_DIRECTORIES "${JPEG_INSTALL_PATH}/include"
    IMPORTED_LOCATION             "${JPEG_INSTALL_PATH}/lib/libjpeg.a"
)
add_dependencies(jpeg third_party_jpeg)

add_library(jpeg_headers INTERFACE)
target_include_directories(jpeg_headers SYSTEM INTERFACE ${JPEG_INSTALL_PATH}/include)
add_dependencies(jpeg_headers third_party_jpeg)

add_library(static_turbojpeg STATIC IMPORTED)
set_target_properties(static_turbojpeg PROPERTIES
    INTERFACE_INCLUDE_DIRECTORIES "${JPEG_INSTALL_PATH}/include"
    IMPORTED_LOCATION             "${JPEG_INSTALL_PATH}/lib/libturbojpeg.a"
)
add_dependencies(static_turbojpeg third_party_jpeg)
