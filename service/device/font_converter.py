"""
Montrics Dynamic Font Converter for LVGL
Converts TrueType and OpenType fonts (.ttf, .otf) into LVGL 8 native binary font buffers:
- Computes typography metrics (line_height, base_line)
- Renders glyph bounding boxes and alpha masks (1-bit, 2-bit, 4-bit, or 8-bit)
- Generates a packed binary glyph descriptor table (DynamicGlyphDsc) and contiguous bitmap buffer
"""
import logging
import os
import struct
from typing import Any, Dict, List, Optional, Sequence, Union

try:
    from PIL import ImageFont
except ImportError:
    ImageFont = None

logger = logging.getLogger(__name__)

# Formato de empacotamento da struct DynamicGlyphDsc (14 bytes, little-endian):
# uint32 unicode, uint16 adv_w, uint8 box_w, uint8 box_h, int8 ofs_x, int8 ofs_y, uint32 bmp_idx
GLYPH_DSC_STRUCT_FMT = "<IHBBbbI"
GLYPH_DSC_STRUCT_SIZE = struct.calcsize(GLYPH_DSC_STRUCT_FMT)

DEFAULT_EXTRA_SYMBOLS = "°•↓↑±µ"
DEFAULT_CHARSET = "".join(chr(i) for i in range(32, 127)) + DEFAULT_EXTRA_SYMBOLS


def _pack_bpp1(mask_bytes: Sequence[int]) -> bytes:
    """Empacota lista de valores 0-255 em 1 bit por pixel (MSB first)."""
    bits = [1 if b > 127 else 0 for b in mask_bytes]
    out = bytearray((len(bits) + 7) // 8)
    for i, bit in enumerate(bits):
        if bit:
            out[i // 8] |= (1 << (7 - (i % 8)))
    return bytes(out)


def _pack_bpp2(mask_bytes: Sequence[int]) -> bytes:
    """Empacota lista de valores 0-255 em 2 bits por pixel (0-3)."""
    vals = [b >> 6 for b in mask_bytes]
    out = bytearray((len(vals) + 3) // 4)
    for i, val in enumerate(vals):
        shift = 6 - (2 * (i % 4))
        out[i // 4] |= ((val & 0x03) << shift)
    return bytes(out)


def _pack_bpp4(mask_bytes: Sequence[int]) -> bytes:
    """Empacota lista de valores 0-255 em 4 bits por pixel (0-15, high nibble first)."""
    vals = [b >> 4 for b in mask_bytes]
    out = bytearray((len(vals) + 1) // 2)
    for i, val in enumerate(vals):
        if i % 2 == 0:
            out[i // 2] |= ((val & 0x0F) << 4)
        else:
            out[i // 2] |= (val & 0x0F)
    return bytes(out)


def convert_font_to_lvgl(
    font_input: Union[str, os.PathLike, Any],
    size: int = 16,
    bpp: int = 4,
    charset: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Rasteriza uma fonte TTF/OTF para estrutura binária do LVGL 8.

    :param font_input: Caminho do arquivo .ttf/.otf ou instância PIL.ImageFont
    :param size: Altura em pixels desejada
    :param bpp: Bits por pixel (1, 2, 4 ou 8)
    :param charset: String de caracteres ou preset ("ascii", "numeric", None para padrão)
    :return: Dicionário com metadados, tabela de descritores binária e buffer de bitmaps
    """
    if ImageFont is None:
        raise RuntimeError("Biblioteca Pillow (PIL) não está instalada.")

    if isinstance(font_input, (str, os.PathLike)):
        font = ImageFont.truetype(str(font_input), size=size)
    else:
        font = font_input

    # 1. Determina métricas da fonte
    try:
        ascent, descent = font.getmetrics()
    except Exception:
        ascent, descent = int(size * 0.8), int(size * 0.2)

    line_height = max(1, ascent + descent)
    base_line = max(0, descent)

    # 2. Determina caracteres
    if charset is None or charset == "default":
        char_set = set(DEFAULT_CHARSET)
    elif charset.lower() == "ascii":
        char_set = set(chr(i) for i in range(32, 127))
    elif charset.lower() == "numeric":
        char_set = set("0123456789.:, -+%°")
    else:
        char_set = set(charset)

    # Garante que espaço sempre exista
    char_set.add(" ")

    # Ordena estritamente por codepoint unicode para permitir busca binária no ESP32
    sorted_chars = sorted(char_set, key=ord)

    dsc_bytes = bytearray()
    bmp_bytes = bytearray()

    valid_glyph_count = 0

    for ch in sorted_chars:
        cp = ord(ch)
        adv_w = int(round(font.getlength(ch)))

        bbox = font.getbbox(ch)
        if bbox is None:
            box_w, box_h, ofs_x, ofs_y, bmp_idx = 0, 0, 0, 0, 0
        else:
            left, top, right, bottom = bbox
            box_w = max(0, right - left)
            box_h = max(0, bottom - top)
            ofs_x = left
            ofs_y = ascent - bottom
            bmp_idx = len(bmp_bytes)

            if box_w > 0 and box_h > 0:
                mask = font.getmask(ch, mode="L")
                mask_data = bytes(mask)

                if bpp == 1:
                    packed_bmp = _pack_bpp1(mask_data)
                elif bpp == 2:
                    packed_bmp = _pack_bpp2(mask_data)
                elif bpp == 4:
                    packed_bmp = _pack_bpp4(mask_data)
                elif bpp == 8:
                    packed_bmp = mask_data
                else:
                    raise ValueError(f"bpp não suportado: {bpp} (use 1, 2, 4 ou 8)")

                bmp_bytes.extend(packed_bmp)
            else:
                box_w = 0
                box_h = 0
                bmp_idx = 0

        # Empacota entrada do descritor (14 bytes)
        dsc_entry = struct.pack(
            GLYPH_DSC_STRUCT_FMT,
            cp,
            adv_w,
            min(255, box_w),
            min(255, box_h),
            max(-128, min(127, ofs_x)),
            max(-128, min(127, ofs_y)),
            bmp_idx,
        )
        dsc_bytes.extend(dsc_entry)
        valid_glyph_count += 1

    return {
        "line_height": line_height,
        "base_line": base_line,
        "bpp": bpp,
        "glyph_count": valid_glyph_count,
        "dsc_data": bytes(dsc_bytes),
        "bitmap_data": bytes(bmp_bytes),
    }


def find_font_file(
    file_or_name: str,
    layout_dir: Optional[str] = None,
    search_dirs: Optional[List[str]] = None,
) -> Optional[str]:
    """Busca o arquivo de fonte TTF/OTF relativo ao layout_dir ou caminhos diretos."""
    if not file_or_name:
        return None

    if not layout_dir and search_dirs and len(search_dirs) > 0:
        layout_dir = search_dirs[0]

    # 1. Caminho direto relativo ao layout.yml (layout_dir)
    if layout_dir:
        candidate = os.path.normpath(os.path.join(layout_dir, file_or_name))
        if os.path.isfile(candidate):
            return os.path.abspath(candidate)

    # 2. Caminho absoluto direto
    if os.path.isabs(file_or_name) and os.path.isfile(file_or_name):
        return os.path.abspath(file_or_name)

    # 3. Caminho relativo ao diretório atual
    if os.path.isfile(file_or_name):
        return os.path.abspath(file_or_name)

    return None


def process_layout_fonts(
    layout_dict: Dict[str, Any],
    layout_dir: Optional[str] = None,
    search_dirs: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Percorre a lista 'fonts' de um layout e converte arquivos TTF/OTF
    em tabelas binárias e buffers de bitmaps nativos para envio via MessagePack.
    """
    if not isinstance(layout_dict, dict):
        return layout_dict

    fonts_list = layout_dict.get("fonts", [])
    if not isinstance(fonts_list, list) or len(fonts_list) == 0:
        return layout_dict

    if not layout_dir and search_dirs and len(search_dirs) > 0:
        layout_dir = search_dirs[0]

    for f_item in fonts_list:
        if not isinstance(f_item, dict):
            continue

        # Já processado?
        if "dsc" in f_item and isinstance(f_item["dsc"], bytes):
            continue

        font_id = f_item.get("id") or f_item.get("name")
        src_file = f_item.get("src") or f_item.get("file")

        if not src_file:
            logger.warning("Dynamic font entry missing 'src'/'file': %s", f_item)
            continue

        resolved_path = find_font_file(str(src_file), layout_dir=layout_dir)
        if not resolved_path:
            logger.warning(
                "Dynamic font file not found: '%s' (relative to layout dir: '%s', id: %s)",
                src_file,
                layout_dir,
                font_id,
            )
            continue

        try:
            size = int(f_item.get("size", 16))
            bpp = int(f_item.get("bpp", 4))
            charset = f_item.get("charset")

            font_data = convert_font_to_lvgl(
                resolved_path,
                size=size,
                bpp=bpp,
                charset=charset,
            )

            f_item["id"] = font_id or os.path.splitext(os.path.basename(resolved_path))[0]
            f_item["line_height"] = font_data["line_height"]
            f_item["base_line"] = font_data["base_line"]
            f_item["bpp"] = font_data["bpp"]
            f_item["count"] = font_data["glyph_count"]
            f_item["dsc"] = font_data["dsc_data"]
            f_item["bitmaps"] = font_data["bitmap_data"]

            logger.info(
                "Converted dynamic font '%s' -> ID '%s', size=%d, bpp=%d (%d glyphs, dsc=%d B, bmp=%d B)",
                os.path.basename(resolved_path),
                f_item["id"],
                size,
                bpp,
                font_data["glyph_count"],
                len(font_data["dsc_data"]),
                len(font_data["bitmap_data"]),
            )
        except Exception:
            logger.error("Failed to convert dynamic font '%s'", resolved_path, exc_info=True)

    # Validação e proteção contra o uso de fontes da tela inicial nos widgets
    blocked_splash_fonts = {
        "montserrat_10", "montserrat_20", "montserrat_12", "montserrat_14",
        "montserrat_16", "montserrat_18", "montserrat_24", "montserrat_28",
        "montserrat_32", "unscii_8", "unscii_16"
    }

    first_dynamic_font_id = None
    if fonts_list and isinstance(fonts_list[0], dict):
        first_dynamic_font_id = fonts_list[0].get("id") or fonts_list[0].get("name")

    for w in layout_dict.get("widgets", []):
        if not isinstance(w, dict) or "font" not in w:
            continue
        font_ref = str(w["font"]).lower().strip()
        if font_ref in blocked_splash_fonts or font_ref.startswith("montserrat_") or font_ref.startswith("unscii_"):
            logger.warning(
                "Widget '%s' tentou usar a fonte '%s'. Fontes compiladas da tela inicial não são permitidas em layouts! "
                "Substituindo pela fonte dinâmica '%s'.",
                w.get("id", "unnamed"),
                w["font"],
                first_dynamic_font_id or "default",
            )
            if first_dynamic_font_id:
                w["font"] = first_dynamic_font_id

    return layout_dict
