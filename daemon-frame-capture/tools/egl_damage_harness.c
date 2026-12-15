/*
 * egl_damage_harness: cliente EGL/Wayland mínimo para validar os hooks
 * eglSwapBuffersWithDamageKHR/EXT da camada de captura, sem jogo.
 *
 * Standalone e sem headers de desenvolvimento: declara os próprios
 * protótipos (handles como void *, constantes EGL numéricas literais) e
 * se liga a libEGL.so.1 e libwayland-client.so.0 por dlopen/dlsym, usando
 * apenas stdio, stdlib e dlfcn.
 *
 * Fluxo: conecta ao display Wayland, obtém wl_compositor pelo registry
 * (roundtrip com listener manual, sem papel xdg_shell) e cria uma
 * wl_surface; resolve todos os entry points EGL por eglGetProcAddress
 * (caminho interposto pela camada quando o shim está pré-carregado);
 * cria display EGL, contexto GLES2 e superfície pbuffer (window surface
 * sem xdg_shell não pode ser current neste cliente mínimo); chama cada
 * variante de damage swap 32 vezes com um retângulo e imprime o resumo
 * "KHR ok=K/32 EXT ok=E/32". Sai 0 somente se K = E = 32.
 */
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

/* Constantes EGL (valores numéricos literais). */
#define EGL_FALSE 0
#define EGL_TRUE 1
#define EGL_NONE 0x3038
#define EGL_PBUFFER_BIT 0x0001
#define EGL_OPENGL_ES2_BIT 0x0004
#define EGL_RED_SIZE 0x3024
#define EGL_GREEN_SIZE 0x3023
#define EGL_BLUE_SIZE 0x3022
#define EGL_ALPHA_SIZE 0x3021
#define EGL_DEPTH_SIZE 0x3025
#define EGL_SURFACE_TYPE 0x3033
#define EGL_RENDERABLE_TYPE 0x3032
#define EGL_CONTEXT_CLIENT_VERSION 0x3098
#define EGL_WIDTH 0x3057
#define EGL_HEIGHT 0x3056

#define DAMAGE_CALLS 32

/* Protótipos EGL próprios (handles opacos como void *). */
typedef void *(*pfn_eglGetProcAddress)(const char *);
typedef void *(*pfn_eglGetDisplay)(void *native_display);
typedef void *(*pfn_eglGetPlatformDisplay)(unsigned int platform, void *native_display, const intptr_t *attrib_list);
typedef unsigned int (*pfn_eglInitialize)(void *dpy, unsigned int *major, unsigned int *minor);
typedef unsigned int (*pfn_eglChooseConfig)(void *dpy, const int *attrib_list, void **configs, int config_size, int *num_config);
typedef int (*pfn_eglGetError)(void);
typedef void *(*pfn_eglCreateContext)(void *dpy, void *config, void *share_context, const int *attrib_list);
typedef void *(*pfn_eglCreatePbufferSurface)(void *dpy, void *config, const int *attrib_list);
typedef unsigned int (*pfn_eglMakeCurrent)(void *dpy, void *draw, void *read, void *ctx);
typedef unsigned int (*pfn_eglSwapBuffersWithDamageKHR)(void *dpy, void *surface, int *rects, int n_rects);
typedef unsigned int (*pfn_eglSwapBuffersWithDamageEXT)(void *dpy, void *surface, const int *rects, int n_rects);

/* Protótipos Wayland próprios (handles opacos como void *). */
typedef void *(*pfn_wl_display_connect)(const char *name);
typedef int (*pfn_wl_display_roundtrip)(void *display);
typedef void *(*pfn_wl_proxy_marshal_flags)(void *proxy, unsigned int opcode,
                                            const void *interface, unsigned int version,
                                            unsigned int flags, ...);
typedef int (*pfn_wl_proxy_add_listener)(void *proxy, void (**implementation)(void), void *data);
typedef unsigned int (*pfn_wl_proxy_get_version)(void *proxy);

struct registry_state {
    void *registry;
    void *compositor;
    const void *compositor_interface;
    pfn_wl_proxy_marshal_flags marshal;
};

/* Listener manual do registry: layout idêntico ao wl_registry_listener. */
struct registry_listener {
    void (*global)(void *data, void *registry, unsigned int id, const char *interface, unsigned int version);
    void (*global_remove)(void *data, void *registry, unsigned int id);
};

static int erro_igual(const char *a, const char *b)
{
    while (*a != '\0' && *a == *b) {
        a++;
        b++;
    }
    return *a == *b;
}

static void registry_global(void *data, void *registry, unsigned int id, const char *interface, unsigned int version)
{
    struct registry_state *state = (struct registry_state *)data;

    if (!erro_igual(interface, "wl_compositor"))
        return;

    /* Liga a versão anunciada, limitada a 4 (sempre suportada). */
    if (version > 4)
        version = 4;
    if (version == 0)
        version = 1;

    state->compositor = state->marshal(registry, 0, state->compositor_interface,
                                       version, 0, id, "wl_compositor", version);
}

static void registry_global_remove(void *data, void *registry, unsigned int id)
{
    (void)data;
    (void)registry;
    (void)id;
}

static void *resolver_simbolo(void *handle, const char *nome)
{
    void *simbolo = dlsym(handle, nome);

    if (!simbolo) {
        const char *erro = dlerror();
        fprintf(stderr, "egl_damage_harness: erro: dlsym(\"%s\") retornou NULL: %s\n",
                nome, erro != NULL ? erro : "erro desconhecido");
    }
    return simbolo;
}

static void *resolver_egl(pfn_eglGetProcAddress get_proc_address, const char *nome)
{
    void *funcao = get_proc_address(nome);

    if (!funcao)
        fprintf(stderr, "egl_damage_harness: erro: eglGetProcAddress(\"%s\") retornou NULL\n", nome);
    return funcao;
}

int main(void)
{
    void *egl_handle;
    void *wayland_handle;
    pfn_eglGetProcAddress p_eglGetProcAddress;
    pfn_eglGetDisplay p_eglGetDisplay;
    pfn_eglGetPlatformDisplay p_eglGetPlatformDisplay;
    pfn_eglInitialize p_eglInitialize;
    pfn_eglChooseConfig p_eglChooseConfig;
    pfn_eglGetError p_eglGetError;
    pfn_eglCreateContext p_eglCreateContext;
    pfn_eglCreatePbufferSurface p_eglCreatePbufferSurface;
    pfn_eglMakeCurrent p_eglMakeCurrent;
    pfn_eglSwapBuffersWithDamageKHR p_eglSwapBuffersWithDamageKHR;
    pfn_eglSwapBuffersWithDamageEXT p_eglSwapBuffersWithDamageEXT;
    pfn_wl_display_connect p_wl_display_connect;
    pfn_wl_display_roundtrip p_wl_display_roundtrip;
    pfn_wl_proxy_marshal_flags p_wl_proxy_marshal_flags;
    pfn_wl_proxy_add_listener p_wl_proxy_add_listener;
    pfn_wl_proxy_get_version p_wl_proxy_get_version;
    const void *wl_registry_interface;
    const void *wl_compositor_interface;
    const void *wl_surface_interface;
    struct registry_state registry_state;
    struct registry_listener listener;
    void *display;
    void *registry;
    void *wl_surface;
    void *egl_display;
    void *config;
    void *context;
    void *egl_surface;
    unsigned int major = 0;
    unsigned int minor = 0;
    int num_configs = 0;
    int damage_rects[4] = {0, 0, 1280, 720};
    int khr_ok = 0;
    int ext_ok = 0;
    int i;
    const char *erro;

    static const int config_attribs[] = {
        EGL_SURFACE_TYPE, EGL_PBUFFER_BIT,
        EGL_NONE
    };
    static const int context_attribs[] = {
        EGL_CONTEXT_CLIENT_VERSION, 2,
        EGL_NONE
    };

    /* RTLD_GLOBAL: deixa libEGL visível ao resolver o escopo padrão. */
    egl_handle = dlopen("libEGL.so.1", RTLD_NOW | RTLD_GLOBAL);
    if (!egl_handle) {
        erro = dlerror();
        fprintf(stderr, "egl_damage_harness: erro: dlopen(\"libEGL.so.1\") falhou: %s\n",
                erro != NULL ? erro : "erro desconhecido");
        return 1;
    }

    wayland_handle = dlopen("libwayland-client.so.0", RTLD_NOW | RTLD_GLOBAL);
    if (!wayland_handle) {
        erro = dlerror();
        fprintf(stderr, "egl_damage_harness: erro: dlopen(\"libwayland-client.so.0\") falhou: %s\n",
                erro != NULL ? erro : "erro desconhecido");
        return 1;
    }

    p_wl_display_connect = (pfn_wl_display_connect)resolver_simbolo(wayland_handle, "wl_display_connect");
    p_wl_display_roundtrip = (pfn_wl_display_roundtrip)resolver_simbolo(wayland_handle, "wl_display_roundtrip");
    p_wl_proxy_marshal_flags = (pfn_wl_proxy_marshal_flags)resolver_simbolo(wayland_handle, "wl_proxy_marshal_flags");
    p_wl_proxy_add_listener = (pfn_wl_proxy_add_listener)resolver_simbolo(wayland_handle, "wl_proxy_add_listener");
    p_wl_proxy_get_version = (pfn_wl_proxy_get_version)resolver_simbolo(wayland_handle, "wl_proxy_get_version");
    wl_registry_interface = resolver_simbolo(wayland_handle, "wl_registry_interface");
    wl_compositor_interface = resolver_simbolo(wayland_handle, "wl_compositor_interface");
    wl_surface_interface = resolver_simbolo(wayland_handle, "wl_surface_interface");
    if (!p_wl_display_connect || !p_wl_display_roundtrip || !p_wl_proxy_marshal_flags ||
        !p_wl_proxy_add_listener || !p_wl_proxy_get_version ||
        !wl_registry_interface || !wl_compositor_interface || !wl_surface_interface)
        return 1;

    display = p_wl_display_connect(NULL);
    if (!display) {
        fprintf(stderr, "egl_damage_harness: erro: wl_display_connect(NULL) retornou NULL\n");
        return 1;
    }

    registry = p_wl_proxy_marshal_flags(display, 1, wl_registry_interface,
                                        p_wl_proxy_get_version(display), 0);
    if (!registry) {
        fprintf(stderr, "egl_damage_harness: erro: wl_display_get_registry retornou NULL\n");
        return 1;
    }

    registry_state.registry = registry;
    registry_state.compositor = NULL;
    registry_state.compositor_interface = wl_compositor_interface;
    registry_state.marshal = p_wl_proxy_marshal_flags;

    listener.global = registry_global;
    listener.global_remove = registry_global_remove;

    if (p_wl_proxy_add_listener(registry, (void (**)(void))&listener, &registry_state) != 0) {
        fprintf(stderr, "egl_damage_harness: erro: wl_registry_add_listener falhou\n");
        return 1;
    }

    if (p_wl_display_roundtrip(display) < 0) {
        fprintf(stderr, "egl_damage_harness: erro: wl_display_roundtrip falhou\n");
        return 1;
    }

    if (!registry_state.compositor) {
        fprintf(stderr, "egl_damage_harness: erro: wl_compositor não anunciado pelo registry\n");
        return 1;
    }

    wl_surface = p_wl_proxy_marshal_flags(registry_state.compositor, 0, wl_surface_interface,
                                          p_wl_proxy_get_version(registry_state.compositor), 0);
    if (!wl_surface) {
        fprintf(stderr, "egl_damage_harness: erro: wl_compositor_create_surface retornou NULL\n");
        return 1;
    }

    /*
     * O resolvedor vem do escopo padrão (RTLD_DEFAULT): com o shim
     * pré-carregado, esse é o eglGetProcAddress interposto pela camada;
     * sem o shim, é o da própria libEGL (carregada globalmente acima).
     * Sem escopo padrão, recorre-se ao handle da libEGL.
     */
    p_eglGetProcAddress = (pfn_eglGetProcAddress)dlsym(RTLD_DEFAULT, "eglGetProcAddress");
    if (!p_eglGetProcAddress)
        p_eglGetProcAddress = (pfn_eglGetProcAddress)resolver_simbolo(egl_handle, "eglGetProcAddress");
    if (!p_eglGetProcAddress)
        return 1;

    p_eglGetDisplay = (pfn_eglGetDisplay)resolver_egl(p_eglGetProcAddress, "eglGetDisplay");
    p_eglGetPlatformDisplay = (pfn_eglGetPlatformDisplay)resolver_egl(p_eglGetProcAddress, "eglGetPlatformDisplay");
    p_eglInitialize = (pfn_eglInitialize)resolver_egl(p_eglGetProcAddress, "eglInitialize");
    p_eglChooseConfig = (pfn_eglChooseConfig)resolver_egl(p_eglGetProcAddress, "eglChooseConfig");
    p_eglGetError = (pfn_eglGetError)resolver_egl(p_eglGetProcAddress, "eglGetError");
    p_eglCreateContext = (pfn_eglCreateContext)resolver_egl(p_eglGetProcAddress, "eglCreateContext");
    p_eglCreatePbufferSurface = (pfn_eglCreatePbufferSurface)resolver_egl(p_eglGetProcAddress, "eglCreatePbufferSurface");
    p_eglMakeCurrent = (pfn_eglMakeCurrent)resolver_egl(p_eglGetProcAddress, "eglMakeCurrent");
    p_eglSwapBuffersWithDamageKHR = (pfn_eglSwapBuffersWithDamageKHR)resolver_egl(p_eglGetProcAddress, "eglSwapBuffersWithDamageKHR");
    p_eglSwapBuffersWithDamageEXT = (pfn_eglSwapBuffersWithDamageEXT)resolver_egl(p_eglGetProcAddress, "eglSwapBuffersWithDamageEXT");
    if (!p_eglGetDisplay || !p_eglGetPlatformDisplay || !p_eglInitialize || !p_eglChooseConfig ||
        !p_eglCreateContext || !p_eglCreatePbufferSurface ||
        !p_eglMakeCurrent || !p_eglSwapBuffersWithDamageKHR || !p_eglSwapBuffersWithDamageEXT)
        return 1;

    egl_display = p_eglGetPlatformDisplay(0x31D8, display, NULL);
    if (!egl_display) {
        fprintf(stderr, "egl_damage_harness: erro: eglGetPlatformDisplay retornou EGL_NO_DISPLAY\n");
        return 1;
    }

    if (p_eglInitialize(egl_display, &major, &minor) != EGL_TRUE) {
        fprintf(stderr, "egl_damage_harness: erro: eglInitialize falhou\n");
        return 1;
    }

    if (p_eglChooseConfig(egl_display, config_attribs, &config, 1, &num_configs) != EGL_TRUE ||
        num_configs < 1) {
        fprintf(stderr, "egl_damage_harness: erro: eglChooseConfig não encontrou configuração EGL_PBUFFER_BIT (err=0x%x, num=%d)\n",
                p_eglGetError ? p_eglGetError() : 0, num_configs);
        return 1;
    }

    context = p_eglCreateContext(egl_display, config, NULL, context_attribs);
    if (!context) {
        fprintf(stderr, "egl_damage_harness: erro: eglCreateContext retornou NULL\n");
        return 1;
    }

    {
        static const int pbuffer_attribs[] = {
            EGL_WIDTH, 1280,
            EGL_HEIGHT, 720,
            EGL_NONE
        };
        egl_surface = p_eglCreatePbufferSurface(egl_display, config, pbuffer_attribs);
    }
    if (!egl_surface) {
        fprintf(stderr, "egl_damage_harness: erro: eglCreatePbufferSurface retornou NULL\n");
        return 1;
    }

    if (p_eglMakeCurrent(egl_display, egl_surface, egl_surface, context) != EGL_TRUE) {
        fprintf(stderr, "egl_damage_harness: erro: eglMakeCurrent falhou\n");
        return 1;
    }

    for (i = 0; i < DAMAGE_CALLS; i++) {
        if (p_eglSwapBuffersWithDamageKHR(egl_display, egl_surface, damage_rects, 1) == EGL_TRUE)
            khr_ok++;
    }

    for (i = 0; i < DAMAGE_CALLS; i++) {
        if (p_eglSwapBuffersWithDamageEXT(egl_display, egl_surface, damage_rects, 1) == EGL_TRUE)
            ext_ok++;
    }

    printf("KHR ok=%d/32 EXT ok=%d/32\n", khr_ok, ext_ok);

    return (khr_ok == DAMAGE_CALLS && ext_ok == DAMAGE_CALLS) ? 0 : 1;
}
