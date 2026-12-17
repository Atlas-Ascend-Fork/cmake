# Security Statement

## Recommended Running User

For security reasons, do not run any command as root or another administrator account, and follow the principle of least privilege.

## File Permission Control

- It is recommended that you set the umask value of the running system to 0027 or higher on hosts (including host machines) and in containers. This ensures that new directories have a default maximum permission of 750 and new files have a default maximum permission of 640.
- It is recommended that you implement permission control and other security measures for sensitive content, such as personal privacy data, commercial assets, source files, and files saved during Runtime development. For example, for permission control of this project's installation directory and input public data files, set the permissions by referring to [A-Recommended maximum permission values for files and directories in each scenario](#a-recommended-maximum-permission-values-for-files-and-directories-in-each-scenario).
- Control permissions properly during installation and use. It is recommended that you set file permissions by referring to [A-Recommended maximum permission values for files and directories in each scenario](#a-recommended-maximum-permission-values-for-files-and-directories-in-each-scenario).

## Public Network Address Declaration

| Type | Open-source code address | File name | Public IP address/public URL address/domain/email address/compressed file address | Purpose description |
| :------------: |:------------------------------------------------------------------------------------------:|:----------------------------------------------------------| :---------------------------------------------------------- |:-----------------------------------------|
| Dependency | Not involved | third_party/abseil-cpp.cmake | https://gitcode.com/cann-src-third-party/abseil-cpp/releases/download/20230802.1/abseil-cpp-20230802.1.tar.gz | Downloads abseil-cpp source code from gitcode as a build dependency. |
| Dependency | Not involved | third_party/acl_compat.cmake | https://mirrors.huaweicloud.com/artifactory/cann-run/8.5.0/inner/${TARGET_ARCH}/acl-compat_8.5.0_linux-${TARGET_ARCH}.tar.gz | Downloads a binary dependency from huaweicloud. |
| Dependency | Not involved | third_party/benchmark.cmake | https://gitcode.com/cann-src-third-party/benchmark/releases/download/v1.8.3/benchmark-1.8.3.tar.gz | Downloads benchmark source code from gitcode as a build dependency. |
| Dependency | Not involved | third_party/boost.cmake | https://gitcode.com/cann-src-third-party/boost/releases/download/v1.87.0/boost_1_87_0.tar.gz | Downloads boost source code from gitcode as a build dependency. |
| Dependency | Not involved | third_party/cesc.cmake | https://gitcode.com/cann-src-third-party/libboundscheck/releases/download/v1.1.16/libboundscheck-v1.1.16.tar.gz | Downloads libboundscheck source code from gitcode as a build dependency. |
| Dependency | Not involved | third_party/eigen.cmake | https://gitcode.com/cann-src-third-party/eigen/releases/download/5.0.0-h0.trunk/eigen-5.0.0.tar.gz | Downloads eigen source code from gitcode as a build dependency. |
| Dependency | Not involved | third_party/gtest.cmake | https://gitcode.com/cann-src-third-party/googletest/releases/download/v1.14.0/googletest-1.14.0.tar.gz | Downloads googletest source code from gitcode as a build dependency. |
| Dependency | Not involved | third_party/gtest_shared.cmake | https://gitcode.com/cann-src-third-party/googletest/releases/download/v1.14.0/googletest-1.14.0.tar.gz | Downloads googletest source code from gitcode as a build dependency. |
| Dependency | Not involved | third_party/json.cmake | https://gitcode.com/cann-src-third-party/json/releases/download/v3.12.0/json-3.12.0.tar.gz | Downloads json source code from gitcode as a build dependency. |
| Dependency | Not involved | third_party/libboundscheck.cmake | https://gitcode.com/cann-src-third-party/libboundscheck/releases/download/v1.1.16/libboundscheck-v1.1.16.tar.gz | Downloads libboundscheck source code from gitcode as a build dependency. |
| Dependency | Not involved | third_party/makeself-fetch.cmake | https://gitcode.com/cann-src-third-party/makeself/releases/download/release-2.5.0-patch1.0/makeself-release-2.5.0-patch1.tar.gz | Downloads makeself source code from gitcode as a build dependency. |
| Dependency | Not involved | third_party/openssl.cmake | https://gitcode.com/cann-src-third-party/openssl/releases/download/openssl-3.0.9/openssl-openssl-3.0.9.tar.gz | Downloads openssl source code from gitcode as a build dependency. |
| Dependency | Not involved | third_party/pybind11.cmake | https://gitcode.com/cann-src-third-party/pybind11/releases/download/v2.13.6/pybind11-2.13.6.tar.gz | Downloads pybind11 source code from gitcode as a build dependency. |
| Dependency | Not involved | third_party/rdma-core.cmake | https://gitcode.com/cann-src-third-party/rdma-core/releases/download/v42.7-h1/ | Downloads rdma-core source code and patches from gitcode as a build dependency. |
| Dependency | Not involved | third_party/seccomp.cmake | https://gitcode.com/cann-src-third-party/libseccomp/releases/download/v2.5.4/libseccomp-2.5.4.tar.gz | Downloads seccomp source code from gitcode as a build dependency. |
| Dependency | Not involved | third_party/secure_c.cmake | https://gitee.com/openeuler/libboundscheck/repository/archive/v1.1.16.tar.gz | Downloads libboundscheck source code from openeuler as a build dependency. |
---

## Vulnerability Handling Mechanism

[Vulnerability management](https://gitcode.com/cann/community/blob/master/security/security.md)

## Appendix

### A-Recommended maximum permission values for files and directories in each scenario

| Type | Recommended maximum Linux permission |
| -------------- | ---------------  |
| User home directory                        |   750 (rwxr-x---)            |
| Program files (including script files and library files)       |   550 (r-xr-x---)             |
| Program file directory                      |   550 (r-xr-x---)            |
| Configuration file                          |  640 (rw-r-----)             |
| Configuration file directory                      |   750 (rwxr-x---)            |
| Log files (recording completed or archived)        |  440 (r--r-----)             |
| Log files (being recorded)                |    640 (rw-r-----)           |
| Log file directory                      |   750 (rwxr-x---)            |
| Debug files                         |  640 (rw-r-----)         |
| Debug file directory                     |   750 (rwxr-x---)  |
| Temporary file directory                      |   750 (rwxr-x---)   |
| Maintenance and upgrade file directory                  |   770 (rwxrwx---)    |
| Service data file                      |   640 (rw-r-----)    |
| Service data file directory                  |   750 (rwxr-x---)      |
| Key component, private key, certificate, and ciphertext file directories    |  700 (rwx-----)      |
| Key components, private keys, certificates, and encrypted ciphertexts        | 600 (rw-------)      |
| Encryption and decryption APIs, encryption and decryption scripts            |   500 (r-x------)        |
