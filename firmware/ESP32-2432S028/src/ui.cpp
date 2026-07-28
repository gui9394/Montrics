#include "ui.h"
#include "display_hal.h"
#include <lvgl.h>
#include <stdio.h>
#include <limits.h>

#define HISTORY_POINTS 30

// Declaração dos 4 ícones C da pasta src/icons (22x22px nativos agora)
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

// FPS (Framerate)
static lv_obj_t* label_fps_title;
static lv_obj_t* label_fps_val;
static lv_obj_t* label_fps_unit;

// FPS Mínimo
static lv_obj_t* label_fps_min_val;
static lv_obj_t* label_fps_min_unit;

// FT (Frametime)
static lv_obj_t* label_ft_title;
static lv_obj_t* label_ft_val;
static lv_obj_t* label_ft_unit;

// Bolinhas indicadoras (Legenda)
static lv_obj_t* dot_fps;
static lv_obj_t* dot_fps_min;
static lv_obj_t* dot_ft;

// Gráfico Unificado (FPS + FT)
static lv_obj_t* chart_fps;
static lv_chart_series_t* ser_fps;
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

    // ================= 1. SEÇÃO CPU (Y: 12px .. 80px) =================
    img_cpu = lv_img_create(scr);
    lv_img_set_src(img_cpu, &cpu);
    lv_obj_align(img_cpu, LV_ALIGN_TOP_LEFT, 12, 12);

    label_cpu_title = lv_label_create(scr);
    lv_label_set_text(label_cpu_title, "");
    lv_obj_set_style_text_font(label_cpu_title, &lv_font_montserrat_18, 0);
    lv_obj_set_style_text_color(label_cpu_title, lv_color_white(), 0);
    lv_obj_align(label_cpu_title, LV_ALIGN_TOP_LEFT, 38, 11);

    // Alinhados abaixo do ícone (X = 12px)
    label_cpu_sub1 = lv_label_create(scr);
    lv_label_set_text(label_cpu_sub1, "");
    lv_obj_set_style_text_font(label_cpu_sub1, &lv_font_montserrat_14, 0);
    lv_obj_set_style_text_color(label_cpu_sub1, lv_palette_main(LV_PALETTE_GREY), 0);
    lv_obj_align(label_cpu_sub1, LV_ALIGN_TOP_LEFT, 12, 38);

    label_cpu_sub2 = lv_label_create(scr);
    lv_label_set_text(label_cpu_sub2, "");
    lv_obj_set_style_text_font(label_cpu_sub2, &lv_font_montserrat_14, 0);
    lv_obj_set_style_text_color(label_cpu_sub2, lv_palette_main(LV_PALETTE_GREY), 0);
    lv_obj_align(label_cpu_sub2, LV_ALIGN_TOP_LEFT, 12, 55);

    // Ajustado X para 197px para alinhar as unidades respeitando a margem direita
    label_cpu_units = lv_label_create(scr);
    lv_label_set_text(label_cpu_units, "");
    lv_obj_set_style_text_font(label_cpu_units, &lv_font_montserrat_14, 0);
    lv_obj_set_style_text_color(label_cpu_units, lv_palette_main(LV_PALETTE_GREY), 0);
    lv_obj_align(label_cpu_units, LV_ALIGN_TOP_LEFT, 197, 12);

    // Sem bolinha: Ajustado X para -46px (termina em 194px, mantendo exatamente 3px de espaço para a unidade em 197px)
    label_cpu_vals = lv_label_create(scr);
    lv_label_set_text(label_cpu_vals, "");
    lv_obj_set_style_text_font(label_cpu_vals, &lv_font_montserrat_14, 0);
    lv_obj_set_style_text_align(label_cpu_vals, LV_TEXT_ALIGN_RIGHT, 0);
    lv_obj_set_style_text_color(label_cpu_vals, lv_color_white(), 0);
    lv_obj_align(label_cpu_vals, LV_ALIGN_TOP_RIGHT, -46, 12);

    // ================= 2. SEÇÃO GPU (Y: 92px .. 160px) =================
    img_gpu = lv_img_create(scr);
    lv_img_set_src(img_gpu, &gpu);
    lv_obj_align(img_gpu, LV_ALIGN_TOP_LEFT, 12, 92);

    label_gpu_title = lv_label_create(scr);
    lv_label_set_text(label_gpu_title, "");
    lv_obj_set_style_text_font(label_gpu_title, &lv_font_montserrat_18, 0);
    lv_obj_set_style_text_color(label_gpu_title, lv_color_white(), 0);
    lv_obj_align(label_gpu_title, LV_ALIGN_TOP_LEFT, 38, 91);

    // Alinhados abaixo do ícone (X = 12px)
    label_gpu_sub1 = lv_label_create(scr);
    lv_label_set_text(label_gpu_sub1, "");
    lv_obj_set_style_text_font(label_gpu_sub1, &lv_font_montserrat_14, 0);
    lv_obj_set_style_text_color(label_gpu_sub1, lv_palette_main(LV_PALETTE_GREY), 0);
    lv_obj_align(label_gpu_sub1, LV_ALIGN_TOP_LEFT, 12, 118);

    label_gpu_sub2 = lv_label_create(scr);
    lv_label_set_text(label_gpu_sub2, "");
    lv_obj_set_style_text_font(label_gpu_sub2, &lv_font_montserrat_14, 0);
    lv_obj_set_style_text_color(label_gpu_sub2, lv_palette_main(LV_PALETTE_GREY), 0);
    lv_obj_align(label_gpu_sub2, LV_ALIGN_TOP_LEFT, 12, 135);

    // Ajustado X para 197px
    label_gpu_units = lv_label_create(scr);
    lv_label_set_text(label_gpu_units, "");
    lv_obj_set_style_text_font(label_gpu_units, &lv_font_montserrat_14, 0);
    lv_obj_set_style_text_color(label_gpu_units, lv_palette_main(LV_PALETTE_GREY), 0);
    lv_obj_align(label_gpu_units, LV_ALIGN_TOP_LEFT, 197, 92);

    // Sem bolinha: Ajustado X para -46px (termina em 194px, mantendo exatamente 3px de espaço)
    label_gpu_vals = lv_label_create(scr);
    lv_label_set_text(label_gpu_vals, "");
    lv_obj_set_style_text_font(label_gpu_vals, &lv_font_montserrat_14, 0);
    lv_obj_set_style_text_align(label_gpu_vals, LV_TEXT_ALIGN_RIGHT, 0);
    lv_obj_set_style_text_color(label_gpu_vals, lv_color_white(), 0);
    lv_obj_align(label_gpu_vals, LV_ALIGN_TOP_RIGHT, -46, 92);

    // ================= 3. SEÇÃO UNIFICADA FPS & FT (Y: 172px .. 308px) =================
    // Ícone FPS (22x22px nativo) -> X=12, Y=172
    img_fps = lv_img_create(scr);
    lv_img_set_src(img_fps, &framerate);
    lv_obj_align(img_fps, LV_ALIGN_TOP_LEFT, 12, 172);

    // Título FPS -> X=38, Y=171 (Fonte 18)
    label_fps_title = lv_label_create(scr);
    lv_label_set_text(label_fps_title, "");
    lv_obj_set_style_text_font(label_fps_title, &lv_font_montserrat_18, 0);
    lv_obj_set_style_text_color(label_fps_title, lv_color_white(), 0);
    lv_obj_align(label_fps_title, LV_ALIGN_TOP_LEFT, 38, 171);

    // Ícone e Título FT (ocultados da tela)
    img_ft = lv_img_create(scr);
    lv_img_set_src(img_ft, &frametime);
    lv_obj_add_flag(img_ft, LV_OBJ_FLAG_HIDDEN);

    label_ft_title = lv_label_create(scr);
    lv_label_set_text(label_ft_title, "");
    lv_obj_add_flag(label_ft_title, LV_OBJ_FLAG_HIDDEN);

    // --- COLUNA DE UNIDADES (Alinhada uniformemente em X=197px) ---
    label_fps_unit = lv_label_create(scr);
    lv_label_set_text(label_fps_unit, "");
    lv_obj_set_style_text_font(label_fps_unit, &lv_font_montserrat_14, 0);
    lv_obj_set_style_text_color(label_fps_unit, lv_palette_main(LV_PALETTE_GREY), 0);
    lv_obj_align(label_fps_unit, LV_ALIGN_TOP_LEFT, 197, 172);

    label_fps_min_unit = lv_label_create(scr);
    lv_label_set_text(label_fps_min_unit, "");
    lv_obj_set_style_text_font(label_fps_min_unit, &lv_font_montserrat_14, 0);
    lv_obj_set_style_text_color(label_fps_min_unit, lv_palette_main(LV_PALETTE_GREY), 0);
    lv_obj_align(label_fps_min_unit, LV_ALIGN_TOP_LEFT, 197, 189);

    label_ft_unit = lv_label_create(scr);
    lv_label_set_text(label_ft_unit, "");
    lv_obj_set_style_text_font(label_ft_unit, &lv_font_montserrat_14, 0);
    lv_obj_set_style_text_color(label_ft_unit, lv_palette_main(LV_PALETTE_GREY), 0);
    lv_obj_align(label_ft_unit, LV_ALIGN_TOP_LEFT, 197, 206);

    // --- BOLINHAS DE LEGENDA (Alinhadas de forma dinâmica e perfeita no Y do texto e X=191px) ---
    // Removemos todos os estilos padrão para evitar margens ou offsets fantasmas do LVGL
    dot_fps = lv_obj_create(scr);
    lv_obj_remove_style_all(dot_fps);
    lv_obj_set_size(dot_fps, 6, 6);
    lv_obj_set_style_radius(dot_fps, LV_RADIUS_CIRCLE, 0);
    lv_obj_set_style_bg_opa(dot_fps, LV_OPA_COVER, 0);
    // Posiciona exatamente com 3px de espaçamento antes da unidade (X = 197 - 3 - 6 = 188px para o início do dot)
    lv_obj_align_to(dot_fps, label_fps_unit, LV_ALIGN_OUT_LEFT_MID, -3, 0);

    dot_fps_min = lv_obj_create(scr);
    lv_obj_remove_style_all(dot_fps_min);
    lv_obj_set_size(dot_fps_min, 6, 6);
    lv_obj_set_style_radius(dot_fps_min, LV_RADIUS_CIRCLE, 0);
    lv_obj_set_style_bg_opa(dot_fps_min, LV_OPA_COVER, 0);
    lv_obj_align_to(dot_fps_min, label_fps_min_unit, LV_ALIGN_OUT_LEFT_MID, -3, 0);

    dot_ft = lv_obj_create(scr);
    lv_obj_remove_style_all(dot_ft);
    lv_obj_set_size(dot_ft, 6, 6);
    lv_obj_set_style_radius(dot_ft, LV_RADIUS_CIRCLE, 0);
    lv_obj_set_style_bg_opa(dot_ft, LV_OPA_COVER, 0);
    lv_obj_align_to(dot_ft, label_ft_unit, LV_ALIGN_OUT_LEFT_MID, -3, 0);

    // --- COLUNA DE VALORES (Ajustado X para -55px / 185px, mantendo exatamente 3px de espaço antes da bolinha em 188px) ---
    label_fps_val = lv_label_create(scr);
    lv_label_set_text(label_fps_val, "");
    lv_obj_set_style_text_font(label_fps_val, &lv_font_montserrat_14, 0);
    lv_obj_set_style_text_align(label_fps_val, LV_TEXT_ALIGN_RIGHT, 0);
    lv_obj_set_style_text_color(label_fps_val, lv_color_white(), 0);
    lv_obj_align(label_fps_val, LV_ALIGN_TOP_RIGHT, -55, 172);

    label_fps_min_val = lv_label_create(scr);
    lv_label_set_text(label_fps_min_val, "");
    lv_obj_set_style_text_font(label_fps_min_val, &lv_font_montserrat_14, 0);
    lv_obj_set_style_text_align(label_fps_min_val, LV_TEXT_ALIGN_RIGHT, 0);
    lv_obj_set_style_text_color(label_fps_min_val, lv_color_white(), 0);
    lv_obj_align(label_fps_min_val, LV_ALIGN_TOP_RIGHT, -55, 189);

    label_ft_val = lv_label_create(scr);
    lv_label_set_text(label_ft_val, "");
    lv_obj_set_style_text_font(label_ft_val, &lv_font_montserrat_14, 0);
    lv_obj_set_style_text_align(label_ft_val, LV_TEXT_ALIGN_RIGHT, 0);
    lv_obj_set_style_text_color(label_ft_val, lv_color_white(), 0);
    lv_obj_align(label_ft_val, LV_ALIGN_TOP_RIGHT, -55, 206);

    // Gráfico Unificado (Sem margens laterais: X=0, Largura=240px, Altura=81px)
    chart_fps = lv_chart_create(scr);
    lv_obj_set_size(chart_fps, 240, 81);
    lv_obj_align(chart_fps, LV_ALIGN_TOP_LEFT, 0, 227);
    
    lv_obj_set_style_bg_opa(chart_fps, LV_OPA_TRANSP, 0);
    lv_obj_set_style_border_width(chart_fps, 0, 0);
    lv_obj_set_style_pad_all(chart_fps, 0, 0);
    lv_chart_set_div_line_count(chart_fps, 0, 0);
    
    // Zera qualquer padding interno no eixo X para as linhas irem exatamente de ponta a ponta
    lv_obj_set_style_pad_left(chart_fps, 0, LV_PART_MAIN);
    lv_obj_set_style_pad_right(chart_fps, 0, LV_PART_MAIN);
    lv_obj_set_style_pad_top(chart_fps, 0, LV_PART_MAIN);
    lv_obj_set_style_pad_bottom(chart_fps, 0, LV_PART_MAIN);
    
    lv_chart_set_type(chart_fps, LV_CHART_TYPE_LINE);
    lv_obj_set_style_bg_opa(chart_fps, LV_OPA_50, LV_PART_ITEMS);
    lv_obj_set_style_size(chart_fps, 0, LV_PART_INDICATOR);
    lv_chart_set_point_count(chart_fps, HISTORY_POINTS);
    
    ser_fps = lv_chart_add_series(chart_fps, lv_color_hex(0x00E676), LV_CHART_AXIS_PRIMARY_Y);
    ser_ft  = lv_chart_add_series(chart_fps, lv_color_hex(0xFFD600), LV_CHART_AXIS_SECONDARY_Y);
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

    // ================= APLICAÇÃO DE CORES =================
    lv_color_t color_bg = parse_hex_color(data->bg_color, lv_color_black());
    lv_obj_set_style_bg_color(lv_scr_act(), color_bg, 0);

    // Cor única para os valores (Branco)
    lv_color_t color_vals = lv_color_white();

    // 1. CPU Colors
    lv_obj_set_style_text_color(label_cpu_title, parse_hex_color(data->cpu_title_color, lv_color_white()), 0);
    lv_obj_set_style_text_color(label_cpu_sub1,  parse_hex_color(data->cpu_subtitle_1_color, lv_palette_main(LV_PALETTE_GREY)), 0);
    lv_obj_set_style_text_color(label_cpu_sub2,  parse_hex_color(data->cpu_subtitle_2_color, lv_palette_main(LV_PALETTE_GREY)), 0);
    lv_obj_set_style_text_color(label_cpu_vals,  color_vals, 0); // Cor única de valores
    lv_obj_set_style_text_color(label_cpu_units, parse_hex_color(data->cpu_units_color, lv_palette_main(LV_PALETTE_GREY)), 0);

    lv_obj_set_style_img_recolor(img_cpu, parse_hex_color(data->cpu_icon_color, lv_color_hex(0x00E5FF)), 0);
    lv_obj_set_style_img_recolor_opa(img_cpu, LV_OPA_COVER, 0);

    // 2. GPU Colors
    lv_obj_set_style_text_color(label_gpu_title, parse_hex_color(data->gpu_title_color, lv_color_white()), 0);
    lv_obj_set_style_text_color(label_gpu_sub1,  parse_hex_color(data->gpu_subtitle_1_color, lv_palette_main(LV_PALETTE_GREY)), 0);
    lv_obj_set_style_text_color(label_gpu_sub2,  parse_hex_color(data->gpu_subtitle_2_color, lv_palette_main(LV_PALETTE_GREY)), 0);
    lv_obj_set_style_text_color(label_gpu_vals,  color_vals, 0); // Cor única de valores
    lv_obj_set_style_text_color(label_gpu_units, parse_hex_color(data->gpu_units_color, lv_palette_main(LV_PALETTE_GREY)), 0);

    lv_obj_set_style_img_recolor(img_gpu, parse_hex_color(data->gpu_icon_color, lv_color_hex(0xFF5252)), 0);
    lv_obj_set_style_img_recolor_opa(img_gpu, LV_OPA_COVER, 0);

    // 3. FPS Colors
    lv_obj_set_style_text_color(label_fps_title,    parse_hex_color(data->fps_title_color, lv_color_white()), 0);
    lv_obj_set_style_text_color(label_fps_val,      color_vals, 0); // Cor única de valores
    lv_obj_set_style_text_color(label_fps_unit,     parse_hex_color(data->fps_unit_color,  lv_palette_main(LV_PALETTE_GREY)), 0);
    lv_obj_set_style_text_color(label_fps_min_val,  color_vals, 0); // Cor única de valores
    lv_obj_set_style_text_color(label_fps_min_unit, parse_hex_color(data->fps_min_unit_color, lv_palette_main(LV_PALETTE_GREY)), 0);
    
    // Cores do gráfico e do indicador (bolinha) associadas à métrica FPS (Verde)
    lv_color_t color_fps_indicator = parse_hex_color(data->fps_val_color, lv_color_hex(0x00E676));
    ser_fps->color = parse_hex_color(data->fps_chart_color, color_fps_indicator);
    lv_obj_set_style_bg_color(dot_fps, color_fps_indicator, 0);
    lv_obj_set_style_bg_color(dot_fps_min, color_fps_indicator, 0);

    lv_obj_set_style_img_recolor(img_fps, parse_hex_color(data->fps_icon_color, lv_color_hex(0x00E676)), 0);
    lv_obj_set_style_img_recolor_opa(img_fps, LV_OPA_COVER, 0);

    // 4. FT Colors
    lv_obj_set_style_text_color(label_ft_title, parse_hex_color(data->ft_title_color, lv_color_white()), 0);
    lv_obj_set_style_text_color(label_ft_val,   color_vals, 0); // Cor única de valores
    lv_obj_set_style_text_color(label_ft_unit,  parse_hex_color(data->ft_unit_color,  lv_palette_main(LV_PALETTE_GREY)), 0);
    
    // Cores do gráfico e do indicador (bolinha) associadas à métrica FT (Amarelo)
    lv_color_t color_ft_indicator = parse_hex_color(data->ft_val_color, lv_color_hex(0xFFD600));
    ser_ft->color = parse_hex_color(data->ft_chart_color, color_ft_indicator);
    lv_obj_set_style_bg_color(dot_ft, color_ft_indicator, 0);

    lv_obj_set_style_img_recolor(img_ft, parse_hex_color(data->ft_icon_color, lv_color_hex(0xFFD600)), 0);
    lv_obj_set_style_img_recolor_opa(img_ft, LV_OPA_COVER, 0);

    char buf[128];

    // CPU Text & Subtitles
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
    } else if (temp_unit_str.length() > 0) {
        formatted_temp_unit = "°" + temp_unit_str;
    } else {
        formatted_temp_unit = "";
    }

    // Atualiza Unidades CPU & GPU
    if (data->freq_unit.length() > 0 || formatted_temp_unit.length() > 0 || data->mem_unit.length() > 0) {
        snprintf(buf, sizeof(buf), "%%\n%s\n%s\n%s", 
                 data->freq_unit.c_str(), formatted_temp_unit.c_str(), data->mem_unit.c_str());
        lv_label_set_text(label_cpu_units, buf);
        lv_label_set_text(label_gpu_units, buf);
    } else {
        lv_label_set_text(label_cpu_units, "");
        lv_label_set_text(label_gpu_units, "");
    }

    // Atualiza Valores CPU
    if (data->cpu_title.length() > 0) {
        format_section_vals(buf, sizeof(buf), data->cpu_use, data->cpu_clock, data->cpu_temp, data->ram_use, data->freq_unit, data->mem_unit);
        lv_label_set_text(label_cpu_vals, buf);
    } else {
        lv_label_set_text(label_cpu_vals, "");
    }

    // GPU Text & Subtitles
    if (data->gpu_title.length() > 0) lv_label_set_text(label_gpu_title, data->gpu_title.c_str());
    lv_label_set_text(label_gpu_sub1, data->gpu_subtitle_1.c_str());
    lv_label_set_text(label_gpu_sub2, data->gpu_subtitle_2.c_str());

    // Atualiza Valores GPU
    if (data->gpu_title.length() > 0) {
        format_section_vals(buf, sizeof(buf), data->gpu_use, data->gpu_clock, data->gpu_temp, data->vram_use, data->freq_unit, data->mem_unit);
        lv_label_set_text(label_gpu_vals, buf);
    } else {
        lv_label_set_text(label_gpu_vals, "");
    }

    // Títulos de FPS
    if (data->fps_title.length() > 0) lv_label_set_text(label_fps_title, data->fps_title.c_str());
    if (data->fps_title.length() > 0) {
        lv_label_set_text(label_fps_unit, "fps");
    } else {
        lv_label_set_text(label_fps_unit, "");
    }

    // Atualiza Unidades de FPS Min e FT
    if (data->fps_min_unit.length() > 0) lv_label_set_text(label_fps_min_unit, data->fps_min_unit.c_str());
    else lv_label_set_text(label_fps_min_unit, "");

    if (data->fps_title.length() > 0) {
        lv_label_set_text(label_ft_unit, "ms");
    } else {
        lv_label_set_text(label_ft_unit, "");
    }

    // Gerenciamento de visibilidade das bolinhas indicadoras
    if (data->fps_title.length() > 0) {
        lv_obj_clear_flag(dot_fps, LV_OBJ_FLAG_HIDDEN);
        lv_obj_clear_flag(dot_ft, LV_OBJ_FLAG_HIDDEN);
    } else {
        lv_obj_add_flag(dot_fps, LV_OBJ_FLAG_HIDDEN);
        lv_obj_add_flag(dot_ft, LV_OBJ_FLAG_HIDDEN);
    }

    if (data->fps_min_unit.length() > 0) {
        lv_obj_clear_flag(dot_fps_min, LV_OBJ_FLAG_HIDDEN);
    } else {
        lv_obj_add_flag(dot_fps_min, LV_OBJ_FLAG_HIDDEN);
    }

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

    // Auto scaling
    int min_fps = INT_MAX, max_fps = INT_MIN;
    int min_ft  = INT_MAX, max_ft  = INT_MIN;
    for (int i = 0; i < history_count; i++) {
        if (fps_history[i] < min_fps) min_fps = fps_history[i];
        if (fps_history[i] > max_fps) max_fps = fps_history[i];
        if (ft_history[i] < min_ft) min_ft = ft_history[i];
        if (ft_history[i] > max_ft) max_ft = ft_history[i];
    }

    // Valor de FPS Atual
    if (data->fps_title.length() > 0) {
        snprintf(buf, sizeof(buf), "%d", data->fps);
        lv_label_set_text(label_fps_val, buf);
    } else {
        lv_label_set_text(label_fps_val, "");
    }

    // Valor de FPS Mínimo (exibe valor enviado pelo host se >= 0, senao exibe "--")
    if (data->fps_min_unit.length() > 0) {
        if (data->fps_min >= 0) {
            snprintf(buf, sizeof(buf), "%d", data->fps_min);
        } else {
            snprintf(buf, sizeof(buf), "--");
        }
        lv_label_set_text(label_fps_min_val, buf);
    } else {
        lv_label_set_text(label_fps_min_val, "");
    }

    // Valor de FT
    if (data->fps_title.length() > 0) {
        snprintf(buf, sizeof(buf), "%.0f", data->ft);
        lv_label_set_text(label_ft_val, buf);
    } else {
        lv_label_set_text(label_ft_val, "");
    }

    // ================ AUTO SCALING DINÂMICO DUAL (FPS + FT) ================
    int fps_margin = (max_fps - min_fps) / 5;
    if (fps_margin < 3) fps_margin = 3;
    int y_min_fps = (min_fps - fps_margin > 0) ? (min_fps - fps_margin) : 0;
    int y_max_fps = max_fps + fps_margin;

    lv_chart_set_range(chart_fps, LV_CHART_AXIS_PRIMARY_Y, y_min_fps, y_max_fps);
    lv_chart_set_next_value(chart_fps, ser_fps, data->fps);

    // Scaling FT
    int ft_margin = (max_ft - min_ft) / 5;
    if (ft_margin < 2) ft_margin = 2;
    int y_min_ft = (min_ft - ft_margin > 0) ? (min_ft - ft_margin) : 0;
    int y_max_ft = max_ft + ft_margin;

    lv_chart_set_range(chart_fps, LV_CHART_AXIS_SECONDARY_Y, y_min_ft, y_max_ft);
    lv_chart_set_next_value(chart_fps, ser_ft, (int)data->ft);
}
