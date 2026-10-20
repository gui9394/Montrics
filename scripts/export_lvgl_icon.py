#!/usr/bin/env python3
"""
Montrics Icon to LVGL C Exporter
Converts 1-bit binary pixel grids into LVGL 8 ALPHA_1BIT image structures.
"""
import sys
import os

def grid_to_lvgl_c(grid, var_name, width, height):
    """
    grid: list of lists of 0 or 1, dimensions (height, width)
    LVGL ALPHA_1BIT format:
    Each row is padded to whole byte boundary (width + 7) // 8 bytes.
    MSB first: bit 7 is the leftmost pixel of that byte.
    1 = solid / visible, 0 = transparent.
    """
    row_bytes_count = (width + 7) // 8
    byte_array = []

    for r in range(height):
        row_data = grid[r]
        for b_idx in range(row_bytes_count):
            byte_val = 0
            for bit in range(8):
                px_idx = b_idx * 8 + bit
                if px_idx < width:
                    if row_data[px_idx]:
                        byte_val |= (1 << (7 - bit))
            byte_array.append(byte_val)

    # Format hex lines (12 per line)
    hex_lines = []
    for i in range(0, len(byte_array), 12):
        chunk = byte_array[i:i+12]
        hex_chunk = ", ".join(f"0x{b:02x}" for b in chunk)
        hex_lines.append("  " + hex_chunk + ",")
    hex_body = "\n".join(hex_lines)
    if hex_body.endswith(","):
        hex_body = hex_body[:-1]

    data_size = len(byte_array)

    c_source = f"""#ifdef __has_include
    #if __has_include("lvgl.h")
        #ifndef LV_LVGL_H_INCLUDE_SIMPLE
            #define LV_LVGL_H_INCLUDE_SIMPLE
        #endif
    #endif
#endif

#if defined(LV_LVGL_H_INCLUDE_SIMPLE)
    #include "lvgl.h"
#else
    #include "lvgl/lvgl.h"
#endif

#ifndef LV_ATTRIBUTE_MEM_ALIGN
#define LV_ATTRIBUTE_MEM_ALIGN
#endif

#ifndef LV_ATTRIBUTE_IMG_{var_name.upper()}
#define LV_ATTRIBUTE_IMG_{var_name.upper()}
#endif

const LV_ATTRIBUTE_MEM_ALIGN LV_ATTRIBUTE_LARGE_CONST LV_ATTRIBUTE_IMG_{var_name.upper()} uint8_t {var_name}_map[] = {{
{hex_body}
}};

const lv_img_dsc_t {var_name} = {{
  .header.cf = LV_IMG_CF_ALPHA_1BIT,
  .header.always_zero = 0,
  .header.reserved = 0,
  .header.w = {width},
  .header.h = {height},
  .data_size = {data_size},
  .data = {var_name}_map,
}};
"""
    return c_source

if __name__ == "__main__":
    print("LVGL Exporter ready.")
