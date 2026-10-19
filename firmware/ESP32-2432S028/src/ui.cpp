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
static lv_obj_t* label_cpu_vals[4];
static lv_obj_t* label_cpu_units[4];

// Labels da GPU
static lv_obj_t* label_gpu_title;
static lv_obj_t* label_gpu_sub1;
static lv_obj_t* label_gpu_sub2;
static lv_obj_t* label_gpu_vals[4];
static lv_obj_t* label_gpu_units[4];

// FPS (Framerate)
static lv_obj_t* label_fps_title;
static lv_obj_t* label_fps_val;
static lv_obj_t* label_fps_unit;

// FPS Mínimo
static lv_obj_t* label_fps_min_val;
static lv_obj_t* label_fps_min_unit;

// FG (Frame Generation)
static lv_obj_t* label_fg_val;
static lv_obj_t* label_fg_unit;

// FT (Frametime)
static lv_obj_t* label_ft_title;
static lv_obj_t* label_ft_val;
static lv_obj_t* label_ft_unit;

// Bolinhas indicadoras (Legenda)

static lv_obj_t* dot_fps_app;
static lv_obj_t* dot_fps_app_min;
static lv_obj_t* dot_fps_out;
static lv_obj_t* dot_fps_out_min;

// Gráfico Unificado (FPS App + Output)
static lv_obj_t* chart_fps;
static lv_chart_series_t* ser_fps_app;
static lv_chart_series_t* ser_fps_app_min;
static lv_chart_series_t* ser_fps_out;
static lv_chart_series_t* ser_fps_out_min;

// Buffers de Histórico para Auto-scaling de Y
static int fps_app_history[HISTORY_POINTS] = {0};
static int fps_app_min_history[HISTORY_POINTS] = {0};
static int fps_out_history[HISTORY_POINTS] = {0};
static int fps_out_min_history[HISTORY_POINTS] = {0};
static int history_count = 0;

void UI_Init() {
    lv_obj_t* scr = lv_scr_act();
    lv_obj_clean(scr);
    
    // Fundo preto puro
    lv_obj_set_style_bg_color(scr, lv_color_black(), 0);

    // Margens externas de 8px ao redor da tela (320x240) e 12px de espaço entre os blocos (rows)

    // ================= 1. SEÇÃO CPU (Primeira Linha: Y=12px .. 50px, Altura útil: 38px) =================
    img_cpu = lv_img_create(scr);
    lv_img_set_src(img_cpu, &cpu);
    lv_obj_align(img_cpu, LV_ALIGN_TOP_LEFT, 12, 11);

    label_cpu_title = lv_label_create(scr);
    lv_label_set_text(label_cpu_title, "");
    lv_obj_set_style_text_font(label_cpu_title, &lv_font_montserrat_18, 0);
    lv_obj_set_style_text_color(label_cpu_title, lv_color_white(), 0);
    lv_obj_align(label_cpu_title, LV_ALIGN_TOP_LEFT, 38, 12);


    // Subtítulo alinhado ao lado da segunda linha de dados (X=12px, Y=36px)
    label_cpu_sub1 = lv_label_create(scr);
    lv_label_set_text(label_cpu_sub1, "");
    lv_obj_set_style_text_font(label_cpu_sub1, &lv_font_montserrat_14, 0);
    lv_obj_set_style_text_color(label_cpu_sub1, lv_palette_main(LV_PALETTE_GREY), 0);
    lv_obj_align(label_cpu_sub1, LV_ALIGN_TOP_LEFT, 12, 36);

    // Segundo subtítulo ocultado por enquanto
    label_cpu_sub2 = lv_label_create(scr);
    lv_label_set_text(label_cpu_sub2, "");
    lv_obj_add_flag(label_cpu_sub2, LV_OBJ_FLAG_HIDDEN);

    // Criar labels em grid 2x2 para CPU (Valores Montserrat 16, Unidades Montserrat 12)
    for (int i = 0; i < 4; i++) {
        int col = (i >= 2) ? 1 : 0;
        int row = (i % 2 == 1) ? 1 : 0;
        
        int x_val_offset = (col == 0) ? -116 : -42;
        int x_unit = (col == 0) ? 208 : 282;
        int y_val = 12 + row * 22; // Alinhado com o título no Y=12px, com 6px de gap para a segunda linha (16 + 6 = 22)
        int y_unit = y_val + 3;

        label_cpu_vals[i] = lv_label_create(scr);
        lv_label_set_text(label_cpu_vals[i], "");
        lv_obj_set_style_text_font(label_cpu_vals[i], &lv_font_montserrat_16, 0);
        lv_obj_set_style_text_align(label_cpu_vals[i], LV_TEXT_ALIGN_RIGHT, 0);
        lv_obj_set_style_text_color(label_cpu_vals[i], lv_color_white(), 0);
        lv_obj_align(label_cpu_vals[i], LV_ALIGN_TOP_RIGHT, x_val_offset, y_val);

        label_cpu_units[i] = lv_label_create(scr);
        lv_label_set_text(label_cpu_units[i], "");
        lv_obj_set_style_text_font(label_cpu_units[i], &lv_font_montserrat_12, 0);
        lv_obj_set_style_text_color(label_cpu_units[i], lv_palette_main(LV_PALETTE_GREY), 0);
        lv_obj_align(label_cpu_units[i], LV_ALIGN_TOP_LEFT, x_unit, y_unit);
    }

    // ================= 2. SEÇÃO GPU (Segunda Linha: Y=62px .. 100px, Altura útil: 38px, Gap de 12px após a CPU) =================
    img_gpu = lv_img_create(scr);
    lv_img_set_src(img_gpu, &gpu);
    lv_obj_align(img_gpu, LV_ALIGN_TOP_LEFT, 12, 61);

    label_gpu_title = lv_label_create(scr);
    lv_label_set_text(label_gpu_title, "");
    lv_obj_set_style_text_font(label_gpu_title, &lv_font_montserrat_18, 0);
    lv_obj_set_style_text_color(label_gpu_title, lv_color_white(), 0);
    lv_obj_align(label_gpu_title, LV_ALIGN_TOP_LEFT, 38, 62);


    // Subtítulo alinhado ao lado da segunda linha de dados (X=12px, Y=86px)
    label_gpu_sub1 = lv_label_create(scr);
    lv_label_set_text(label_gpu_sub1, "");
    lv_obj_set_style_text_font(label_gpu_sub1, &lv_font_montserrat_14, 0);
    lv_obj_set_style_text_color(label_gpu_sub1, lv_palette_main(LV_PALETTE_GREY), 0);
    lv_obj_align(label_gpu_sub1, LV_ALIGN_TOP_LEFT, 12, 86);

    // Segundo subtítulo ocultado por enquanto
    label_gpu_sub2 = lv_label_create(scr);
    lv_label_set_text(label_gpu_sub2, "");
    lv_obj_add_flag(label_gpu_sub2, LV_OBJ_FLAG_HIDDEN);

    // Criar labels em grid 2x2 para GPU (Valores Montserrat 16, Unidades Montserrat 12)
    for (int i = 0; i < 4; i++) {
        int col = (i >= 2) ? 1 : 0;
        int row = (i % 2 == 1) ? 1 : 0;
        
        int x_val_offset = (col == 0) ? -116 : -42;
        int x_unit = (col == 0) ? 208 : 282;
        int y_val = 62 + row * 22; // Alinhado com o título no Y=62px, com 6px de gap
        int y_unit = y_val + 3;

        label_gpu_vals[i] = lv_label_create(scr);
        lv_label_set_text(label_gpu_vals[i], "");
        lv_obj_set_style_text_font(label_gpu_vals[i], &lv_font_montserrat_16, 0);
        lv_obj_set_style_text_align(label_gpu_vals[i], LV_TEXT_ALIGN_RIGHT, 0);
        lv_obj_set_style_text_color(label_gpu_vals[i], lv_color_white(), 0);
        lv_obj_align(label_gpu_vals[i], LV_ALIGN_TOP_RIGHT, x_val_offset, y_val);

        label_gpu_units[i] = lv_label_create(scr);
        lv_label_set_text(label_gpu_units[i], "");
        lv_obj_set_style_text_font(label_gpu_units[i], &lv_font_montserrat_12, 0);
        lv_obj_set_style_text_color(label_gpu_units[i], lv_palette_main(LV_PALETTE_GREY), 0);
        lv_obj_align(label_gpu_units[i], LV_ALIGN_TOP_LEFT, x_unit, y_unit);
     }

    // ================= 3. SEÇÃO UNIFICADA FPS (Terceira Linha: Y=112px .. 228px, Altura útil: 116px, Gap de 12px após a GPU) =================
    // Ícone FPS posicionado acima do gráfico no lado esquerdo -> X=12px, Y=111px
    img_fps = lv_img_create(scr);
    lv_img_set_src(img_fps, &framerate);
    lv_obj_align(img_fps, LV_ALIGN_TOP_LEFT, 12, 111);

    // Título FPS acima do gráfico -> X=38px, Y=112px (Fonte 18)
    label_fps_title = lv_label_create(scr);
    lv_label_set_text(label_fps_title, "");
    lv_obj_set_style_text_font(label_fps_title, &lv_font_montserrat_18, 0);
    lv_obj_set_style_text_color(label_fps_title, lv_color_white(), 0);
    lv_obj_align(label_fps_title, LV_ALIGN_TOP_LEFT, 38, 112);

    // Ícone e Título FT (ocultados da tela)
    img_ft = lv_img_create(scr);
    lv_img_set_src(img_ft, &frametime);
    lv_obj_add_flag(img_ft, LV_OBJ_FLAG_HIDDEN);

    label_ft_title = lv_label_create(scr);
    lv_label_set_text(label_ft_title, "");
    lv_obj_add_flag(label_ft_title, LV_OBJ_FLAG_HIDDEN);

    // --- COLUNA DE UNIDADES (Alinhada à direita em X=282px, Fonte Montserrat 12, Y offset de +3px) ---
    label_fps_unit = lv_label_create(scr);
    lv_label_set_text(label_fps_unit, "");
    lv_obj_set_style_text_font(label_fps_unit, &lv_font_montserrat_12, 0);
    lv_obj_set_style_text_color(label_fps_unit, lv_palette_main(LV_PALETTE_GREY), 0);
    lv_obj_align(label_fps_unit, LV_ALIGN_TOP_LEFT, 282, 137);

    label_fps_min_unit = lv_label_create(scr);
    lv_label_set_text(label_fps_min_unit, "");
    lv_obj_set_style_text_font(label_fps_min_unit, &lv_font_montserrat_12, 0);
    lv_obj_set_style_text_color(label_fps_min_unit, lv_palette_main(LV_PALETTE_GREY), 0);
    lv_obj_align(label_fps_min_unit, LV_ALIGN_TOP_LEFT, 282, 159);

    label_fg_unit = lv_label_create(scr);
    lv_label_set_text(label_fg_unit, "");
    lv_obj_set_style_text_font(label_fg_unit, &lv_font_montserrat_12, 0);
    lv_obj_set_style_text_color(label_fg_unit, lv_palette_main(LV_PALETTE_GREY), 0);
    lv_obj_align(label_fg_unit, LV_ALIGN_TOP_LEFT, 282, 181);

    label_ft_unit = lv_label_create(scr);
    lv_label_set_text(label_ft_unit, "");
    lv_obj_set_style_text_font(label_ft_unit, &lv_font_montserrat_12, 0);
    lv_obj_set_style_text_color(label_ft_unit, lv_palette_main(LV_PALETTE_GREY), 0);
    lv_obj_align(label_ft_unit, LV_ALIGN_TOP_LEFT, 282, 203);

    // --- COLUNA DE VALORES (Alinhados à direita terminando em X=278px / offset -42px, Fonte Montserrat 16) ---
    label_fps_val = lv_label_create(scr);
    lv_label_set_text(label_fps_val, "");
    lv_obj_set_style_text_font(label_fps_val, &lv_font_montserrat_16, 0);
    lv_obj_set_style_text_align(label_fps_val, LV_TEXT_ALIGN_RIGHT, 0);
    lv_obj_set_style_text_color(label_fps_val, lv_color_white(), 0);
    lv_obj_align(label_fps_val, LV_ALIGN_TOP_RIGHT, -42, 134);

    label_fps_min_val = lv_label_create(scr);
    lv_label_set_text(label_fps_min_val, "");
    lv_obj_set_style_text_font(label_fps_min_val, &lv_font_montserrat_16, 0);
    lv_obj_set_style_text_align(label_fps_min_val, LV_TEXT_ALIGN_RIGHT, 0);
    lv_obj_set_style_text_color(label_fps_min_val, lv_color_white(), 0);
    lv_obj_align(label_fps_min_val, LV_ALIGN_TOP_RIGHT, -42, 156);

    label_fg_val = lv_label_create(scr);
    lv_label_set_text(label_fg_val, "");
    lv_obj_set_style_text_font(label_fg_val, &lv_font_montserrat_16, 0);
    lv_obj_set_style_text_align(label_fg_val, LV_TEXT_ALIGN_RIGHT, 0);
    lv_obj_set_style_text_color(label_fg_val, lv_color_white(), 0);
    lv_obj_align(label_fg_val, LV_ALIGN_TOP_RIGHT, -42, 178);

    label_ft_val = lv_label_create(scr);
    lv_label_set_text(label_ft_val, "");
    lv_obj_set_style_text_font(label_ft_val, &lv_font_montserrat_16, 0);
    lv_obj_set_style_text_align(label_ft_val, LV_TEXT_ALIGN_RIGHT, 0);
    lv_obj_set_style_text_color(label_ft_val, lv_color_white(), 0);
    lv_obj_align(label_ft_val, LV_ALIGN_TOP_RIGHT, -42, 200);

    // --- 4 BOLINHAS DE LEGENDA (Alinhadas em coluna fixa em X=236px) ---
    // Row 1 (Y=139): fps_out
    dot_fps_out = lv_obj_create(scr);
    lv_obj_remove_style_all(dot_fps_out);
    lv_obj_set_size(dot_fps_out, 6, 6);
    lv_obj_set_style_radius(dot_fps_out, LV_RADIUS_CIRCLE, 0);
    lv_obj_set_style_bg_opa(dot_fps_out, LV_OPA_COVER, 0);
    lv_obj_align(dot_fps_out, LV_ALIGN_TOP_LEFT, 236, 139);

    // Row 2 (Y=161): fps_out_min
    dot_fps_out_min = lv_obj_create(scr);
    lv_obj_remove_style_all(dot_fps_out_min);
    lv_obj_set_size(dot_fps_out_min, 6, 6);
    lv_obj_set_style_radius(dot_fps_out_min, LV_RADIUS_CIRCLE, 0);
    lv_obj_set_style_bg_opa(dot_fps_out_min, LV_OPA_COVER, 0);
    lv_obj_align(dot_fps_out_min, LV_ALIGN_TOP_LEFT, 236, 161);

    // Row 3 (Y=183): fps_app
    dot_fps_app = lv_obj_create(scr);
    lv_obj_remove_style_all(dot_fps_app);
    lv_obj_set_size(dot_fps_app, 6, 6);
    lv_obj_set_style_radius(dot_fps_app, LV_RADIUS_CIRCLE, 0);
    lv_obj_set_style_bg_opa(dot_fps_app, LV_OPA_COVER, 0);
    lv_obj_align(dot_fps_app, LV_ALIGN_TOP_LEFT, 236, 183);

    // Row 4 (Y=205): fps_app_min
    dot_fps_app_min = lv_obj_create(scr);
    lv_obj_remove_style_all(dot_fps_app_min);
    lv_obj_set_size(dot_fps_app_min, 6, 6);
    lv_obj_set_style_radius(dot_fps_app_min, LV_RADIUS_CIRCLE, 0);
    lv_obj_set_style_bg_opa(dot_fps_app_min, LV_OPA_COVER, 0);
    lv_obj_align(dot_fps_app_min, LV_ALIGN_TOP_LEFT, 236, 205);



    // --- GRÁFICO UNIFICADO DE FPS (4 Séries de Linhas) ---
    chart_fps = lv_chart_create(scr);
    lv_obj_set_size(chart_fps, 212, 94);
    lv_obj_align(chart_fps, LV_ALIGN_TOP_LEFT, 12, 134);
    
    lv_obj_set_style_bg_opa(chart_fps, LV_OPA_TRANSP, 0);
    lv_obj_set_style_border_width(chart_fps, 0, 0);
    lv_obj_set_style_pad_all(chart_fps, 0, 0);
    lv_chart_set_div_line_count(chart_fps, 0, 0);
    
    lv_obj_set_style_pad_left(chart_fps, 0, LV_PART_MAIN);
    lv_obj_set_style_pad_right(chart_fps, 0, LV_PART_MAIN);
    lv_obj_set_style_pad_top(chart_fps, 0, LV_PART_MAIN);
    lv_obj_set_style_pad_bottom(chart_fps, 0, LV_PART_MAIN);
    
    lv_chart_set_type(chart_fps, LV_CHART_TYPE_LINE);
    lv_obj_set_style_bg_opa(chart_fps, LV_OPA_50, LV_PART_ITEMS);
    lv_obj_set_style_size(chart_fps, 0, LV_PART_INDICATOR);
    lv_chart_set_point_count(chart_fps, HISTORY_POINTS);
    
    ser_fps_app     = lv_chart_add_series(chart_fps, lv_color_hex(0x00E676), LV_CHART_AXIS_PRIMARY_Y);
    ser_fps_app_min = lv_chart_add_series(chart_fps, lv_color_hex(0x00A354), LV_CHART_AXIS_PRIMARY_Y);
    ser_fps_out     = lv_chart_add_series(chart_fps, lv_color_hex(0x00B0FF), LV_CHART_AXIS_PRIMARY_Y);
    ser_fps_out_min = lv_chart_add_series(chart_fps, lv_color_hex(0x0277BD), LV_CHART_AXIS_PRIMARY_Y);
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
    for (int i = 0; i < 4; i++) {
        lv_obj_set_style_text_color(label_cpu_vals[i],  color_vals, 0);
        lv_obj_set_style_text_color(label_cpu_units[i], parse_hex_color(data->cpu_units_color, lv_palette_main(LV_PALETTE_GREY)), 0);
    }

    lv_obj_set_style_img_recolor(img_cpu, parse_hex_color(data->cpu_icon_color, lv_color_hex(0x00E5FF)), 0);
    lv_obj_set_style_img_recolor_opa(img_cpu, LV_OPA_COVER, 0);

    // 2. GPU Colors
    lv_obj_set_style_text_color(label_gpu_title, parse_hex_color(data->gpu_title_color, lv_color_white()), 0);
    lv_obj_set_style_text_color(label_gpu_sub1,  parse_hex_color(data->gpu_subtitle_1_color, lv_palette_main(LV_PALETTE_GREY)), 0);
    lv_obj_set_style_text_color(label_gpu_sub2,  parse_hex_color(data->gpu_subtitle_2_color, lv_palette_main(LV_PALETTE_GREY)), 0);
    for (int i = 0; i < 4; i++) {
        lv_obj_set_style_text_color(label_gpu_vals[i],  color_vals, 0);
        lv_obj_set_style_text_color(label_gpu_units[i], parse_hex_color(data->gpu_units_color, lv_palette_main(LV_PALETTE_GREY)), 0);
    }

    lv_obj_set_style_img_recolor(img_gpu, parse_hex_color(data->gpu_icon_color, lv_color_hex(0xFF5252)), 0);
    lv_obj_set_style_img_recolor_opa(img_gpu, LV_OPA_COVER, 0);

    // 3. FPS / Frame Colors
    lv_color_t color_frame_val  = parse_hex_color(data->frame_val_color, lv_color_white());
    lv_color_t color_frame_unit = parse_hex_color(data->frame_unit_color, lv_palette_main(LV_PALETTE_GREY));


    lv_obj_set_style_text_color(label_fps_title,    parse_hex_color(data->fps_title_color, lv_color_white()), 0);
    lv_obj_set_style_text_color(label_fps_val,      color_frame_val, 0);
    lv_obj_set_style_text_color(label_fps_unit,     color_frame_unit, 0);
    lv_obj_set_style_text_color(label_fps_min_val,  color_frame_val, 0);
    lv_obj_set_style_text_color(label_fps_min_unit, color_frame_unit, 0);

    // Cores das linhas do gráfico
    ser_fps_app->color     = parse_hex_color(data->fps_app_chart_color, lv_color_hex(0x00E676));
    ser_fps_app_min->color = parse_hex_color(data->fps_app_min_chart_color, lv_color_hex(0x00A354));
    ser_fps_out->color     = parse_hex_color(data->fps_out_chart_color, lv_color_hex(0x00B0FF));
    ser_fps_out_min->color = parse_hex_color(data->fps_out_min_chart_color, lv_color_hex(0x0277BD));

    // Bolinhas com as MESMAS CORES das linhas do gráfico correspondente
    lv_obj_set_style_bg_color(dot_fps_app,     ser_fps_app->color, 0);
    lv_obj_set_style_bg_color(dot_fps_app_min, ser_fps_app_min->color, 0);
    lv_obj_set_style_bg_color(dot_fps_out,     ser_fps_out->color, 0);
    lv_obj_set_style_bg_color(dot_fps_out_min, ser_fps_out_min->color, 0);

    lv_obj_set_style_img_recolor(img_fps, parse_hex_color(data->fps_icon_color, lv_color_hex(0x00E676)), 0);
    lv_obj_set_style_img_recolor_opa(img_fps, LV_OPA_COVER, 0);

    // 5. FG Colors
    lv_obj_set_style_text_color(label_fg_val,  color_frame_val, 0);
    lv_obj_set_style_text_color(label_fg_unit, color_frame_unit, 0);

    // 4. FT Colors
    lv_obj_set_style_text_color(label_ft_title, parse_hex_color(data->ft_title_color, lv_color_white()), 0);
    lv_obj_set_style_text_color(label_ft_val,   color_frame_val, 0);
    lv_obj_set_style_text_color(label_ft_unit,  color_frame_unit, 0);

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

    // Atualiza Unidades & Valores da CPU
    if (data->cpu_title.length() > 0) {
        lv_label_set_text(label_cpu_units[0], "%");
        lv_label_set_text(label_cpu_units[1], data->mem_unit.c_str());
        lv_label_set_text(label_cpu_units[2], formatted_temp_unit.c_str());
        lv_label_set_text(label_cpu_units[3], data->freq_unit.c_str());

        snprintf(buf, sizeof(buf), "%d", data->cpu_use);
        lv_label_set_text(label_cpu_vals[0], buf);

        if (data->mem_unit.equalsIgnoreCase("MB")) {
            snprintf(buf, sizeof(buf), "%.0f", data->ram_use);
        } else {
            snprintf(buf, sizeof(buf), "%.1f", data->ram_use);
        }
        lv_label_set_text(label_cpu_vals[1], buf);

        snprintf(buf, sizeof(buf), "%d", data->cpu_temp);
        lv_label_set_text(label_cpu_vals[2], buf);

        if (data->freq_unit.equalsIgnoreCase("GHz")) {
            snprintf(buf, sizeof(buf), "%.2f", data->cpu_clock);
        } else {
            snprintf(buf, sizeof(buf), "%.0f", data->cpu_clock);
        }
        lv_label_set_text(label_cpu_vals[3], buf);
    } else {
        for (int i = 0; i < 4; i++) {
            lv_label_set_text(label_cpu_vals[i], "");
            lv_label_set_text(label_cpu_units[i], "");
        }
    }

    // GPU Text & Subtitles
    if (data->gpu_title.length() > 0) lv_label_set_text(label_gpu_title, data->gpu_title.c_str());
    lv_label_set_text(label_gpu_sub1, data->gpu_subtitle_1.c_str());
    lv_label_set_text(label_gpu_sub2, data->gpu_subtitle_2.c_str());

    // Atualiza Unidades & Valores da GPU
    if (data->gpu_title.length() > 0) {
        lv_label_set_text(label_gpu_units[0], "%");
        lv_label_set_text(label_gpu_units[1], data->mem_unit.c_str());
        lv_label_set_text(label_gpu_units[2], formatted_temp_unit.c_str());
        lv_label_set_text(label_gpu_units[3], data->freq_unit.c_str());

        snprintf(buf, sizeof(buf), "%d", data->gpu_use);
        lv_label_set_text(label_gpu_vals[0], buf);

        if (data->mem_unit.equalsIgnoreCase("MB")) {
            snprintf(buf, sizeof(buf), "%.0f", data->vram_use);
        } else {
            snprintf(buf, sizeof(buf), "%.1f", data->vram_use);
        }
        lv_label_set_text(label_gpu_vals[1], buf);

        snprintf(buf, sizeof(buf), "%d", data->gpu_temp);
        lv_label_set_text(label_gpu_vals[2], buf);

        if (data->freq_unit.equalsIgnoreCase("GHz")) {
            snprintf(buf, sizeof(buf), "%.2f", data->gpu_clock);
        } else {
            snprintf(buf, sizeof(buf), "%.0f", data->gpu_clock);
        }
        lv_label_set_text(label_gpu_vals[3], buf);
    } else {
        for (int i = 0; i < 4; i++) {
            lv_label_set_text(label_gpu_vals[i], "");
            lv_label_set_text(label_gpu_units[i], "");
        }
    }

    // Título de FPS
    if (data->fps_title.length() > 0) lv_label_set_text(label_fps_title, data->fps_title.c_str());

    // --- REORDENAÇÃO DAS LINHAS (Cima para Baixo: fps_out, fps_out_min, fps_app, fps_app_min) ---

    // 1. Row 1: fps_out
    if (data->fps_title.length() > 0 && data->fps_out > 0) {
        snprintf(buf, sizeof(buf), "%d", data->fps_out);
        lv_label_set_text(label_fps_val, buf);
        lv_label_set_text(label_fps_unit, "fps");
        lv_obj_clear_flag(dot_fps_out, LV_OBJ_FLAG_HIDDEN);
    } else {
        lv_label_set_text(label_fps_val, "");
        lv_label_set_text(label_fps_unit, "");
        lv_obj_add_flag(dot_fps_out, LV_OBJ_FLAG_HIDDEN);
    }

    // 2. Row 2: fps_out_min
    if (data->fps_title.length() > 0 && data->fps_out_min >= 0) {
        snprintf(buf, sizeof(buf), "%d", data->fps_out_min);
        lv_label_set_text(label_fps_min_val, buf);
        lv_label_set_text(label_fps_min_unit, data->fps_min_unit.length() > 0 ? data->fps_min_unit.c_str() : "min");
        lv_obj_clear_flag(dot_fps_out_min, LV_OBJ_FLAG_HIDDEN);
    } else {
        lv_label_set_text(label_fps_min_val, "");
        lv_label_set_text(label_fps_min_unit, "");
        lv_obj_add_flag(dot_fps_out_min, LV_OBJ_FLAG_HIDDEN);
    }

    // 3 & 4. Rows 3 & 4: fps_app e fps_app_min (Exibidos APENAS quando fg_active == true)
    if (data->fg_active) {
        // Row 3: fps_app
        snprintf(buf, sizeof(buf), "%d", data->fps_app);
        lv_label_set_text(label_fg_val, buf);
        lv_label_set_text(label_fg_unit, "app");
        lv_obj_clear_flag(dot_fps_app, LV_OBJ_FLAG_HIDDEN);

        // Row 4: fps_app_min
        int display_fps_app_min = (data->fps_app_min >= 0) ? data->fps_app_min : data->fps_app;
        snprintf(buf, sizeof(buf), "%d", display_fps_app_min);
        lv_label_set_text(label_ft_val, buf);
        lv_label_set_text(label_ft_unit, "min");
        lv_obj_clear_flag(dot_fps_app_min, LV_OBJ_FLAG_HIDDEN);
    } else {
        // Oculta completamente bolinhas, valores e símbolos quando fg_active == false
        lv_label_set_text(label_fg_val, "");
        lv_label_set_text(label_fg_unit, "");
        lv_obj_add_flag(dot_fps_app, LV_OBJ_FLAG_HIDDEN);

        lv_label_set_text(label_ft_val, "");
        lv_label_set_text(label_ft_unit, "");
        lv_obj_add_flag(dot_fps_app_min, LV_OBJ_FLAG_HIDDEN);
    }

    // Atualiza histórico em Ring Buffer
    if (history_count < HISTORY_POINTS) {
        fps_app_history[history_count]     = data->fps_app;
        fps_app_min_history[history_count] = (data->fps_app_min >= 0) ? data->fps_app_min : data->fps_app;
        fps_out_history[history_count]     = (data->fps_out > 0) ? data->fps_out : data->fps_app;
        fps_out_min_history[history_count] = (data->fps_out_min >= 0) ? data->fps_out_min : fps_out_history[history_count];
        history_count++;
    } else {
        for (int i = 0; i < HISTORY_POINTS - 1; i++) {
            fps_app_history[i]     = fps_app_history[i + 1];
            fps_app_min_history[i] = fps_app_min_history[i + 1];
            fps_out_history[i]     = fps_out_history[i + 1];
            fps_out_min_history[i] = fps_out_min_history[i + 1];
        }
        fps_app_history[HISTORY_POINTS - 1]     = data->fps_app;
        fps_app_min_history[HISTORY_POINTS - 1] = (data->fps_app_min >= 0) ? data->fps_app_min : data->fps_app;
        fps_out_history[HISTORY_POINTS - 1]     = (data->fps_out > 0) ? data->fps_out : data->fps_app;
        fps_out_min_history[HISTORY_POINTS - 1] = (data->fps_out_min >= 0) ? data->fps_out_min : fps_out_history[HISTORY_POINTS - 1];
    }

    // Auto scaling dinâmico considerando as séries ativas
    int min_fps = INT_MAX, max_fps = INT_MIN;
    for (int i = 0; i < history_count; i++) {
        if (fps_out_history[i] > 0 && fps_out_history[i] < min_fps) min_fps = fps_out_history[i];
        if (fps_out_min_history[i] > 0 && fps_out_min_history[i] < min_fps) min_fps = fps_out_min_history[i];

        if (fps_out_history[i] > max_fps) max_fps = fps_out_history[i];
        if (fps_out_min_history[i] > max_fps) max_fps = fps_out_min_history[i];

        if (data->fg_active) {
            if (fps_app_history[i] > 0 && fps_app_history[i] < min_fps) min_fps = fps_app_history[i];
            if (fps_app_min_history[i] > 0 && fps_app_min_history[i] < min_fps) min_fps = fps_app_min_history[i];

            if (fps_app_history[i] > max_fps) max_fps = fps_app_history[i];
            if (fps_app_min_history[i] > max_fps) max_fps = fps_app_min_history[i];
        }
    }

    if (min_fps == INT_MAX) min_fps = 0;
    if (max_fps == INT_MIN) max_fps = 60;

    // ================ PLOTAGEM NO GRÁFICO ================
    int fps_margin = (max_fps - min_fps) / 5;
    if (fps_margin < 3) fps_margin = 3;
    int y_min_fps = (min_fps - fps_margin > 0) ? (min_fps - fps_margin) : 0;
    int y_max_fps = max_fps + fps_margin;

    lv_chart_set_range(chart_fps, LV_CHART_AXIS_PRIMARY_Y, y_min_fps, y_max_fps);

    // Plota as séries principais (fps_out e fps_out_min)
    lv_chart_set_next_value(chart_fps, ser_fps_out, (data->fps_out > 0) ? data->fps_out : LV_CHART_POINT_NONE);
    lv_chart_set_next_value(chart_fps, ser_fps_out_min, (data->fps_out_min >= 0) ? data->fps_out_min : LV_CHART_POINT_NONE);

    // Plota as séries de app (fps_app e fps_app_min) APENAS se fg_active == true
    if (data->fg_active) {
        lv_chart_set_next_value(chart_fps, ser_fps_app, data->fps_app);
        lv_chart_set_next_value(chart_fps, ser_fps_app_min, (data->fps_app_min >= 0) ? data->fps_app_min : data->fps_app);
    } else {
        lv_chart_set_next_value(chart_fps, ser_fps_app, LV_CHART_POINT_NONE);
        lv_chart_set_next_value(chart_fps, ser_fps_app_min, LV_CHART_POINT_NONE);
    }
}



