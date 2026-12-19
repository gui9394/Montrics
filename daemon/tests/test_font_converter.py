import os
import struct
import sys
import tempfile
import unittest

_daemon_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _daemon_dir not in sys.path:
    sys.path.insert(0, _daemon_dir)

import msgpack
from PIL import ImageFont

from montrics_daemon.device.font_converter import (
    GLYPH_DSC_STRUCT_SIZE,
    convert_font_to_lvgl,
    find_font_file,
    process_layout_fonts,
)


class TestFontConverter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Localiza uma fonte TTF existente no sistema para testes
        candidates = [
            "/usr/share/fonts/adwaita-mono-fonts/AdwaitaMono-Regular.ttf",
            "/usr/share/fonts/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
        cls.sample_font_path = None
        for p in candidates:
            if os.path.isfile(p):
                cls.sample_font_path = p
                break

    def test_convert_font_bpp4(self):
        if not self.sample_font_path:
            self.skipTest("Nenhuma fonte TTF de teste encontrada no sistema.")

        res = convert_font_to_lvgl(
            self.sample_font_path,
            size=18,
            bpp=4,
            charset="0123456789.:% °C",
        )

        self.assertIn("line_height", res)
        self.assertIn("base_line", res)
        self.assertGreater(res["line_height"], 0)
        self.assertEqual(res["bpp"], 4)
        self.assertGreater(res["glyph_count"], 0)

        # Cada glifo deve ter exatamente GLYPH_DSC_STRUCT_SIZE (14 bytes)
        expected_dsc_size = res["glyph_count"] * GLYPH_DSC_STRUCT_SIZE
        self.assertEqual(len(res["dsc_data"]), expected_dsc_size)
        self.assertGreater(len(res["bitmap_data"]), 0)

        # Testa empacotamento em MessagePack
        packed = msgpack.packb(res, use_bin_type=True)
        unpacked = msgpack.unpackb(packed, raw=False)
        self.assertEqual(unpacked["glyph_count"], res["glyph_count"])
        self.assertEqual(len(unpacked["dsc_data"]), len(res["dsc_data"]))

    def test_convert_font_bpp1(self):
        if not self.sample_font_path:
            self.skipTest("Nenhuma fonte TTF de teste encontrada no sistema.")

        res = convert_font_to_lvgl(
            self.sample_font_path,
            size=16,
            bpp=1,
            charset="numeric",
        )

        self.assertEqual(res["bpp"], 1)
        self.assertGreater(res["glyph_count"], 0)
        self.assertEqual(len(res["dsc_data"]), res["glyph_count"] * GLYPH_DSC_STRUCT_SIZE)

    def test_process_layout_fonts(self):
        if not self.sample_font_path:
            self.skipTest("Nenhuma fonte TTF de teste encontrada no sistema.")

        with tempfile.TemporaryDirectory() as tmpdir:
            # Copia ou usa sample font
            font_dest = os.path.join(tmpdir, "test_font.ttf")
            with open(self.sample_font_path, "rb") as f_in, open(font_dest, "wb") as f_out:
                f_out.write(f_in.read())

            layout = {
                "type": "layout_config",
                "fonts": [
                    {
                        "id": "my_test_font",
                        "src": "test_font.ttf",
                        "size": 20,
                        "bpp": 4,
                        "charset": "0123456789",
                    }
                ],
                "widgets": [
                    {
                        "id": "lbl1",
                        "type": "label",
                        "text": "123",
                        "font": "my_test_font",
                    }
                ],
            }

            processed = process_layout_fonts(layout, layout_dir=tmpdir)
            fonts = processed.get("fonts", [])
            self.assertEqual(len(fonts), 1)
            font_entry = fonts[0]

            self.assertEqual(font_entry["id"], "my_test_font")
            self.assertIn("dsc", font_entry)
            self.assertIn("bitmaps", font_entry)
            self.assertIsInstance(font_entry["dsc"], bytes)
            self.assertIsInstance(font_entry["bitmaps"], bytes)
            self.assertGreater(len(font_entry["dsc"]), 0)
            self.assertGreater(len(font_entry["bitmaps"]), 0)

    def test_blocked_splash_fonts_in_widgets(self):
        if not self.sample_font_path:
            self.skipTest("Nenhuma fonte TTF de teste encontrada no sistema.")

        with tempfile.TemporaryDirectory() as tmpdir:
            font_dest = os.path.join(tmpdir, "test_font.ttf")
            with open(self.sample_font_path, "rb") as f_in, open(font_dest, "wb") as f_out:
                f_out.write(f_in.read())

            layout = {
                "type": "layout_config",
                "fonts": [
                    {
                        "id": "allowed_dynamic_font",
                        "src": "test_font.ttf",
                        "size": 16,
                    }
                ],
                "widgets": [
                    {
                        "id": "lbl_blocked",
                        "type": "label",
                        "text": "Teste",
                        "font": "montserrat_20",  # Fonte proibida da tela inicial
                    }
                ],
            }

            processed = process_layout_fonts(layout, layout_dir=tmpdir)
            widget = processed["widgets"][0]
            # Deve ser redirecionada para a fonte dinâmica permitida
            self.assertEqual(widget["font"], "allowed_dynamic_font")


if __name__ == "__main__":
    unittest.main()
