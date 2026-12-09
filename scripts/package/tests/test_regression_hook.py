# -----------------------------------------------------------------------------------------------------------
# Copyright (c) 2025 Huawei Technologies Co., Ltd.
# This program is free software, you can redistribute it and/or modify it under the terms and conditions of
# CANN Open Software License Agreement Version 2.0 (the "License").
# Please refer to the License for details. You may not use this file except in compliance with the License.
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND, EITHER EXPRESS OR IMPLIED,
# INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT, MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE.
# See LICENSE in the root of the software repository for the full text of the License.
# -----------------------------------------------------------------------------------------------------------

import pytest

from gen_postinst_prerm import generate_postinst, read_append_file


def test_postinst_rejects_directory_at_custom_hook_path(tmp_path):
    hook = tmp_path / "scripts/package/demo/rpm_deb/custom_postinst.sh"
    hook.mkdir(parents=True)

    with pytest.raises(OSError, match="Cannot read custom package hook"):
        generate_postinst("demo", "9.0.0", {}, str(tmp_path))


def test_missing_optional_hook_is_ignored(tmp_path):
    assert read_append_file(tmp_path / "missing.sh") == ""
