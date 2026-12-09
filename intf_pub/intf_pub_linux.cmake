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
if(TARGET intf_pub)
    return()
endif()

add_library(intf_pub_base INTERFACE)

target_compile_options(intf_pub_base INTERFACE
    -fPIC
    -pipe
    -Wall
    -Wextra
    -Wfloat-equal
    -fno-common
    $<$<COMPILE_LANG_AND_ID:C,GNU>:$<IF:$<VERSION_GREATER:${CMAKE_C_COMPILER_VERSION},4.8.5>,-fstack-protector-strong,-fstack-protector-all>>
    $<$<COMPILE_LANG_AND_ID:C,Clang>:$<IF:$<VERSION_GREATER:${CMAKE_C_COMPILER_VERSION},10.0.0>,-fstack-protector-strong,-fstack-protector-all>>
    $<$<COMPILE_LANG_AND_ID:CXX,GNU>:$<IF:$<VERSION_GREATER:${CMAKE_CXX_COMPILER_VERSION},4.8.5>,-fstack-protector-strong,-fstack-protector-all>>
    $<$<COMPILE_LANG_AND_ID:CXX,Clang>:$<IF:$<VERSION_GREATER:${CMAKE_CXX_COMPILER_VERSION},10.0.0>,-fstack-protector-strong,-fstack-protector-all>>
    $<$<BOOL:${ENABLE_ASAN}>:-fsanitize=address -fsanitize=leak -fsanitize-recover=address -fno-stack-protector -fno-omit-frame-pointer -g>
    $<$<BOOL:${ENABLE_TSAN}>:-fsanitize=thread -fno-omit-frame-pointer -g>
    $<$<BOOL:${ENABLE_UBSAN}>:-fsanitize=undefined -fno-sanitize=alignment -g>
    $<$<BOOL:${ENABLE_GCOV}>:--coverage>
)

# 增强告警选项，仅当 ENABLE_STRICT_WARNINGS 开启时生效。
# 单仓编译：组件 set(ENABLE_STRICT_WARNINGS ON) 后调用 add_cann_target_options（首次 include intf_pub）即生效。
# 多仓联编：通过命令行 -DENABLE_STRICT_WARNINGS=ON 整体控制（首次 include 时展开固化）。
if(ENABLE_STRICT_WARNINGS)
    target_compile_options(intf_pub_base INTERFACE
        -Wformat=2
        $<$<OR:$<COMPILE_LANG_AND_ID:C,GNU>,$<COMPILE_LANG_AND_ID:CXX,GNU>>:-Wformat-overflow=2>
        $<$<OR:$<COMPILE_LANG_AND_ID:C,GNU>,$<COMPILE_LANG_AND_ID:CXX,GNU>>:-Wformat-truncation=2>
        $<$<OR:$<COMPILE_LANG_AND_ID:C,GNU>,$<COMPILE_LANG_AND_ID:CXX,GNU>>:-Wduplicated-cond>
        $<$<OR:$<COMPILE_LANG_AND_ID:C,GNU>,$<COMPILE_LANG_AND_ID:CXX,GNU>>:-Wlogical-op>
        -Winit-self
        $<$<OR:$<COMPILE_LANG_AND_ID:C,GNU>,$<COMPILE_LANG_AND_ID:CXX,GNU>>:-Wtrampolines>
        $<$<OR:$<COMPILE_LANG_AND_ID:C,GNU>,$<COMPILE_LANG_AND_ID:CXX,GNU>>:-Wshift-overflow=2>
        -Wpointer-arith
        -Wcast-qual
        -Wcast-align
        -Wvla
        -Wdouble-promotion
        $<$<OR:$<COMPILE_LANG_AND_ID:C,GNU>,$<COMPILE_LANG_AND_ID:CXX,GNU>>:-Wshadow=local>
        -Wdate-time
        $<$<COMPILE_LANGUAGE:CXX>:-Wnon-virtual-dtor>
    )
endif()

# __FILE__ 路径重映射：选项由 __cann_setup_file_remap（经 init_cann_project）在 configure 期
# 探测并计算（编译器不支持或老框架联编时变量为空），此处统一挂到 intf_pub_base，所有链接
# intf_pub 族的 target 生效；未调用 init_cann_project 的直接 include 场景变量未定义，自动跳过。
# 列表顺序即命令行顺序，不可重排：多条 map 重叠时 GCC 取最后一条匹配者，框架已按该约束排好序
if(CANN_FILE_REMAP_SUPPORTED AND CANN_FILE_REMAP_FLAGS)
    target_compile_options(intf_pub_base INTERFACE ${CANN_FILE_REMAP_FLAGS})
endif()

# ABI 值由 init_cann_project() 统一计算，此处直接引用
# 若未调用 init_cann_project()（如直接 include intf_pub），使用与 init_cann_project 一致的默认值
if(NOT DEFINED CANN_CXX11_ABI)
    if(DEFINED USE_CXX11_ABI)
        if(USE_CXX11_ABI)
            set(CANN_CXX11_ABI 1)
        else()
            set(CANN_CXX11_ABI 0)
        endif()
    elseif(NOT PRODUCT_SIDE STREQUAL "device")
        set(CANN_CXX11_ABI 0)
    else()
        set(CANN_CXX11_ABI 1)
    endif()
endif()
if(DEFINED CANN_CXX11_ABI)
    # 支持target通设置CANN_GLIBCXX_USE_CXX11_ABI属性，配置_GLIBCXX_USE_CXX11_ABI编译宏的值
    string(CONCAT _GEN_EXPR
        "$<$<COMPILE_LANGUAGE:CXX>:"
        "$<IF:"
        "$<OR:"
        "$<STREQUAL:$<TARGET_PROPERTY:CANN_GLIBCXX_USE_CXX11_ABI>,0>,"
        "$<BOOL:$<TARGET_PROPERTY:CANN_GLIBCXX_USE_CXX11_ABI>>>,"
        "_GLIBCXX_USE_CXX11_ABI=$<TARGET_PROPERTY:CANN_GLIBCXX_USE_CXX11_ABI>,"
        "_GLIBCXX_USE_CXX11_ABI=${CANN_CXX11_ABI}>>"
    )
    target_compile_definitions(intf_pub_base INTERFACE
        "${_GEN_EXPR}"
    )
    unset(_GEN_EXPR)
endif()

target_compile_definitions(intf_pub_base INTERFACE
    $<$<CONFIG:Release>:CFG_BUILD_NDEBUG>
    $<$<CONFIG:Debug>:CFG_BUILD_DEBUG>
    $<$<CONFIG:Release>:NDEBUG>
    LINUX=0
)

target_link_options(intf_pub_base INTERFACE
    -Wl,-z,relro
    -Wl,-z,now
    -Wl,-z,noexecstack
    $<$<STREQUAL:$<TARGET_PROPERTY:TYPE>,EXECUTABLE>:-pie>
    $<$<CONFIG:Release>:-Wl,--build-id=none>
    $<$<CONFIG:Release>:-s>
    $<$<BOOL:${ENABLE_ASAN}>:-fsanitize=address>
    $<$<BOOL:${ENABLE_TSAN}>:-fsanitize=thread>
    $<$<BOOL:${ENABLE_UBSAN}>:-fsanitize=undefined>
    $<$<BOOL:${ENABLE_GCOV}>:--coverage>
)

target_link_libraries(intf_pub_base INTERFACE
    -pthread
)

add_library(intf_pub INTERFACE)
target_link_libraries(intf_pub INTERFACE
    intf_pub_base
)

target_compile_options(intf_pub INTERFACE
    $<$<COMPILE_LANGUAGE:CXX>:-std=c++17>
)

add_library(intf_pub_cxx14 INTERFACE)
target_link_libraries(intf_pub_cxx14 INTERFACE
    intf_pub_base
)

target_compile_options(intf_pub_cxx14 INTERFACE
    $<$<COMPILE_LANGUAGE:CXX>:-std=c++14>
)
