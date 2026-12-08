# -----------------------------------------------------------------------------------------------------------
# Copyright (c) 2025 Huawei Technologies Co., Ltd.
# This program is free software, you can redistribute it and/or modify it under the terms and conditions of
# CANN Open Software License Agreement Version 2.0 (the "License").
# Please refer to the License for details. You may not use this file except in compliance with the License.
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND, EITHER EXPRESS OR IMPLIED,
# INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT, MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE.
# See LICENSE in the root of the software repository for the full text of the License.
# -----------------------------------------------------------------------------------------------------------

"""Check filename and location diagnostics for malformed batch shards."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from .. import merge_binary_info_config


class TestMergeBinaryInfoConfigDiagnostics(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.first = self.root / "first.json"
        self.last = self.root / "last.json"
        self.output = self.root / "merged.json"
        self.first.write_text('{"Add": {"mode": "first"}}', encoding="utf-8")
        self.last.write_text('{"Add": {"mode": "last"}}', encoding="utf-8")

    def test_bad_middle_shard_reports_path_and_location(self):
        bad = self.root / "bad config.json"
        bad.write_text("{\ninvalid\n}", encoding="utf-8")
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            ok = merge_binary_info_config.main(
                [
                    "--input-files",
                    str(self.first),
                    str(bad),
                    str(self.last),
                    "--output-file",
                    str(self.output),
                ]
            )
        self.assertFalse(ok)
        self.assertIn(str(bad), stderr.getvalue())
        self.assertIn("line 2 column 1", stderr.getvalue())
        self.assertFalse(self.output.exists())

    def test_valid_shards_are_written_in_merge_order(self):
        self.assertTrue(
            merge_binary_info_config.main(
                [
                    "--input-files",
                    str(self.first),
                    str(self.last),
                    "--output-file",
                    str(self.output),
                ]
            )
        )
        self.assertEqual(
            json.loads(self.output.read_text(encoding="utf-8")),
            {"Add": {"mode": "last"}},
        )
