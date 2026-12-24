from __future__ import annotations

import hashlib
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from check_frozen_release import _check_linux_sources


class ReleaseNativeSourcesTests(unittest.TestCase):
    def test_rejects_changed_corresponding_source(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            notices = Path(tmp)
            data = b"fixture"
            digest = hashlib.sha256(data).hexdigest()
            for name in ("libc6", "musl", "zlib1g"):
                package = notices / f"ubuntu-{name}"
                package.mkdir()
                (package / "COPYRIGHT").write_text("license", encoding="utf-8")
                (package / "SOURCE").write_text(f"{name}=1.0", encoding="utf-8")
                (package / "package.dsc").write_text(
                    f"Checksums-Sha256:\n {digest} {len(data)} package.tar.gz\n",
                    encoding="utf-8",
                )
                (package / "package.tar.gz").write_bytes(data)
            (notices / "staticx").mkdir()
            (notices / "staticx" / "staticx-1.0.tar.gz").write_bytes(data)
            _check_linux_sources(notices)
            (notices / "ubuntu-libc6" / "package.tar.gz").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "Source checksum mismatch"):
                _check_linux_sources(notices)
