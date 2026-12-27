import os
import subprocess
import sys
import tempfile
import unittest

WRAPPER = os.path.normpath(
    os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "..",
        "..",
        "daemon-frame-capture",
        "montrics-capture-gl",
    )
)

STEAM_PRELOAD = (
    "/opt/steam/steamrt64/gameoverlayrenderer.so:"
    "/opt/steam/steamrt32/gameoverlayrenderer.so"
)

# Sentinela para distinguir "LD_PRELOAD ausente" de "LD_PRELOAD vazio".
_ABSENT = object()


@unittest.skipUnless(
    sys.platform.startswith("linux"),
    "montrics-capture-gl é um script shell e só executa no Linux",
)
class TestFrameCaptureWrapper(unittest.TestCase):
    """Teste black-box do wrapper real, sem carregar o shim.

    O ``HOME`` temporário faz o caminho do shim apontar para um arquivo
    inexistente; o ``ld.so`` avisa no stderr do filho e segue em frente.
    O stderr é, portanto, ignorado — o critério é o ambiente observado.
    """

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.home = self._tmp.name
        self.shim = os.path.join(
            self.home,
            ".local/lib/montrics-capture/$LIB/libmontrics_capture_shim.so",
        )

    def _env(self, ld_preload=_ABSENT):
        env = dict(os.environ)
        env["HOME"] = self.home
        if ld_preload is _ABSENT:
            env.pop("LD_PRELOAD", None)
        else:
            env["LD_PRELOAD"] = ld_preload
        return env

    def _run_wrapper(self, args, ld_preload=_ABSENT):
        return subprocess.run(
            [WRAPPER] + list(args),
            env=self._env(ld_preload),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=10,
        )

    def _observed_env(self, ld_preload=_ABSENT):
        result = self._run_wrapper(
            ["printenv", "LD_PRELOAD", "MONTRICS_CAPTURE_GL_ENABLE"],
            ld_preload,
        )
        self.assertEqual(
            result.returncode,
            0,
            msg=f"printenv falhou (stdout={result.stdout!r}, stderr={result.stderr!r})",
        )
        lines = result.stdout.splitlines()
        self.assertEqual(len(lines), 2, msg=f"stdout inesperado: {result.stdout!r}")
        return lines[0], lines[1]

    def test_appends_shim_preserving_existing_prefix_and_order(self):
        observed, _ = self._observed_env(STEAM_PRELOAD)
        self.assertEqual(observed, f"{STEAM_PRELOAD}:{self.shim}")
        self.assertEqual(observed.count(self.shim), 1)
        self.assertTrue(observed.endswith(self.shim))

    def test_shim_already_present_is_left_byte_for_byte_unchanged(self):
        observed, _ = self._observed_env(self.shim)
        self.assertEqual(observed, self.shim)
        self.assertEqual(observed.count(self.shim), 1)

    def test_absent_ld_preload_yields_only_shim(self):
        observed, _ = self._observed_env()
        self.assertEqual(observed, self.shim)
        self.assertFalse(observed.startswith(":"))
        self.assertFalse(observed.endswith(":"))

    def test_empty_ld_preload_yields_only_shim(self):
        observed, _ = self._observed_env("")
        self.assertEqual(observed, self.shim)
        self.assertFalse(observed.startswith(":"))
        self.assertFalse(observed.endswith(":"))

    def test_literal_lib_token_is_preserved(self):
        observed, _ = self._observed_env(STEAM_PRELOAD)
        self.assertIn("$LIB", observed)

    def test_capture_enable_flag_is_exported(self):
        _, enable = self._observed_env(STEAM_PRELOAD)
        self.assertEqual(enable, "1")

    def test_wrapper_replaces_itself_via_exec(self):
        result = self._run_wrapper(["sh", "-c", "echo $PPID"], STEAM_PRELOAD)
        self.assertEqual(
            result.returncode,
            0,
            msg=f"sh falhou (stdout={result.stdout!r}, stderr={result.stderr!r})",
        )
        self.assertEqual(result.stdout.strip(), str(os.getpid()))


if __name__ == "__main__":
    unittest.main()
