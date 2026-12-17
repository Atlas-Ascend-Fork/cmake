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

unset(GTEST_FOUND CACHE)
unset(GTEST_INCLUDE CACHE)
unset(GTEST_LIBRARY CACHE)
unset(GTEST_MAIN_LIBRARY CACHE)
unset(GMOCK_LIBRARY CACHE)
unset(GMOCK_MAIN_LIBRARY CACHE)
set(GTEST_INSTALL_PATH ${CANN_3RD_LIB_PATH}/lib_cache/gtest_shared)

find_path(GTEST_INCLUDE
    NAMES gtest/gtest.h
    NO_CMAKE_SYSTEM_PATH
    NO_CMAKE_FIND_ROOT_PATH
    PATHS ${GTEST_INSTALL_PATH}/include)

find_library(GTEST_LIBRARY
    NAMES libgtest.so
    PATH_SUFFIXES lib lib64
    NO_CMAKE_SYSTEM_PATH
    NO_CMAKE_FIND_ROOT_PATH
    PATHS ${GTEST_INSTALL_PATH})

find_library(GTEST_MAIN_LIBRARY
    NAMES libgtest_main.so
    PATH_SUFFIXES lib lib64
    NO_CMAKE_SYSTEM_PATH
    NO_CMAKE_FIND_ROOT_PATH
    PATHS ${GTEST_INSTALL_PATH})

find_library(GMOCK_LIBRARY
    NAMES libgmock.so
    PATH_SUFFIXES lib lib64
    NO_CMAKE_SYSTEM_PATH
    NO_CMAKE_FIND_ROOT_PATH
    PATHS ${GTEST_INSTALL_PATH})

find_library(GMOCK_MAIN_LIBRARY
    NAMES libgmock_main.so
    PATH_SUFFIXES lib lib64
    NO_CMAKE_SYSTEM_PATH
    NO_CMAKE_FIND_ROOT_PATH
    PATHS ${GTEST_INSTALL_PATH})

include(FindPackageHandleStandardArgs)
find_package_handle_standard_args(gtest
    FOUND_VAR
    GTEST_FOUND
    REQUIRED_VARS
    GTEST_INCLUDE
    GTEST_LIBRARY
    GTEST_MAIN_LIBRARY
    GMOCK_LIBRARY
    GMOCK_MAIN_LIBRARY)

if(GTEST_FOUND AND NOT FORCE_REBUILD_CANN_3RD)
    message(STATUS "[ThirdParty][gtest_shared] shared found in ${GTEST_INSTALL_PATH}, and not force rebuild cann third_party")
    add_custom_target(gtest_shared_build)
else()
    if (EXISTS "${CANN_3RD_LIB_PATH}/googletest-1.14.0.tar.gz")
        message(STATUS "[ThirdParty][gtest_shared] use local tar.gz")
        set(REQ_URL "${CANN_3RD_LIB_PATH}/googletest-1.14.0.tar.gz")
    else()
        message(STATUS "[ThirdParty][gtest_shared] not use cache, download the source code")
        set(REQ_URL "https://cann-3rd.obs.cn-north-4.myhuaweicloud.com/googletest/googletest-1.14.0.tar.gz")
    endif()
    set (gtest_CXXFLAGS "-D_GLIBCXX_USE_CXX11_ABI=${CANN_CXX11_ABI} -O2 -D_FORTIFY_SOURCE=2 -fPIC -fstack-protector-all -Wl,-z,relro,-z,now,-z,noexecstack")
    set (gtest_CFLAGS   "-O2 -D_FORTIFY_SOURCE=2 -fPIC -fstack-protector-all -Wl,-z,relro,-z,now,-z,noexecstack")

    include(ExternalProject)
    if(CMAKE_GENERATOR MATCHES "Makefiles")
        set(GTEST_SHARED_EP_BUILD_CMD $(MAKE))
        set(GTEST_SHARED_EP_INSTALL_CMD $(MAKE) install)
    else()
        set(GTEST_SHARED_EP_BUILD_CMD ${CMAKE_COMMAND} --build <BINARY_DIR> --config $<CONFIG>)
        set(GTEST_SHARED_EP_INSTALL_CMD ${CMAKE_COMMAND} --build <BINARY_DIR> --config $<CONFIG> --target install)
    endif()
    ExternalProject_Add(gtest_shared_build
        URL ${REQ_URL}
        URL_HASH SHA256=8ad598c73ad796e0d8280b082cebd82a630d73e73cd3c70057938a6501bba5d7
        TIMEOUT 300
        DOWNLOAD_DIR ${CANN_3RD_LIB_PATH}/pkg
        SOURCE_DIR ${GTEST_INSTALL_PATH}
        CONFIGURE_COMMAND ${CMAKE_COMMAND}
        -G ${CMAKE_GENERATOR}
        -DCMAKE_CXX_FLAGS=${gtest_CXXFLAGS}
        -DCMAKE_C_FLAGS=${gtest_CFLAGS}
        -DCMAKE_INSTALL_PREFIX=${GTEST_INSTALL_PATH}
        -DCMAKE_INSTALL_LIBDIR=lib64
        -DBUILD_SHARED_LIBS=ON
        -DCMAKE_C_COMPILER_LAUNCHER=${CMAKE_C_COMPILER_LAUNCHER}
        -DCMAKE_CXX_COMPILER_LAUNCHER=${CMAKE_CXX_COMPILER_LAUNCHER}
        <SOURCE_DIR>
        BUILD_COMMAND ${GTEST_SHARED_EP_BUILD_CMD}
        INSTALL_COMMAND ${GTEST_SHARED_EP_INSTALL_CMD}
        EXCLUDE_FROM_ALL TRUE
        )
    set(GTEST_INCLUDE ${GTEST_INSTALL_PATH}/include)
    set(GTEST_LIBRARY ${GTEST_INSTALL_PATH}/lib64/libgtest.so.1.14.0)
    set(GMOCK_LIBRARY ${GTEST_INSTALL_PATH}/lib64/libgmock.so.1.14.0)
    set(GTEST_MAIN_LIBRARY ${GTEST_INSTALL_PATH}/lib64/libgtest_main.so.1.14.0)
    set(GMOCK_MAIN_LIBRARY ${GTEST_INSTALL_PATH}/lib64/libgmock_main.so.1.14.0)
endif()

add_library(GTestShared::gtest SHARED IMPORTED GLOBAL)
add_dependencies(GTestShared::gtest gtest_shared_build)

add_library(GTestShared::gmock SHARED IMPORTED GLOBAL)
add_dependencies(GTestShared::gmock gtest_shared_build)
target_link_libraries(GTestShared::gmock INTERFACE GTestShared::gtest)

add_library(GTestShared::gtest_main SHARED IMPORTED GLOBAL)
add_dependencies(GTestShared::gtest_main gtest_shared_build)
target_link_libraries(GTestShared::gtest_main INTERFACE GTestShared::gtest)

add_library(GTestShared::gmock_main SHARED IMPORTED GLOBAL)
add_dependencies(GTestShared::gmock_main gtest_shared_build)
target_link_libraries(GTestShared::gmock_main INTERFACE GTestShared::gmock)

if (NOT EXISTS ${GTEST_INCLUDE})
    file(MAKE_DIRECTORY "${GTEST_INCLUDE}")
endif ()

# 缓存命中时使用实际探测结果；构建分支使用 ExternalProject 的安装路径。
set_target_properties(GTestShared::gtest PROPERTIES
    IMPORTED_LOCATION ${GTEST_LIBRARY}
    INTERFACE_INCLUDE_DIRECTORIES ${GTEST_INCLUDE})

set_target_properties(GTestShared::gmock PROPERTIES
    IMPORTED_LOCATION ${GMOCK_LIBRARY}
    INTERFACE_INCLUDE_DIRECTORIES ${GTEST_INCLUDE})

set_target_properties(GTestShared::gtest_main PROPERTIES
    IMPORTED_LOCATION ${GTEST_MAIN_LIBRARY}
    INTERFACE_INCLUDE_DIRECTORIES ${GTEST_INCLUDE})

set_target_properties(GTestShared::gmock_main PROPERTIES
    IMPORTED_LOCATION ${GMOCK_MAIN_LIBRARY}
    INTERFACE_INCLUDE_DIRECTORIES ${GTEST_INCLUDE})
