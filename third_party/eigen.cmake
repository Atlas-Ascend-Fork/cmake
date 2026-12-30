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

if(EXISTS "${CANN_3RD_LIB_PATH}/eigen-5.0.0.tar.gz")
    message(STATUS "[ThirdParty][eigen] tar.gz found in cache: ${CANN_3RD_LIB_PATH}/eigen-5.0.0.tar.gz")
    set(REQ_URL "${CANN_3RD_LIB_PATH}/eigen-5.0.0.tar.gz")
elseif(IS_DIRECTORY "${CANN_3RD_LIB_PATH}/eigen-5.0.0")
    message(STATUS "[ThirdParty][eigen] path found in cache: ${CANN_3RD_LIB_PATH}/eigen-5.0.0")
    set(REQ_URL "${CANN_3RD_LIB_PATH}/eigen-5.0.0")
elseif(IS_DIRECTORY "${CANN_3RD_LIB_PATH}/eigen")
    message(STATUS "[ThirdParty][eigen] path found in cache: ${CANN_3RD_LIB_PATH}/eigen")
    set(REQ_URL "${CANN_3RD_LIB_PATH}/eigen")
else()
    message(STATUS "[ThirdParty][eigen] package needs to be downloaded.")
    set(REQ_URL "https://cann-3rd.obs.cn-north-4.myhuaweicloud.com/eigen/eigen-5.0.0.tar.gz")
endif()

include(ExternalProject)
ExternalProject_Add(external_eigen
    URL ${REQ_URL}
    URL_HASH SHA256=93f7f0462988b934e632a9fba58af55192ffceae38e8f46233f4f62cb1e79370
    TIMEOUT 300
    DOWNLOAD_DIR ${CANN_3RD_LIB_PATH}/pkg
    PREFIX third_party
    INSTALL_COMMAND ""
    BUILD_COMMAND ""
    EXCLUDE_FROM_ALL TRUE
)

ExternalProject_Get_Property(external_eigen SOURCE_DIR)

add_library(Eigen INTERFACE)
target_compile_options(Eigen INTERFACE -w)
target_include_directories(Eigen SYSTEM INTERFACE "${SOURCE_DIR}")
add_dependencies(Eigen external_eigen)

add_library(Eigen3::Eigen ALIAS Eigen)
