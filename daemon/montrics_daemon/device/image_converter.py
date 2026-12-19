"""
Montrics Dynamic Image/Icon Converter for LVGL
Converts standard images (PNG, JPEG, BMP, WEBP) to LVGL 8 native binary image buffers:
- alpha_8bit: 8-bit alpha mask (tintable, smooth anti-aliased edges)
- alpha_1bit: 1-bit alpha mask (tintable, byte-aligned rows, lowest memory)
- true_color: 16-bit RGB565 (full color without alpha)
- true_color_alpha: 16-bit RGB565 + 8-bit alpha (full color with transparency)
"""
import logging
import os
from typing import Any, Dict, List, Optional, Tuple, Union

try:
    from PIL import Image, ImageOps
except ImportError:
    Image = None
    ImageOps = None

logger = logging.getLogger(__name__)


def convert_image_to_lvgl(
    image_input: Union[str, os.PathLike, Any],
    target_w: Optional[int] = None,
    target_h: Optional[int] = None,
    format_type: str = "auto",
    has_color_tint: bool = False,
    threshold: int = 127,
) -> Tuple[bytes, int, int, str]:
    """
    Converte uma imagem para buffer de bytes nativo do LVGL 8.

    :param image_input: Caminho do arquivo ou instância PIL.Image
    :param target_w: Largura desejada em pixels (opcional, redimensiona se informada)
    :param target_h: Altura desejada em pixels (opcional, redimensiona se informada)
    :param format_type: "auto", "alpha_8bit", "alpha_1bit", "true_color", "true_color_alpha"
    :param has_color_tint: Se verdadeiro e format_type="auto", escolhe "alpha_8bit" para tingimento
    :param threshold: Limiar (0-255) para binarização em alpha_1bit
    :return: (dados_binarios, largura, altura, formato_utilizado)
    """
    if Image is None:
        raise RuntimeError("Biblioteca Pillow (PIL) não está instalada.")

    if isinstance(image_input, (str, os.PathLike)):
        img = Image.open(image_input)
    else:
        img = image_input

    # Redimensionamento proporcional ou exato
    orig_w, orig_h = img.size
    if target_w and target_h:
        if (orig_w, orig_h) != (target_w, target_h):
            img = img.resize((target_w, target_h), Image.Resampling.LANCZOS)
    elif target_w and not target_h:
        new_h = max(1, int(orig_h * (target_w / orig_w)))
        img = img.resize((target_w, new_h), Image.Resampling.LANCZOS)
    elif target_h and not target_w:
        new_w = max(1, int(orig_w * (target_h / orig_h)))
        img = img.resize((new_w, target_h), Image.Resampling.LANCZOS)

    w, h = img.size

    # Seleção automática de formato
    fmt = format_type.lower().strip()
    if fmt == "auto":
        if has_color_tint:
            fmt = "alpha_8bit"
        else:
            has_alpha = img.mode in ("RGBA", "LA") or ("transparency" in img.info)
            fmt = "true_color_alpha" if has_alpha else "true_color"

    if fmt in ("alpha_8bit", "alpha8", "8bit", "alpha"):
        # Extração de canal alfa para máscara com suavização (antialiasing)
        if img.mode in ("RGBA", "LA"):
            im_rgba = img.convert("RGBA")
            alpha = im_rgba.getchannel("A")
            extrema = alpha.getextrema()
            if extrema == (255, 255):
                # Imagem totalmente opaca (sem transparência): usa luminância como máscara
                lum = im_rgba.convert("L")
                corners = [
                    lum.getpixel((0, 0)),
                    lum.getpixel((w - 1, 0)),
                    lum.getpixel((0, h - 1)),
                    lum.getpixel((w - 1, h - 1)),
                ]
                if sum(corners) / 4 > 127:
                    lum = ImageOps.invert(lum)
                data = bytes(lum.tobytes())
            else:
                data = bytes(alpha.tobytes())
        else:
            lum = img.convert("L")
            corners = [
                lum.getpixel((0, 0)),
                lum.getpixel((w - 1, 0)),
                lum.getpixel((0, h - 1)),
                lum.getpixel((w - 1, h - 1)),
            ]
            if sum(corners) / 4 > 127:
                lum = ImageOps.invert(lum)
            data = bytes(lum.tobytes())

        return data, w, h, "alpha_8bit"

    elif fmt in ("alpha_1bit", "alpha1", "1bit"):
        # Extração de canal alfa e bit-packing (MSB first, linhas alinhadas a byte)
        if img.mode in ("RGBA", "LA"):
            im_rgba = img.convert("RGBA")
            alpha = im_rgba.getchannel("A")
            extrema = alpha.getextrema()
            if extrema == (255, 255):
                lum = im_rgba.convert("L")
                corners = [
                    lum.getpixel((0, 0)),
                    lum.getpixel((w - 1, 0)),
                    lum.getpixel((0, h - 1)),
                    lum.getpixel((w - 1, h - 1)),
                ]
                if sum(corners) / 4 > 127:
                    lum = ImageOps.invert(lum)
                alpha_bytes = lum.tobytes()
            else:
                alpha_bytes = alpha.tobytes()
        else:
            lum = img.convert("L")
            corners = [
                lum.getpixel((0, 0)),
                lum.getpixel((w - 1, 0)),
                lum.getpixel((0, h - 1)),
                lum.getpixel((w - 1, h - 1)),
            ]
            if sum(corners) / 4 > 127:
                lum = ImageOps.invert(lum)
            alpha_bytes = lum.tobytes()

        row_bytes = (w + 7) // 8
        out = bytearray(row_bytes * h)
        for r in range(h):
            r_offset = r * w
            out_offset = r * row_bytes
            for c in range(w):
                if alpha_bytes[r_offset + c] > threshold:
                    out[out_offset + (c >> 3)] |= 1 << (7 - (c & 7))

        return bytes(out), w, h, "alpha_1bit"

    elif fmt in ("true_color", "rgb565", "rgb"):
        # RGB565 Little-Endian (2 bytes por pixel)
        im_rgb = img.convert("RGB")
        raw = im_rgb.tobytes()
        out = bytearray(w * h * 2)
        idx = 0
        for i in range(0, len(raw), 3):
            r, g, b = raw[i], raw[i + 1], raw[i + 2]
            c16 = ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)
            out[idx] = c16 & 0xFF
            out[idx + 1] = (c16 >> 8) & 0xFF
            idx += 2

        return bytes(out), w, h, "true_color"

    elif fmt in ("true_color_alpha", "rgba", "rgb565a8", "rgba5658"):
        # RGB565 Little-Endian + 8-bit Alpha (3 bytes por pixel)
        im_rgba = img.convert("RGBA")
        raw = im_rgba.tobytes()
        out = bytearray(w * h * 3)
        idx = 0
        for i in range(0, len(raw), 4):
            r, g, b, a = raw[i], raw[i + 1], raw[i + 2], raw[i + 3]
            c16 = ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)
            out[idx] = c16 & 0xFF
            out[idx + 1] = (c16 >> 8) & 0xFF
            out[idx + 2] = a
            idx += 3

        return bytes(out), w, h, "true_color_alpha"

    else:
        raise ValueError(f"Formato de imagem LVGL não suportado: '{format_type}'")


def find_icon_file(
    file_or_name: str,
    layout_dir: Optional[str] = None,
    search_dirs: Optional[List[str]] = None,
) -> Optional[str]:
    """
    Busca um arquivo de imagem estritamente pelo caminho direto relativo ao layout.yml (layout_dir).
    """
    if not file_or_name:
        return None

    # Se search_dirs foi passado e layout_dir não, assume search_dirs[0] como layout_dir
    if not layout_dir and search_dirs and len(search_dirs) > 0:
        layout_dir = search_dirs[0]

    # 1. Caminho direto relativo ao layout.yml (layout_dir)
    if layout_dir:
        candidate = os.path.normpath(os.path.join(layout_dir, file_or_name))
        if os.path.isfile(candidate):
            return os.path.abspath(candidate)

    # 2. Caminho absoluto direto (se já fornecido completo)
    if os.path.isabs(file_or_name) and os.path.isfile(file_or_name):
        return os.path.abspath(file_or_name)

    return None


def process_layout_icons(
    layout_dict: Dict[str, Any],
    layout_dir: Optional[str] = None,
    search_dirs: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Percorre o dicionário de layout e converte widgets do tipo 'image' que apontam para
    arquivos de imagem em buffers binários nativos do LVGL. Os caminhos de imagem são
    resolvidos estritamente como caminho direto relativo ao layout_dir (pasta do layout.yml).
    """
    if not isinstance(layout_dict, dict):
        return layout_dict

    widgets = layout_dict.get("widgets", [])
    if not isinstance(widgets, list):
        return layout_dict

    # Se search_dirs foi fornecido e layout_dir não, assume o primeiro diretório como layout_dir
    if not layout_dir and search_dirs and len(search_dirs) > 0:
        layout_dir = search_dirs[0]

    top_icons = layout_dict.get("icons", {})

    for w in widgets:
        if not isinstance(w, dict):
            continue

        w_type = str(w.get("type", "")).lower()
        if w_type != "image":
            continue

        # Verifica se já possui dados binários pré-processados
        if "data" in w and isinstance(w["data"], bytes):
            continue

        # Identifica origem da imagem: 'file', 'image' ou 'src'
        target_file = w.get("file") or w.get("image")
        src_name = w.get("src")

        if not target_file and src_name and isinstance(src_name, str):
            # Se src_name está mapeado no dicionário top_icons
            if isinstance(top_icons, dict) and src_name in top_icons:
                target_file = top_icons[src_name]
            else:
                target_file = src_name

        if not target_file:
            continue

        resolved_path = find_icon_file(str(target_file), layout_dir=layout_dir)
        if not resolved_path:
            logger.warning(
                "Dynamic image file not found: '%s' (relative to layout dir: '%s', widget id: %s)",
                target_file,
                layout_dir,
                w.get("id"),
            )
            continue

        try:
            target_w = w.get("w") or w.get("width")
            target_h = w.get("h") or w.get("height")
            fmt = w.get("format", "auto")
            has_color = bool(w.get("color"))

            bin_data, width, height, used_fmt = convert_image_to_lvgl(
                resolved_path,
                target_w=target_w,
                target_h=target_h,
                format_type=fmt,
                has_color_tint=has_color,
            )

            w["data"] = bin_data
            w["w"] = width
            w["h"] = height
            w["cf"] = used_fmt

            logger.info(
                "Converted dynamic icon '%s' -> %dx%d px (%s, %d bytes) for widget '%s'",
                os.path.basename(resolved_path),
                width,
                height,
                used_fmt,
                len(bin_data),
                w.get("id", "unnamed"),
            )
        except Exception:
            logger.error("Failed to convert dynamic icon '%s'", resolved_path, exc_info=True)

    return layout_dict
