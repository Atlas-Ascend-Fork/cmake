# -----------------------------------------------------------------------------------------------------------
# Copyright (c) 2026 Huawei Technologies Co., Ltd.
# This program is free software, you can redistribute it and/or modify it under the terms and conditions of
# CANN Open Software License Agreement Version 2.0 (the "License").
# Please refer to the License for details. You may not use this file except in compliance with the License.
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND, EITHER EXPRESS OR IMPLIED,
# INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT, MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE.
# See LICENSE in the root of the software repository for the full text of the License.
# -----------------------------------------------------------------------------------------------------------
# 打包公共函数

# 打包前处理
function(pre_package_process component share_info_name source_dir enable_device package_dir suffix)
    set(CANN_PACKAGE_DIR "${package_dir}")

    if(enable_device)
        execute_process(
            COMMAND tar --keep-old-files -zxpf device-${component}.tar.gz
            WORKING_DIRECTORY "${CANN_PACKAGE_DIR}"
            RESULT_VARIABLE RETCODE
        )
        if(RETCODE)
            message(FATAL_ERROR "Extract device-${component}.tar.gz failed, return code is ${RETCODE}.")
        endif()

        file(REMOVE "${CANN_PACKAGE_DIR}/device-${component}.tar.gz")
    endif()

    if(CPACK_CANN_PRE_PKG_${component})
        include(${CPACK_CANN_PRE_PKG_${component}})
    endif()

    if(CPACK_CANN_${component}_PKG_OS_ARCH)
        set(OS_ARCH "${CPACK_CANN_${component}_PKG_OS_ARCH}")
    elseif(CPACK_CANN_PKG_OS_ARCH)
        set(OS_ARCH "${CPACK_CANN_PKG_OS_ARCH}")
    else()
        set(OS_ARCH "linux-${CMAKE_SYSTEM_PROCESSOR}")
    endif()

    set(PKG_NAME_STYLE)
    if(CPACK_CANN_${component}_PKG_NAME_STYLE)
        set(PKG_NAME_STYLE "--pkg-name-style" "${CPACK_CANN_${component}_PKG_NAME_STYLE}")
    elseif(CPACK_CANN_PKG_NAME_STYLE)
        set(PKG_NAME_STYLE "--pkg-name-style" "${CPACK_CANN_PKG_NAME_STYLE}")
    endif()

    execute_process(
        COMMAND python3 ${CMAKE_CURRENT_LIST_DIR}/package.py --pkg_name ${share_info_name} --chip_name ${CPACK_SOC}
                --os_arch ${OS_ARCH} --version_dir ${CPACK_PACKAGE_VERSION} --delivery_dir ${CANN_PACKAGE_DIR}
                --source_dir ${source_dir} --suffix ${suffix} ${PKG_NAME_STYLE} --command-output "${STAGING_DIR}/makeself.txt"
        WORKING_DIRECTORY ${CPACK_CMAKE_BINARY_DIR}
        OUTPUT_VARIABLE result
        ERROR_VARIABLE error
        RESULT_VARIABLE code
        OUTPUT_STRIP_TRAILING_WHITESPACE
    )
    if (NOT code EQUAL 0)
        message(FATAL_ERROR "Filelist generation failed: ${result} ${error}")
    endif()
endfunction()

# 把 staging 目录下的 run 包复制到安装前缀；没有产物时明确失败
function(copy_run_packages staging_dir install_prefix)
    file(MAKE_DIRECTORY "${install_prefix}")

    execute_process(
        COMMAND find . -name "cann-*.run" -print
        WORKING_DIRECTORY "${staging_dir}"
        OUTPUT_VARIABLE run_files
        RESULT_VARIABLE find_result
        ERROR_VARIABLE find_error
    )

    if(NOT find_result EQUAL 0)
        message(FATAL_ERROR "Failed to enumerate run packages in ${staging_dir}: ${find_error}")
    endif()

    if(NOT run_files)
        message(FATAL_ERROR "No cann-*.run package found in ${staging_dir}")
    endif()

    string(REPLACE "\n" ";" run_file_list "${run_files}")
    foreach(run_file IN LISTS run_file_list)
        if(NOT run_file)
            continue()
        endif()
        execute_process(
            COMMAND "${CMAKE_COMMAND}" -E copy "${run_file}" "${install_prefix}/"
            WORKING_DIRECTORY "${staging_dir}"
            RESULT_VARIABLE copy_result
            ERROR_VARIABLE copy_error
        )
        if(NOT copy_result EQUAL 0)
            message(FATAL_ERROR "Failed to copy ${run_file} to ${install_prefix}: ${copy_error}")
        endif()
    endforeach()
endfunction()

# 打包run包
function(pack_run_package component share_info_name source_dir enable_device)
    # 创建临时安装目录
    file(REMOVE_RECURSE "${STAGING_DIR}")
    file(MAKE_DIRECTORY "${STAGING_DIR}")

    # 执行安装到临时目录
    execute_process(
        COMMAND "${CMAKE_COMMAND}" --install "${CPACK_CMAKE_BINARY_DIR}" --prefix "${STAGING_DIR}" --component "${component}"
        RESULT_VARIABLE INSTALL_RESULT
    )

    if(NOT INSTALL_RESULT EQUAL 0)
        message(FATAL_ERROR "Installation to staging directory failed: ${INSTALL_RESULT}")
    endif()

    pre_package_process("${component}" "${share_info_name}" "${source_dir}" "${enable_device}" "${STAGING_DIR}" "run")

    # makeself打包
    file(STRINGS ${STAGING_DIR}/makeself.txt script_output)
    string(REPLACE " " ";" makeself_param_string "${script_output}")
    string(REGEX MATCH "cann.*\\.run" package_name "${makeself_param_string}")
    file(REMOVE "${STAGING_DIR}/makeself.txt")

    list(LENGTH makeself_param_string LIST_LENGTH)
    math(EXPR INSERT_INDEX "${LIST_LENGTH} - 2")
    list(INSERT makeself_param_string ${INSERT_INDEX} "${STAGING_DIR}")

    message(STATUS "script output: ${script_output}")
    message(STATUS "makeself: ${makeself_param_string}")
    message(STATUS "package: ${package_name}")

    if(NOT DEFINED CPACK_HELP_HEADER_PATH)
        set(CPACK_HELP_HEADER_PATH "share/info/${share_info_name}/script/help.info")
    endif()

    if(NOT DEFINED CPACK_INSTALL_PATH)
        set(CPACK_INSTALL_PATH "share/info/${share_info_name}/script/install.sh")
    endif()

    execute_process(COMMAND bash ${MAKESELF_EXE}
            --header ${MAKESELF_HEADER_EXE}
            --help-header ${CPACK_HELP_HEADER_PATH}
            ${makeself_param_string} ${CPACK_INSTALL_PATH}
            WORKING_DIRECTORY ${STAGING_DIR}
            RESULT_VARIABLE EXEC_RESULT
            ERROR_VARIABLE  EXEC_ERROR
    )

    if(NOT EXEC_RESULT EQUAL 0)
        message(FATAL_ERROR "makeself packaging failed: ${EXEC_ERROR}")
    endif()

    if(CPACK_CMAKE_INSTALL_PREFIX STREQUAL STAGING_DIR)
        return()
    endif()

    copy_run_packages("${STAGING_DIR}" "${CPACK_CMAKE_INSTALL_PREFIX}")
    message(STATUS "Build pkg success: ${CPACK_CMAKE_INSTALL_PREFIX}/${package_name}")
endfunction()
