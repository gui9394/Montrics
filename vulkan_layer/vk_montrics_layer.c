#include <vulkan/vulkan.h>
#include <vulkan/vk_layer.h>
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

static int debug_logging_state = -1;

static bool is_debug_logging_enabled()
{
    if (debug_logging_state < 0)
    {
        const char *env = getenv("MONTRICS_LAYER_DEBUG");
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
        snprintf(log_path, sizeof(log_path), "%s/montrics_layer.log", home);
    }
    else
    {
        strcpy(log_path, "/tmp/montrics_layer.log");
    }
    FILE *f = fopen(log_path, "a");
    if (f)
    {
        va_list args;
        va_start(args, format);
        fprintf(f, "[Montrics Layer] ");
        vfprintf(f, format, args);
        fprintf(f, "\n");
        va_end(args);
        fclose(f);
    }
}

#define MAX_SAMPLE_FRAMES 4096
// Intervalo entre presents/acquires acima deste limiar é tratado como descontinuidade
// (alt-tab, pause, apresentador esporádico) e reinicia a janela de medição.
#define IDLE_GAP_RESET_MS 250.0

static pthread_mutex_t g_telemetry_mutex = PTHREAD_MUTEX_INITIALIZER;

// --- Unified sampling window state ---
static struct timespec window_start_time = {0};
static int window_app_frames = 0;
static int window_out_frames = 0;

static struct timespec last_app_instant = {0};
static struct timespec last_out_instant = {0};

static double app_ft_samples[MAX_SAMPLE_FRAMES];
static int app_ft_sample_count = 0;
static double out_ft_samples[MAX_SAMPLE_FRAMES];
static int out_ft_sample_count = 0;

// --- Published / Current Metrics ---
static int current_fps_app = 0;
static int current_fps_app_min = 0;
static bool has_fps_app_min = false;
static double current_ft_app = 0.0;

static int current_fps_out = 0;
static int current_fps_out_min = 0;
static double current_ft_out = 0.0;

static bool current_fg_active = false;
static int fg_consecutive_hits = 0;
static int fg_consecutive_misses = 0;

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

static PFN_vkQueuePresentKHR next_vkQueuePresentKHR = NULL;
static PFN_vkAcquireNextImageKHR next_vkAcquireNextImageKHR = NULL;
static PFN_vkAcquireNextImage2KHR next_vkAcquireNextImage2KHR = NULL;
static PFN_vkGetDeviceProcAddr next_GetDeviceProcAddr = NULL;
static PFN_vkGetInstanceProcAddr next_GetInstanceProcAddr = NULL;

#define DEFAULT_MONTRICS_PORT 9881

static void init_network()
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

static bool send_telemetry_locked(char *debug_copy, size_t debug_copy_size)
{
    if (udp_socket < 0)
        return false;

    int fps_a = (current_fps_app > 0) ? current_fps_app : current_fps_out;
    int fps_out_min = (current_fps_out_min >= 0) ? current_fps_out_min : 0;
    int fps_a_min = has_fps_app_min
                        ? ((current_fps_app_min >= 0) ? current_fps_app_min : 0)
                        : fps_out_min;
    double ft_a = (current_ft_app > 0.0) ? current_ft_app : current_ft_out;

    // Format float values locale-independently with dot decimal separator
    int ft_a_int = (int)ft_a;
    int ft_a_dec = (int)round((ft_a - ft_a_int) * 100.0);
    if (ft_a_dec >= 100) { ft_a_int += 1; ft_a_dec = 0; }
    if (ft_a_dec < 0) ft_a_dec = 0;

    int ft_out_int = (int)current_ft_out;
    int ft_out_dec = (int)round((current_ft_out - ft_out_int) * 100.0);
    if (ft_out_dec >= 100) { ft_out_int += 1; ft_out_dec = 0; }
    if (ft_out_dec < 0) ft_out_dec = 0;

    char buffer[256];
    snprintf(buffer, sizeof(buffer),
             "{\"fps_app\":%d,\"fps_app_min\":%d,\"ft_app\":%d.%02d,\"fps_out\":%d,\"fps_out_min\":%d,\"ft_out\":%d.%02d,\"fg_active\":%s}",
             fps_a, fps_a_min, ft_a_int, ft_a_dec,
             current_fps_out, fps_out_min, ft_out_int, ft_out_dec,
             current_fg_active ? "true" : "false");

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

static void record_app_frame()
{
    struct timespec current_time;
    clock_gettime(CLOCK_MONOTONIC, &current_time);

    pthread_mutex_lock(&g_telemetry_mutex);

    if (last_app_instant.tv_sec != 0 || last_app_instant.tv_nsec != 0)
    {
        double dt = (current_time.tv_sec - last_app_instant.tv_sec) +
                    (current_time.tv_nsec - last_app_instant.tv_nsec) / 1e9;
        if (dt > 0.0 && dt <= IDLE_GAP_RESET_MS / 1000.0)
        {
            current_ft_app = dt * 1000.0;
            if (app_ft_sample_count < MAX_SAMPLE_FRAMES)
            {
                app_ft_samples[app_ft_sample_count++] = current_ft_app;
            }
        }
    }
    last_app_instant = current_time;
    window_app_frames++;

    pthread_mutex_unlock(&g_telemetry_mutex);
}

VKAPI_ATTR VkResult VKAPI_CALL my_vkAcquireNextImageKHR(VkDevice device, VkSwapchainKHR swapchain, uint64_t timeout, VkSemaphore semaphore, VkFence fence, uint32_t *pImageIndex)
{
    record_app_frame();
    if (next_vkAcquireNextImageKHR)
    {
        return next_vkAcquireNextImageKHR(device, swapchain, timeout, semaphore, fence, pImageIndex);
    }
    return VK_SUCCESS;
}

VKAPI_ATTR VkResult VKAPI_CALL my_vkAcquireNextImage2KHR(VkDevice device, const VkAcquireNextImageInfoKHR *pAcquireInfo, uint32_t *pImageIndex)
{
    record_app_frame();
    if (next_vkAcquireNextImage2KHR)
    {
        return next_vkAcquireNextImage2KHR(device, pAcquireInfo, pImageIndex);
    }
    return VK_SUCCESS;
}

VKAPI_ATTR VkResult VKAPI_CALL my_vkQueuePresentKHR(VkQueue queue, const VkPresentInfoKHR *pPresentInfo)
{
    if (!network_initialized)
    {
        init_network();
    }

    struct timespec current_time;
    clock_gettime(CLOCK_MONOTONIC, &current_time);

    pthread_mutex_lock(&g_telemetry_mutex);

    if (window_start_time.tv_sec == 0 && window_start_time.tv_nsec == 0)
    {
        window_start_time = current_time;
    }

    if (last_out_instant.tv_sec != 0 || last_out_instant.tv_nsec != 0)
    {
        double dt = (current_time.tv_sec - last_out_instant.tv_sec) +
                    (current_time.tv_nsec - last_out_instant.tv_nsec) / 1e9;
        if (dt > IDLE_GAP_RESET_MS / 1000.0)
        {
            // Descontinuidade: descarta a janela corrente em vez de derivar fps/frametime
            // do tempo ocioso. O present atual inicia uma nova janela.
            window_start_time = current_time;
            window_app_frames = 0;
            window_out_frames = 0;
            app_ft_sample_count = 0;
            out_ft_sample_count = 0;
        }
        else if (dt > 0.0)
        {
            current_ft_out = dt * 1000.0;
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

    char debug_payload[256];
    bool has_debug_payload = false;
    int log_port = 0;

    if (window_elapsed >= 1.0)
    {
        int calc_fps_out = (int)round(window_out_frames / window_elapsed);
        int calc_fps_app = (window_app_frames > 0) ? (int)round(window_app_frames / window_elapsed) : calc_fps_out;

        current_fps_out = calc_fps_out;
        current_fps_out_min = calc_1pct_low(out_ft_samples, out_ft_sample_count, current_fps_out);

        // Robust Frame Generation detection with unified sampling window:
        if (window_app_frames > 0 && calc_fps_app > 0)
        {
            bool satisfies_fg = (calc_fps_out >= calc_fps_app + 8) &&
                                (calc_fps_out >= (int)(calc_fps_app * 1.35));

            if (satisfies_fg)
            {
                fg_consecutive_hits++;
                fg_consecutive_misses = 0;
                if (fg_consecutive_hits >= 2)
                {
                    current_fg_active = true;
                }
            }
            else
            {
                fg_consecutive_misses++;
                fg_consecutive_hits = 0;
                if (fg_consecutive_misses >= 2)
                {
                    current_fg_active = false;
                }
            }

            if (current_fg_active)
            {
                current_fps_app = calc_fps_app;
                current_fps_app_min = calc_1pct_low(app_ft_samples, app_ft_sample_count, current_fps_app);
                has_fps_app_min = true;
            }
            else
            {
                // When FG is inactive, normalize app metrics to output to eliminate boundary delta
                current_fps_app = current_fps_out;
                current_fps_app_min = current_fps_out_min;
                has_fps_app_min = false;
                current_ft_app = current_ft_out;
            }
        }
        else
        {
            // If app frames were not intercepted, default to output FPS and disable FG
            current_fps_app = current_fps_out;
            current_fps_app_min = current_fps_out_min;
            has_fps_app_min = false;
            current_ft_app = current_ft_out;
            current_fg_active = false;
            fg_consecutive_hits = 0;
            fg_consecutive_misses = 0;
        }

        has_debug_payload = send_telemetry_locked(debug_payload, sizeof(debug_payload));
        log_port = target_port;

        // Reset unified window counters
        window_app_frames = 0;
        window_out_frames = 0;
        app_ft_sample_count = 0;
        out_ft_sample_count = 0;
        window_start_time = current_time;
    }

    pthread_mutex_unlock(&g_telemetry_mutex);

    if (has_debug_payload)
    {
        log_msg("Sent telemetry: %s to port %d", debug_payload, log_port);
    }

    if (next_vkQueuePresentKHR)
        return next_vkQueuePresentKHR(queue, pPresentInfo);
    return VK_SUCCESS;
}

VKAPI_ATTR VkResult VKAPI_CALL my_vkCreateDevice(VkPhysicalDevice physicalDevice, const VkDeviceCreateInfo *pCreateInfo, const VkAllocationCallbacks *pAllocator, VkDevice *pDevice)
{
    VkLayerDeviceCreateInfo *chain_info = (VkLayerDeviceCreateInfo *)pCreateInfo->pNext;
    while (chain_info != NULL && (chain_info->sType != VK_STRUCTURE_TYPE_LOADER_DEVICE_CREATE_INFO || chain_info->function != VK_LAYER_LINK_INFO))
    {
        chain_info = (VkLayerDeviceCreateInfo *)chain_info->pNext;
    }
    if (chain_info)
    {
        PFN_vkGetInstanceProcAddr fpGetInstanceProcAddr = chain_info->u.pLayerInfo->pfnNextGetInstanceProcAddr;
        PFN_vkGetDeviceProcAddr fpGetDeviceProcAddr = chain_info->u.pLayerInfo->pfnNextGetDeviceProcAddr;
        PFN_vkCreateDevice fpCreateDevice = (PFN_vkCreateDevice)fpGetInstanceProcAddr(NULL, "vkCreateDevice");
        if (!fpCreateDevice)
            fpCreateDevice = (PFN_vkCreateDevice)fpGetDeviceProcAddr(NULL, "vkCreateDevice");
        chain_info->u.pLayerInfo = chain_info->u.pLayerInfo->pNext;
        VkResult res = fpCreateDevice(physicalDevice, pCreateInfo, pAllocator, pDevice);
        if (res == VK_SUCCESS)
        {
            next_vkQueuePresentKHR = (PFN_vkQueuePresentKHR)fpGetDeviceProcAddr(*pDevice, "vkQueuePresentKHR");
            next_vkAcquireNextImageKHR = (PFN_vkAcquireNextImageKHR)fpGetDeviceProcAddr(*pDevice, "vkAcquireNextImageKHR");
            next_vkAcquireNextImage2KHR = (PFN_vkAcquireNextImage2KHR)fpGetDeviceProcAddr(*pDevice, "vkAcquireNextImage2KHR");
            next_GetDeviceProcAddr = fpGetDeviceProcAddr;
            log_msg("Layer vkCreateDevice success, vkQueuePresentKHR, vkAcquireNextImageKHR, and vkAcquireNextImage2KHR hooked");
        }
        return res;
    }
    log_msg("Layer vkCreateDevice failed to get chain_info");
    return VK_ERROR_INITIALIZATION_FAILED;
}

VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL montrics_vkGetDeviceProcAddr(VkDevice device, const char *pName)
{
    if (strcmp(pName, "vkQueuePresentKHR") == 0)
        return (PFN_vkVoidFunction)my_vkQueuePresentKHR;
    if (strcmp(pName, "vkAcquireNextImageKHR") == 0)
        return (PFN_vkVoidFunction)my_vkAcquireNextImageKHR;
    if (strcmp(pName, "vkAcquireNextImage2KHR") == 0)
        return (PFN_vkVoidFunction)my_vkAcquireNextImage2KHR;
    if (strcmp(pName, "vkCreateDevice") == 0)
        return (PFN_vkVoidFunction)my_vkCreateDevice;
    if (next_GetDeviceProcAddr)
        return next_GetDeviceProcAddr(device, pName);
    return NULL;
}

VKAPI_ATTR VkResult VKAPI_CALL my_vkCreateInstance(const VkInstanceCreateInfo *pCreateInfo, const VkAllocationCallbacks *pAllocator, VkInstance *pInstance)
{
    VkLayerInstanceCreateInfo *chain_info = (VkLayerInstanceCreateInfo *)pCreateInfo->pNext;
    while (chain_info != NULL && (chain_info->sType != VK_STRUCTURE_TYPE_LOADER_INSTANCE_CREATE_INFO || chain_info->function != VK_LAYER_LINK_INFO))
    {
        chain_info = (VkLayerInstanceCreateInfo *)chain_info->pNext;
    }
    if (chain_info)
    {
        PFN_vkGetInstanceProcAddr fpGetInstanceProcAddr = chain_info->u.pLayerInfo->pfnNextGetInstanceProcAddr;
        PFN_vkCreateInstance fpCreateInstance = (PFN_vkCreateInstance)fpGetInstanceProcAddr(NULL, "vkCreateInstance");
        chain_info->u.pLayerInfo = chain_info->u.pLayerInfo->pNext;
        VkResult res = fpCreateInstance(pCreateInfo, pAllocator, pInstance);
        if (res == VK_SUCCESS)
        {
            next_GetInstanceProcAddr = fpGetInstanceProcAddr;
            log_msg("Layer vkCreateInstance success");
        }
        return res;
    }
    log_msg("Layer vkCreateInstance failed to get chain_info");
    return VK_ERROR_INITIALIZATION_FAILED;
}

VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL montrics_vkGetInstanceProcAddr(VkInstance instance, const char *pName)
{
    if (strcmp(pName, "vkCreateInstance") == 0)
        return (PFN_vkVoidFunction)my_vkCreateInstance;
    if (strcmp(pName, "vkCreateDevice") == 0)
        return (PFN_vkVoidFunction)my_vkCreateDevice;
    if (strcmp(pName, "vkGetDeviceProcAddr") == 0)
        return (PFN_vkVoidFunction)montrics_vkGetDeviceProcAddr;
    if (next_GetInstanceProcAddr)
        return next_GetInstanceProcAddr(instance, pName);
    return NULL;
}

VKAPI_ATTR VkResult VKAPI_CALL vkNegotiateLoaderLayerInterfaceVersion(VkNegotiateLayerInterface *pVersionStruct)
{
    if (pVersionStruct->loaderLayerInterfaceVersion >= 2)
    {
        pVersionStruct->pfnGetInstanceProcAddr = montrics_vkGetInstanceProcAddr;
        pVersionStruct->pfnGetDeviceProcAddr = montrics_vkGetDeviceProcAddr;
        pVersionStruct->pfnGetPhysicalDeviceProcAddr = NULL;
    }
    return VK_SUCCESS;
}
