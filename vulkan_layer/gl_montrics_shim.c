#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <sys/socket.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#include <unistd.h>
#include <stdbool.h>
#include <stdarg.h>
#include <pthread.h>
#include <math.h>
#include <dlfcn.h>

// Shim OpenGL (GLX/EGL) via LD_PRELOAD que emite o mesmo payload canonico da
// camada Vulkan. O nucleo de medicao abaixo e copiado de vk_montrics_layer.c
// (janela de 1 s, descarte por gap > IDLE_GAP_RESET_MS, 1% low pelos maiores
// frametimes, formatacao decimal com ponto independente de locale).

static int debug_logging_state = -1;

static bool is_debug_logging_enabled(void)
{
    if (debug_logging_state < 0)
    {
        const char *env = getenv("MONTRICS_GL_DEBUG");
        debug_logging_state = (env && strcmp(env, "1") == 0) ? 1 : 0;
    }
    return debug_logging_state == 1;
}

static void log_msg(const char *format, ...)
{
    if (!is_debug_logging_enabled())
    {
        return;
    }

    char log_path[512];
    const char *home = getenv("HOME");
    if (home)
    {
        snprintf(log_path, sizeof(log_path), "%s/montrics_gl.log", home);
    }
    else
    {
        strcpy(log_path, "/tmp/montrics_gl.log");
    }
    FILE *f = fopen(log_path, "a");
    if (f)
    {
        va_list args;
        va_start(args, format);
        fprintf(f, "[Montrics GL Shim] ");
        vfprintf(f, format, args);
        fprintf(f, "\n");
        va_end(args);
        fclose(f);
    }
}

static int gl_enabled_state = -1;

static bool is_gl_enabled(void)
{
    if (gl_enabled_state < 0)
    {
        const char *env = getenv("MONTRICS_GL_ENABLE");
        gl_enabled_state = (env && strcmp(env, "1") == 0) ? 1 : 0;
    }
    return gl_enabled_state == 1;
}

#define MAX_SAMPLE_FRAMES 4096
// Intervalo entre trocas de buffer acima deste limiar e tratado como
// descontinuidade (alt-tab, pause) e reinicia a janela de medicao.
#define IDLE_GAP_RESET_MS 250.0

static pthread_mutex_t g_telemetry_mutex = PTHREAD_MUTEX_INITIALIZER;

static struct timespec window_start_time = {0};
static int window_out_frames = 0;
static struct timespec last_out_instant = {0};
static double out_ft_samples[MAX_SAMPLE_FRAMES];
static int out_ft_sample_count = 0;

static int compare_doubles_desc(const void *a, const void *b)
{
    double da = *(const double *)a;
    double db = *(const double *)b;
    if (da < db)
        return 1;
    if (da > db)
        return -1;
    return 0;
}

static int udp_socket = -1;
static struct sockaddr_in server_addr;
static bool network_initialized = false;
static int target_port = 9881;

#define DEFAULT_MONTRICS_PORT 9881

// Chamado com g_telemetry_mutex adquirido.
static void init_network_locked(void)
{
    if (network_initialized)
        return;
    network_initialized = true;

    target_port = DEFAULT_MONTRICS_PORT;

    const char *env_port = getenv("MONTRICS_LAYER_PORT");
    if (env_port)
    {
        int p = atoi(env_port);
        if (p > 0)
            target_port = p;
    }

    udp_socket = socket(AF_INET, SOCK_DGRAM, 0);
    if (udp_socket >= 0)
    {
        memset(&server_addr, 0, sizeof(server_addr));
        server_addr.sin_family = AF_INET;
        server_addr.sin_port = htons(target_port);
        server_addr.sin_addr.s_addr = inet_addr("127.0.0.1");
    }
}

// Envia o payload canonico com fps_app = fps_out, fps_app_min = fps_out_min e
// fg_active = false (sem sinal observavel de Frame Generation em OpenGL).
// Chamado com g_telemetry_mutex adquirido.
static bool send_telemetry_locked(int fps_out, int fps_out_min, double ft_out_ms,
                                  char *debug_copy, size_t debug_copy_size)
{
    if (udp_socket < 0)
        return false;

    // Formata floats com separador decimal ponto, independente de locale.
    int ft_int = (int)ft_out_ms;
    int ft_dec = (int)round((ft_out_ms - ft_int) * 100.0);
    if (ft_dec >= 100) { ft_int += 1; ft_dec = 0; }
    if (ft_dec < 0) ft_dec = 0;

    int fps_out_min_safe = (fps_out_min >= 0) ? fps_out_min : 0;
    int fps_out_value = (fps_out >= 0) ? fps_out : 0;

    char buffer[256];
    snprintf(buffer, sizeof(buffer),
             "{\"fps_app\":%d,\"fps_app_min\":%d,\"ft_app\":%d.%02d,\"fps_out\":%d,\"fps_out_min\":%d,\"ft_out\":%d.%02d,\"fg_active\":false}",
             fps_out_value, fps_out_min_safe, ft_int, ft_dec,
             fps_out_value, fps_out_min_safe, ft_int, ft_dec);

    sendto(udp_socket, buffer, strlen(buffer), 0, (struct sockaddr *)&server_addr, sizeof(server_addr));

    if (debug_copy && debug_copy_size > 0 && is_debug_logging_enabled())
    {
        snprintf(debug_copy, debug_copy_size, "%s", buffer);
        return true;
    }
    return false;
}

static int calc_1pct_low(double *samples, int count, int default_fps)
{
    if (count <= 0)
        return default_fps;
    qsort(samples, count, sizeof(double), compare_doubles_desc);
    int k = (int)(count * 0.01);
    if (k < 1)
        k = 1;
    double sum = 0.0;
    for (int i = 0; i < k; i++)
    {
        sum += samples[i];
    }
    double avg = sum / k;
    return (avg > 0.0) ? (int)(1000.0 / avg) : default_fps;
}

// Registra um quadro na janela corrente. Se a janela fechar, copia o payload
// enviado para debug_copy (apenas com MONTRICS_GL_DEBUG=1) e retorna true; o
// chamador grava o log ja fora do mutex e depois de delegar ao swap real.
static bool record_frame(char *debug_copy, size_t debug_copy_size)
{
    if (debug_copy && debug_copy_size > 0)
        debug_copy[0] = '\0';
    if (!is_gl_enabled())
        return false;

    struct timespec current_time;
    clock_gettime(CLOCK_MONOTONIC, &current_time);

    bool has_debug_payload = false;

    pthread_mutex_lock(&g_telemetry_mutex);

    init_network_locked();

    if (window_start_time.tv_sec == 0 && window_start_time.tv_nsec == 0)
    {
        window_start_time = current_time;
    }

    double current_ft_out = 0.0;
    bool have_ft = false;

    if (last_out_instant.tv_sec != 0 || last_out_instant.tv_nsec != 0)
    {
        double dt = (current_time.tv_sec - last_out_instant.tv_sec) +
                    (current_time.tv_nsec - last_out_instant.tv_nsec) / 1e9;
        if (dt > IDLE_GAP_RESET_MS / 1000.0)
        {
            // Descontinuidade: descarta a janela corrente sem emitir pacote.
            // O swap atual inicia uma nova janela.
            window_start_time = current_time;
            window_out_frames = 0;
            out_ft_sample_count = 0;
            current_ft_out = 0.0;
            have_ft = false;
        }
        else if (dt > 0.0)
        {
            current_ft_out = dt * 1000.0;
            have_ft = true;
            if (out_ft_sample_count < MAX_SAMPLE_FRAMES)
            {
                out_ft_samples[out_ft_sample_count++] = current_ft_out;
            }
        }
    }
    last_out_instant = current_time;
    window_out_frames++;

    double window_elapsed = (current_time.tv_sec - window_start_time.tv_sec) +
                            (current_time.tv_nsec - window_start_time.tv_nsec) / 1e9;

    if (window_elapsed >= 1.0)
    {
        int calc_fps_out = (int)round(window_out_frames / window_elapsed);
        int calc_fps_out_min = calc_1pct_low(out_ft_samples, out_ft_sample_count, calc_fps_out);
        double ft_out = have_ft ? current_ft_out : 0.0;

        has_debug_payload = send_telemetry_locked(calc_fps_out, calc_fps_out_min, ft_out,
                                                  debug_copy, debug_copy_size);

        window_out_frames = 0;
        out_ft_sample_count = 0;
        window_start_time = current_time;
    }

    pthread_mutex_unlock(&g_telemetry_mutex);
    return has_debug_payload;
}


// ---------------------------------------------------------------------------
// Resolucao dos simbolos reais (RTLD_NEXT) e interposicao
// ---------------------------------------------------------------------------

typedef void (*glXSwapBuffers_fn)(void *dpy, unsigned long drawable);
typedef void (*glXSwapBuffersWithDamage_fn)(void *dpy, unsigned long drawable, const int *rectangles, int nrectangles);
typedef int (*eglSwapBuffers_fn)(void *display, void *surface);
typedef int (*eglSwapBuffersWithDamage_fn)(void *display, void *surface, const int *rects, int nrects);
typedef void *(*glXGetProcAddress_fn)(const unsigned char *procName);
typedef void *(*eglGetProcAddress_fn)(const char *procname);
typedef void *(*dlsym_fn)(void *handle, const char *symbol);
typedef void (*sdl_gl_swap_fn)(void *window);

static glXSwapBuffers_fn real_glXSwapBuffers = NULL;
static glXSwapBuffersWithDamage_fn real_glXSwapBuffersWithDamageKHR = NULL;
static glXSwapBuffersWithDamage_fn real_glXSwapBuffersWithDamageEXT = NULL;
static eglSwapBuffers_fn real_eglSwapBuffers = NULL;
static eglSwapBuffersWithDamage_fn real_eglSwapBuffersWithDamageKHR = NULL;
static eglSwapBuffersWithDamage_fn real_eglSwapBuffersWithDamageEXT = NULL;
static glXGetProcAddress_fn real_glXGetProcAddress = NULL;
static glXGetProcAddress_fn real_glXGetProcAddressARB = NULL;
static eglGetProcAddress_fn real_eglGetProcAddress = NULL;
static sdl_gl_swap_fn real_SDL_GL_SwapWindow = NULL;
static __thread int in_sdl_swap = 0;

static dlsym_fn real_dlsym_ptr = NULL;
static __thread int in_real_dlsym_resolution = 0;

// Resolve o dlsym real via dlvsym(RTLD_NEXT) com guarda de recursao, sem
// passar pelo nosso proprio interposer de dlsym.
static dlsym_fn get_real_dlsym(void)
{
    if (real_dlsym_ptr)
        return real_dlsym_ptr;
    if (in_real_dlsym_resolution)
        return NULL;
    in_real_dlsym_resolution = 1;
    void *p = dlvsym(RTLD_NEXT, "dlsym", "GLIBC_2.2.5");
    in_real_dlsym_resolution = 0;
    real_dlsym_ptr = (dlsym_fn)p;
    return real_dlsym_ptr;
}

// SDL/FNA3D chamam SDL_GL_SwapWindow; o hook abaixo cobre a troca sem
// precisar interpor dlsym, que quebra a cadeia do Steam runtime.
static volatile int glx_symbols_resolved = 0;
static volatile int egl_symbols_resolved = 0;
static volatile int sdl_symbols_resolved = 0;
static volatile int hooks_logging_pending = 0;

static void resolve_glx_symbols(void)
{
    if (__atomic_load_n(&glx_symbols_resolved, __ATOMIC_ACQUIRE))
        return;
    dlsym_fn real_dl = get_real_dlsym();
    if (!real_dl)
        return;
    void *scope = RTLD_NEXT;
    if (!real_glXSwapBuffers)
        real_glXSwapBuffers = (glXSwapBuffers_fn)real_dl(scope, "glXSwapBuffers");
    if (!real_glXSwapBuffersWithDamageKHR)
        real_glXSwapBuffersWithDamageKHR = (glXSwapBuffersWithDamage_fn)real_dl(scope, "glXSwapBuffersWithDamageKHR");
    if (!real_glXSwapBuffersWithDamageEXT)
        real_glXSwapBuffersWithDamageEXT = (glXSwapBuffersWithDamage_fn)real_dl(scope, "glXSwapBuffersWithDamageEXT");
    if (!real_glXGetProcAddress)
        real_glXGetProcAddress = (glXGetProcAddress_fn)real_dl(scope, "glXGetProcAddress");
    if (!real_glXGetProcAddressARB)
        real_glXGetProcAddressARB = (glXGetProcAddress_fn)real_dl(scope, "glXGetProcAddressARB");
    if (!real_glXSwapBuffers && real_glXGetProcAddressARB)
        real_glXSwapBuffers = (glXSwapBuffers_fn)real_glXGetProcAddressARB((const unsigned char *)"glXSwapBuffers");
    if (!real_glXSwapBuffers && real_glXGetProcAddress)
        real_glXSwapBuffers = (glXSwapBuffers_fn)real_glXGetProcAddress((const unsigned char *)"glXSwapBuffers");
    if (real_glXSwapBuffers || real_glXSwapBuffersWithDamageKHR ||
        real_glXSwapBuffersWithDamageEXT)
    {
        __atomic_store_n(&hooks_logging_pending, 1, __ATOMIC_RELEASE);
        __atomic_store_n(&glx_symbols_resolved, 1, __ATOMIC_RELEASE);
    }
}

static void resolve_egl_symbols(void)
{
    if (__atomic_load_n(&egl_symbols_resolved, __ATOMIC_ACQUIRE))
        return;
    dlsym_fn real_dl = get_real_dlsym();
    if (!real_dl)
        return;
    void *scope = RTLD_NEXT;
    if (!real_eglSwapBuffers)
        real_eglSwapBuffers = (eglSwapBuffers_fn)real_dl(scope, "eglSwapBuffers");
    if (!real_eglSwapBuffersWithDamageKHR)
        real_eglSwapBuffersWithDamageKHR = (eglSwapBuffersWithDamage_fn)real_dl(scope, "eglSwapBuffersWithDamageKHR");
    if (!real_eglSwapBuffersWithDamageEXT)
        real_eglSwapBuffersWithDamageEXT = (eglSwapBuffersWithDamage_fn)real_dl(scope, "eglSwapBuffersWithDamageEXT");
    if (!real_eglGetProcAddress)
        real_eglGetProcAddress = (eglGetProcAddress_fn)real_dl(scope, "eglGetProcAddress");
    if (!real_eglSwapBuffers && real_eglGetProcAddress)
        real_eglSwapBuffers = (eglSwapBuffers_fn)real_eglGetProcAddress("eglSwapBuffers");
    if (real_eglSwapBuffers || real_eglSwapBuffersWithDamageKHR ||
        real_eglSwapBuffersWithDamageEXT)
    {
        __atomic_store_n(&hooks_logging_pending, 1, __ATOMIC_RELEASE);
        __atomic_store_n(&egl_symbols_resolved, 1, __ATOMIC_RELEASE);
    }
}

static void resolve_sdl_symbols(void)
{
    if (__atomic_load_n(&sdl_symbols_resolved, __ATOMIC_ACQUIRE))
        return;
    dlsym_fn real_dl = get_real_dlsym();
    if (!real_dl)
        return;
    if (!real_SDL_GL_SwapWindow)
        real_SDL_GL_SwapWindow = (sdl_gl_swap_fn)real_dl(RTLD_NEXT, "SDL_GL_SwapWindow");
    if (!real_SDL_GL_SwapWindow)
    {
        void *handle = dlopen("libSDL2-2.0.so.0", RTLD_NOW | RTLD_NOLOAD);
        if (handle)
        {
            real_SDL_GL_SwapWindow = (sdl_gl_swap_fn)real_dl(handle, "SDL_GL_SwapWindow");
            dlclose(handle);
        }
    }
    if (real_SDL_GL_SwapWindow)
    {
        __atomic_store_n(&hooks_logging_pending, 1, __ATOMIC_RELEASE);
        __atomic_store_n(&sdl_symbols_resolved, 1, __ATOMIC_RELEASE);
    }
}

// Registra a instalacao dos hooks uma unica vez, fora do mutex de telemetria
// (chamado apos delegar ao swap real ou ao resolver real).
static void maybe_log_hooks(void)
{
    if (!__atomic_exchange_n(&hooks_logging_pending, 0, __ATOMIC_ACQ_REL))
        return;
    log_msg("hooks: glXSwapBuffers=%s glXSwapBuffersWithDamageKHR=%s glXSwapBuffersWithDamageEXT=%s eglSwapBuffers=%s eglSwapBuffersWithDamageKHR=%s eglSwapBuffersWithDamageEXT=%s SDL_GL_SwapWindow=%s",
            real_glXSwapBuffers ? "installed" : "missing",
            real_glXSwapBuffersWithDamageKHR ? "installed" : "missing",
            real_glXSwapBuffersWithDamageEXT ? "installed" : "missing",
            real_eglSwapBuffers ? "installed" : "missing",
            real_eglSwapBuffersWithDamageKHR ? "installed" : "missing",
            real_eglSwapBuffersWithDamageEXT ? "installed" : "missing",
            real_SDL_GL_SwapWindow ? "installed" : "missing");
}

// ---------------------------------------------------------------------------
// Wrappers de troca de buffers
// ---------------------------------------------------------------------------

void glXSwapBuffers(void *dpy, unsigned long drawable)
{
    resolve_glx_symbols();
    char debug_payload[256];
    bool has_debug_payload = false;
    if (!in_sdl_swap)
        has_debug_payload = record_frame(debug_payload, sizeof(debug_payload));
    int log_port = target_port;
    if (real_glXSwapBuffers)
        real_glXSwapBuffers(dpy, drawable);
    if (has_debug_payload)
        log_msg("Sent telemetry: %s to port %d", debug_payload, log_port);
    maybe_log_hooks();
}

void glXSwapBuffersWithDamageKHR(void *dpy, unsigned long drawable, const int *rectangles, int nrectangles)
{
    resolve_glx_symbols();
    char debug_payload[256];
    bool has_debug_payload = false;
    if (!in_sdl_swap)
        has_debug_payload = record_frame(debug_payload, sizeof(debug_payload));
    int log_port = target_port;
    if (real_glXSwapBuffersWithDamageKHR)
        real_glXSwapBuffersWithDamageKHR(dpy, drawable, rectangles, nrectangles);
    else if (real_glXSwapBuffers)
        real_glXSwapBuffers(dpy, drawable);
    if (has_debug_payload)
        log_msg("Sent telemetry: %s to port %d", debug_payload, log_port);
    maybe_log_hooks();
}

void glXSwapBuffersWithDamageEXT(void *dpy, unsigned long drawable, const int *rectangles, int nrectangles)
{
    resolve_glx_symbols();
    char debug_payload[256];
    bool has_debug_payload = false;
    if (!in_sdl_swap)
        has_debug_payload = record_frame(debug_payload, sizeof(debug_payload));
    int log_port = target_port;
    if (real_glXSwapBuffersWithDamageEXT)
        real_glXSwapBuffersWithDamageEXT(dpy, drawable, rectangles, nrectangles);
    else if (real_glXSwapBuffers)
        real_glXSwapBuffers(dpy, drawable);
    if (has_debug_payload)
        log_msg("Sent telemetry: %s to port %d", debug_payload, log_port);
    maybe_log_hooks();
}

int eglSwapBuffers(void *display, void *surface)
{
    resolve_egl_symbols();
    char debug_payload[256];
    bool has_debug_payload = false;
    if (!in_sdl_swap)
        has_debug_payload = record_frame(debug_payload, sizeof(debug_payload));
    int log_port = target_port;
    int result = 0;
    if (real_eglSwapBuffers)
        result = real_eglSwapBuffers(display, surface);
    if (has_debug_payload)
        log_msg("Sent telemetry: %s to port %d", debug_payload, log_port);
    maybe_log_hooks();
    return result;
}

int eglSwapBuffersWithDamageKHR(void *display, void *surface, const int *rects, int nrects)
{
    resolve_egl_symbols();
    char debug_payload[256];
    bool has_debug_payload = false;
    if (!in_sdl_swap)
        has_debug_payload = record_frame(debug_payload, sizeof(debug_payload));
    int log_port = target_port;
    int result = 0;
    if (real_eglSwapBuffersWithDamageKHR)
        result = real_eglSwapBuffersWithDamageKHR(display, surface, rects, nrects);
    else if (real_eglSwapBuffers)
        result = real_eglSwapBuffers(display, surface);
    if (has_debug_payload)
        log_msg("Sent telemetry: %s to port %d", debug_payload, log_port);
    maybe_log_hooks();
    return result;
}

int eglSwapBuffersWithDamageEXT(void *display, void *surface, const int *rects, int nrects)
{
    resolve_egl_symbols();
    char debug_payload[256];
    bool has_debug_payload = false;
    if (!in_sdl_swap)
        has_debug_payload = record_frame(debug_payload, sizeof(debug_payload));
    int log_port = target_port;
    int result = 0;
    if (real_eglSwapBuffersWithDamageEXT)
        result = real_eglSwapBuffersWithDamageEXT(display, surface, rects, nrects);
    else if (real_eglSwapBuffers)
        result = real_eglSwapBuffers(display, surface);
    if (has_debug_payload)
        log_msg("Sent telemetry: %s to port %d", debug_payload, log_port);
    maybe_log_hooks();
    return result;
}

void SDL_GL_SwapWindow(void *window)
{
    resolve_sdl_symbols();
    char debug_payload[256];
    bool has_debug_payload = false;
    in_sdl_swap++;
    if (in_sdl_swap == 1)
        has_debug_payload = record_frame(debug_payload, sizeof(debug_payload));
    int log_port = target_port;
    if (real_SDL_GL_SwapWindow)
        real_SDL_GL_SwapWindow(window);
    in_sdl_swap--;
    if (has_debug_payload)
        log_msg("Sent telemetry: %s to port %d", debug_payload, log_port);
    maybe_log_hooks();
}

// ---------------------------------------------------------------------------
// Interposers de resolucao dinamica
// ---------------------------------------------------------------------------

void *glXGetProcAddress(const unsigned char *procName);
void *glXGetProcAddressARB(const unsigned char *procName);
void *eglGetProcAddress(const char *procname);

// Mapas separados por API: o resolvedor de GLX não deve devolver símbolos EGL
// (e vice-versa). Não há interposer de dlsym: ele quebrava a cadeia do Steam
// runtime, então SDL/FNA3D são cobertos por SDL_GL_SwapWindow.
static void *glx_swap_wrapper(const char *name)
{
    if (!name)
        return NULL;
    if (strcmp(name, "glXSwapBuffers") == 0)
        return (void *)glXSwapBuffers;
    if (strcmp(name, "glXSwapBuffersWithDamageKHR") == 0)
        return (void *)glXSwapBuffersWithDamageKHR;
    if (strcmp(name, "glXSwapBuffersWithDamageEXT") == 0)
        return (void *)glXSwapBuffersWithDamageEXT;
    return NULL;
}

static void *egl_swap_wrapper(const char *name)
{
    if (!name)
        return NULL;
    if (strcmp(name, "eglSwapBuffers") == 0)
        return (void *)eglSwapBuffers;
    if (strcmp(name, "eglSwapBuffersWithDamageKHR") == 0)
        return (void *)eglSwapBuffersWithDamageKHR;
    if (strcmp(name, "eglSwapBuffersWithDamageEXT") == 0)
        return (void *)eglSwapBuffersWithDamageEXT;
    return NULL;
}

void *glXGetProcAddress(const unsigned char *procName)
{
    resolve_glx_symbols();
    const char *name = procName ? (const char *)procName : NULL;
    if (is_gl_enabled())
    {
        void *wrapper = glx_swap_wrapper(name);
        if (wrapper)
        {
            log_msg("glXGetProcAddress returned wrapper for %s", name);
            maybe_log_hooks();
            return wrapper;
        }
    }
    maybe_log_hooks();
    if (real_glXGetProcAddress)
        return real_glXGetProcAddress(procName);
    if (real_glXGetProcAddressARB)
        return real_glXGetProcAddressARB(procName);
    return NULL;
}

void *glXGetProcAddressARB(const unsigned char *procName)
{
    resolve_glx_symbols();
    const char *name = procName ? (const char *)procName : NULL;
    if (is_gl_enabled())
    {
        void *wrapper = glx_swap_wrapper(name);
        if (wrapper)
        {
            log_msg("glXGetProcAddressARB returned wrapper for %s", name);
            maybe_log_hooks();
            return wrapper;
        }
    }
    maybe_log_hooks();
    if (real_glXGetProcAddressARB)
        return real_glXGetProcAddressARB(procName);
    if (real_glXGetProcAddress)
        return real_glXGetProcAddress(procName);
    return NULL;
}

void *eglGetProcAddress(const char *procname)
{
    resolve_egl_symbols();
    if (is_gl_enabled())
    {
        void *wrapper = egl_swap_wrapper(procname);
        if (wrapper)
        {
            log_msg("eglGetProcAddress returned wrapper for %s", procname);
            maybe_log_hooks();
            return wrapper;
        }
    }
    maybe_log_hooks();
    if (real_eglGetProcAddress)
        return real_eglGetProcAddress(procname);
    return NULL;
}


