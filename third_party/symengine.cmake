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

add_library(symengine STATIC IMPORTED GLOBAL)
set(SYMENGINE_INSTALL_DIR "${CANN_3RD_LIB_PATH}/lib_cache/symengine")
set(SYMENGINE_LIB_FILE "${SYMENGINE_INSTALL_DIR}/lib/libsymengine.a")
set(SYMENGINE_INCLUDE_DIR "${SYMENGINE_INSTALL_DIR}/include")
if(NOT EXISTS ${SYMENGINE_INCLUDE_DIR})
    file(MAKE_DIRECTORY "${SYMENGINE_INCLUDE_DIR}")
endif()
set_target_properties(symengine PROPERTIES
    IMPORTED_LOCATION "${SYMENGINE_LIB_FILE}"
    INTERFACE_INCLUDE_DIRECTORIES "${SYMENGINE_INCLUDE_DIR}"
)

set(LIB_FILE "${SYMENGINE_LIB_FILE}") # 编译之后才会有的文件，用于判断是否已经编译
set(MOD_FILE "${CANN_3RD_LIB_PATH}/symengine/symengine/mod.cpp") # 打上patch之后才会有的文件,用于判断是否打了patch
set(CMAKE_FILE "${CANN_3RD_LIB_PATH}/symengine/CMakeLists.txt") # 用于判断是否已下载并解压
set(REQ_URL "${CANN_3RD_LIB_PATH}/symengine/symengine-0.12.0.tar.gz")
set(SYMENGINE_EXTRA_ARGS "")
if(EXISTS ${LIB_FILE})
    message(STATUS "[ThirdParty][symengine] ${LIB_FILE} found, symengine is ready after compile.")
else()
    if(EXISTS ${MOD_FILE})
        message(STATUS "[ThirdParty][symengine] ${MOD_FILE} found, symengine is ready with patch installed.")
    elseif(EXISTS ${CMAKE_FILE})
        message(STATUS "[ThirdParty][symengine] ${CMAKE_FILE} found, symengine is ready without patch installed.")
        list(APPEND SYMENGINE_EXTRA_ARGS
            PATCH_COMMAND patch --forward --batch --quiet -r - -p1 < ${CMAKE_CURRENT_LIST_DIR}/patch/symengine_add_mod.patch
        )
    elseif(EXISTS ${REQ_URL})
        message(STATUS "[ThirdParty][symengine] ${REQ_URL} found.")
        list(APPEND SYMENGINE_EXTRA_ARGS
            URL ${REQ_URL}
            PATCH_COMMAND patch --forward --batch --quiet -r - -p1 < ${CMAKE_CURRENT_LIST_DIR}/patch/symengine_add_mod.patch
        )
    else()
        message(STATUS "[ThirdParty][symengine] symengine not found, need download.")
        set(REQ_URL "https://gitcode.com/cann-src-third-party/symengine/releases/download/v0.12.0/symengine-0.12.0.tar.gz")
        list(APPEND SYMENGINE_EXTRA_ARGS
            URL ${REQ_URL}
            URL_HASH SHA256=1b5c3b0bc6a9f187635f93585649f24a18e9c7f2167cebcd885edeaaf211d956
            TIMEOUT 300
            DOWNLOAD_DIR ${CANN_3RD_LIB_PATH}/symengine
            PATCH_COMMAND patch --forward --batch --quiet -r - -p1 < ${CMAKE_CURRENT_LIST_DIR}/patch/symengine_add_mod.patch
        )
    endif()
    set(SYMENGINE_CXXFLAGS "-fPIC -D_GLIBCXX_USE_CXX11_ABI=${CANN_CXX11_ABI} -std=c++17")
    include(ExternalProject)
    if(CMAKE_GENERATOR MATCHES "Makefiles")
        set(SYMENGINE_EP_BUILD_CMD $(MAKE))
        set(SYMENGINE_EP_INSTALL_CMD $(MAKE) install)
    else()
        set(SYMENGINE_EP_BUILD_CMD ${CMAKE_COMMAND} --build <BINARY_DIR> --config $<CONFIG>)
        set(SYMENGINE_EP_INSTALL_CMD ${CMAKE_COMMAND} --build <BINARY_DIR> --config $<CONFIG> --target install)
    endif()
    ExternalProject_Add(symengine_build
        SOURCE_DIR ${CANN_3RD_LIB_PATH}/symengine
        ${SYMENGINE_EXTRA_ARGS}
        CONFIGURE_COMMAND ${CMAKE_COMMAND}
            -G ${CMAKE_GENERATOR}
            -DCMAKE_VERBOSE_MAKEFILE=ON
            -DINTEGER_CLASS:STRING=boostmp
            -DBUILD_SHARED_LIBS:BOOL=OFF
            -DBOOST_ROOT=${CANN_3RD_LIB_PATH}/lib_cache/boost
            -DBUILD_TESTS=off
            -DCMAKE_POLICY_VERSION_MINIMUM=3.5
            -DCMAKE_CXX_STANDARD=17
            -DWITH_SYMENGINE_THREAD_SAFE:BOOL=ON
            -DCMAKE_CXX_EXTENSIONS=OFF
            -DCMAKE_INSTALL_LIBDIR=lib
            -DCMAKE_CXX_FLAGS=${SYMENGINE_CXXFLAGS}
            -DCMAKE_C_COMPILER_LAUNCHER=${CMAKE_C_COMPILER_LAUNCHER}
            -DCMAKE_CXX_COMPILER_LAUNCHER=${CMAKE_CXX_COMPILER_LAUNCHER}
            -DCMAKE_INSTALL_PREFIX=${SYMENGINE_INSTALL_DIR}
            -DCMAKE_PREFIX_PATH=${CANN_3RD_LIB_PATH}/lib_cache/boost
            <SOURCE_DIR>
        BUILD_COMMAND ${SYMENGINE_EP_BUILD_CMD}
        INSTALL_COMMAND ${SYMENGINE_EP_INSTALL_CMD}
        EXCLUDE_FROM_ALL TRUE
    )
    include(${CMAKE_CURRENT_LIST_DIR}/boost.cmake)
    add_dependencies(symengine_build third_party_boost_headers)
    add_dependencies(symengine symengine_build)
endif()
