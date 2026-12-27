import json
import os
import subprocess
import sys
import unittest


ROOT = os.path.normpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
)
WRAPPER = os.path.join(
    ROOT,
    "daemon-frame-capture",
    "packaging",
    "nfpm",
    "montrics-capture-gl",
)
MANIFEST_64 = os.path.join(
    ROOT,
    "daemon-frame-capture",
    "packaging",
    "nfpm",
    "montrics_capture.json",
)
MANIFEST_32 = os.path.join(
    ROOT,
    "daemon-frame-capture",
    "packaging",
    "nfpm",
    "montrics_capture_32.json",
)

SHIM = "/usr/lib/montrics-capture/$LIB/libmontrics_capture_shim.so"
STEAM_PRELOAD = (
    "/opt/steam/steamrt64/gameoverlayrenderer.so:"
    "/opt/steam/steamrt32/gameoverlayrenderer.so"
)


@unittest.skipUnless(
    sys.platform.startswith("linux"),
    "montrics-capture-gl é um script shell e só executa no Linux",
)
class TestFrameCaptureSystemWrapper(unittest.TestCase):
    def _env(self, ld_preload=None):
        env = dict(os.environ)
        if ld_preload is None:
            env.pop("LD_PRELOAD", None)
        else:
            env["LD_PRELOAD"] = ld_preload
        return env

    def _run_wrapper(self, ld_preload=None):
        return subprocess.run(
            [WRAPPER, "printenv", "LD_PRELOAD", "MONTRICS_CAPTURE_GL_ENABLE"],
            env=self._env(ld_preload),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=10,
        )

    def test_system_wrapper_appends_shim_once(self):
        result = self._run_wrapper(STEAM_PRELOAD)
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        lines = result.stdout.splitlines()
        self.assertEqual(
            lines,
            [f"{STEAM_PRELOAD}:{SHIM}", "1"],
        )
        self.assertEqual(lines[0].count(SHIM), 1)

    def test_system_wrapper_does_not_duplicate_shim(self):
        result = self._run_wrapper(SHIM)
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        lines = result.stdout.splitlines()
        self.assertEqual(lines, [SHIM, "1"])

    def test_system_wrapper_preserves_literal_lib_token(self):
        result = self._run_wrapper(STEAM_PRELOAD)
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        self.assertIn("$LIB", result.stdout)

    def test_system_wrapper_exports_enable_flag(self):
        result = self._run_wrapper(STEAM_PRELOAD)
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        self.assertEqual(result.stdout.splitlines()[1], "1")


class TestFrameCaptureSystemManifests(unittest.TestCase):
    def _load(self, path):
        with open(path, "r", encoding="utf-8") as manifest_file:
            return json.load(manifest_file)

    def _assert_manifest(self, manifest, library_path):
        self.assertEqual(manifest["file_format_version"], "1.0.0")
        layer = manifest["layer"]
        self.assertEqual(layer["name"], "VK_LAYER_MONTRICS_capture")
        self.assertEqual(layer["type"], "GLOBAL")
        self.assertEqual(layer["library_path"], library_path)
        self.assertEqual(layer["api_version"], "1.3.0")
        self.assertEqual(layer["implementation_version"], "1")
        self.assertEqual(layer["description"], "Montrics frame capture")
        self.assertEqual(
            layer["functions"]["vkNegotiateLoaderLayerInterfaceVersion"],
            "vkNegotiateLoaderLayerInterfaceVersion",
        )
        self.assertEqual(
            layer["enable_environment"]["MONTRICS_CAPTURE_ENABLE"],
            "1",
        )
        self.assertEqual(
            layer["disable_environment"]["MONTRICS_CAPTURE_DISABLE"],
            "1",
        )

    def test_64_bit_manifest(self):
        manifest = self._load(MANIFEST_64)
        self._assert_manifest(
            manifest,
            "/usr/lib/montrics-capture/lib/x86_64-linux-gnu/libmontrics_capture_vk.so",
        )

    def test_32_bit_manifest(self):
        manifest = self._load(MANIFEST_32)
        self._assert_manifest(
            manifest,
            "/usr/lib/montrics-capture/lib/i386-linux-gnu/libmontrics_capture_vk.so",
        )


if __name__ == "__main__":
    unittest.main()
