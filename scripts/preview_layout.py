#!/usr/bin/env python3
"""
Montrics Display Preview Generator
Renders a faithful pixel-perfect PNG preview of Montrics YAML layouts as displayed
on the ESP32-2432S028 (CYD) running LVGL 8.

Supports:
- All widgets: label, image (with dynamic tint recoloring), chart (multi-series),
  dot/box/rect (with boolean opacity), bar (progress indicators).
- Exact coordinate and alignment anchoring (top_left, top_right, center, etc.).
- Custom dynamic TTF fonts matching layout definitions.
- Logical expressions and conditional visibility (!key, >=, <=, >, <, truthy).
- Telemetry simulation or custom JSON/YAML data input.
- High-resolution integer scaling (crisp pixel preview) and CYD device mockup bezel.
"""

import argparse
import json
import math
import os
import random
import re
import sys
from typing import Any, Dict, List, Optional, Tuple, Union

try:
    from PIL import Image, ImageDraw, ImageFont, ImageOps
except ImportError:
    print("Erro: Pillow não está instalado. Instale com: pip install Pillow")
    sys.exit(1)

try:
    import yaml
except ImportError:
    print("Erro: PyYAML não está instalado. Instale com: pip install pyyaml")
    sys.exit(1)


# Raiz do projeto
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_LAYOUT = os.path.join(ROOT_DIR, "device-layout", "default_320x240", "layout.yml")


def parse_hex_color(color_str: Optional[str], default: Tuple[int, int, int, int] = (255, 255, 255, 255)) -> Tuple[int, int, int, int]:
    """Converte strings hex (#RRGGBB, #RRGGBBAA, 0xRRGGBB) para tupla RGBA."""
    if not color_str:
        return default
    s = color_str.strip()
    if s.startswith("#"):
        s = s[1:]
    elif s.lower().startswith("0x"):
        s = s[2:]

    try:
        if len(s) == 3:
            r = int(s[0] * 2, 16)
            g = int(s[1] * 2, 16)
            b = int(s[2] * 2, 16)
            return (r, g, b, 255)
        elif len(s) == 6:
            r = int(s[0:2], 16)
            g = int(s[2:4], 16)
            b = int(s[4:6], 16)
            return (r, g, b, 255)
        elif len(s) == 8:
            r = int(s[0:2], 16)
            g = int(s[2:4], 16)
            b = int(s[4:6], 16)
            a = int(s[6:8], 16)
            return (r, g, b, a)
    except ValueError:
        pass
    return default


def resolve_key(data: Dict[str, Any], key_path: str) -> Any:
    """Resolve chave direta ou caminho aninhado com notação de ponto (<id>.<prop>)."""
    if not key_path or not isinstance(data, dict):
        return None
    if "." not in key_path:
        return data.get(key_path)

    cur: Any = data
    for segment in key_path.split("."):
        if not segment or not isinstance(cur, dict) or segment not in cur:
            return None
        cur = cur[segment]
    return cur


def evaluate_condition(cond_str: Optional[str], data: Dict[str, Any]) -> bool:
    """
    Avalia expressão condicional de visibilidade igual ao firmware Montrics:
    !key, key >= X, key <= X, key > X, key < X, key
    """
    if not cond_str:
        return True

    s = cond_str.strip()
    if not s:
        return True

    # Negação: !key
    if s.startswith("!"):
        key = s[1:].strip()
        val = resolve_key(data, key)
        if val is None:
            return True
        if isinstance(val, bool):
            return not val
        try:
            return float(val) == 0.0
        except (ValueError, TypeError):
            return not bool(val)

    # Operadores de comparação
    for op, func in [
        (">=", lambda v, t: v >= t),
        ("<=", lambda v, t: v <= t),
        (">", lambda v, t: v > t),
        ("<", lambda v, t: v < t),
        ("==", lambda v, t: v == t),
        ("!=", lambda v, t: v != t),
    ]:
        if op in s:
            parts = s.split(op, 1)
            key = parts[0].strip()
            thresh_str = parts[1].strip()
            try:
                thresh = float(thresh_str)
            except ValueError:
                thresh = 0.0

            val = resolve_key(data, key)
            if val is None:
                return True
            try:
                num_val = float(val)
                return func(num_val, thresh)
            except (ValueError, TypeError):
                return False

    # Chave simples direta (truthy)
    val = resolve_key(data, s)
    if val is None:
        return True
    if isinstance(val, bool):
        return val
    try:
        return float(val) != 0.0
    except (ValueError, TypeError):
        return bool(val)


_IDENT_PATH = r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*"
_TWO_KEY_PAREN_RE = re.compile(
    rf"^\(\s*({_IDENT_PATH})\s*([+-])\s*({_IDENT_PATH})\s*\)(.*)$"
)
_TWO_KEY_RE = re.compile(
    rf"^({_IDENT_PATH})\s*([+-])\s*({_IDENT_PATH})(.*)$"
)
_LINEAR_KEY_RE = re.compile(rf"^({_IDENT_PATH})(.*)$")
_LINEAR_OP_RE = re.compile(r"\s*([*/+-])\s*([+-]?\d+(?:\.\d+)?)")


def _parse_linear_ops(rest: str, require_op: bool = True) -> Tuple[bool, bool, float, float]:
    scale = 1.0
    offset = 0.0
    pos = 0
    parsed = False
    while pos < len(rest):
        op_m = _LINEAR_OP_RE.match(rest, pos)
        if not op_m:
            return False, False, 1.0, 0.0
        op_ch, operand = op_m.group(1), float(op_m.group(2))
        if op_ch == "*":
            scale *= operand
            offset *= operand
        elif op_ch == "/":
            if operand == 0.0:
                return False, False, 1.0, 0.0
            scale /= operand
            offset /= operand
        elif op_ch == "+":
            offset += operand
        elif op_ch == "-":
            offset -= operand
        parsed = True
        pos = op_m.end()

    if require_op and not parsed:
        return False, False, 1.0, 0.0
    return True, True, scale, offset


def parse_linear_expr(expr_str: Optional[str]) -> Tuple[str, Optional[str], int, bool, float, float]:
    """Interpreta chave simples, soma/subtração de duas chaves e/ou aritmética linear."""
    if not expr_str:
        return "", None, 1, False, 1.0, 0.0
    s = str(expr_str).strip()

    m2 = _TWO_KEY_PAREN_RE.match(s) or _TWO_KEY_RE.match(s)
    if m2:
        k1, op_ch, k2, rest = m2.group(1), m2.group(2), m2.group(3), m2.group(4).strip()
        second_sign = 1 if op_ch == "+" else -1
        ok, _, scale, offset = _parse_linear_ops(rest, require_op=False)
        if ok:
            return k1, k2, second_sign, True, scale, offset
        return s, None, 1, False, 1.0, 0.0

    m = _LINEAR_KEY_RE.match(s)
    if not m:
        return s, None, 1, False, 1.0, 0.0

    key, rest = m.group(1), m.group(2).strip()
    if not rest:
        return key, None, 1, False, 1.0, 0.0

    ok, parsed, scale, offset = _parse_linear_ops(rest, require_op=True)
    if not ok:
        return s, None, 1, False, 1.0, 0.0
    return key, None, 1, parsed, scale, offset


def evaluate_value_expr(expr_str: Optional[str], data: Dict[str, Any]) -> Any:
    """Avalia value no layout (chave direta, soma de duas chaves, lógica ou linear)."""
    if not expr_str:
        return None
    s = str(expr_str).strip()
    if s.startswith("!") or any(op in s for op in (">=", "<=", ">", "<", "==", "!=")):
        return evaluate_condition(s, data)

    key, second_key, second_sign, has_math, scale, offset = parse_linear_expr(s)
    val = resolve_key(data, key)
    if val is None or isinstance(val, bool):
        return val
    if second_key is not None:
        val2 = resolve_key(data, second_key)
        if val2 is None or isinstance(val2, bool):
            return None
        try:
            base = float(val) + second_sign * float(val2)
            return base * scale + offset
        except (ValueError, TypeError):
            return None
    if not has_math:
        return val
    try:
        return float(val) * scale + offset
    except (ValueError, TypeError):
        return val


def format_value(val: Any, fmt: Optional[str]) -> str:
    """Formata valor conforme especificações do Montrics / LVGL."""
    if val is None:
        val_str = "--"
    elif isinstance(val, bool):
        val_str = "ON" if val else "OFF"
    elif isinstance(val, float):
        if val.is_integer():
            val_str = str(int(val))
        else:
            val_str = f"{val:.1f}"
    elif isinstance(val, int):
        val_str = str(val)
    else:
        val_str = str(val)

    if not fmt:
        return val_str

    # Substituição macro {val}
    if "{val}" in fmt:
        return fmt.replace("{val}", val_str)

    # Formatação estilo printf
    try:
        if "%d" in fmt or "%i" in fmt:
            return fmt % int(val)
        elif "%f" in fmt or "%.1f" in fmt or "%.2f" in fmt:
            return fmt % float(val)
        elif "%s" in fmt:
            return fmt % val_str
    except Exception:
        pass

    return val_str


class LayoutRenderer:
    def __init__(self, layout_path: str, telemetry_data: Optional[Dict[str, Any]] = None, random_seed: int = 42):
        self.layout_path = os.path.abspath(layout_path)
        self.layout_dir = os.path.dirname(self.layout_path)
        self.random_seed = random_seed
        random.seed(random_seed)

        with open(self.layout_path, "r", encoding="utf-8") as f:
            self.layout = yaml.safe_load(f)

        # Configurações de tela
        screen_cfg = self.layout.get("screen", {})
        self.width = screen_cfg.get("width") or self.layout.get("width", 320)
        self.height = screen_cfg.get("height") or self.layout.get("height", 240)
        bg_hex = screen_cfg.get("bg_color") or self.layout.get("bg_color", "#000000")
        self.bg_color = parse_hex_color(bg_hex)

        # Telemetria
        self.data = self._build_default_telemetry()
        if telemetry_data:
            self._deep_merge(self.data, telemetry_data)

        # Carregador de fontes
        self.font_cache: Dict[str, ImageFont.FreeTypeFont] = {}
        self._load_fonts()

    @staticmethod
    def _deep_merge(target: Dict[str, Any], updates: Dict[str, Any]) -> None:
        for k, v in updates.items():
            if isinstance(v, dict) and isinstance(target.get(k), dict):
                LayoutRenderer._deep_merge(target[k], v)
            else:
                target[k] = v

    def _build_default_telemetry(self) -> Dict[str, Any]:
        """Gera dados realistas em unidades canônicas (MHz, MB, °C, KB/s) caso nenhum seja informado."""
        fps_app = 65
        ft_app = round(1000.0 / fps_app, 2)
        fps_app_min = 48
        fg_active = True
        fps_out = fps_app * 2 if fg_active else fps_app
        fps_out_min = fps_app_min * 2 if fg_active else fps_app_min
        ft_out = round(1000.0 / fps_out, 2)

        payload = {
            "type": "data",
            "cpu": {"use": 45, "clock": 4200, "temp": 62, "name": "Intel Core i5-11600K"},
            "ram": {"use": 8602, "swap": 512},
            "gpu": {
                "use": 78,
                "clock": 2350,
                "temp": 58,
                "vram_use": 4915,
                "vram_shared": 1024,
                "name": "AMD RX 6600XT",
            },
            "frame": {
                "fps_app": fps_app,
                "fps_app_min": fps_app_min,
                "ft_app": ft_app,
                "fps_out": fps_out,
                "fps_out_min": fps_out_min,
                "ft_out": ft_out,
                "fg_active": fg_active,
            },
            "net": {"down": 5120, "up": 1024},
        }
        payload["_status"] = {monitor_id: True for monitor_id in payload if monitor_id != "type"}
        return payload

    def _find_font_file(self, src: str) -> Optional[str]:
        """Procura o arquivo TTF/OTF em pastas relativas ao layout ou conhecidas do projeto/sistema."""
        candidates = [
            os.path.join(self.layout_dir, src),
            os.path.join(ROOT_DIR, src),
            os.path.join(ROOT_DIR, "device-layout", "default_320x240", src),
            os.path.join(ROOT_DIR, "device-layout", "default_240x320", src),
            os.path.join(ROOT_DIR, "device-layout", "default_320x240", "fonts", os.path.basename(src)),
            os.path.join(ROOT_DIR, "device-firmware", "ESP32-2432S028", ".pio", "libdeps", "esp32dev", "lvgl", "scripts", "built_in_font", "Montserrat-Medium.ttf"),
            "/usr/share/fonts/julietaula-montserrat-fonts/Montserrat-Medium.otf",
            "/usr/share/fonts/dejavu/DejaVuSans.ttf",
        ]
        for c in candidates:
            if os.path.isfile(c):
                return c
        return None

    def _load_fonts(self):
        """Inicializa e armazena em cache todas as fontes declaradas na seção `fonts:`."""
        fonts_decl = self.layout.get("fonts", [])
        for fentry in fonts_decl:
            fid = fentry.get("id") or fentry.get("name")
            src = fentry.get("src") or fentry.get("file")
            size = int(fentry.get("size", 16))
            if not fid or not src:
                continue

            font_path = self._find_font_file(src)
            if font_path:
                try:
                    self.font_cache[fid] = ImageFont.truetype(font_path, size=size)
                except Exception as e:
                    print(f"[Aviso] Falha ao carregar fonte '{fid}' de '{font_path}': {e}")

    def get_font(self, font_name: Optional[str], size: int = 16) -> ImageFont.FreeTypeFont:
        """Obtém fonte correspondente ou aplica fallback seguro para Roboto/Montserrat."""
        if font_name and font_name in self.font_cache:
            return self.font_cache[font_name]

        # Extrai possível tamanho do nome (ex: roboto_bold_16 -> 16, montserrat_18 -> 18)
        detected_size = size
        if font_name:
            match = re.search(r"(\d+)$", font_name)
            if match:
                detected_size = int(match.group(1))

        # Tenta achar fonte padrão adequada
        is_bold = "bold" in (font_name or "").lower()
        font_file = "roboto_bold.ttf" if is_bold else "roboto_medium.ttf"
        font_path = self._find_font_file(os.path.join("fonts", font_file))
        if font_path:
            try:
                f = ImageFont.truetype(font_path, size=detected_size)
                if font_name:
                    self.font_cache[font_name] = f
                return f
            except Exception:
                pass

        # Fallback para fonte padrão PIL
        return ImageFont.load_default()

    def _compute_anchor(
        self,
        align_str: Optional[str],
        x: int,
        y: int,
        obj_w: int,
        obj_h: int,
    ) -> Tuple[int, int]:
        """Calcula coordenadas exatas (px, py) do canto superior esquerdo com base no alinhamento LVGL."""
        align = (align_str or "top_left").lower()
        pw, ph = self.width, self.height

        if align == "top_left":
            px = x
            py = y
        elif align in ("top_mid", "top_center"):
            px = (pw - obj_w) // 2 + x
            py = y
        elif align == "top_right":
            px = pw + x - obj_w
            py = y
        elif align == "left_mid":
            px = x
            py = (ph - obj_h) // 2 + y
        elif align == "center":
            px = (pw - obj_w) // 2 + x
            py = (ph - obj_h) // 2 + y
        elif align == "right_mid":
            px = pw + x - obj_w
            py = (ph - obj_h) // 2 + y
        elif align == "bottom_left":
            px = x
            py = ph + y - obj_h
        elif align in ("bottom_mid", "bottom_center"):
            px = (pw - obj_w) // 2 + x
            py = ph + y - obj_h
        elif align == "bottom_right":
            px = pw + x - obj_w
            py = ph + y - obj_h
        else:
            px = x
            py = y
        return px, py

    def _render_label(self, img: Image.Image, w_cfg: Dict[str, Any]):
        """Renderiza widget de texto / rótulo numérico com alinhamento e formatação exatos."""
        # Valor estático ou dinâmico
        if "value" in w_cfg:
            raw_val = evaluate_value_expr(w_cfg["value"], self.data)
            text = format_value(raw_val, w_cfg.get("format"))
        else:
            text = str(w_cfg.get("text", ""))

        if not text:
            return

        font_name = w_cfg.get("font")
        font = self.get_font(font_name)
        color = parse_hex_color(w_cfg.get("color", "#FFFFFF"))

        # Métricas de texto
        text_w = int(round(font.getlength(text)))
        try:
            ascent, descent = font.getmetrics()
            line_height = ascent + descent
        except Exception:
            bbox = font.getbbox(text)
            line_height = bbox[3] - bbox[1] if bbox else 16

        explicit_w = w_cfg.get("w") or w_cfg.get("width")
        explicit_h = w_cfg.get("h") or w_cfg.get("height")
        obj_w = explicit_w if explicit_w is not None else text_w
        obj_h = explicit_h if explicit_h is not None else line_height

        x = w_cfg.get("x", 0)
        y = w_cfg.get("y", 0)
        align = w_cfg.get("align", "top_left")

        box_x, box_y = self._compute_anchor(align, x, y, obj_w, obj_h)

        # Alinhamento interno de texto se houver largura explícita
        text_align = (w_cfg.get("text_align") or "left").lower()
        if explicit_w is not None and explicit_w > text_w:
            if text_align == "right":
                text_x = box_x + explicit_w - text_w
            elif text_align == "center":
                text_x = box_x + (explicit_w - text_w) // 2
            else:
                text_x = box_x
        else:
            text_x = box_x

        text_y = box_y

        # Suporte a fundo (bg_color), borda externa (border_color) e padding
        bg_color_cfg = w_cfg.get("bg_color")
        border_color_cfg = w_cfg.get("border_color")
        border_w = int(w_cfg.get("border_width", 1))
        pad_x = int(w_cfg.get("pad_x", w_cfg.get("pad", 0)))
        pad_y = int(w_cfg.get("pad_y", w_cfg.get("pad", 0)))
        radius = int(w_cfg.get("radius", 0))

        draw = ImageDraw.Draw(img)
        if bg_color_cfg or border_color_cfg:
            rect_x0 = text_x - pad_x
            rect_y0 = text_y - pad_y
            rect_x1 = text_x + text_w + pad_x
            rect_y1 = text_y + line_height + pad_y
            bg_col = parse_hex_color(bg_color_cfg) if bg_color_cfg else None
            b_col = parse_hex_color(border_color_cfg) if border_color_cfg else None
            draw.rounded_rectangle(
                [rect_x0, rect_y0, rect_x1, rect_y1],
                radius=radius,
                fill=bg_col,
                outline=b_col,
                width=border_w
            )

        # Suporte a borda preta / contorno ao redor do texto (stroke)
        stroke_w = int(w_cfg.get("stroke_width", w_cfg.get("stroke", 0)))
        stroke_c = parse_hex_color(w_cfg.get("stroke_color", "#000000")) if stroke_w > 0 else None

        draw.text(
            (text_x, text_y),
            text,
            font=font,
            fill=color,
            stroke_width=stroke_w,
            stroke_fill=stroke_c
        )

    def _render_image(self, img: Image.Image, w_cfg: Dict[str, Any]):
        """Renderiza imagem com tingimento por máscara alfa (recolor) idêntico ao LVGL."""
        src = w_cfg.get("src")
        if not src:
            return

        # Localiza arquivo de imagem
        candidates = [
            os.path.join(self.layout_dir, src),
            os.path.join(ROOT_DIR, src),
            os.path.join(ROOT_DIR, "device-layout", "default_320x240", src),
            os.path.join(ROOT_DIR, "device-layout", "default_240x320", src),
        ]
        img_path = None
        for c in candidates:
            if os.path.isfile(c):
                img_path = c
                break

        if not img_path:
            return

        try:
            icon = Image.open(img_path)
        except Exception:
            return

        w = w_cfg.get("w") or w_cfg.get("width")
        h = w_cfg.get("h") or w_cfg.get("height")
        if w and h and (icon.width != w or icon.height != h):
            icon = icon.resize((w, h), Image.Resampling.LANCZOS)

        color_str = w_cfg.get("color")
        if color_str:
            # Tingimento idêntico ao firmware LVGL: usa máscara alfa do ícone preenchida com a cor
            tint_color = parse_hex_color(color_str)
            if icon.mode in ("RGBA", "LA"):
                alpha = icon.getchannel("A")
            else:
                alpha = ImageOps.invert(icon.convert("L"))

            tinted = Image.new("RGBA", icon.size, tint_color)
            tinted.putalpha(alpha)
            rendered_icon = tinted
        else:
            rendered_icon = icon.convert("RGBA")

        x = w_cfg.get("x", 0)
        y = w_cfg.get("y", 0)
        align = w_cfg.get("align", "top_left")
        px, py = self._compute_anchor(align, x, y, rendered_icon.width, rendered_icon.height)

        img.alpha_composite(rendered_icon, (px, py))

    def _render_dot_box(self, img: Image.Image, w_cfg: Dict[str, Any]):
        """Renderiza elementos geométricos preenchidos (dot, box, rect) com suporte a opacidade booleana."""
        w = w_cfg.get("w") or w_cfg.get("width", 6)
        h = w_cfg.get("h") or w_cfg.get("height", 6)
        x = w_cfg.get("x", 0)
        y = w_cfg.get("y", 0)
        align = w_cfg.get("align", "top_left")
        px, py = self._compute_anchor(align, x, y, w, h)

        color_str = w_cfg.get("color") or w_cfg.get("bg_color", "#FFFFFF")
        r, g, b, a = parse_hex_color(color_str)

        # Se houver vínculo de valor booleano, reduz opacidade se inativo (LV_OPA_20 = 20%)
        if "value" in w_cfg:
            val = resolve_key(self.data, w_cfg["value"])
            is_active = bool(val)
            if not is_active:
                a = int(a * 0.20)

        element_color = (r, g, b, a)

        # Renderiza em camada temporária com canal alfa
        overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d_overlay = ImageDraw.Draw(overlay)

        radius = w_cfg.get("radius")
        if radius == "circle":
            d_overlay.ellipse([0, 0, w - 1, h - 1], fill=element_color)
        elif isinstance(radius, int) and radius > 0:
            d_overlay.rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=element_color)
        else:
            d_overlay.rectangle([0, 0, w - 1, h - 1], fill=element_color)

        img.alpha_composite(overlay, (px, py))

    def _render_bar(self, img: Image.Image, w_cfg: Dict[str, Any]):
        """Renderiza barra de progresso horizontal estilo LVGL (trilha + indicador)."""
        w = w_cfg.get("w") or w_cfg.get("width", 100)
        h = w_cfg.get("h") or w_cfg.get("height", 12)
        x = w_cfg.get("x", 0)
        y = w_cfg.get("y", 0)
        align = w_cfg.get("align", "top_left")
        px, py = self._compute_anchor(align, x, y, w, h)

        b_min = float(w_cfg.get("min", 0))
        b_max = float(w_cfg.get("max", 100))
        val_expr = w_cfg.get("value")
        evaluated = evaluate_value_expr(val_expr, self.data) if val_expr else None
        raw_val = float(evaluated) if evaluated is not None else b_min
        clamped_val = max(b_min, min(b_max, raw_val))

        bg_color = parse_hex_color(w_cfg.get("bg_color", "#333333"))
        ind_color = parse_hex_color(w_cfg.get("color", "#ED1C24"))

        overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(overlay)

        # Trilha de fundo
        radius = min(h // 2, 2)
        d.rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=bg_color)

        # Indicador de progresso
        if b_max > b_min and clamped_val > b_min:
            ind_w = int(round((clamped_val - b_min) / (b_max - b_min) * w))
            if ind_w > 0:
                d.rounded_rectangle([0, 0, ind_w - 1, h - 1], radius=radius, fill=ind_color)

        img.alpha_composite(overlay, (px, py))

    def _monitor_unavailable(self, key: Optional[str]) -> bool:
        """Igual ao firmware: `_status.<monitor>` falso vira ponto NONE e a série sai da curva."""
        status = self.data.get("_status")
        if not isinstance(status, dict) or not key:
            return False
        flag = status.get(str(key).split(".", 1)[0])
        return flag is False

    def _generate_series_curve(self, key: str, base_val: float, points_cnt: int) -> List[float]:
        """Gera histórico realista de pontos para gráficos quando apenas valor instantâneo está disponível."""
        # Se os dados contiverem uma lista direta de histórico, utiliza-a
        data_entry = resolve_key(self.data, key)
        if isinstance(data_entry, list) and len(data_entry) > 0:
            if len(data_entry) >= points_cnt:
                return [float(v) for v in data_entry[-points_cnt:]]
            else:
                pts = [float(v) for v in data_entry]
                while len(pts) < points_cnt:
                    pts.insert(0, pts[0])
                return pts

        # Simulação sintética orgânica que converge suavemente até o valor atual
        pts = []
        freq1 = 0.25 + (hash(key) % 10) * 0.03
        freq2 = 0.5 + (hash(key) % 7) * 0.05
        phase = (hash(key) % 100) * 0.1
        amp = max(2.0, base_val * 0.08)

        for i in range(points_cnt):
            t = (i - points_cnt + 1)
            wave = math.sin(t * freq1 + phase) * amp + math.cos(t * freq2) * (amp * 0.5)
            noise = (random.random() - 0.5) * (amp * 0.3)
            val = base_val + wave + noise
            if key in ("cpu_use", "gpu_use", "cpu.use", "gpu.use") or key.endswith(".use") or "percent" in key:
                val = max(0.0, min(100.0, val))
            elif val < 0:
                val = 0.0
            pts.append(round(val, 1))

        # O último ponto é exatamente o valor instantâneo atual
        pts[-1] = base_val
        return pts

    @staticmethod
    def _compute_auto_scale(
        obs_min: float,
        obs_max: float,
        has_y_min: bool,
        cfg_y_min: float,
        has_y_max: bool,
        cfg_y_max: float,
    ) -> Tuple[float, float]:
        target_min = cfg_y_min if has_y_min else obs_min
        target_max = max(obs_max, cfg_y_max) if has_y_max else obs_max
        raw_span = target_max - target_min
        if raw_span <= 1e-4:
            if has_y_min:
                return target_min, target_min + 1.0
            return target_min - 1.0, target_max + 1.0

        mag = 10.0 ** math.floor(math.log10(raw_span))
        norm = raw_span / mag
        if norm <= 1.5:
            step = 0.2 * mag
        elif norm <= 3.0:
            step = 0.5 * mag
        elif norm <= 7.0:
            step = 1.0 * mag
        else:
            step = 2.0 * mag

        pad = raw_span * 0.05
        out_min = cfg_y_min if has_y_min else (math.floor((target_min - pad) / step) * step)
        out_max = math.ceil((target_max + pad) / step) * step
        if has_y_max and out_max < cfg_y_max:
            out_max = cfg_y_max
        if out_max <= out_min:
            out_max = out_min + step
        return out_min, out_max

    def _render_chart(self, img: Image.Image, w_cfg: Dict[str, Any], is_multi: bool = False):
        """Renderiza gráfico temporal chart (escala única) ou chart_multi (escala por série) idêntico ao LVGL."""
        cw = w_cfg.get("w") or w_cfg.get("width", 212)
        ch = w_cfg.get("h") or w_cfg.get("height", 94)
        x = w_cfg.get("x", 0)
        y = w_cfg.get("y", 0)
        align = w_cfg.get("align", "top_left")
        chart_x, chart_y = self._compute_anchor(align, x, y, cw, ch)

        pts_cnt = int(w_cfg.get("points", 30))

        series_list = w_cfg.get("series", [])
        if not series_list:
            return

        # Coleta séries ativas (respeitando condition de cada série)
        active_series = []
        for s in series_list:
            s_cond = s.get("condition")
            if s_cond and not evaluate_condition(s_cond, self.data):
                continue

            val_expr = s.get("value")
            if not val_expr:
                continue

            key, second_key, second_sign, has_math, scale, offset = parse_linear_expr(val_expr)
            if self._monitor_unavailable(key):
                continue
            raw_val = resolve_key(self.data, key)
            if isinstance(raw_val, list) and raw_val:
                raw_val2 = resolve_key(self.data, second_key) if second_key is not None else None
                if second_key is not None and isinstance(raw_val2, list):
                    seq1 = raw_val[-pts_cnt:] if len(raw_val) >= pts_cnt else ([raw_val[0]] * (pts_cnt - len(raw_val)) + raw_val)
                    seq2 = raw_val2[-pts_cnt:] if len(raw_val2) >= pts_cnt else ([raw_val2[0]] * (pts_cnt - len(raw_val2)) + raw_val2)
                    curve_points = [
                        (float(v1) + second_sign * float(v2)) * scale + offset
                        for v1, v2 in zip(seq1, seq2)
                    ]
                else:
                    curve_points = [
                        (float(v) * scale + offset) if has_math else float(v)
                        for v in (raw_val[-pts_cnt:] if len(raw_val) >= pts_cnt else ([raw_val[0]] * (pts_cnt - len(raw_val)) + raw_val))
                    ]
            else:
                try:
                    base_val = float(evaluate_value_expr(val_expr, self.data) or 0.0)
                except (ValueError, TypeError):
                    base_val = 0.0
                curve_points = self._generate_series_curve(key or val_expr, base_val, pts_cnt)

            color = parse_hex_color(s.get("color", "#00E676"))
            s_has_min = s.get("y_min") is not None
            s_has_max = s.get("y_max") is not None
            s_min = float(s["y_min"]) if s_has_min else 0.0
            s_max = float(s["y_max"]) if s_has_max else 100.0
            s_auto = bool(s["auto_scale"]) if "auto_scale" in s else (not s_has_max)

            active_series.append({
                "key": val_expr,
                "color": color,
                "points": curve_points,
                "has_y_min": s_has_min,
                "has_y_max": s_has_max,
                "cfg_y_min": s_min,
                "cfg_y_max": s_max,
                "auto_scale": s_auto,
            })

        if not active_series:
            return

        if not is_multi:
            w_has_min = w_cfg.get("y_min") is not None
            w_has_max = w_cfg.get("y_max") is not None
            w_min = float(w_cfg["y_min"]) if w_has_min else 0.0
            w_max = float(w_cfg["y_max"]) if w_has_max else 100.0
            w_auto = bool(w_cfg["auto_scale"]) if "auto_scale" in w_cfg else (not w_has_max)

            if w_auto:
                all_vals = [p for s in active_series for p in s["points"]]
                shared_min, shared_max = self._compute_auto_scale(
                    min(all_vals), max(all_vals), w_has_min, w_min, w_has_max, w_max
                )
            else:
                shared_min, shared_max = w_min, (w_max if w_max > w_min else w_min + 1.0)

        # Desenha as séries de linhas normalizando em [0..1000] como no LVGL
        overlay = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        d = ImageDraw.Draw(overlay)

        for s in active_series:
            pts = s["points"]
            if is_multi:
                if s["auto_scale"]:
                    y_min, y_max = self._compute_auto_scale(
                        min(pts), max(pts), s["has_y_min"], s["cfg_y_min"], s["has_y_max"], s["cfg_y_max"]
                    )
                else:
                    y_min = s["cfg_y_min"]
                    y_max = s["cfg_y_max"] if s["cfg_y_max"] > y_min else y_min + 1.0
            else:
                y_min, y_max = shared_min, shared_max

            coords = []
            span = y_max - y_min
            pad_x = 1 if cw >= 4 else 0
            pad_y_top = 1 if ch >= 4 else 0
            pad_y_bottom = 2 if ch >= 4 else 0
            draw_w = max(1, (cw - 1) - 2 * pad_x)
            draw_h = max(1, (ch - 1) - pad_y_top - pad_y_bottom)
            for i, val in enumerate(pts):
                px = pad_x + int(round(draw_w * i / max(1, pts_cnt - 1)))
                clamped = max(y_min, min(y_max, val))
                ratio = (clamped - y_min) / span if span > 1e-6 else 0.0
                norm_val = round(ratio * 1000.0)
                py = pad_y_top + int(round(draw_h * (1.0 - (norm_val / 1000.0))))
                coords.append((px, py))

            # Conecta pontos com linha contínua de 2px
            if len(coords) >= 2:
                d.line(coords, fill=s["color"], width=2)

        img.alpha_composite(overlay, (chart_x, chart_y))

    def render(self) -> Image.Image:
        """Processa a lista de widgets e produz a imagem RGBA na resolução nativa."""
        screen = Image.new("RGBA", (self.width, self.height), self.bg_color)

        widgets = self.layout.get("widgets", [])
        for w in widgets:
            # Avalia visibilidade condicional
            cond = w.get("condition")
            if cond and not evaluate_condition(cond, self.data):
                continue

            w_type = (w.get("type") or "label").lower()
            if w_type == "label":
                self._render_label(screen, w)
            elif w_type == "image":
                self._render_image(screen, w)
            elif w_type in ("dot", "box", "rect"):
                self._render_dot_box(screen, w)
            elif w_type == "bar":
                self._render_bar(screen, w)
            elif w_type == "chart":
                self._render_chart(screen, w, is_multi=False)
            elif w_type == "chart_multi":
                self._render_chart(screen, w, is_multi=True)

        return screen


def render_cyd_bezel(display_img: Image.Image) -> Image.Image:
    """
    Renderiza um mockup do display ESP32-2432S028 ('Cheap Yellow Display')
    com moldura da tela, placa PCB, conector micro-USB, slot microSD e pinos.
    """
    dw, dh = display_img.size
    pad_h = 36
    pad_v = 40
    board_w = dw + pad_h * 2
    board_h = dh + pad_v * 2

    # PCB industrial elegante
    board = Image.new("RGBA", (board_w, board_h), (25, 25, 27, 255))
    d = ImageDraw.Draw(board)

    # 1. Base do PCB (Cantos arredondados e borda chanfrada)
    pcb_color = (32, 34, 38, 255)
    pcb_edge = (55, 58, 65, 255)
    d.rounded_rectangle([4, 4, board_w - 5, board_h - 5], radius=10, fill=pcb_color, outline=pcb_edge, width=2)

    # 2. Furos de fixação nos 4 cantos com anel dourado de terra
    for cx, cy in [(14, 14), (board_w - 14, 14), (14, board_h - 14), (board_w - 14, board_h - 14)]:
        d.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], fill=(20, 20, 22, 255), outline=(190, 165, 80, 255), width=2)

    # 3. Barramento de pinos nas bordas superior e inferior (headers metálicos)
    pin_color = (210, 175, 80, 255)
    hole_color = (15, 15, 15, 255)
    for px in range(pad_h + 10, board_w - pad_h - 10, 14):
        # Header superior
        d.rectangle([px, 9, px + 5, 16], fill=pin_color)
        d.rectangle([px + 1, 10, px + 4, 15], fill=hole_color)
        # Header inferior
        d.rectangle([px, board_h - 17, px + 5, board_h - 10], fill=pin_color)
        d.rectangle([px + 1, board_h - 16, px + 4, board_h - 11], fill=hole_color)

    # 4. Moldura externa do display LCD (Bezel cinza escuro metálico)
    bezel_pad = 6
    bx1 = pad_h - bezel_pad
    by1 = pad_v - bezel_pad
    bx2 = pad_h + dw + bezel_pad
    by2 = pad_v + dh + bezel_pad
    d.rounded_rectangle([bx1, by1, bx2, by2], radius=4, fill=(16, 17, 19, 255), outline=(60, 63, 70, 255), width=2)

    # Inset interno fino da moldura
    d.rectangle([pad_h - 2, pad_v - 2, pad_h + dw + 1, pad_v + dh + 1], outline=(10, 10, 10, 255), width=2)

    # 5. Insere a tela renderizada
    board.alpha_composite(display_img, (pad_h, pad_v))

    # 6. Gravação da marca 'MONTRICS ESP32-2432S028' no silkscreen do PCB
    try:
        font_silk = ImageFont.truetype("/usr/share/fonts/dejavu/DejaVuSans.ttf", 8)
    except Exception:
        font_silk = ImageFont.load_default()

    brand_text = "MONTRICS ESP32-2432S028"
    bw = int(round(font_silk.getlength(brand_text)))
    d.text(((board_w - bw) // 2, by2 + 5), brand_text, font=font_silk, fill=(160, 165, 175, 200))

    return board


def main():
    parser = argparse.ArgumentParser(
        description="Montrics Display Preview Generator - Gera um PNG fiel ao exibido no display.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--layout", "-l",
        default=DEFAULT_LAYOUT,
        help="Caminho do arquivo layout.yml a ser visualizado.",
    )
    parser.add_argument(
        "--output", "-o",
        default=None,
        help="Caminho de saída da imagem PNG (padrão: preview_<nome_layout>.png).",
    )
    parser.add_argument(
        "--data", "-d",
        default=None,
        help="Arquivo JSON ou YAML opcional com dados de telemetria.",
    )
    parser.add_argument(
        "--scale", "-s",
        type=int,
        default=1,
        help="Fator de escala da imagem (ex: 2 para 640x480, 3 para 960x720).",
    )
    parser.add_argument(
        "--device", "--bezel", "--cyd",
        action="store_true",
        help="Renderiza a prévia dentro da moldura física do display ESP32-2432S028 (CYD).",
    )
    parser.add_argument(
        "--smooth",
        action="store_true",
        help="Aplica anti-aliasing (Lanczos) ao ampliar em vez de Nearest Neighbor (pixel-perfect).",
    )
    parser.add_argument(
        "--fg",
        dest="fg_active",
        action="store_const",
        const=True,
        default=None,
        help="Força ativação do Frame Generation (fg_active = True).",
    )
    parser.add_argument(
        "--no-fg",
        dest="fg_active",
        action="store_const",
        const=False,
        help="Força desativação do Frame Generation (fg_active = False).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Semente aleatória para consistência das curvas de gráfico.",
    )

    args = parser.parse_args()

    # 1. Carrega layout
    if not os.path.isfile(args.layout):
        print(f"Erro: Arquivo de layout não encontrado: '{args.layout}'")
        sys.exit(1)

    # 2. Carrega dados de telemetria
    telemetry = {}
    if args.data:
        if not os.path.isfile(args.data):
            print(f"Erro: Arquivo de telemetria não encontrado: '{args.data}'")
            sys.exit(1)
        with open(args.data, "r", encoding="utf-8") as f:
            if args.data.endswith(".json"):
                telemetry = json.load(f)
            else:
                telemetry = yaml.safe_load(f)

    if args.fg_active is not None:
        telemetry.setdefault("frame", {})["fg_active"] = args.fg_active

    # 3. Renderiza o layout
    renderer = LayoutRenderer(args.layout, telemetry_data=telemetry, random_seed=args.seed)
    screen_img = renderer.render()

    if args.output:
        out_path = args.output
    else:
        default_name = "preview_nofg.png" if args.fg_active is False else "preview.png"
        out_path = os.path.join(renderer.layout_dir, default_name)

    # 4. Adiciona moldura do hardware se solicitado
    final_img = screen_img
    if args.device:
        final_img = render_cyd_bezel(final_img)

    # 5. Escala se solicitado
    if args.scale > 1:
        resample = Image.Resampling.LANCZOS if args.smooth else Image.Resampling.NEAREST
        new_size = (final_img.width * args.scale, final_img.height * args.scale)
        final_img = final_img.resize(new_size, resample=resample)

    # 6. Salva o PNG
    final_img.save(out_path, format="PNG")
    print(f"Prévia gerada com sucesso: {os.path.abspath(out_path)}")
    print(f"  • Resolução da tela: {renderer.width}x{renderer.height} px")
    print(f"  • Resolução da imagem: {final_img.width}x{final_img.height} px (escala: {args.scale}x)")
    print(f"  • Frame Generation (frame.fg_active): {resolve_key(renderer.data, 'frame.fg_active')}")
    print(f"  • Moldura física: {'Ativada' if args.device else 'Desativada'}")


if __name__ == "__main__":
    main()
