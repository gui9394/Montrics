#include "ui.h"
#include "display_hal.h"
#include <lvgl.h>
#include <stdio.h>
#include <limits.h>

#define HISTORY_POINTS 30

// Declaração dos 4 ícones C da pasta src/icons (20x20px nativos)
LV_IMG_DECLARE(cpu);
LV_IMG_DECLARE(gpu);
LV_IMG_DECLARE(framerate);
LV_IMG_DECLARE(frametime);

// Objetos de Imagem dos Ícones
static lv_obj_t* img_cpu;
static lv_obj_t* img_gpu;
static lv_obj_t* img_fps;
static lv_obj_t* img_ft;

// Labels da CPU
static lv_obj_t* label_cpu_title;
static lv_obj_t* label_cpu_sub1;
static lv_obj_t* label_cpu_sub2;
static lv_obj_t* label_cpu_vals;
static lv_obj_t* label_cpu_units;

// Labels da GPU
static lv_obj_t* label_gpu_title;
static lv_obj_t* label_gpu_sub1;
static lv_obj_t* label_gpu_sub2;
static lv_obj_t* label_gpu_vals;
static lv_obj_t* label_gpu_units;

// FPS
static lv_obj_t* label_fps_title;
static lv_obj_t* label_fps_val;
static lv_obj_t* label_fps_unit;
static lv_obj_t* chart_fps;
static lv_chart_series_t* ser_fps;

// FT (ms)
static lv_obj_t* label_ft_title;
static lv_obj_t* label_ft_val;
static lv_obj_t* label_ft_unit;
static lv_obj_t* chart_ft;
static lv_chart_series_t* ser_ft;

// Buffers de Histórico para Auto-scaling de Y
static int fps_history[HISTORY_POINTS] = {0};
static int ft_history[HISTORY_POINTS] = {0};
static int history_count = 0;

void UI_Init() {
    lv_obj_t* scr = lv_scr_act();
    lv_obj_clean(scr);
    
    // Fundo preto puro
    lv_obj_set_style_bg_color(scr, lv_color_black(), 0);

    // Margem externa perfeitamente simétrica de 12px em todos os lados:
    // Esquerda: 12px (X = 12px)
    // Direita: 12px (X = 228px)
    // Topo: 12px (Y = 12px)
    // Base: 12px (Y = 308px)
    //
    // Coluna de Unidades: Inicia em X = 202px (o maior texto 'MHz' termina em 228px, exatamente na borda de 12px)
    // Coluna de Valores: Termina em X = 196px (X = -44px da direita, gap de 6px até as unidades)

    // ================= 1. SEÇÃO CPU (Y: 12px .. 77px) =================
    // Ícone da CPU (20x20px) -> Alinhado em X=12, Y=12
    img_cpu = lv_img_create(scr);
    lv_img_set_src(img_cpu, &cpu);
    lv_obj_align(img_cpu, LV_ALIGN_TOP_LEFT, 12, 12);

    // Título da CPU -> Alinhado em X=36, Y=11 (Fonte 16)
    label_cpu_title = lv_label_create(scr);
    lv_label_set_text(label_cpu_title, "CPU");
    lv_obj_set_style_text_font(label_cpu_title, &lv_font_montserrat_16, 0);
    lv_obj_set_style_text_color(label_cpu_title, lv_color_white(), 0);
    lv_obj_align(label_cpu_title, LV_ALIGN_TOP_LEFT, 36, 11);

    // Subtítulo 1 da CPU -> Alinhado em X=36, Y=32 (Fonte 12)
    label_cpu_sub1 = lv_label_create(scr);
    lv_label_set_text(label_cpu_sub1, "");
    lv_obj_set_style_text_font(label_cpu_sub1, &lv_font_montserrat_12, 0);
    lv_obj_set_style_text_color(label_cpu_sub1, lv_palette_main(LV_PALETTE_GREY), 0);
    lv_obj_align(label_cpu_sub1, LV_ALIGN_TOP_LEFT, 36, 32);

    // Subtítulo 2 da CPU -> Alinhado em X=36, Y=47 (Fonte 12)
    label_cpu_sub2 = lv_label_create(scr);
    lv_label_set_text(label_cpu_sub2, "");
    lv_obj_set_style_text_font(label_cpu_sub2, &lv_font_montserrat_12, 0);
    lv_obj_set_style_text_color(label_cpu_sub2, lv_palette_main(LV_PALETTE_GREY), 0);
    lv_obj_align(label_cpu_sub2, LV_ALIGN_TOP_LEFT, 36, 47);

    // Unidades da CPU -> Inicia em X=202px, Y=12px (MHz termina em 228px = Borda de 12px)
    label_cpu_units = lv_label_create(scr);
    lv_label_set_text(label_cpu_units, "%\nMHz\n°C\nGB");
    lv_obj_set_style_text_font(label_cpu_units, &lv_font_montserrat_12, 0);
    lv_obj_set_style_text_color(label_cpu_units, lv_palette_main(LV_PALETTE_GREY), 0);
    lv_obj_align(label_cpu_units, LV_ALIGN_TOP_LEFT, 202, 12);

    // Valores da CPU -> Alinhados à DIREITA em X=-44px (196px), Y=12px (Fonte 12)
    label_cpu_vals = lv_label_create(scr);
    lv_label_set_text(label_cpu_vals, "0\n0\n0\n0.0");
    lv_obj_set_style_text_font(label_cpu_vals, &lv_font_montserrat_12, 0);
    lv_obj_set_style_text_align(label_cpu_vals, LV_TEXT_ALIGN_RIGHT, 0);
    lv_obj_set_style_text_color(label_cpu_vals, lv_color_white(), 0);
    lv_obj_align(label_cpu_vals, LV_ALIGN_TOP_RIGHT, -44, 12);

    // ================= 2. SEÇÃO GPU (Y: 89px .. 154px) =================
    // Ícone da GPU (20x20px) -> Alinhado em X=12, Y=89
    img_gpu = lv_img_create(scr);
    lv_img_set_src(img_gpu, &gpu);
    lv_obj_align(img_gpu, LV_ALIGN_TOP_LEFT, 12, 89);

    // Título da GPU -> Alinhado em X=36, Y=88 (Fonte 16)
    label_gpu_title = lv_label_create(scr);
    lv_label_set_text(label_gpu_title, "GPU");
    lv_obj_set_style_text_font(label_gpu_title, &lv_font_montserrat_16, 0);
    lv_obj_set_style_text_color(label_gpu_title, lv_color_white(), 0);
    lv_obj_align(label_gpu_title, LV_ALIGN_TOP_LEFT, 36, 88);

    // Subtítulo 1 da GPU -> Alinhado em X=36, Y=109 (Fonte 12)
    label_gpu_sub1 = lv_label_create(scr);
    lv_label_set_text(label_gpu_sub1, "");
    lv_obj_set_style_text_font(label_gpu_sub1, &lv_font_montserrat_12, 0);
    lv_obj_set_style_text_color(label_gpu_sub1, lv_palette_main(LV_PALETTE_GREY), 0);
    lv_obj_align(label_gpu_sub1, LV_ALIGN_TOP_LEFT, 36, 109);

    // Subtítulo 2 da GPU -> Alinhado em X=36, Y=124 (Fonte 12)
    label_gpu_sub2 = lv_label_create(scr);
    lv_label_set_text(label_gpu_sub2, "");
    lv_obj_set_style_text_font(label_gpu_sub2, &lv_font_montserrat_12, 0);
    lv_obj_set_style_text_color(label_gpu_sub2, lv_palette_main(LV_PALETTE_GREY), 0);
    lv_obj_align(label_gpu_sub2, LV_ALIGN_TOP_LEFT, 36, 124);

    // Unidades da GPU -> Inicia em X=202px, Y=89px (MHz termina em 228px = Borda de 12px)
    label_gpu_units = lv_label_create(scr);
    lv_label_set_text(label_gpu_units, "%\nMHz\n°C\nGB");
    lv_obj_set_style_text_font(label_gpu_units, &lv_font_montserrat_12, 0);
    lv_obj_set_style_text_color(label_gpu_units, lv_palette_main(LV_PALETTE_GREY), 0);
    lv_obj_align(label_gpu_units, LV_ALIGN_TOP_LEFT, 202, 89);

    // Valores da GPU -> Alinhados à DIREITA em X=-44px (196px), Y=89px (Fonte 12)
    label_gpu_vals = lv_label_create(scr);
    lv_label_set_text(label_gpu_vals, "0\n0\n0\n0.0");
    lv_obj_set_style_text_font(label_gpu_vals, &lv_font_montserrat_12, 0);
    lv_obj_set_style_text_align(label_gpu_vals, LV_TEXT_ALIGN_RIGHT, 0);
    lv_obj_set_style_text_color(label_gpu_vals, lv_color_white(), 0);
    lv_obj_align(label_gpu_vals, LV_ALIGN_TOP_RIGHT, -44, 89);

    // ================= 3. SEÇÃO FPS (Y: 166px .. 231px) =================
    // Ícone FPS (20x20px) -> Alinhado em X=12, Y=166
    img_fps = lv_img_create(scr);
    lv_img_set_src(img_fps, &framerate);
    lv_obj_align(img_fps, LV_ALIGN_TOP_LEFT, 12, 166);

    // Título FPS -> Alinhado em X=36, Y=165 (Fonte 16)
    label_fps_title = lv_label_create(scr);
    lv_label_set_text(label_fps_title, "FPS");
    lv_obj_set_style_text_font(label_fps_title, &lv_font_montserrat_16, 0);
    lv_obj_set_style_text_color(label_fps_title, lv_color_white(), 0);
    lv_obj_align(label_fps_title, LV_ALIGN_TOP_LEFT, 36, 165);

    // Unidade "fps" -> Inicia em X=202px, Y=165px (Fonte 12 - idêntico a CPU/GPU)
    label_fps_unit = lv_label_create(scr);
    lv_label_set_text(label_fps_unit, "fps");
    lv_obj_set_style_text_font(label_fps_unit, &lv_font_montserrat_12, 0);
    lv_obj_set_style_text_color(label_fps_unit, lv_palette_main(LV_PALETTE_GREY), 0);
    lv_obj_align(label_fps_unit, LV_ALIGN_TOP_LEFT, 202, 165);

    // Valor FPS -> Alinhado à DIREITA em X=-44px (196px), Y=165px (Fonte 12)
    label_fps_val = lv_label_create(scr);
    lv_label_set_text(label_fps_val, "--");
    lv_obj_set_style_text_font(label_fps_val, &lv_font_montserrat_12, 0);
    lv_obj_set_style_text_align(label_fps_val, LV_TEXT_ALIGN_RIGHT, 0);
    lv_obj_set_style_text_color(label_fps_val, lv_color_white(), 0);
    lv_obj_align(label_fps_val, LV_ALIGN_TOP_RIGHT, -44, 165);

    // Gráfico de FPS (216x47px) -> Alinhado em Y=184
    chart_fps = lv_chart_create(scr);
    lv_obj_set_size(chart_fps, 216, 47);
    lv_obj_align(chart_fps, LV_ALIGN_TOP_MID, 0, 184);
    
    lv_obj_set_style_bg_opa(chart_fps, LV_OPA_TRANSP, 0);
    lv_obj_set_style_border_width(chart_fps, 0, 0);
    lv_obj_set_style_pad_all(chart_fps, 0, 0);
    lv_chart_set_div_line_count(chart_fps, 0, 0);
    
    lv_chart_set_type(chart_fps, LV_CHART_TYPE_LINE);
    lv_obj_set_style_bg_opa(chart_fps, LV_OPA_50, LV_PART_ITEMS);
    lv_obj_set_style_size(chart_fps, 0, LV_PART_INDICATOR);
    lv_chart_set_point_count(chart_fps, HISTORY_POINTS);
    
    ser_fps = lv_chart_add_series(chart_fps, lv_color_white(), LV_CHART_AXIS_PRIMARY_Y);

    // ================= 4. SEÇÃO FT (Y: 243px .. 308px) =================
    // Ícone FT (20x20px) -> Alinhado em X=12, Y=243
    img_ft = lv_img_create(scr);
    lv_img_set_src(img_ft, &frametime);
    lv_obj_align(img_ft, LV_ALIGN_TOP_LEFT, 12, 243);

    // Título FT -> Alinhado em X=36, Y=242 (Fonte 16)
    label_ft_title = lv_label_create(scr);
    lv_label_set_text(label_ft_title, "FT");
    lv_obj_set_style_text_font(label_ft_title, &lv_font_montserrat_16, 0);
    lv_obj_set_style_text_color(label_ft_title, lv_color_white(), 0);
    lv_obj_align(label_ft_title, LV_ALIGN_TOP_LEFT, 36, 242);

    // Unidade "ms" -> Inicia em X=202px, Y=242px (Fonte 12 - idêntico a CPU/GPU)
    label_ft_unit = lv_label_create(scr);
    lv_label_set_text(label_ft_unit, "ms");
    lv_obj_set_style_text_font(label_ft_unit, &lv_font_montserrat_12, 0);
    lv_obj_set_style_text_color(label_ft_unit, lv_palette_main(LV_PALETTE_GREY), 0);
    lv_obj_align(label_ft_unit, LV_ALIGN_TOP_LEFT, 202, 242);

    // Valor FT -> Alinhado à DIREITA em X=-44px (196px), Y=242px (Fonte 12)
    label_ft_val = lv_label_create(scr);
    lv_label_set_text(label_ft_val, "--");
    lv_obj_set_style_text_font(label_ft_val, &lv_font_montserrat_12, 0);
    lv_obj_set_style_text_align(label_ft_val, LV_TEXT_ALIGN_RIGHT, 0);
    lv_obj_set_style_text_color(label_ft_val, lv_color_white(), 0);
    lv_obj_align(label_ft_val, LV_ALIGN_TOP_RIGHT, -44, 242);

    // Gráfico de FT (216x47px) -> Alinhado em Y=261
    chart_ft = lv_chart_create(scr);
    lv_obj_set_size(chart_ft, 216, 47);
    lv_obj_align(chart_ft, LV_ALIGN_TOP_MID, 0, 261);
    
    lv_obj_set_style_bg_opa(chart_ft, LV_OPA_TRANSP, 0);
    lv_obj_set_style_border_width(chart_ft, 0, 0);
    lv_obj_set_style_pad_all(chart_ft, 0, 0);
    lv_chart_set_div_line_count(chart_ft, 0, 0);
    
    lv_chart_set_type(chart_ft, LV_CHART_TYPE_LINE);
    lv_obj_set_style_bg_opa(chart_ft, LV_OPA_50, LV_PART_ITEMS);
    lv_obj_set_style_size(chart_ft, 0, LV_PART_INDICATOR);
    lv_chart_set_point_count(chart_ft, HISTORY_POINTS);
    
    ser_ft = lv_chart_add_series(chart_ft, lv_color_white(), LV_CHART_AXIS_PRIMARY_Y);
}

static lv_color_t parse_hex_color(const String& hex_str, lv_color_t default_color) {
    if (hex_str.length() == 0) return default_color;
    const char* ptr = hex_str.c_str();
    if (ptr[0] == '#') ptr++;
    else if (ptr[0] == '0' && (ptr[1] == 'x' || ptr[1] == 'X')) ptr += 2;
    uint32_t val = strtoul(ptr, NULL, 16);
    return lv_color_hex(val);
}

static void format_section_vals(char* out, size_t size, int use, float clock, int temp, float mem, const String& freq_unit, const String& mem_unit) {
    char clock_str[16];
    if (freq_unit.equalsIgnoreCase("GHz")) {
        snprintf(clock_str, sizeof(clock_str), "%.2f", clock);
    } else {
        snprintf(clock_str, sizeof(clock_str), "%.0f", clock);
    }

    char mem_str[16];
    if (mem_unit.equalsIgnoreCase("MB")) {
        snprintf(mem_str, sizeof(mem_str), "%.0f", mem);
    } else {
        snprintf(mem_str, sizeof(mem_str), "%.1f", mem);
    }

    snprintf(out, size, "%d\n%s\n%d\n%s", use, clock_str, temp, mem_str);
}

void UI_Update(const HardwareData* data) {
    if (!data->connected) {
        DisplayHAL_SetBacklight(false);
        return;
    }

    DisplayHAL_SetBacklight(true);

    // ================= APLICAÇÃO DE CORES GRANULARES =================
    lv_color_t color_bg = parse_hex_color(data->bg_color, lv_color_black());
    lv_obj_set_style_bg_color(lv_scr_act(), color_bg, 0);

    // 1. CPU Colors
    lv_obj_set_style_text_color(label_cpu_title, parse_hex_color(data->cpu_title_color, lv_color_white()), 0);
    lv_obj_set_style_text_color(label_cpu_sub1,  parse_hex_color(data->cpu_subtitle_1_color, lv_palette_main(LV_PALETTE_GREY)), 0);
    lv_obj_set_style_text_color(label_cpu_sub2,  parse_hex_color(data->cpu_subtitle_2_color, lv_palette_main(LV_PALETTE_GREY)), 0);
    lv_obj_set_style_text_color(label_cpu_vals,  parse_hex_color(data->cpu_vals_color,  lv_color_white()), 0);
    lv_obj_set_style_text_color(label_cpu_units, parse_hex_color(data->cpu_units_color, lv_palette_main(LV_PALETTE_GREY)), 0);

    // Ícone da CPU
    lv_obj_set_style_img_recolor(img_cpu, parse_hex_color(data->cpu_icon_color, lv_color_hex(0x00E5FF)), 0);
    lv_obj_set_style_img_recolor_opa(img_cpu, LV_OPA_COVER, 0);

    // 2. GPU Colors
    lv_obj_set_style_text_color(label_gpu_title, parse_hex_color(data->gpu_title_color, lv_color_white()), 0);
    lv_obj_set_style_text_color(label_gpu_sub1,  parse_hex_color(data->gpu_subtitle_1_color, lv_palette_main(LV_PALETTE_GREY)), 0);
    lv_obj_set_style_text_color(label_gpu_sub2,  parse_hex_color(data->gpu_subtitle_2_color, lv_palette_main(LV_PALETTE_GREY)), 0);
    lv_obj_set_style_text_color(label_gpu_vals,  parse_hex_color(data->gpu_vals_color,  lv_color_white()), 0);
    lv_obj_set_style_text_color(label_gpu_units, parse_hex_color(data->gpu_units_color, lv_palette_main(LV_PALETTE_GREY)), 0);

    // Ícone da GPU
    lv_obj_set_style_img_recolor(img_gpu, parse_hex_color(data->gpu_icon_color, lv_color_hex(0xFF5252)), 0);
    lv_obj_set_style_img_recolor_opa(img_gpu, LV_OPA_COVER, 0);

    // 3. FPS Colors
    lv_obj_set_style_text_color(label_fps_title, parse_hex_color(data->fps_title_color, lv_color_white()), 0);
    lv_obj_set_style_text_color(label_fps_val,   parse_hex_color(data->fps_val_color,   lv_color_white()), 0);
    lv_obj_set_style_text_color(label_fps_unit,  parse_hex_color(data->fps_unit_color,  lv_palette_main(LV_PALETTE_GREY)), 0);
    ser_fps->color = parse_hex_color(data->fps_chart_color, lv_color_white());

    // Ícone do FPS
    lv_obj_set_style_img_recolor(img_fps, parse_hex_color(data->fps_icon_color, lv_color_hex(0x00E676)), 0);
    lv_obj_set_style_img_recolor_opa(img_fps, LV_OPA_COVER, 0);

    // 4. FT (ms) Colors
    lv_obj_set_style_text_color(label_ft_title, parse_hex_color(data->ft_title_color, lv_color_white()), 0);
    lv_obj_set_style_text_color(label_ft_val,   parse_hex_color(data->ft_val_color,   lv_color_white()), 0);
    lv_obj_set_style_text_color(label_ft_unit,  parse_hex_color(data->ft_unit_color,  lv_palette_main(LV_PALETTE_GREY)), 0);
    ser_ft->color = parse_hex_color(data->ft_chart_color, lv_color_white());

    // Ícone do FT
    lv_obj_set_style_img_recolor(img_ft, parse_hex_color(data->ft_icon_color, lv_color_hex(0xFFD600)), 0);
    lv_obj_set_style_img_recolor_opa(img_ft, LV_OPA_COVER, 0);

    char buf[128];


    // Textos de Título e Subtítulos CPU
    if (data->cpu_title.length() > 0) lv_label_set_text(label_cpu_title, data->cpu_title.c_str());
    lv_label_set_text(label_cpu_sub1, data->cpu_subtitle_1.c_str());
    lv_label_set_text(label_cpu_sub2, data->cpu_subtitle_2.c_str());

    // Prepara a unidade de temperatura (Kelvin 'K' não usa símbolo '°')
    String temp_unit_str = data->temp_unit;
    String formatted_temp_unit;
    if (temp_unit_str.equalsIgnoreCase("K") || temp_unit_str.equalsIgnoreCase("Kelvin")) {
        formatted_temp_unit = "K";
    } else if (temp_unit_str.startsWith("°") || temp_unit_str.startsWith("\xC2\xB0")) {
        formatted_temp_unit = temp_unit_str;
    } else {
        formatted_temp_unit = "°" + temp_unit_str;
    }

    // Atualiza Unidades CPU & GPU (frequência dinamicamente GHz / MHz)
    snprintf(buf, sizeof(buf), "%%\n%s\n%s\n%s", 
             data->freq_unit.c_str(), formatted_temp_unit.c_str(), data->mem_unit.c_str());
    lv_label_set_text(label_cpu_units, buf);
    lv_label_set_text(label_gpu_units, buf);

    // Atualiza Valores CPU
    format_section_vals(buf, sizeof(buf), data->cpu_use, data->cpu_clock, data->cpu_temp, data->ram_use, data->freq_unit, data->mem_unit);
    lv_label_set_text(label_cpu_vals, buf);

    // Textos de Título e Subtítulos GPU
    if (data->gpu_title.length() > 0) lv_label_set_text(label_gpu_title, data->gpu_title.c_str());
    lv_label_set_text(label_gpu_sub1, data->gpu_subtitle_1.c_str());
    lv_label_set_text(label_gpu_sub2, data->gpu_subtitle_2.c_str());

    // Atualiza Valores GPU
    format_section_vals(buf, sizeof(buf), data->gpu_use, data->gpu_clock, data->gpu_temp, data->vram_use, data->freq_unit, data->mem_unit);
    lv_label_set_text(label_gpu_vals, buf);


    // Títulos de FPS e FT
    if (data->fps_title.length() > 0) lv_label_set_text(label_fps_title, data->fps_title.c_str());
    if (data->ft_title.length() > 0)  lv_label_set_text(label_ft_title,  data->ft_title.c_str());

    // Atualiza Valores de FPS e FT
    snprintf(buf, sizeof(buf), "%d", data->fps);
    lv_label_set_text(label_fps_val, buf);

    snprintf(buf, sizeof(buf), "%.0f", data->ft);
    lv_label_set_text(label_ft_val, buf);

    // Atualiza histórico em Ring Buffer
    if (history_count < HISTORY_POINTS) {
        fps_history[history_count] = data->fps;
        ft_history[history_count]  = (int)data->ft;
        history_count++;
    } else {
        for (int i = 0; i < HISTORY_POINTS - 1; i++) {
            fps_history[i] = fps_history[i + 1];
            ft_history[i]  = ft_history[i + 1];
        }
        fps_history[HISTORY_POINTS - 1] = data->fps;
        ft_history[HISTORY_POINTS - 1]  = (int)data->ft;
    }

    // ================ AUTO SCALING DINÂMICO PARA FPS ================
    int min_fps = INT_MAX;
    int max_fps = INT_MIN;
    for (int i = 0; i < history_count; i++) {
        if (fps_history[i] < min_fps) min_fps = fps_history[i];
        if (fps_history[i] > max_fps) max_fps = fps_history[i];
    }
    
    int fps_margin = (max_fps - min_fps) / 5;
    if (fps_margin < 3) fps_margin = 3;

    int y_min_fps = (min_fps - fps_margin > 0) ? (min_fps - fps_margin) : 0;
    int y_max_fps = max_fps + fps_margin;

    lv_chart_set_range(chart_fps, LV_CHART_AXIS_PRIMARY_Y, y_min_fps, y_max_fps);
    lv_chart_set_next_value(chart_fps, ser_fps, data->fps);

    // ================ AUTO SCALING DINÂMICO PARA FT ================
    int min_ft = INT_MAX;
    int max_ft = INT_MIN;
    for (int i = 0; i < history_count; i++) {
        if (ft_history[i] < min_ft) min_ft = ft_history[i];
        if (ft_history[i] > max_ft) max_ft = ft_history[i];
    }

    int ft_margin = (max_ft - min_ft) / 5;
    if (ft_margin < 2) ft_margin = 2;

    int y_min_ft = (min_ft - ft_margin > 0) ? (min_ft - ft_margin) : 0;
    int y_max_ft = max_ft + ft_margin;

    lv_chart_set_range(chart_ft, LV_CHART_AXIS_PRIMARY_Y, y_min_ft, y_max_ft);
    lv_chart_set_next_value(chart_ft, ser_ft, (int)data->ft);
}
