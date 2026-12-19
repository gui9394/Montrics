#!/usr/bin/env python3
import os
import re

ICONS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "device-firmware",
    "ESP32-2432S028",
    "src",
    "icons",
)

def resize_icon(name, map_name):
    filepath = os.path.join(ICONS_DIR, f"{name}.c")
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    # Find the byte array content
    array_match = re.search(r"uint8_t\s+" + map_name + r"_map\[\]\s*=\s*\{([^}]+)\};", content)
    if not array_match:
        print(f"Could not find array in {filepath}")
        return

    array_text = array_match.group(1)
    # Parse hex bytes
    bytes_list = []
    for val in re.split(r",\s*", array_text.strip()):
        val = val.strip()
        if val.startswith("0x") or val.startswith("0X"):
            bytes_list.append(int(val, 16))
        elif val:
            bytes_list.append(int(val))

    if len(bytes_list) != 60:
        print(f"Unexpected array size {len(bytes_list)} in {name}.c (expected 60)")
        return

    # Reconstruct 20x20 grid
    grid = []
    for r in range(20):
        row_bytes = bytes_list[r*3 : (r+1)*3]
        bits = f"{row_bytes[0]:08b}{row_bytes[1]:08b}{row_bytes[2]:08b}"
        grid.append([int(b) for b in bits[:20]])

    # Resize 20x20 to 22x22 using nearest neighbor
    new_grid = []
    for r in range(22):
        src_r = min(19, int(r * 20 / 22))
        new_row = []
        for c in range(22):
            src_c = min(19, int(c * 20 / 22))
            new_row.append(grid[src_r][src_c])
        new_grid.append(new_row)

    # Convert 22x22 grid to 66 bytes (22 bits per row padded with 2 bits to 24 bits / 3 bytes)
    new_bytes = []
    for r in range(22):
        row = new_grid[r]
        bits_str = "".join(str(b) for b in row) + "00"
        new_bytes.append(int(bits_str[0:8], 2))
        new_bytes.append(int(bits_str[8:16], 2))
        new_bytes.append(int(bits_str[16:24], 2))

    # Format the new array text
    new_array_lines = []
    for i in range(0, len(new_bytes), 12):
        chunk = new_bytes[i:i+12]
        hex_chunk = ", ".join(f"0x{b:02x}" for b in chunk)
        new_array_lines.append("  " + hex_chunk + ",")
    new_array_text = "\n".join(new_array_lines)
    # Remove trailing comma from the last line
    if new_array_text.endswith(","):
        new_array_text = new_array_text[:-1]

    # Replace the old array map
    old_array_decl = array_match.group(0)
    new_array_decl = f"uint8_t {map_name}_map[] = {{\n{new_array_text}\n}};"
    new_content = content.replace(old_array_decl, new_array_decl)

    # Replace the metadata structure w, h, data_size
    new_content = re.sub(r"\.header\.w\s*=\s*20\b", ".header.w = 22", new_content)
    new_content = re.sub(r"\.header\.h\s*=\s*20\b", ".header.h = 22", new_content)
    new_content = re.sub(r"\.data_size\s*=\s*60\b", ".data_size = 66", new_content)

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(new_content)
    print(f"Resized {name}.c to 22x22 px successfully!")

if __name__ == "__main__":
    resize_icon("cpu", "cpu")
    resize_icon("gpu", "gpu")
    resize_icon("framerate", "framerate")
    resize_icon("frametime", "frametime")
