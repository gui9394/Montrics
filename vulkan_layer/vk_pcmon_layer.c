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

static void log_msg(const char* format, ...) {
    char log_path[512];
    const char* home = getenv("HOME");
    if (home) {
        snprintf(log_path, sizeof(log_path), "%s/pcmon_layer.log", home);
    } else {
        strcpy(log_path, "/tmp/pcmon_layer.log");
    }
    FILE *f = fopen(log_path, "a");
    if (f) {
        va_list args;
        va_start(args, format);
        fprintf(f, "[PcMon Layer] ");
        vfprintf(f, format, args);
        fprintf(f, "\n");
        va_end(args);
        fclose(f);
    }
}

static struct timespec last_time = {0};
static int frame_count = 0;
static double elapsed_sec = 0.0;
static int current_fps = 0;
static double current_ft = 0.0;
static int udp_socket = -1;
static struct sockaddr_in server_addr;
static bool network_initialized = false;
static int target_port = 8081;
static PFN_vkQueuePresentKHR next_vkQueuePresentKHR = NULL;
static PFN_vkGetDeviceProcAddr next_GetDeviceProcAddr = NULL;
static PFN_vkGetInstanceProcAddr next_GetInstanceProcAddr = NULL;

static void read_port_file() {
    const char* home = getenv("HOME");
    if (home) {
        char path[512];
        snprintf(path, sizeof(path), "%s/.config/PcMon/vulkan_layer_socket_port", home);
        
        FILE *f = fopen(path, "r");
        if (f) {
            fscanf(f, "%d", &target_port);
            fclose(f);
        }
    }
}

static void init_network() {
    if (network_initialized) return;
    network_initialized = true;
    
    read_port_file();
    
    udp_socket = socket(AF_INET, SOCK_DGRAM, 0);
    if (udp_socket >= 0) {
        memset(&server_addr, 0, sizeof(server_addr));
        server_addr.sin_family = AF_INET;
        server_addr.sin_addr.s_addr = inet_addr("127.0.0.1");
    }
}

static void send_telemetry() {
    if (udp_socket < 0) return;
    
    read_port_file(); // get updated port dynamically
    server_addr.sin_port = htons(target_port);

    char buffer[64];
    snprintf(buffer, sizeof(buffer), "{\"fps\":%d,\"ft\":%.1f}", current_fps, current_ft);
    sendto(udp_socket, buffer, strlen(buffer), 0, (struct sockaddr*)&server_addr, sizeof(server_addr));
    log_msg("Sent telemetry: %s to port %d", buffer, target_port);
}

VKAPI_ATTR VkResult VKAPI_CALL my_vkQueuePresentKHR(VkQueue queue, const VkPresentInfoKHR* pPresentInfo) {
    if (!network_initialized) {
        init_network();
        clock_gettime(CLOCK_MONOTONIC, &last_time);
    }
    struct timespec current_time;
    clock_gettime(CLOCK_MONOTONIC, &current_time);
    double dt = (current_time.tv_sec - last_time.tv_sec) + (current_time.tv_nsec - last_time.tv_nsec) / 1e9;
    if (dt > 0) current_ft = dt * 1000.0;
    elapsed_sec += dt;
    frame_count++;
    last_time = current_time;
    if (elapsed_sec >= 1.0) {
        current_fps = (int)(frame_count / elapsed_sec);
        elapsed_sec = 0.0;
        frame_count = 0;
        send_telemetry();
    }
    if (next_vkQueuePresentKHR) return next_vkQueuePresentKHR(queue, pPresentInfo);
    return VK_SUCCESS;
}

VKAPI_ATTR VkResult VKAPI_CALL my_vkCreateDevice(VkPhysicalDevice physicalDevice, const VkDeviceCreateInfo* pCreateInfo, const VkAllocationCallbacks* pAllocator, VkDevice* pDevice) {
    VkLayerDeviceCreateInfo *chain_info = (VkLayerDeviceCreateInfo *)pCreateInfo->pNext;
    while (chain_info != NULL && (chain_info->sType != VK_STRUCTURE_TYPE_LOADER_DEVICE_CREATE_INFO || chain_info->function != VK_LAYER_LINK_INFO)) {
        chain_info = (VkLayerDeviceCreateInfo *)chain_info->pNext;
    }
    if (chain_info) {
        PFN_vkGetInstanceProcAddr fpGetInstanceProcAddr = chain_info->u.pLayerInfo->pfnNextGetInstanceProcAddr;
        PFN_vkGetDeviceProcAddr fpGetDeviceProcAddr = chain_info->u.pLayerInfo->pfnNextGetDeviceProcAddr;
        PFN_vkCreateDevice fpCreateDevice = (PFN_vkCreateDevice)fpGetInstanceProcAddr(NULL, "vkCreateDevice");
        if (!fpCreateDevice) fpCreateDevice = (PFN_vkCreateDevice)fpGetDeviceProcAddr(NULL, "vkCreateDevice");
        chain_info->u.pLayerInfo = chain_info->u.pLayerInfo->pNext;
        VkResult res = fpCreateDevice(physicalDevice, pCreateInfo, pAllocator, pDevice);
        if (res == VK_SUCCESS) {
            next_vkQueuePresentKHR = (PFN_vkQueuePresentKHR)fpGetDeviceProcAddr(*pDevice, "vkQueuePresentKHR");
            next_GetDeviceProcAddr = fpGetDeviceProcAddr;
            log_msg("Layer vkCreateDevice success, vkQueuePresentKHR hooked");
        }
        return res;
    }
    log_msg("Layer vkCreateDevice failed to get chain_info");
    return VK_ERROR_INITIALIZATION_FAILED;
}

VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL pcmon_vkGetDeviceProcAddr(VkDevice device, const char* pName) {
    if (strcmp(pName, "vkQueuePresentKHR") == 0) return (PFN_vkVoidFunction)my_vkQueuePresentKHR;
    if (strcmp(pName, "vkCreateDevice") == 0) return (PFN_vkVoidFunction)my_vkCreateDevice;
    if (next_GetDeviceProcAddr) return next_GetDeviceProcAddr(device, pName);
    return NULL;
}

VKAPI_ATTR VkResult VKAPI_CALL my_vkCreateInstance(const VkInstanceCreateInfo* pCreateInfo, const VkAllocationCallbacks* pAllocator, VkInstance* pInstance) {
    VkLayerInstanceCreateInfo *chain_info = (VkLayerInstanceCreateInfo *)pCreateInfo->pNext;
    while (chain_info != NULL && (chain_info->sType != VK_STRUCTURE_TYPE_LOADER_INSTANCE_CREATE_INFO || chain_info->function != VK_LAYER_LINK_INFO)) {
        chain_info = (VkLayerInstanceCreateInfo *)chain_info->pNext;
    }
    if (chain_info) {
        PFN_vkGetInstanceProcAddr fpGetInstanceProcAddr = chain_info->u.pLayerInfo->pfnNextGetInstanceProcAddr;
        PFN_vkCreateInstance fpCreateInstance = (PFN_vkCreateInstance)fpGetInstanceProcAddr(NULL, "vkCreateInstance");
        chain_info->u.pLayerInfo = chain_info->u.pLayerInfo->pNext;
        VkResult res = fpCreateInstance(pCreateInfo, pAllocator, pInstance);
        if (res == VK_SUCCESS) {
            next_GetInstanceProcAddr = fpGetInstanceProcAddr;
            log_msg("Layer vkCreateInstance success");
        }
        return res;
    }
    log_msg("Layer vkCreateInstance failed to get chain_info");
    return VK_ERROR_INITIALIZATION_FAILED;
}

VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL pcmon_vkGetInstanceProcAddr(VkInstance instance, const char* pName) {
    if (strcmp(pName, "vkCreateInstance") == 0) return (PFN_vkVoidFunction)my_vkCreateInstance;
    if (strcmp(pName, "vkCreateDevice") == 0) return (PFN_vkVoidFunction)my_vkCreateDevice;
    if (strcmp(pName, "vkGetDeviceProcAddr") == 0) return (PFN_vkVoidFunction)pcmon_vkGetDeviceProcAddr;
    if (next_GetInstanceProcAddr) return next_GetInstanceProcAddr(instance, pName);
    return NULL;
}

VKAPI_ATTR VkResult VKAPI_CALL vkNegotiateLoaderLayerInterfaceVersion(VkNegotiateLayerInterface *pVersionStruct) {
    if (pVersionStruct->loaderLayerInterfaceVersion >= 2) {
        pVersionStruct->pfnGetInstanceProcAddr = pcmon_vkGetInstanceProcAddr;
        pVersionStruct->pfnGetDeviceProcAddr = pcmon_vkGetDeviceProcAddr;
        pVersionStruct->pfnGetPhysicalDeviceProcAddr = NULL;
    }
    return VK_SUCCESS;
}
