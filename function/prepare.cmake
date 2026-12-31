# -----------------------------------------------------------------------------------------------------------
# Copyright (c) 2026 Huawei Technologies Co., Ltd.
# This program is free software, you can redistribute it and/or modify it under the terms and conditions of
# CANN Open Software License Agreement Version 2.0 (the "License").
# Please refer to the License for details. You may not use this file except in compliance with the License.
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND, EITHER EXPRESS OR IMPLIED,
# INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT, MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE.
# See LICENSE in the root of the software repository for the full text of the License.
# -----------------------------------------------------------------------------------------------------------

get_filename_component(CANN_CMAKE_DIR "${CMAKE_CURRENT_LIST_DIR}" DIRECTORY)

if(NOT PROJECT_SOURCE_DIR)
    # 单仓编译
    set(TOPLEVEL_PROJECT ON)
else()
    # 多仓联编
    set(TOPLEVEL_PROJECT OFF)
endif()

function(__cann_print_summary)
    if(ENABLE_CCACHE)
        if(CCACHE_PROGRAM)
            set(CCACHE_FOUND_MSG "Found ccache, ")
        else()
            set(CCACHE_FOUND_MSG "Ccache not found, ")
        endif()
    else()
        set(CCACHE_FOUND_MSG "")
    endif()

    message(STATUS "Initialization summary: ${CCACHE_FOUND_MSG}TARGET_ARCH: ${TARGET_ARCH}")
endfunction()

function(__cann_get_target_arch)
    string(TOLOWER "${CMAKE_SYSTEM_PROCESSOR}" ARCH_LOW)
    if (ARCH_LOW MATCHES "x86_64|amd64")
        set(TARGET_ARCH x86_64 PARENT_SCOPE)
    elseif (ARCH_LOW MATCHES "aarch64|arm64|arm")
        set(TARGET_ARCH aarch64 PARENT_SCOPE)
    else ()
        message(WARNING "Unknown architecture: ${CMAKE_SYSTEM_PROCESSOR}")
        set(TARGET_ARCH PARENT_SCOPE)
    endif()
endfunction()

# 检查构建环境是否满足要求：编译器版本、依赖工具等
function(__cann_check_build_env)
    set(_min_version "7.3.0")
    if(CMAKE_C_COMPILER_ID STREQUAL "GNU" AND CMAKE_C_COMPILER_VERSION VERSION_LESS "${_min_version}")
        message(FATAL_ERROR "gcc version ${CMAKE_C_COMPILER_VERSION} is too old, requires >= ${_min_version}.")
    endif()

    check_cann_build_tool(python3)
endfunction()

# 添加target公共编译和链接选项
macro(add_cann_target_options)
    include(${CANN_CMAKE_DIR}/intf_pub/intf_pub_linux.cmake)
endmacro()

# __FILE__ 路径重映射（在 init_cann_project 中调用，须位于 add_subdirectory 引入组件仓之前）
#
# 目标：__FILE__（及 __builtin_FILE）输出源码树相对路径，不泄露构建机绝对路径。
# 手段：-fmacro-prefix-map=<前缀>=.（GCC 8+/Clang 10+，生成器无关、PCH 兼容，业界标准做法），
#       编译器展开源文件绝对路径时，命中前缀的部分替换为 "."，例（前缀=仓库根）：
#       /home/user/cann/runtime/src/a.cc  ->  ./src/a.cc
#       设置 CCACHE_BASEDIR 后，ccache 会把源文件、-I 等绝对路径改写为相对"编译 cwd"的路径
#       （形如 ../../../<pkg>/src/a.cc），无法命中绝对前缀，因此另按生成器追加相对形态前缀：
#       Ninja 的编译 cwd 恒为构建根，configure 期直接算出相对前缀；Make 的编译 cwd 为各 target
#       自身的二进制目录（深度无法在 configure 期预知），CMake 3.24+ 下用 $<PATH:RELATIVE_PATH>
#       在生成期按 target 计算
#
# 生效范围：单仓（TOPLEVEL_PROJECT）与新框架联编（ENABLE_UNIFIED_BUILD）；
# 老框架联编（两者皆否）直接置 FALSE 回退旧版行为，不做探测不做注入
#
# 本函数产出：
#   - 模式与编译器能力均满足时：置 CANN_FILE_REMAP_SUPPORTED=TRUE 与 CANN_FILE_REMAP_FLAGS
#     （均 PARENT_SCOPE，供 intf_pub_linux.cmake 消费）；FLAGS 为每个归一化前缀一条绝对形态选项，
#     外加按生成器生成的相对形态选项（genex 语言列表按已启用语言拼接），由 intf_pub_linux.cmake
#     挂到 intf_pub_base，仅链接 intf_pub 族的 target 生效；探测结果进 cache
#     （CANN_C(XX)_HAS_MACRO_PREFIX_MAP，同一 build 目录只探测一次）；打一条 STATUS 消息
#   - 任一条件不满足（老框架联编 / gcc 7.x 无此选项 / 已启用 C/CXX 未全部支持）时：
#     仅置 CANN_FILE_REMAP_SUPPORTED=FALSE，零注入零消息，由 init_cann_project 兜底回退
#     旧版编译规则覆写（详见调用处注释）
#   - 已知局限：
#     1) 生成器为 Make 且 CMake < 3.24 时无法生成相对形态前缀，设置 CCACHE_BASEDIR 后
#        __FILE__ 仍为相对编译 cwd 的路径（日志中带 ../..）
#     2) target 自身目录下的生成源文件被 ccache 改写后不含 ../ 段（形如
#        CMakeFiles/<tgt>.dir/x.pb.cc），相对形态前缀无法匹配，保持该写法
#
# 映射前缀的选取 —— 与编译命令中源文件路径的字面前缀保持一致（不做 REALPATH 改写，
# 避免 symlink 检出场景失配）：
#   - 用户设置 CANN_FILE_REMAP_ROOT（cache，分号分隔多根）时：整体覆盖下方自动源码根
#   - 单仓（TOPLEVEL_PROJECT）：仓库根（device 入口在 <仓库>/cmake/device，源码在仓库根下，需回溯两层）
#   - 联编（host/device superbuild）：CANN_TOP_DIR（REALPATH，与 function.cmake 的计算方式一致）
#   - CMAKE_BINARY_DIR：生成源（如 .pb.cc）所在，仅当不在已有前缀之下时追加
#   - 三方件（CANN_3RD_LIB_PATH）不映射：经 ExternalProject 独立构建，不继承父工程编译选项
function(__cann_setup_file_remap)
    # 用户自定义映射根（cache 变量，-D 可传，分号分隔多根），相对路径补全为绝对路径
    set(CANN_FILE_REMAP_ROOT "" CACHE STRING "Custom source root(s) for __FILE__ remap, overrides the auto-detected root")

    # 1. 模式守卫：老框架联编（未设置 ENABLE_UNIFIED_BUILD）不走 prefix-map，
    #    置 FALSE 交由调用方回退旧版编译规则覆写，与该特性合入前行为完全一致
    if(NOT TOPLEVEL_PROJECT AND NOT ENABLE_UNIFIED_BUILD)
        set(CANN_FILE_REMAP_SUPPORTED FALSE PARENT_SCOPE)
        return()
    endif()

    # 2. 能力探测（先于一切前缀计算，样本用合成值：编译器是否接受该选项与路径取值无关）：
    #    C/CXX 各自探测、结果按变量名进 cache；判定取 AND——已启用语言须全部支持，
    #    异构工具链（如 CC=gcc-7、CXX=g++-9）下一并回退、行为全仓一致；
    #    探测仅编译成静态库，规避交叉工具链下的链接依赖
    set(_flag "-fmacro-prefix-map=")
    set(_probe_flag "${_flag}x=x")
    get_property(_langs GLOBAL PROPERTY ENABLED_LANGUAGES)
    set(_applicable_langs)
    set(_supported TRUE)
    set(CMAKE_TRY_COMPILE_TARGET_TYPE STATIC_LIBRARY)
    if("C" IN_LIST _langs)
        list(APPEND _applicable_langs C)
        include(CheckCCompilerFlag)
        check_c_compiler_flag("${_probe_flag}" CANN_C_HAS_MACRO_PREFIX_MAP)
        if(NOT CANN_C_HAS_MACRO_PREFIX_MAP)
            set(_supported FALSE)
        endif()
    endif()
    if("CXX" IN_LIST _langs)
        list(APPEND _applicable_langs CXX)
        include(CheckCXXCompilerFlag)
        check_cxx_compiler_flag("${_probe_flag}" CANN_CXX_HAS_MACRO_PREFIX_MAP)
        if(NOT CANN_CXX_HAS_MACRO_PREFIX_MAP)
            set(_supported FALSE)
        endif()
    endif()
    unset(CMAKE_TRY_COMPILE_TARGET_TYPE)
    if(NOT _applicable_langs OR NOT _supported)
        # 无 C/CXX 语言或存在不支持的已启用语言（如 gcc 7.x）：静默回退
        set(CANN_FILE_REMAP_SUPPORTED FALSE PARENT_SCOPE)
        return()
    endif()

    # 3. 计算映射前缀根（原始列表：源码根 + CMAKE_BINARY_DIR）
    set(_prefixes)
    set(_root_from_user FALSE)
    if(CANN_FILE_REMAP_ROOT)
        set(_root_from_user TRUE)
        foreach(_r IN LISTS CANN_FILE_REMAP_ROOT)
            get_filename_component(_r "${_r}" ABSOLUTE)
            list(APPEND _prefixes "${_r}")
        endforeach()
    elseif(TOPLEVEL_PROJECT)
        if(PRODUCT_SIDE STREQUAL "device")
            get_filename_component(_root "${CMAKE_SOURCE_DIR}/../.." ABSOLUTE)
        else()
            set(_root "${CMAKE_SOURCE_DIR}")
        endif()
        list(APPEND _prefixes "${_root}")
    else()
        get_filename_component(_root "${CANN_CMAKE_DIR}/.." REALPATH)
        list(APPEND _prefixes "${_root}")
    endif()
    list(APPEND _prefixes "${CMAKE_BINARY_DIR}")

    # 4. 归一化：去尾斜杠 + 去重 + 剔除互相嵌套的前缀（保留更短者，不依赖多条 map 的匹配优先级）
    #    嵌套判定：_p 相对已收录前缀 _f 的路径不以 ../ 开头，即 _p 落在 _f 之下；
    #    例：[CANN_TOP_DIR, CANN_TOP_DIR/build] -> 仅保留 CANN_TOP_DIR（build 嵌套于其下）
    set(_normalized)
    foreach(_p IN LISTS _prefixes)
        string(REGEX REPLACE "/+$" "" _p "${_p}")
        if(NOT _p)
            continue()
        endif()
        set(_covered FALSE)
        foreach(_f IN LISTS _normalized)
            file(RELATIVE_PATH _rel "${_f}" "${_p}")
            if(NOT _rel MATCHES "^\\.\\./")
                set(_covered TRUE)
                break()
            endif()
        endforeach()
        if(NOT _covered)
            list(APPEND _normalized "${_p}")
        endif()
    endforeach()
    #    按字典序升序：GCC 的 prefix-map 按字面前缀匹配并取最后一条匹配者，而互相重叠的两个根
    #    必为"短者是长者的前缀"关系（如构建目录名恰为源码目录名的前缀），字典序恰好把短者排在前面
    list(SORT _normalized)
    if(NOT _normalized)
        # 无可映射前缀（实际不可达，兜底）：视为已走 prefix-map 路径，不触发调用方回退
        set(CANN_FILE_REMAP_SUPPORTED TRUE PARENT_SCOPE)
        return()
    endif()

    # 5. 构造并导出：每个归一化前缀一条绝对形态选项，外加按生成器生成的相对形态选项（genex 语言
    #    列表按已启用语言拼接，Make/Ninja 通用，compile_commands.json 干净），经 CANN_FILE_REMAP_FLAGS
    #    交由 intf_pub_linux.cmake 挂到 intf_pub_base（仅链接 intf_pub 族的 target 生效）
    list(JOIN _applicable_langs "," _langs_genex)
    set(_opts)
    foreach(_p IN LISTS _normalized)
        list(APPEND _opts "$<$<COMPILE_LANGUAGE:${_langs_genex}>:${_flag}${_p}=.>")
    endforeach()

    # 5b. 相对形态前缀（见文件头说明），各映射根的相对前缀须"短者在前"（GCC 取最后一条匹配者）：
    #     互相重叠的相对前缀必为"短者是长者的前缀"关系，字典序恰好满足这一点，故按相对前缀排序后注入。
    #     排序不使用拼接键（路径中可能出现任意分隔符）：对"相对 CMAKE_BINARY_DIR 的前缀"副本排序，
    #     再按值找回对应的映射根（Make 下各 target 的前缀仅公共 ../ 段数不同，长短关系与之一致）。
    #     映射根即构建根时相对路径为空串，统一记作 "."：空列表追加空串不产生元素，该根排在首位时
    #     两个列表会错位（相对前缀取到别的映射根），必须归一
    set(_rel_list)
    set(_rel_roots)
    foreach(_p IN LISTS _normalized)
        file(RELATIVE_PATH _rel "${CMAKE_BINARY_DIR}" "${_p}")
        string(REGEX REPLACE "/+$" "" _rel "${_rel}")
        if(NOT _rel)
            set(_rel ".")
        endif()
        list(APPEND _rel_list "${_rel}")
        list(APPEND _rel_roots "${_p}")
    endforeach()
    set(_rel_sorted ${_rel_list})
    list(SORT _rel_sorted)
    set(_rel_note "")
    foreach(_rel IN LISTS _rel_sorted)
        if(CMAKE_GENERATOR MATCHES "Ninja")
            # 编译 cwd 恒为构建根；映射根即构建根时没有可映射的相对前缀（"."），跳过
            if(_rel STREQUAL ".")
                continue()
            endif()
            set(_opt "${_flag}${_rel}=.")
        elseif(CMAKE_GENERATOR MATCHES "Makefiles" AND CMAKE_VERSION VERSION_GREATER_EQUAL 3.24)
            # 编译 cwd 为各 target 自身的 BINARY_DIR，在生成期按消费 target 计算；
            # 根路径中的逗号须写成 $<COMMA>，否则会被当作 genex 的参数分隔符；
            # 映射根即 cwd 时结果为 "."（根目录下的 target），没有可映射的相对前缀，跳过
            list(FIND _rel_list "${_rel}" _idx)
            list(GET _rel_roots ${_idx} _p)
            string(REPLACE "," "$<COMMA>" _p_genex "${_p}")
            set(_rel_genex "$<PATH:RELATIVE_PATH,${_p_genex},$<TARGET_PROPERTY:BINARY_DIR>>")
            set(_opt "$<$<NOT:$<STREQUAL:${_rel_genex},.>>:${_flag}${_rel_genex}=.>")
        else()
            # 其它生成器，或 Make + CMake < 3.24（无 $<PATH:RELATIVE_PATH>）：已知局限
            continue()
        endif()
        list(APPEND _opts "$<$<COMPILE_LANGUAGE:${_langs_genex}>:${_opt}>")
        set(_rel_note " + relative prefix")
    endforeach()
    set(CANN_FILE_REMAP_FLAGS ${_opts} PARENT_SCOPE)
    set(CANN_FILE_REMAP_SUPPORTED TRUE PARENT_SCOPE)
    string(REPLACE ";" " " _prefixes_str "${_normalized}")
    if(_root_from_user)
        message(STATUS "__FILE__ remap active${_rel_note} (CANN_FILE_REMAP_ROOT): ${_flag}${_prefixes_str} -> .")
    else()
        message(STATUS "__FILE__ remap active${_rel_note}: ${_flag}${_prefixes_str} -> .")
    endif()
endfunction()

# 生成 DEB 和 RPM 依赖字符串
# 辅助函数：规范化版本比较符，确保操作符与版本号之间有空格
function(normalize_version_cond input_str output_var)
    # 如果没有前缀，默认加 >=
    if(input_str MATCHES "^[0-9]")
        set(input_str ">= ${input_str}")
    endif()
    # 将 ">=8.5" 变成 ">= 8.5"
    string(REGEX REPLACE "([><=]+)([0-9])" "\\1 \\2" normalized "${input_str}")
    set(${output_var} "${normalized}" PARENT_SCOPE)
endfunction()

function(__cann_convert_dependencies_to_package_formats DEP_LIST OUT_DEB OUT_RPM)
    # 获取依赖列表的值
    set(dependencies ${${DEP_LIST}})

    set(DEB_DEPENDS "")
    set(RPM_REQUIRES "")

    foreach(dep_entry ${dependencies})
        # dep_entry 格式: "pkg >=8.5" 或 "pkg >= 8.5"（由 set_cann_run_dependencies 组合为单个字符串）
        string(REGEX MATCH "^([^ ]+) +(.*)" _ ${dep_entry})
        if(CMAKE_MATCH_COUNT GREATER 1)
            set(pkg_name "${CMAKE_MATCH_1}")
            set(raw_cond "${CMAKE_MATCH_2}")
        else()
            message(WARNING "Invalid dependency entry: ${dep_entry}")
            continue()
        endif()

        # 规范包名
        if(pkg_name STREQUAL "runtime")
            set(pkg_name "npu-runtime")
        endif()
        string(REPLACE "_" "-" pkg_name "${pkg_name}")

        # 规范化版本条件，确保操作符后有空格
        normalize_version_cond("${raw_cond}" cond_normalized)

        # ---- DEB 格式: "pkg (op version)" ----
        set(deb_entry "${pkg_name} (${cond_normalized})")
        if(DEB_DEPENDS)
            set(DEB_DEPENDS "${DEB_DEPENDS}, ${deb_entry}")
        else()
            set(DEB_DEPENDS "${deb_entry}")
        endif()

        # ---- RPM 格式: "pkg op version" ----
        set(rpm_entry "${pkg_name} ${cond_normalized}")
        if(RPM_REQUIRES)
            set(RPM_REQUIRES "${RPM_REQUIRES}, ${rpm_entry}")
        else()
            set(RPM_REQUIRES "${rpm_entry}")
        endif()
    endforeach()

    # 将结果返回给父作用域
    set(${OUT_DEB} "${DEB_DEPENDS}" PARENT_SCOPE)
    set(${OUT_RPM} "${RPM_REQUIRES}" PARENT_SCOPE)
endfunction()

# 设置cann工程公共参数
macro(init_cann_project)
    # 联合构建时，init函数可能被调用多次，保证第一次调用时生效，忽略后续调用
    if(NOT CANN_PROJECT_INITED)
        cmake_parse_arguments(CANN "PREPEND_MODULE_PATH" "PRODUCT_SIDE" "" ${ARGN})

        if(CANN_PRODUCT_SIDE)
            set(PRODUCT_SIDE "${CANN_PRODUCT_SIDE}")
        endif()

        # 统一计算 CXX11 ABI 值，供 intf_pub 和三方库共用
        # USE_CXX11_ABI 支持 0/1/ON/OFF/TRUE/FALSE 等布尔写法，统一归一化为 0 或 1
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

        if(POLICY CMP0135)
            cmake_policy(SET CMP0135 NEW)
        endif()

        include(CMakePrintHelpers)

        set(CANN_BINARY_COMPONENTS)
        set(CANN_BINARY_COMPONENTS_ALL FALSE)

        set(CMAKE_EXPORT_COMPILE_COMMANDS ON)
        set(CMAKE_CXX_STANDARD 17)
        set(CMAKE_CXX_STANDARD_REQUIRED ON)
        set(CMAKE_CXX_EXTENSIONS OFF)

        # __FILE__ 重映射：模式（单仓或 ENABLE_UNIFIED_BUILD 联编）与编译器能力均满足时
        # 将 -fmacro-prefix-map 选项经 intf_pub_base 注入（生成器无关、PCH 兼容，仅链接
        # intf_pub 族的 target 生效）；否则（gcc 7.x 或老框架联编）回退旧版编译规则覆写
        # （-D__FILE__ 取 basename，仅 Make 生成器生效，Ninja 下不重映射），静默处理，
        # 不干预 PCH（与旧版行为一致）
        __cann_setup_file_remap()
        if(NOT CANN_FILE_REMAP_SUPPORTED AND CMAKE_GENERATOR MATCHES "Makefiles")
            set(CMAKE_C_COMPILE_OBJECT
                "<CMAKE_C_COMPILER> <DEFINES> -D__FILE__='\"$(notdir $(abspath <SOURCE>))\"' -Wno-builtin-macro-redefined <INCLUDES> <FLAGS> -o <OBJECT> -c <SOURCE>"
            )
            set(CMAKE_CXX_COMPILE_OBJECT
                "<CMAKE_CXX_COMPILER> <DEFINES> -D__FILE__='\"$(notdir $(abspath <SOURCE>))\"' -Wno-builtin-macro-redefined <INCLUDES> <FLAGS> -o <OBJECT> -c <SOURCE>"
            )
        endif()

        if(DEFINED CACHE{ENABLE_CCACHE})
            set(ENABLE_CCACHE "${ENABLE_CCACHE}" CACHE BOOL "Enable ccache")
        else()
            if(DEFINED ENV{CANN_ENABLE_CCACHE})
                set(ENABLE_CCACHE "$ENV{CANN_ENABLE_CCACHE}" CACHE BOOL "Enable ccache")
            else()
                set(ENABLE_CCACHE "TRUE" CACHE BOOL "Enable ccache")
            endif()
        endif()

        if(ENABLE_CCACHE)
            find_program(CCACHE_PROGRAM ccache)
            if (CCACHE_PROGRAM)
                set(CMAKE_C_COMPILER_LAUNCHER ${CCACHE_PROGRAM})
                set(CMAKE_CXX_COMPILER_LAUNCHER ${CCACHE_PROGRAM})
            endif()
        endif()

        if(TOPLEVEL_PROJECT OR ENABLE_UNIFIED_BUILD)
            # install时不添加OPTIONAL选项，以保证打包产物完整
            set(INSTALL_OPTIONAL)
        endif()

        set(TARGET_SYSTEM_NAME Linux)

        set(INSTALL_LIBRARY_DIR lib)
        set(INSTALL_RUNTIME_DIR bin)
        set(INSTALL_INCLUDE_DIR include)
        set(INSTALL_CONFIG_DIR cmake)

        set(CANN_ASAN_COMPILE_OPTIONS "-fsanitize=address -fsanitize=leak -fsanitize-recover=address -fno-stack-protector -fno-omit-frame-pointer -g")

        # 组件使用ASCEND_INSTALL_PATH或ASCEND_CANN_PACKAGE_PATH作为cann包安装路径
        if(NOT ASCEND_INSTALL_PATH AND ASCEND_CANN_PACKAGE_PATH)
            set(ASCEND_INSTALL_PATH "${ASCEND_CANN_PACKAGE_PATH}")
        endif()

        # Init third_party default path witch not set in services.
        if(NOT CANN_3RD_LIB_PATH)
            set(CANN_3RD_LIB_PATH ${CMAKE_SOURCE_DIR}/third_party)
            message("set third_party default path: ${CANN_3RD_LIB_PATH}.")
        endif()

        # Currently used in third_party cmake scripts
        set(ENABLE_BIN_SRC FALSE CACHE BOOL "Use bin source path under CMAKE_BINARY_DIR to avoid concurrent write conflicts")

        __cann_get_target_arch()
        __cann_check_build_env()

        if(CANN_PREPEND_MODULE_PATH)
            list(PREPEND CMAKE_MODULE_PATH "${CANN_CMAKE_DIR}/modules")
            list(PREPEND CMAKE_PREFIX_PATH "${ASCEND_INSTALL_PATH}")
        endif()

        __cann_print_summary()

        set(CANN_PROJECT_INITED TRUE)
        unset(CANN_PREPEND_MODULE_PATH)
        unset(CANN_PRODUCT_SIDE)
    endif()
endmacro()

# 添加device侧工程
function(add_cann_device_project component)
    # 多仓联编时跳过device工程（superbuild 由 ExternalProject_Add 统一处理）
    if(NOT TOPLEVEL_PROJECT)
        return()
    endif()

    # ENABLE_BUILD_DEVICE为FALSE时跳过device工程
    # 注意：superbuild 模式下 ENABLE_BUILD_DEVICE 被置为 FALSE（见 superbuild/CMakeLists.txt），
    # 以避免子包各自启动 device 编译与 superbuild 的 ExternalProject_Add 冲突。
    if(DEFINED ENABLE_BUILD_DEVICE AND NOT ENABLE_BUILD_DEVICE)
        return()
    endif()

    cmake_parse_arguments(CANN "" "" "EXT_ARGS" ${ARGN})

    set(EP_CMAKE_ARGS)
    if(ASCEND_CANN_PACKAGE_PATH)
        list(APPEND EP_CMAKE_ARGS "-D" "ASCEND_CANN_PACKAGE_PATH=${ASCEND_CANN_PACKAGE_PATH}")
    else()
        list(APPEND EP_CMAKE_ARGS "-D" "ASCEND_INSTALL_PATH=${ASCEND_INSTALL_PATH}")
    endif()
    if(HI_PYTHON)
        list(APPEND EP_CMAKE_ARGS "-D" "HI_PYTHON=${HI_PYTHON}")
    endif()
    if(CANN_UNIFIED_VERSION)
        list(APPEND EP_CMAKE_ARGS "-D" "CANN_UNIFIED_VERSION=${CANN_UNIFIED_VERSION}")
    endif()
    if(CANN_EXT_ARGS)
        list(APPEND EP_CMAKE_ARGS ${CANN_EXT_ARGS})
    endif()

    if(NOT DEFINED DEVICE_TOOLCHAIN_DIR)
        set(DEVICE_TOOLCHAIN_DIR ${ASCEND_INSTALL_PATH}/toolkit/toolchain/hcc)
    endif()
    if(NOT DEFINED DEVICE_TOOLCHAIN_FILE)
        set(DEVICE_TOOLCHAIN_FILE "${CANN_CMAKE_DIR}/toolchain/aarch64-hcc-toolchain.cmake")
    endif()

    include(ExternalProject)
    ExternalProject_Add(cann_device
        SOURCE_DIR ${CMAKE_SOURCE_DIR}/cmake/device
        BINARY_DIR ${CMAKE_BINARY_DIR}/device_build
        CMAKE_ARGS
            ${EP_CMAKE_ARGS}
            -D TOOLCHAIN_DIR=${DEVICE_TOOLCHAIN_DIR}
            -D CMAKE_TOOLCHAIN_FILE=${DEVICE_TOOLCHAIN_FILE}
            -D CANN_3RD_LIB_PATH=${CANN_3RD_LIB_PATH}
            -D CMAKE_BUILD_TYPE=${CMAKE_BUILD_TYPE}
            -D ENABLE_SIGN=${ENABLE_SIGN}
            -D CUSTOM_SIGN_SCRIPT=${CUSTOM_SIGN_SCRIPT}
            -D ENABLE_OPEN_SRC=TRUE
            -D BUILD_OPEN_PROJECT=TRUE
            -D ENABLE_CCACHE=${ENABLE_CCACHE}
        INSTALL_COMMAND ${CMAKE_CPACK_COMMAND}
        BUILD_ALWAYS TRUE
    )
    install(FILES
        ${CMAKE_BINARY_DIR}/device_build/device-${component}.tar.gz
        DESTINATION .
        COMPONENT ${component}
    )
endfunction()

# find_cann_package(ASC)时搜索路径插入asc-devkit源码目录
function(__cann_insert_asc_path_in_find_package_argn outvar asc_path)
    set(ASC_ARGN)
    set(HAS_PATHS FALSE)
    foreach(arg IN LISTS ARGN)
        if(arg STREQUAL "PATHS")
            set(HAS_PATHS TRUE)
            list(APPEND ASC_ARGN "${arg}" "${asc_path}")
        else()
            list(APPEND ASC_ARGN "${arg}")
        endif()
    endforeach()
    if(NOT HAS_PATHS)
        list(APPEND ASC_ARGN PATHS "${asc_path}")
    endif()
    set(${outvar} "${ASC_ARGN}" PARENT_SCOPE)
endfunction()

# 包装 find_package，在联编/统一构建模式下跳过
macro(find_cann_package)
    if(TOPLEVEL_PROJECT OR "${ARGV0}" IN_LIST CANN_BINARY_COMPONENTS OR CANN_BINARY_COMPONENTS_ALL)
        find_package(${ARGN})
    elseif("${ARGV0}" STREQUAL "ASC" OR "${ARGV0}" STREQUAL "asc")
        __cann_insert_asc_path_in_find_package_argn(_ASC_ARGN ${CUSTOM_ASC_CMAKE_PATH} ${ARGN})
        find_package(${_ASC_ARGN})
        unset(_ASC_ARGN)
    endif()
endmacro()

# 添加三方库
macro(add_cann_third_party name)
    if(TOPLEVEL_PROJECT OR ENABLE_UNIFIED_BUILD)
        check_cann_build_tool(patch)
        include(${CANN_CMAKE_DIR}/third_party/${name}.cmake)
    endif()
endmacro()

# 通过相对父目录方式添加子目录
function(add_cann_subdirectories_relative base_dir)
    foreach(source_dir ${ARGN})
        file(RELATIVE_PATH relative_dir "${base_dir}" "${source_dir}")
        add_subdirectory("${source_dir}" "${relative_dir}")
    endforeach()
endfunction()

# 模拟全局列表变量
macro(__cann_append_global_property name value)
    set_property(GLOBAL APPEND
        PROPERTY ${name} "${value}"
    )
    get_property(${name}
        GLOBAL
        PROPERTY ${name}
    )
endmacro()

# 将键值对列表展开为字典
# 使用<变量名>_<键名>的变量模拟字典
function(__cann_expand_list_to_dict varname)
    list(LENGTH ${varname} len)
    math(EXPR len "${len} - 1")
    # 列表格式为偶数位为键，奇数位为值，0为首位
    foreach(index RANGE 0 ${len} 2)
        math(EXPR value_index "${index} + 1")
        list(GET ${varname} ${index} key)
        list(GET ${varname} ${value_index} value)
        set(${varname}_${key} "${value}" PARENT_SCOPE)
    endforeach()
endfunction()

# 根据 SOC 字符串推导芯片名称（去除 "ascend" 前缀）
function(__cann_get_chip_name_by_compute_unit OUTPUT_VAR SOC_VALUE)
    if(NOT SOC_VALUE)
        return()
    endif()

    string(TOLOWER "${SOC_VALUE}" _soc_lower)

    if(_soc_lower STREQUAL "ascend910_93")
        set(${OUTPUT_VAR} "A3" PARENT_SCOPE)
    elseif(_soc_lower MATCHES "^ascend")
        string(REGEX REPLACE "^ascend" "" _chip_name "${_soc_lower}")
        set(${OUTPUT_VAR} "${_chip_name}" PARENT_SCOPE)
    else()
        set(${OUTPUT_VAR} "${_soc_lower}" PARENT_SCOPE)
    endif()
endfunction()

# 设置打包配置，支持多次调用打多个包
# component: 组件名
# ENABLE_DEVICE: 是否解压device-${component}.tar.gz
# COMPUTE_UNIT: 芯片型号
# SHARE_INFO_NAME: 如果子包在share/info目录下的名字与component不一致，则需要设置
# PRE_PKG: 打包前处理脚本路径
# ARCHIVE_FILE_NAME: TGZ包名
# BELONG_TO: 归属包名。部分仓使用的component和包名不一致
function(set_cann_cpack_config component)
    if(NOT TOPLEVEL_PROJECT AND NOT ENABLE_UNIFIED_BUILD)
        return()
    endif()

    cmake_parse_arguments(CANN
        "TGZ"
        "PRE_PKG;ENABLE_DEVICE;PACKAGE_TYPE;COMPUTE_UNIT;SHARE_INFO_NAME;OUTPUT;ARCHIVE_FILE_NAME;BELONG_TO"
        ""
        ${ARGN}
    )

    if(ENABLE_UNIFIED_BUILD)
        if(CANN_BELONG_TO)
            set(BELONG_TO_PKG "${CANN_BELONG_TO}")
        else()
            set(BELONG_TO_PKG "${component}")
        endif()
        if(NOT BELONG_TO_PKG IN_LIST CANN_PACKAGES)
            return()
        endif()
    endif()

    __cann_append_global_property(CPACK_COMPONENTS_ALL "${component}")
    # 组件在不同目录中声明，后续重新生成 CPack 配置时仍需读取各自的运行依赖。
    set_property(GLOBAL PROPERTY CANN_CPACK_RUN_DEPS_${component} "${CANN_VERSION_${component}_RUN_DEPS}")

    if(CANN_OUTPUT)
        if(ENABLE_UNIFIED_BUILD)
            set(CPACK_CMAKE_INSTALL_PREFIX "${CANN_CMAKE_DIR}/build_out")
        else()
            set(CPACK_CMAKE_INSTALL_PREFIX "${CANN_OUTPUT}")
        endif()
    else()
        set(CPACK_CMAKE_INSTALL_PREFIX "${CMAKE_INSTALL_PREFIX}")
    endif()

    if(CANN_TGZ)
        string(TOUPPER "${component}" UPPER_COMPONENT)

        set(CPACK_GENERATOR TGZ)
        set(CPACK_ARCHIVE_COMPONENT_INSTALL ON)

        if(CANN_ARCHIVE_FILE_NAME)
            set(CPACK_ARCHIVE_${UPPER_COMPONENT}_FILE_NAME "${CANN_ARCHIVE_FILE_NAME}")
        endif()
        set(CPACK_POST_BUILD_SCRIPTS "${CANN_CMAKE_DIR}/scripts/package/post_package.cmake")  # 需要使用CPACK_CMAKE_INSTALL_PREFIX
        include(CPack)  # 需要使用CPACK_COMPONENTS_ALL
        return()
    endif()

    if(ENABLE_UNIFIED_BUILD)
        if(component IN_LIST DEVICE_CANN_PACKAGES AND SUPERBUILD_ENABLE_DEVICE)
            set(CANN_ENABLE_DEVICE TRUE)
        else()
            set(CANN_ENABLE_DEVICE FALSE)
        endif()
    endif()

    add_cann_third_party(makeself-fetch)

    if(CANN_COMPUTE_UNIT)
        set(CPACK_SOC "${CANN_COMPUTE_UNIT}")
    endif()

    if(CANN_SHARE_INFO_NAME)
        __cann_append_global_property(CPACK_PACKAGE_PARAM_NAME "${CANN_SHARE_INFO_NAME}")
    else()
        __cann_append_global_property(CPACK_PACKAGE_PARAM_NAME "${component}")
    endif()

    if(CANN_PRE_PKG)
        __cann_append_global_property(CPACK_CANN_PRE_PKG "${component};${CANN_PRE_PKG}")
    else()
        __cann_append_global_property(CPACK_CANN_PRE_PKG "${component};")
    endif()
    __cann_expand_list_to_dict(CPACK_CANN_PRE_PKG)

    # CPACK_PACKAGE_VERSION没有对应的组件变量CPACK_<COMPONENT>_PACKAGE_VERSION
    set(CPACK_PACKAGE_VERSION "${CANN_VERSION_${component}_VERSION}")

    if(NOT CANN_CHIP_NAME AND CANN_COMPUTE_UNIT)
        __cann_get_chip_name_by_compute_unit(CANN_CHIP_NAME "${CANN_COMPUTE_UNIT}")
    endif()
    string(TOLOWER "${CMAKE_SYSTEM_NAME}" CPACK_SYSTEM_NAME)

    foreach(component IN LISTS CPACK_COMPONENTS_ALL)
        string(TOUPPER "${component}" UPPER_COMP)

        set(CPACK_DEBIAN_${UPPER_COMP}_PACKAGE_NAME "${component}")
        set(CPACK_RPM_${UPPER_COMP}_PACKAGE_NAME "${component}")

        # 获取当前组件的依赖配对列表 (pkg;version;pkg;version;...)
        # 同一源码仓库（如 air）可定义多个 set_cann_package，必须按组件隔离依赖，避免并集污染。
        get_property(_RUN_DEPS_PAIRS GLOBAL PROPERTY CANN_CPACK_RUN_DEPS_${component})
        # 转换为 "pkg version" 格式列表
        set(COMPONENT_RUN_DEPS "")
        while(_RUN_DEPS_PAIRS)
            list(POP_FRONT _RUN_DEPS_PAIRS _DEP_PKG) # 取包名
            list(POP_FRONT _RUN_DEPS_PAIRS _DEP_VER) # 取版本
            list(APPEND COMPONENT_RUN_DEPS "${_DEP_PKG} ${_DEP_VER}")
        endwhile()
        # 去重
        list(REMOVE_DUPLICATES COMPONENT_RUN_DEPS)
        # 转换为 DEB/RPM 格式
        __cann_convert_dependencies_to_package_formats(COMPONENT_RUN_DEPS DEB_DEPENDS RPM_REQUIRES)

        # 将生成的依赖字符串传递给 Cpack
        set(CPACK_DEBIAN_${UPPER_COMP}_PACKAGE_DEPENDS "${DEB_DEPENDS}")
        set(CPACK_RPM_${UPPER_COMP}_PACKAGE_REQUIRES "${RPM_REQUIRES}")

        if(CANN_CHIP_NAME)
            set(PACKAGE_FILE_NAME_TEMPLATE "cann-${CANN_CHIP_NAME}-${component}_${CPACK_PACKAGE_VERSION}_${CPACK_SYSTEM_NAME}-${CMAKE_SYSTEM_PROCESSOR}")
        else()
            set(PACKAGE_FILE_NAME_TEMPLATE "cann-${component}_${CPACK_PACKAGE_VERSION}_${CPACK_SYSTEM_NAME}-${CMAKE_SYSTEM_PROCESSOR}")
        endif()
        set(CPACK_DEBIAN_${UPPER_COMP}_FILE_NAME "${PACKAGE_FILE_NAME_TEMPLATE}.deb")
        set(CPACK_RPM_${UPPER_COMP}_FILE_NAME "${PACKAGE_FILE_NAME_TEMPLATE}.rpm")
    endforeach()

    __cann_append_global_property(CPACK_CMAKE_SOURCE_DIR "${CMAKE_CURRENT_SOURCE_DIR}")
    set(CPACK_CMAKE_BINARY_DIR "${CMAKE_BINARY_DIR}")
    __cann_append_global_property(CPACK_ENABLE_DEVICE "${CANN_ENABLE_DEVICE}")
    set(CPACK_SET_DESTDIR OFF)
    set(CPACK_PACKAGING_INSTALL_PREFIX "/usr/local/Ascend/cann-${CPACK_PACKAGE_VERSION}")
    if(CANN_PACKAGE_TYPE STREQUAL "rpm")
        set(CPACK_GENERATOR "RPM")
    elseif(CANN_PACKAGE_TYPE STREQUAL "deb")
        set(CPACK_GENERATOR "DEB")
    elseif(CANN_PACKAGE_TYPE STREQUAL "deb,rpm")
        set(CPACK_GENERATOR "DEB;RPM")
    elseif(CANN_PACKAGE_TYPE STREQUAL "all")
        set(CPACK_GENERATOR "DEB;RPM;External")
    else()
        set(CPACK_GENERATOR External)
    endif()
    set(CPACK_RPM_COMPONENT_INSTALL ON)
    set(CPACK_DEB_COMPONENT_INSTALL ON)
    set(CPACK_RPM_PACKAGE_AUTOREQ OFF)
    set(CPACK_RPM_PACKAGE_AUTOPROV OFF)
    set(CPACK_DEBIAN_PACKAGE_CONTROL_EXTRA
        "${CMAKE_BINARY_DIR}/postinst"
        "${CMAKE_BINARY_DIR}/prerm")
    set(CPACK_RPM_POST_INSTALL_SCRIPT_FILE
        "${CMAKE_BINARY_DIR}/postinst"
    )
    set(CPACK_RPM_PRE_UNINSTALL_SCRIPT_FILE
        "${CMAKE_BINARY_DIR}/prerm"
    )
    set(CPACK_DEBIAN_PACKAGE_MAINTAINER "huawei")

    set(CPACK_EXTERNAL_PACKAGE_SCRIPT "${CANN_CMAKE_DIR}/scripts/package/makeself.cmake")
    set(CPACK_EXTERNAL_ENABLE_STAGING TRUE)
    set(CPACK_PACKAGE_DIRECTORY "${CMAKE_BINARY_DIR}")
    set(CPACK_MAKESELF_PATH "${CANN_3RD_LIB_PATH}/makeself")
    set(CPACK_BUILD_MODE "RUN_COPY")
    set(CPACK_TARGET_ARCH "${TARGET_ARCH}")
    set(CPACK_PRE_BUILD_SCRIPTS "${CANN_CMAKE_DIR}/scripts/package/pre_package.cmake")
    set(CPACK_RPM_SPEC_MORE_DEFINE "%global __strip /bin/true")
    set(CPACK_POST_BUILD_SCRIPTS "${CANN_CMAKE_DIR}/scripts/package/post_package.cmake")
    # 每次include(CPack)都会重新生成CPackConfig.cmake
    include(CPack)
endfunction()

# 设置子工程打包
function(set_cann_subprj_package)
    cmake_parse_arguments(CANN "SUPERBUILD" "" "" ${ARGN})

    if(NOT TOPLEVEL_PROJECT AND NOT CANN_SUPERBUILD)
        return()
    endif()

    if(CANN_SUPERBUILD)
        set(CPACK_COMPONENTS_ALL "${CANN_PACKAGES}")
    else()
        get_cmake_property(CPACK_COMPONENTS_ALL COMPONENTS)
        list(REMOVE_ITEM CPACK_COMPONENTS_ALL "Unspecified")
    endif()
    set(CPACK_GENERATOR TGZ)
    set(CPACK_ARCHIVE_COMPONENT_INSTALL ON)
    set(CPACK_ARCHIVE_FILE_NAME "${PRODUCT_SIDE}")
    include(CPack)
endfunction()

macro(__cann_replace_cur_major_minor_ver)
    string(REPLACE CUR_MAJOR_MINOR_VER "${CANN_VERSION_${CANN_VERSION_CURRENT_PACKAGE}_VERSION_MAJOR_MINOR}" depend "${depend}")
endmacro()

# 设置包和版本号
function(set_cann_package name)
    cmake_parse_arguments(VERSION "" "VERSION" "" ${ARGN})
    if(NOT name)
        message(FATAL_ERROR "The name parameter is not set in set_cann_package.")
    endif()
    if(NOT VERSION_VERSION)
        message(FATAL_ERROR "The VERSION parameter is not set in set_cann_package(${name}).")
    endif()

    if(CANN_UNIFIED_VERSION)
        set(VERSION "${CANN_UNIFIED_VERSION}")
    else()
        set(VERSION "${VERSION_VERSION}")
    endif()
    string(REGEX MATCH "^([0-9]+\\.[0-9]+)" VERSION_MAJOR_MINOR "${VERSION}")
    list(APPEND CANN_VERSION_PACKAGES "${name}")
    set(CANN_VERSION_PACKAGES "${CANN_VERSION_PACKAGES}" PARENT_SCOPE)
    set(CANN_VERSION_CURRENT_PACKAGE "${name}" PARENT_SCOPE)
    set(CANN_VERSION_${name}_VERSION "${VERSION}" PARENT_SCOPE)
    set(CANN_VERSION_${name}_VERSION_MAJOR_MINOR "${VERSION_MAJOR_MINOR}" PARENT_SCOPE)
    set(CANN_VERSION_${name}_BUILD_DEPS PARENT_SCOPE)
    set(CANN_VERSION_${name}_RUN_DEPS PARENT_SCOPE)
endfunction()

# 设置构建依赖
# pkg_name 和 depend 以配对形式追加到 CANN_VERSION_*_BUILD_DEPS 列表，
# 格式为 pkg1;version1;pkg2;version2;...
# 消费者 get_build_pkg_deps 以步长 2 遍历取包名，修改此处参数格式需同步修改该函数。
function(set_cann_build_dependencies pkg_name depend)
    if(NOT CANN_VERSION_CURRENT_PACKAGE)
        message(FATAL_ERROR "The set_cann_package must be invoked first.")
    endif()
    if(NOT pkg_name)
        message(FATAL_ERROR "The pkg_name parameter is not set in set_cann_build_dependencies.")
    endif()
    if(NOT depend)
        message(FATAL_ERROR "The depend parameter is not set in set_cann_build_dependencies.")
    endif()
    __cann_replace_cur_major_minor_ver()
    list(APPEND CANN_VERSION_${CANN_VERSION_CURRENT_PACKAGE}_BUILD_DEPS "${pkg_name}" "${depend}")
    set(CANN_VERSION_${CANN_VERSION_CURRENT_PACKAGE}_BUILD_DEPS "${CANN_VERSION_${CANN_VERSION_CURRENT_PACKAGE}_BUILD_DEPS}" PARENT_SCOPE)
endfunction()

# 设置运行依赖
function(set_cann_run_dependencies pkg_name depend)
    if(NOT CANN_VERSION_CURRENT_PACKAGE)
        message(FATAL_ERROR "The set_cann_package must be invoked first.")
    endif()
    if(NOT pkg_name)
        message(FATAL_ERROR "The pkg_name parameter is not set in set_cann_run_dependencies.")
    endif()
    if(NOT depend)
        message(FATAL_ERROR "The depend parameter is not set in set_cann_run_dependencies.")
    endif()
    __cann_replace_cur_major_minor_ver()
    # CANN_VERSION_*_RUN_DEPS 存储为 pkg;version 配对列表，供 generate_version_info.py 按对解析
    list(APPEND CANN_VERSION_${CANN_VERSION_CURRENT_PACKAGE}_RUN_DEPS "${pkg_name}" "${depend}")
    set(CANN_VERSION_${CANN_VERSION_CURRENT_PACKAGE}_RUN_DEPS "${CANN_VERSION_${CANN_VERSION_CURRENT_PACKAGE}_RUN_DEPS}" PARENT_SCOPE)
endfunction()

# 检查构建依赖
# 版本约束比对通过后，对开发版/预发布基底追加时效检查（渠道豁免 → 版本线判定 → 日期新鲜度，
# 见 scripts/version/check_build_dependencies.py）。脚本从源码目录（--project-dir）探测
# git HEAD 提交日启用精确模式，git 不可得（tarball/非 git 检出）时自动回退墙钟模式。
function(check_cann_pkg_build_deps pkg_name)
    if(NOT TOPLEVEL_PROJECT)
        return()
    endif()
    execute_process(
        COMMAND python3 ${CANN_CMAKE_DIR}/scripts/version/check_build_dependencies.py
                "${ASCEND_INSTALL_PATH}" ${CANN_VERSION_${pkg_name}_BUILD_DEPS}
                "--project-dir=${PROJECT_SOURCE_DIR}"
                --self-version=${CANN_VERSION_${pkg_name}_VERSION}
        RESULT_VARIABLE result
    )
    if(result)
        message(FATAL_ERROR "Check ${pkg_name} build dependencies failed!")
    endif()
endfunction()

# 检查构建依赖的工具是否已安装，未安装则报错终止
# 多仓联合编译时通过全局属性确保同一工具只检查一次
function(check_cann_build_tool tool_name)
    cmake_parse_arguments(CANN_TOOL "" "HINT" "" ${ARGN})

    if(NOT (TOPLEVEL_PROJECT OR ENABLE_UNIFIED_BUILD))
        return()
    endif()

    get_property(_already_checked GLOBAL PROPERTY CANN_TOOL_CHECKED_${tool_name})
    if(_already_checked)
        return()
    endif()

    # find_program 不会复查缓存中的路径，工具移除或迁移后需要重新查找。
    if(DEFINED CACHE{${tool_name}_EXECUTABLE} AND NOT EXISTS "$CACHE{${tool_name}_EXECUTABLE}")
        unset(${tool_name}_EXECUTABLE CACHE)
    endif()
    find_program(${tool_name}_EXECUTABLE ${tool_name})
    if(NOT ${tool_name}_EXECUTABLE)
        set(_msg "Required build tool '${tool_name}' is not found in PATH. Please install it before building.")
        if(CANN_TOOL_HINT)
            set(_msg "${_msg}\nHint: ${CANN_TOOL_HINT}")
        endif()
        message(FATAL_ERROR "${_msg}")
    endif()

    set_property(GLOBAL PROPERTY CANN_TOOL_CHECKED_${tool_name} TRUE)
endfunction()

# 解析包对应的组件仓源码目录
# 单仓编译时 CANN_TOP_DIR 未定义，直接使用调用点目录；
# 联编时包名与源码目录名可能不一致，优先使用 config.cmake 中的 CANN_PACKAGE_DIR_<pkg> 映射。
function(__cann_resolve_repo_dir out pkg_name cur_src)
    set(repo_dir "${cur_src}")
    if(CANN_TOP_DIR AND CANN_PACKAGE_DIR_${pkg_name})
        get_filename_component(mapped_dir "${CANN_TOP_DIR}/${CANN_PACKAGE_DIR_${pkg_name}}" ABSOLUTE)
        if(EXISTS "${mapped_dir}")
            set(repo_dir "${mapped_dir}")
        endif()
    endif()
    set(${out} "${repo_dir}" PARENT_SCOPE)
endfunction()

# 添加生成version.info的目标（两级流水线：生产者采集仓库信息 → 消费者生成文件）
# 目标名格式为：version_${包名}_info
# EXTRA_FIELDS: 可选，附加的 key=value 字段（可多个），追加在 timestamp 之后
function(add_cann_version_info_targets)
    cmake_parse_arguments(CANN_VERSION_INFO "" "" "EXTRA_FIELDS" ${ARGN})
    if(CANN_VERSION_INFO_UNPARSED_ARGUMENTS)
        message(FATAL_ERROR
            "Unknown arguments to add_cann_version_info_targets: ${CANN_VERSION_INFO_UNPARSED_ARGUMENTS}. "
            "Only EXTRA_FIELDS is supported.")
    endif()
    if(CANN_VERSION_INFO_KEYWORDS_MISSING_VALUES)
        message(FATAL_ERROR
            "Missing value for EXTRA_FIELDS in add_cann_version_info_targets.")
    endif()

    # 仓库信息生产者脚本：自定义脚本（CANN_REPO_INFO_GEN_SCRIPT），空时用框架内置 gen_repo_info.py
    set(CANN_REPO_INFO_GEN_SCRIPT "" CACHE STRING
        "Custom repo info producer script for version.info (default: built-in gen_repo_info.py)")
    # 环境变量兜底：-D/cache > ENV{CANN_REPO_INFO_GEN_SCRIPT} > 未设置（用框架内置生产者）；
    # env 派生值不回写 cache，每次 configure 现读现用（避免上次 export 的取值粘滞）
    set(_cann_repo_info_gen_script "${CANN_REPO_INFO_GEN_SCRIPT}")
    if(NOT _cann_repo_info_gen_script AND DEFINED ENV{CANN_REPO_INFO_GEN_SCRIPT})
        set(_cann_repo_info_gen_script "$ENV{CANN_REPO_INFO_GEN_SCRIPT}")
    endif()
    if(_cann_repo_info_gen_script AND NOT IS_ABSOLUTE "${_cann_repo_info_gen_script}")
        get_filename_component(_cann_repo_info_gen_script "${_cann_repo_info_gen_script}"
            ABSOLUTE BASE_DIR "${CMAKE_SOURCE_DIR}")
    endif()
    if(_cann_repo_info_gen_script AND NOT EXISTS "${_cann_repo_info_gen_script}")
        message(FATAL_ERROR "CANN_REPO_INFO_GEN_SCRIPT not found: ${_cann_repo_info_gen_script}")
    endif()
    if(_cann_repo_info_gen_script AND IS_DIRECTORY "${_cann_repo_info_gen_script}")
        message(FATAL_ERROR "CANN_REPO_INFO_GEN_SCRIPT is a directory: ${_cann_repo_info_gen_script}")
    endif()

    foreach(pkg_name ${CANN_VERSION_PACKAGES})
        __cann_resolve_repo_dir(repo_dir "${pkg_name}" "${CMAKE_CURRENT_SOURCE_DIR}")

        # 生产者采集仓库信息（写中间产物 repo_info.<pkg>.json）→ 消费者生成 version.info；
        # 每包单规则双命令，生产者失败即整体失败；每包独立 JSON 路径避免并行构建写竞争
        set(repo_info_producer "${_cann_repo_info_gen_script}")
        if(NOT repo_info_producer)
            set(repo_info_producer "${CANN_CMAKE_DIR}/scripts/version/gen_repo_info.py")
        endif()
        set(repo_info_input ${CMAKE_BINARY_DIR}/repo_info.${pkg_name}.json)

        set(extra_field_args)
        foreach(extra_field IN LISTS CANN_VERSION_INFO_EXTRA_FIELDS)
            list(APPEND extra_field_args --extra-field "${extra_field}")
        endforeach()

        add_custom_command(OUTPUT ${CMAKE_BINARY_DIR}/version.${pkg_name}.info
            COMMAND ${repo_info_producer} --package-name "${pkg_name}"
                    --repo-dir "${repo_dir}" --output "${repo_info_input}"
            COMMAND python3 ${CANN_CMAKE_DIR}/scripts/version/generate_version_info.py --output ${CMAKE_BINARY_DIR}/version.${pkg_name}.info
                    --package-name "${pkg_name}" --repo-info-file "${repo_info_input}" ${extra_field_args}
                    "${CANN_VERSION_${pkg_name}_VERSION}" ${CANN_VERSION_${pkg_name}_RUN_DEPS}
            DEPENDS ${CMAKE_CURRENT_SOURCE_DIR}/version.cmake
                    ${CANN_CMAKE_DIR}/scripts/version/generate_version_info.py
                    ${repo_info_producer}
            BYPRODUCTS "${repo_info_input}"
            VERBATIM
        )
        add_custom_target(version_${pkg_name}_info ALL DEPENDS ${CMAKE_BINARY_DIR}/version.${pkg_name}.info)
    endforeach()
endfunction()

# 将 cc 源文件的相对路径，转换为绝对路径
function(__cann_to_absolute_path origin_sources origin_source_dir output_sources)
    set(sources_list)
    foreach(source_file ${${origin_sources}})
        if(NOT IS_ABSOLUTE ${source_file} AND ${source_file} MATCHES "\\.(c|cc|cpp)$")
            list(APPEND sources_list ${${origin_source_dir}}/${source_file})
        else()
            list(APPEND sources_list ${source_file})
        endif()
    endforeach()
    set(${output_sources} ${sources_list} PARENT_SCOPE)
endfunction()

# 克隆 target 的属性到新 target，IGNORE_PROP 为需要跳过的属性名列表
#
# Usage:
#   clone_cann_target(ORIGIN ccl_kernel OUTPUT aicpu_custom)
#   clone_cann_target(ORIGIN ccl_kernel OUTPUT aicpu_custom IGNORE_PROP LINK_LIBRARIES)
#   clone_cann_target(ORIGIN ccl_kernel OUTPUT aicpu_custom IGNORE_PROP SOURCES LINK_LIBRARIES)
function(clone_cann_target)
    cmake_parse_arguments(ARG
        ""
        "ORIGIN;OUTPUT"
        "IGNORE_PROP"
        ${ARGN}
    )

    if(NOT ARG_ORIGIN OR NOT ARG_OUTPUT)
        message(FATAL_ERROR "clone_cann_target: ORIGIN or OUTPUT is required")
    endif()

    # 克隆源文件，同时将相对路径转换为绝对路径
    if(NOT "SOURCES" IN_LIST ARG_IGNORE_PROP)
        get_target_property(sourceFiles ${ARG_ORIGIN} SOURCES)
        get_target_property(sourceDir ${ARG_ORIGIN} SOURCE_DIR)
        __cann_to_absolute_path(sourceFiles sourceDir absolute_sources_files)
        target_sources(${ARG_OUTPUT} PRIVATE
            ${absolute_sources_files}
        )
    endif()

    # 克隆头文件搜索路径
    if(NOT "INCLUDE_DIRECTORIES" IN_LIST ARG_IGNORE_PROP)
        get_target_property(includeDirs ${ARG_ORIGIN} INCLUDE_DIRECTORIES)
        if(includeDirs)
            target_include_directories(${ARG_OUTPUT} PRIVATE
                ${includeDirs}
            )
        endif()
    endif()

    # 克隆链接库
    if(NOT "LINK_LIBRARIES" IN_LIST ARG_IGNORE_PROP)
        get_target_property(linkLibs ${ARG_ORIGIN} LINK_LIBRARIES)
        if(linkLibs)
            target_link_libraries(${ARG_OUTPUT} PRIVATE
                ${linkLibs}
            )
        endif()
    endif()

    # 克隆链接目录
    if(NOT "LINK_DIRECTORIES" IN_LIST ARG_IGNORE_PROP)
        get_target_property(linkDirs ${ARG_ORIGIN} LINK_DIRECTORIES)
        if(linkDirs)
            target_link_directories(${ARG_OUTPUT} PRIVATE
                ${linkDirs}
            )
        endif()
    endif()

    # 克隆宏定义
    if(NOT "COMPILE_DEFINITIONS" IN_LIST ARG_IGNORE_PROP)
        get_target_property(compileDefs ${ARG_ORIGIN} COMPILE_DEFINITIONS)
        if(compileDefs)
            target_compile_definitions(${ARG_OUTPUT} PRIVATE
                ${compileDefs}
            )
        endif()
    endif()

    # 克隆编译选项
    if(NOT "COMPILE_OPTIONS" IN_LIST ARG_IGNORE_PROP)
        get_target_property(compileOptions ${ARG_ORIGIN} COMPILE_OPTIONS)
        if(compileOptions)
            target_compile_options(${ARG_OUTPUT} PRIVATE
                ${compileOptions}
            )
        endif()
    endif()

    # 克隆链接选项
    if(NOT "LINK_OPTIONS" IN_LIST ARG_IGNORE_PROP)
        get_target_property(linkOpts ${ARG_ORIGIN} LINK_OPTIONS)
        if(linkOpts)
            target_link_options(${ARG_OUTPUT} PRIVATE
                ${linkOpts}
            )
        endif()
    endif()
endfunction()

# 打包目标文件和普通文件
# OUTPUT - 输出文件路径
# MANIFEST - 可选，manifest文件名
# OUTPUT_TARGET - 输出目标名
# TAR_ROOT_DIR - 可选，打包根目录
# SIZE_LIMIT - 可选，大小限制（单位KB），超出则报错
# TARGETS - 目标列表
# FILES - 文件列表
# GEN_INI - 可选标志，传入且设置了 CANN_VERSION_CURRENT_PACKAGE 时生成 .ini 文件并打包
function(cann_pack_targets_and_files)
    cmake_parse_arguments(ARG
        "GEN_INI"
        "OUTPUT;MANIFEST;OUTPUT_TARGET;TAR_ROOT_DIR;SIZE_LIMIT"
        "TARGETS;FILES"
        ${ARGN}
    )

    # --- Validation ---
    if(NOT ARG_OUTPUT)
        message(FATAL_ERROR "[pack_targets_and_files] OUTPUT is required")
    endif()

    if(NOT IS_ABSOLUTE "${ARG_OUTPUT}")
        set(ARG_OUTPUT "${CMAKE_CURRENT_BINARY_DIR}/${ARG_OUTPUT}")
    endif()

    if(NOT ARG_OUTPUT_TARGET)
        message(FATAL_ERROR "[pack_targets_and_files] OUTPUT_TARGET is required")
    endif()

    # Generate safe target name
    get_filename_component(tar_basename "${ARG_OUTPUT}" NAME_WE)
    string(MAKE_C_IDENTIFIER "pack_${tar_basename}" safe_name)
    set(staging_root_dir "${CMAKE_CURRENT_BINARY_DIR}/_${safe_name}_stage")

    if(ARG_TAR_ROOT_DIR)
        set(staging_dir "${staging_root_dir}/${ARG_TAR_ROOT_DIR}")
        set(tar_src ${ARG_TAR_ROOT_DIR})
    else()
        set(staging_dir "${staging_root_dir}")
        set(tar_src ".")
    endif()

    # 仅当调用方传入 GEN_INI 选项时才生成 .ini 文件；同时需要
    # CANN_VERSION_CURRENT_PACKAGE 以解析版本号
    set(ini_file "")
    set(ini_version "")
    if(ARG_GEN_INI AND CANN_VERSION_CURRENT_PACKAGE)
        set(pkg_version "${CANN_VERSION_${CANN_VERSION_CURRENT_PACKAGE}_VERSION}")
        if(pkg_version)
            get_filename_component(output_dir "${ARG_OUTPUT}" DIRECTORY)
            get_filename_component(output_name "${ARG_OUTPUT}" NAME)
            if(output_name MATCHES "(.+)\\.tar\\.gz$")
                set(ini_basename "${CMAKE_MATCH_1}")
            elseif(output_name MATCHES "(.+)\\.tgz$")
                set(ini_basename "${CMAKE_MATCH_1}")
            else()
                get_filename_component(ini_basename "${output_name}" NAME_WE)
            endif()
            set(ini_file "${staging_dir}/${ini_basename}.ini")
            set(ini_version "${pkg_version}")
        endif()
    endif()

    # --- Collect all source items (as generator expressions) ---
    # 可执行目标需显式强制 750：它必须带 x 才能运行，而 gcc 产物权限 = 0777 & ~umask，
    # 极端 umask(≥100) 会剥掉 owner-x 导致无法运行；动态库不在此列——无 x 仍可加载。
    set(src_items "")
    set(chmod_exe "")
    foreach(tgt IN LISTS ARG_TARGETS)
        if(NOT TARGET ${tgt})
            message(FATAL_ERROR "[pack_targets_and_files] Target '${tgt}' does not exist")
        endif()

        get_target_property(type ${tgt} TYPE)
        if(type MATCHES "^(EXECUTABLE|SHARED_LIBRARY|STATIC_LIBRARY)$")
            list(APPEND src_items "$<TARGET_FILE:${tgt}>")
            if(type STREQUAL "EXECUTABLE")
                list(APPEND chmod_exe "${staging_dir}/$<TARGET_FILE_NAME:${tgt}>")
            endif()
        endif()
    endforeach()
    list(APPEND src_items ${ARG_FILES})

    if(NOT src_items)
        message(FATAL_ERROR "[pack_targets_and_files] No targets or files specified to pack")
    endif()

    set(manifest_arg "")
    if("MANIFEST" IN_LIST ARG_KEYWORDS_MISSING_VALUES)
        message(FATAL_ERROR "[pack] MANIFEST filename cannot be empty")
    endif()
    if(DEFINED ARG_MANIFEST)
        if(IS_ABSOLUTE "${ARG_MANIFEST}")
            message(FATAL_ERROR "[pack] MANIFEST must be relative (e.g., 'sha256sums.cfg')")
        endif()
        set(manifest_arg -D_MANIFEST_FILE=${staging_dir}/${ARG_MANIFEST})
    endif()

    add_custom_command(
        OUTPUT ${staging_dir}
        COMMAND ${CMAKE_COMMAND} -E make_directory "${staging_dir}"
        VERBATIM
    )

    set(ini_output "")
    set(ini_command "")
    set(ini_depends "")
    set(ini_copy_command "")
    if(ini_file)
        get_filename_component(output_dir "${ARG_OUTPUT}" DIRECTORY)
        set(ini_output "${ini_file}")
        set(ini_output_dir "${output_dir}/${ini_basename}.ini")
        set(ini_command COMMAND python3 ${CANN_CMAKE_DIR}/scripts/version/generate_package_ini.py
            "${ini_version}" --output "${ini_file}")
        set(ini_copy_command COMMAND ${CMAKE_COMMAND} -E copy "${ini_file}" "${ini_output_dir}")
        set(ini_depends ${CANN_CMAKE_DIR}/scripts/version/generate_package_ini.py)
    endif()

    set(size_check_command "")
    if(ARG_SIZE_LIMIT AND CMAKE_BUILD_TYPE STREQUAL "Release")
        set(size_check_command COMMAND ${CMAKE_COMMAND} -D_OUTPUT_FILE=${ARG_OUTPUT} -D_SIZE_LIMIT_KB=${ARG_SIZE_LIMIT} -P ${CANN_CMAKE_DIR}/function/_check_size_limit.cmake)
    endif()

    set(exec_chmod "")
    if(chmod_exe)
        set(exec_chmod COMMAND chmod 750 ${chmod_exe})
    endif()

    add_custom_command(
        OUTPUT "${ARG_OUTPUT}" ${ini_output}
        ${ini_command}
        ${ini_copy_command}
        COMMAND ${CMAKE_COMMAND}
            -D _STAGING_DIR=${staging_dir}
            ${manifest_arg}
            -D "_ITEMS=$<JOIN:${src_items},;>"
            -P "${CANN_CMAKE_DIR}/function/_pack_stage.cmake"
        ${exec_chmod}
        COMMAND tar "czf" "${ARG_OUTPUT}" ${tar_src}
                "--mode=u=rwX,g=rX,o="
        ${size_check_command}
        WORKING_DIRECTORY ${staging_root_dir}
        DEPENDS ${ARG_TARGETS} ${ARG_FILES} ${staging_dir} ${ini_depends}
        COMMENT "Packing with ${ARG_OUTPUT}"
        VERBATIM
    )

    add_custom_target(${ARG_OUTPUT_TARGET} ALL DEPENDS "${ARG_OUTPUT}")
    set_target_properties(${ARG_OUTPUT_TARGET} PROPERTIES
        TARGET_FILE "${ARG_OUTPUT}"
    )
endfunction()

function(add_cann_sign_file)
    cmake_parse_arguments(
        ARG
        ""
        "OUTPUT_TARGET;INPUT;CONFIG;RESULT_VAR;VERSION"
        "DEPENDS"
        ${ARGN}
    )

    # --- Validation ---
    if(CUSTOM_SIGN_SCRIPT)
        set(SIGN_SCRIPT ${CUSTOM_SIGN_SCRIPT})
    else()
        set(SIGN_SCRIPT ${CANN_CMAKE_DIR}/scripts/sign/community_sign_build.py)
    endif()

    if(ENABLE_SIGN)
        set(sign_flag "true")
    else()
        set(sign_flag "false")
    endif()

    foreach(var INPUT CONFIG RESULT_VAR VERSION)
        if(NOT ARG_${var})
            message(FATAL_ERROR "[sign_file] Missing required: ${var}")
        endif()
    endforeach()

    if(NOT EXISTS "${ARG_CONFIG}")
        message(FATAL_ERROR "[sign_file] Sign config not found: ${ARG_CONFIG}")
    endif()

    # Normalize input
    if(NOT IS_ABSOLUTE "${ARG_INPUT}")
        set(ARG_INPUT "${CMAKE_CURRENT_BINARY_DIR}/${ARG_INPUT}")
    endif()

    get_filename_component(input_name "${ARG_INPUT}" NAME)
    string(MAKE_C_IDENTIFIER "${input_name}" safe_input_name)
    set(signatures_dir "${CMAKE_CURRENT_BINARY_DIR}/signatures_${safe_input_name}")
    set(output_sig "${signatures_dir}/${input_name}")

    if(EXISTS "${SIGN_SCRIPT}")
        set(add_header ${CANN_CMAKE_DIR}/scripts/sign/add_header_sign.py)
        set(sign_cmd python3 ${add_header} ${signatures_dir} ${sign_flag} --bios_check_cfg=${ARG_CONFIG} --sign_script=${SIGN_SCRIPT} --version=${ARG_VERSION})
    else()
        set(sign_cmd )
    endif()

    # Ensure dir exists
    file(MAKE_DIRECTORY "${signatures_dir}")

    # Target name
    get_filename_component(sign_basename "${ARG_INPUT}" NAME_WE)
    string(MAKE_C_IDENTIFIER "${sign_basename}" safe_name)

    if(ARG_OUTPUT_TARGET)
        set(sign_target "${ARG_OUTPUT_TARGET}")
    else()
        set(sign_target "sign_${safe_name}")
    endif()

    add_custom_command(
        OUTPUT "${output_sig}"
        COMMAND ${CMAKE_COMMAND} -E make_directory ${signatures_dir}
        COMMAND ${CMAKE_COMMAND} -E copy ${ARG_INPUT} ${output_sig}
        COMMAND ${sign_cmd}
        DEPENDS "${ARG_INPUT}" "${SIGN_SCRIPT}" ${ARG_DEPENDS} ${ARG_CONFIG}
        COMMENT "Signing: ${ARG_INPUT} → ${output_sig}"
        VERBATIM
    )

    add_custom_target(${sign_target} ALL DEPENDS "${output_sig}")

    # Return path via RESULT_VAR
    if(ARG_RESULT_VAR)
        set(${ARG_RESULT_VAR} "${output_sig}" PARENT_SCOPE)
    endif()
endfunction()

function(__cann_generate_stub_with_output_name name output_name)
    string(FIND ${output_name} "::" temp)
    if(temp EQUAL "-1")
        set(target_plain_name ${output_name})
    else()
        string(REPLACE "::" ";" temp_list ${output_name})
        list(GET temp_list 1 target_plain_name)
    endif()

    # 多个name可以对应一个output_name
    if(NOT TARGET ${target_plain_name}_stub_tmp)
        add_custom_command(OUTPUT ${CMAKE_CURRENT_BINARY_DIR}/stub/${target_plain_name}.c
            COMMAND ${CMAKE_COMMAND} -E make_directory ${CMAKE_CURRENT_BINARY_DIR}/stub
            COMMAND ${CMAKE_COMMAND} -E touch ${CMAKE_CURRENT_BINARY_DIR}/stub/${target_plain_name}.c)
        add_library(${target_plain_name}_stub_tmp SHARED ${CMAKE_CURRENT_BINARY_DIR}/stub/${target_plain_name}.c)
        set_target_properties(${target_plain_name}_stub_tmp PROPERTIES
            WINDOWS_EXPORT_ALL_SYMBOLS TRUE
            LIBRARY_OUTPUT_NAME ${target_plain_name}
            RUNTIME_OUTPUT_NAME ${target_plain_name}
            LIBRARY_OUTPUT_DIRECTORY ${CMAKE_CURRENT_BINARY_DIR}/stub
            RUNTIME_OUTPUT_DIRECTORY ${CMAKE_CURRENT_BINARY_DIR}/stub)
    endif()

    get_target_property(stub_binary_dir ${target_plain_name}_stub_tmp BINARY_DIR)
    add_library(${name} SHARED IMPORTED GLOBAL)
    if(UNIX)
        set_target_properties(${name} PROPERTIES
            IMPORTED_LOCATION "${stub_binary_dir}/stub/lib${target_plain_name}.so")
    endif()
    if(WIN32)
        set_target_properties(${name} PROPERTIES
            IMPORTED_LOCATION "${stub_binary_dir}/stub/${target_plain_name}.dll"
            IMPORTED_IMPLIB "${stub_binary_dir}/stub/${target_plain_name}.lib")
    endif()
    add_dependencies(${name} ${target_plain_name}_stub_tmp)
endfunction()

# 生成打桩库
function(generate_cann_stub_library name)
    cmake_parse_arguments(CANN "" "OUTPUT_NAME" "" ${ARGN})

    if(NOT CANN_OUTPUT_NAME)
        set(CANN_OUTPUT_NAME ${name})
    endif()

    __cann_generate_stub_with_output_name(${name} ${CANN_OUTPUT_NAME})
endfunction()

# 创建导入库头文件搜索目录
function(create_imported_interface_include_directories)
    foreach(target IN LISTS ARGN)
        get_property(DIRS TARGET ${target} PROPERTY INTERFACE_INCLUDE_DIRECTORIES)
        foreach(DIR IN LISTS DIRS)
            if(NOT EXISTS "${DIR}")
                file(MAKE_DIRECTORY "${DIR}")
            endif()
        endforeach()
    endforeach()
endfunction()

# 生成版本号头文件
function(gen_cann_version_header pkg_name)
    cmake_parse_arguments(CANN "TIMESTAMP" "VERSION" "" ${ARGN})
    if(CANN_UNPARSED_ARGUMENTS)
        # 如果有2个位置参数，将第2个位置参数作为component
        list(GET CANN_UNPARSED_ARGUMENTS 0 component)
    else()
        set(component "${pkg_name}")
    endif()
    if(NOT CANN_VERSION)
        set(CANN_VERSION "${CANN_VERSION_${component}_VERSION}")
    endif()
    set(OUTPUT_PATH "${CMAKE_BINARY_DIR}/include/version/${pkg_name}_version.h")
    if(CANN_TIMESTAMP)
        set(TIMESTAMP_OPTION "--timestamp")
    else()
        set(TIMESTAMP_OPTION)
    endif()
    add_custom_command(OUTPUT ${OUTPUT_PATH}
        COMMAND bash ${CANN_CMAKE_DIR}/scripts/package/generate_version_header.sh "${pkg_name}" "${CANN_VERSION}" --output ${OUTPUT_PATH} ${TIMESTAMP_OPTION}
        DEPENDS ${CANN_CMAKE_DIR}/scripts/package/generate_version_header.sh
    )
    add_custom_target(gen_${pkg_name}_version_header ALL DEPENDS ${OUTPUT_PATH})
    if(NOT PRODUCT_SIDE STREQUAL "device")
        install(FILES ${OUTPUT_PATH}
            DESTINATION ${TARGET_ARCH}-linux/include/version
            PERMISSIONS OWNER_READ GROUP_READ
            COMPONENT ${component}
            ${INSTALL_OPTIONAL}
        )
    endif()
    if(NOT TARGET cann_version_headers)
        add_library(cann_version_headers INTERFACE)
    endif()
    set(generated_include "$<BUILD_INTERFACE:${CMAKE_BINARY_DIR}/include>")
    get_target_property(version_includes cann_version_headers INTERFACE_INCLUDE_DIRECTORIES)
    if(NOT generated_include IN_LIST version_includes)
        target_include_directories(cann_version_headers BEFORE INTERFACE "${generated_include}")
    endif()
    add_dependencies(cann_version_headers gen_${pkg_name}_version_header)
endfunction()

# 获取 libasan.so 的真实文件路径
#
# 通过 `${CMAKE_C_COMPILER} -print-file-name=libasan.so` 获取 libasan.so 的路径。
# 某些编译器返回的不是真实的 ELF 共享库，而是 GNU ld 链接脚本（文本文件），格式如：
#   /* GNU ld script */
#   OUTPUT_FORMAT(elf64-x86-64)
#   INPUT ( /usr/lib64/libasan.so.4)
# 此时本函数会读取该文件并解析 INPUT 指令，返回其中指向的真实 .so 文件路径。
# 若返回的路径本身就是 ELF 文件，则直接返回该路径。
#
# 参数:
#   output_var  - 输出变量名，用于接收解析后的真实路径
# 可选参数:
#   COMPILER    - 指定编译器路径，默认使用 ${CMAKE_C_COMPILER}
#
# 示例:
#   cann_get_asan_real_path(ASAN_LIB_PATH)
#   cann_get_asan_real_path(ASAN_LIB_PATH COMPILER /usr/bin/gcc)
function(cann_get_asan_real_path output_var)
    cmake_parse_arguments(ARG "" "COMPILER" "" ${ARGN})

    if(ARG_COMPILER)
        set(_compiler "${ARG_COMPILER}")
    else()
        set(_compiler "${CMAKE_C_COMPILER}")
    endif()

    # 通过编译器获取 libasan.so 的路径
    execute_process(
        COMMAND ${_compiler} -print-file-name=libasan.so
        OUTPUT_VARIABLE _asan_path
        OUTPUT_STRIP_TRAILING_WHITESPACE
    )

    if(NOT _asan_path OR NOT EXISTS "${_asan_path}")
        message(WARNING "cann_get_asan_real_path: libasan.so not found via '${_compiler} -print-file-name=libasan.so'")
        set(${output_var} "" PARENT_SCOPE)
        return()
    endif()

    # 读取文件内容，检查是否为 GNU ld 链接脚本
    file(READ "${_asan_path}" _asan_content LIMIT 512)

    # 匹配 INPUT ( /path/to/libasan.so.x ) 格式，提取真实共享库路径
    if(_asan_content MATCHES "INPUT[ \t\r\n]*\\([ \t\r\n]*([^ \t\r\n)]+)")
        set(_real_path "${CMAKE_MATCH_1}")
        # 若 INPUT 指向的路径为相对路径，则基于 ld 脚本所在目录解析
        if(NOT IS_ABSOLUTE "${_real_path}")
            get_filename_component(_dir "${_asan_path}" DIRECTORY)
            set(_real_path "${_dir}/${_real_path}")
        endif()
        set(${output_var} "${_real_path}" PARENT_SCOPE)
    else()
        # 非 ld 脚本，直接返回原路径
        set(${output_var} "${_asan_path}" PARENT_SCOPE)
    endif()
endfunction()

# 生成protobuf相关文件
# comp: 组件名
# c_var: 输出变量，生成的.pb.cc文件列表
# h_var: 输出变量，生成的.pb.h文件列表
# TYPE <TYPE>: 生成类型，可选值: grpc
# TARGET: 创建${comp}的目标，如果有多个目标依赖${c_var}，使用者需要依赖${comp}目标，
#         避免protobuf生成被并发拉起，一个目标在编译${c_var}时，另一个目标在生成。
function(generate_cann_protobuf comp c_var h_var)
    cmake_parse_arguments(CANN "TARGET" "TYPE" "" ${ARGN})

    if(NOT CANN_UNPARSED_ARGUMENTS)
        message(SEND_ERROR "Error: generate_cann_protobuf() called without any proto files")
        return()
    endif()

    if(CANN_TYPE AND NOT CANN_TYPE STREQUAL "grpc")
        message(SEND_ERROR "Error: Unsupported TYPE ${CANN_TYPE} in generate_cann_protobuf, valid parameter is grpc.")
        return()
    endif()

    set(${c_var})
    set(${h_var})
    set(_protoc_grogram $<TARGET_FILE:host_protoc>)

    set(extra_option)
    foreach(arg IN LISTS CANN_UNPARSED_ARGUMENTS)
        if("${arg}" MATCHES "--proto_path")
            list(APPEND extra_option "${arg}")
        endif()
    endforeach()

    foreach(file IN LISTS CANN_UNPARSED_ARGUMENTS)
        if("${file}" MATCHES "--proto_path")
            continue()
        endif()

        get_filename_component(abs_file ${file} ABSOLUTE)
        get_filename_component(file_name "${file}" NAME_WLE)
        get_filename_component(file_dir ${abs_file} DIRECTORY)
        get_filename_component(parent_subdir ${file_dir} NAME)

        if(CANN_TYPE STREQUAL "grpc")
            if("${parent_subdir}" STREQUAL "proto")
                set(proto_output_path ${CMAKE_BINARY_DIR}/proto_grpc/${comp}/proto)
            else()
                set(proto_output_path ${CMAKE_BINARY_DIR}/proto_grpc/${comp}/proto_grpc/${parent_subdir})
            endif()
        else()
            if("${parent_subdir}" STREQUAL "proto")
                set(proto_output_path ${CMAKE_BINARY_DIR}/proto/${comp}/proto)
            else()
                set(proto_output_path ${CMAKE_BINARY_DIR}/proto/${comp}/proto/${parent_subdir})
            endif()
        endif()
        set(OUTPUT_FILES "${proto_output_path}/${file_name}.pb.cc" "${proto_output_path}/${file_name}.pb.h")
        list(APPEND ${c_var} "${proto_output_path}/${file_name}.pb.cc")
        list(APPEND ${h_var} "${proto_output_path}/${file_name}.pb.h")
        set(extra_command)
        set(extra_depends)
        if(CANN_TYPE STREQUAL "grpc")
            list(APPEND OUTPUT_FILES "${proto_output_path}/${file_name}.grpc.pb.cc" "${proto_output_path}/${file_name}.grpc.pb.h")
            list(APPEND ${c_var} "${proto_output_path}/${file_name}.grpc.pb.cc")
            list(APPEND ${h_var} "${proto_output_path}/${file_name}.grpc.pb.h")
            set(extra_command COMMAND ${_protoc_grogram} -I${file_dir} ${extra_option} --grpc_out=${proto_output_path} --plugin=protoc-gen-grpc=$<TARGET_FILE:grpc_cpp_plugin> ${abs_file})
            set(extra_depends "grpc_cpp_plugin")
        endif()

        add_custom_command(
            OUTPUT ${OUTPUT_FILES}
            WORKING_DIRECTORY ${PROJECT_SOURCE_DIR}
            COMMAND ${CMAKE_COMMAND} -E make_directory "${proto_output_path}"
            COMMAND ${_protoc_grogram} -I${file_dir} ${extra_option} --cpp_out=${proto_output_path} ${abs_file}
            ${extra_command}
            DEPENDS ${abs_file} host_protoc ${extra_depends}
            COMMENT "Running C++ protocol buffer compiler on ${file}" VERBATIM
        )
    endforeach()

    if(CANN_TARGET)
        add_custom_target(
            ${comp} DEPENDS ${${c_var}} ${${h_var}}
        )
    endif()

    set_source_files_properties(${${c_var}} ${${h_var}} PROPERTIES GENERATED TRUE)
    set(${c_var} ${${c_var}} PARENT_SCOPE)
    set(${h_var} ${${h_var}} PARENT_SCOPE)
endfunction()

# 打包run包
function(pack_cann_run_package target component source_dir)
    cmake_parse_arguments(CANN
        ""
        "SHARE_INFO_NAME;ENABLE_DEVICE;COMPUTE_UNIT;VERSION"
        "DEPENDS"
        ${ARGN}
    )

    if(CANN_SHARE_INFO_NAME)
        set(SHARE_INFO_NAME "${CANN_SHARE_INFO_NAME}")
    else()
        set(SHARE_INFO_NAME "${component}")
    endif()

    if(CANN_ENABLE_DEVICE)
        set(ENABLE_DEVICE "${CANN_ENABLE_DEVICE}")
    else()
        set(ENABLE_DEVICE FALSE)
    endif()

    if(CANN_COMPUTE_UNIT)
        set(CPACK_SOC "${CANN_COMPUTE_UNIT}")
    else()
        set(CPACK_SOC)
    endif()

    if(CANN_VERSION)
        set(CPACK_PACKAGE_VERSION "${CANN_VERSION}")
    else()
        set(CPACK_PACKAGE_VERSION "${CANN_VERSION_${component}_VERSION}")
    endif()

    set(PKG_NAME "cann-${component}_${CPACK_PACKAGE_VERSION}_linux-${CMAKE_SYSTEM_PROCESSOR}.run")
    set(OUTPUT_FILEPATH "${CMAKE_BINARY_DIR}/${target}/${PKG_NAME}")

    add_custom_command(
        OUTPUT ${OUTPUT_FILEPATH}
        COMMAND ${CMAKE_COMMAND}
            -D CMAKE_SYSTEM_PROCESSOR=${CMAKE_SYSTEM_PROCESSOR}
            -D CPACK_CMAKE_BINARY_DIR=${CMAKE_BINARY_DIR}
            -D STAGING_DIR=${CMAKE_BINARY_DIR}/${target}/makeself_staging
            -D MAKESELF_EXE=${CANN_3RD_LIB_PATH}/makeself/makeself.sh
            -D MAKESELF_HEADER_EXE=${CANN_3RD_LIB_PATH}/makeself/makeself-header.sh
            -D CPACK_PACKAGE_VERSION=${CPACK_PACKAGE_VERSION}
            -D CPACK_CMAKE_INSTALL_PREFIX=${CMAKE_BINARY_DIR}/${target}
            -D CPACK_SOC=${CPACK_SOC}
            -D COMPONENT=${component}
            -D SHARE_INFO_NAME=${SHARE_INFO_NAME}
            -D SOURCE_DIR=${source_dir}
            -D ENABLE_DEVICE=${ENABLE_DEVICE}
            -P ${CANN_CMAKE_DIR}/scripts/package/_pack_run_package.cmake
        DEPENDS ${CANN_DEPENDS}
        VERBATIM
    )
    add_custom_target(${target} ALL
        DEPENDS ${OUTPUT_FILEPATH}
    )

    set(${target} "${OUTPUT_FILEPATH}" PARENT_SCOPE)
endfunction()
