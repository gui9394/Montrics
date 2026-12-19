import os
import struct
import sys
import tempfile
import unittest

_daemon_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _daemon_dir not in sys.path:
    sys.path.insert(0, _daemon_dir)

import msgpack
from PIL import Image

from montrics_daemon.device.image_converter import convert_image_to_lvgl, find_icon_file, process_layout_icons


class TestImageConverter(unittest.TestCase):
    def test_alpha_8bit_conversion(self):
        # Imagem RGBA 10x10 com transparência
        im = Image.new("RGBA", (10, 10), (255, 0, 0, 128))
        data, w, h, fmt = convert_image_to_lvgl(im, format_type="alpha_8bit")
        self.assertEqual(fmt, "alpha_8bit")
        self.assertEqual(w, 10)
        self.assertEqual(h, 10)
        self.assertEqual(len(data), 100)
        self.assertEqual(data[0], 128)

    def test_alpha_1bit_conversion(self):
        # 16x8 imagem (16 bits de largura = 2 bytes por linha. 8 linhas = 16 bytes)
        im = Image.new("RGBA", (16, 8), (255, 255, 255, 200))
        data, w, h, fmt = convert_image_to_lvgl(im, format_type="alpha_1bit")
        self.assertEqual(fmt, "alpha_1bit")
        self.assertEqual(w, 16)
        self.assertEqual(h, 8)
        self.assertEqual(len(data), 2 * 8)
        # Como todos os pixels são > 127, todos os bits devem ser 1 (0xFF)
        self.assertEqual(data[0], 0xFF)

    def test_true_color_conversion(self):
        # 4x4 imagem RGB565 (2 bytes por pixel = 32 bytes)
        im = Image.new("RGB", (4, 4), (255, 0, 0))  # Vermelho puro: 0xF800
        data, w, h, fmt = convert_image_to_lvgl(im, format_type="true_color")
        self.assertEqual(fmt, "true_color")
        self.assertEqual(w, 4)
        self.assertEqual(h, 4)
        self.assertEqual(len(data), 32)
        # Little endian de 0xF800: byte0 = 0x00, byte1 = 0xF8
        self.assertEqual(data[0], 0x00)
        self.assertEqual(data[1], 0xF8)

    def test_true_color_alpha_conversion(self):
        # 4x4 imagem RGB565 + Alpha (3 bytes por pixel = 48 bytes)
        im = Image.new("RGBA", (4, 4), (0, 255, 0, 200))  # Verde: 0x07E0
        data, w, h, fmt = convert_image_to_lvgl(im, format_type="true_color_alpha")
        self.assertEqual(fmt, "true_color_alpha")
        self.assertEqual(w, 4)
        self.assertEqual(h, 4)
        self.assertEqual(len(data), 48)
        self.assertEqual(data[2], 200)  # Alpha byte

    def test_resizing_during_conversion(self):
        im = Image.new("RGBA", (100, 50), (255, 255, 255, 255))
        data, w, h, fmt = convert_image_to_lvgl(im, target_w=20, target_h=20)
        self.assertEqual(w, 20)
        self.assertEqual(h, 20)

    def test_process_layout_icons(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            icon_path = os.path.join(tmpdir, "test_logo.png")
            im = Image.new("RGBA", (24, 24), (255, 255, 255, 255))
            im.save(icon_path)

            layout = {
                "type": "layout_config",
                "widgets": [
                    {
                        "id": "dynamic_logo",
                        "type": "image",
                        "file": icon_path,
                        "color": "#FF0000",
                        "x": 10,
                        "y": 10,
                    },
                    {
                        "id": "unresolved_icon",
                        "type": "image",
                        "src": "nonexistent_icon_12345",  # Ícone inexistente
                        "x": 40,
                        "y": 10,
                    },
                ],
            }

            processed = process_layout_icons(layout)
            w0 = processed["widgets"][0]
            self.assertIn("data", w0)
            self.assertIsInstance(w0["data"], bytes)
            self.assertEqual(w0["cf"], "alpha_8bit")  # Auto escolheu alpha_8bit devido a 'color'
            self.assertEqual(w0["w"], 24)
            self.assertEqual(w0["h"], 24)

            w1 = processed["widgets"][1]
            self.assertNotIn("data", w1)
            self.assertEqual(w1["src"], "nonexistent_icon_12345")

            # Verifica empacotamento com MessagePack
            packed = msgpack.packb(processed, use_bin_type=True)
            unpacked = msgpack.unpackb(packed, raw=False)
            self.assertEqual(unpacked["widgets"][0]["data"], w0["data"])

    def test_relative_layout_assets(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            # Estrutura: <tmpdir>/layout.yml e <tmpdir>/assets/test.png
            assets_dir = os.path.join(tmpdir, "assets")
            os.makedirs(assets_dir, exist_ok=True)
            img_file = os.path.join(assets_dir, "test.png")
            im = Image.new("RGBA", (16, 16), (255, 0, 0, 200))
            im.save(img_file)

            # Imagem na raiz do layout
            root_img_file = os.path.join(tmpdir, "root.png")
            im.save(root_img_file)

            layout = {
                "type": "layout_config",
                "widgets": [
                    {
                        "id": "rel_img_1",
                        "type": "image",
                        "src": "assets/test.png",  # Caminho direto relativo a layout.yml
                        "x": 0,
                        "y": 0,
                    },
                    {
                        "id": "rel_img_2",
                        "type": "image",
                        "src": "root.png",  # Caminho direto relativo a layout.yml na raiz
                        "x": 20,
                        "y": 0,
                    },
                    {
                        "id": "rel_img_missing",
                        "type": "image",
                        "src": "test.png",  # Não deve achar porque o arquivo está em assets/test.png
                        "x": 40,
                        "y": 0,
                    },
                ],
            }

            processed = process_layout_icons(layout, layout_dir=tmpdir)
            self.assertIn("data", processed["widgets"][0])
            self.assertIn("data", processed["widgets"][1])
            self.assertNotIn("data", processed["widgets"][2])
            self.assertEqual(processed["widgets"][0]["w"], 16)
            self.assertEqual(processed["widgets"][1]["w"], 16)


if __name__ == "__main__":
    unittest.main()
