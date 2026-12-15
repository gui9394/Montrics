#pragma once

// Tabelas de dispatch mínimas da camada Vulkan de captura (task 3.1).
//
// Apenas os PFN encadeados pela camada, carregados por
// fpGetInstanceProcAddr/fpGetDeviceProcAddr — desenho inspirado no
// vk_dispatch_table.h do Vulkan-Utility-Libraries usado pelo MangoHud
// stable, sem vendorizar aquele subprojeto (decisão D12 do design).
//
// Se <vulkan/vulkan.h> estiver disponível, inclua-o antes deste header
// para usar os PFN reais; o bloco mínimo abaixo só existe para que este
// header compile sozinho onde os headers do sistema não estão presentes.

#include <stddef.h>
#include <stdint.h>
#include <string.h>

#if defined(__has_include)
#if __has_include(<vulkan/vulkan.h>)
#define MONTRICS_CAPTURE_VK_DISPATCH_HAS_VULKAN_HEADERS 1
#include <vulkan/vulkan.h>
#endif
#endif

#ifndef MONTRICS_CAPTURE_VK_DISPATCH_HAS_VULKAN_HEADERS

#ifndef VKAPI_ATTR
#define VKAPI_ATTR __attribute__((visibility("default")))
#endif
#ifndef VKAPI_CALL
#define VKAPI_CALL
#endif
#ifndef VKAPI_PTR
#define VKAPI_PTR
#endif

typedef enum VkResult {
    VK_SUCCESS = 0,
    VK_ERROR_INITIALIZATION_FAILED = -3,
} VkResult;

typedef struct VkInstance_T *VkInstance;
typedef struct VkPhysicalDevice_T *VkPhysicalDevice;
typedef struct VkDevice_T *VkDevice;
typedef uint64_t VkQueue;
typedef uint64_t VkSwapchainKHR;

typedef struct VkAllocationCallbacks VkAllocationCallbacks;
typedef struct VkInstanceCreateInfo VkInstanceCreateInfo;
typedef struct VkDeviceCreateInfo VkDeviceCreateInfo;
typedef struct VkSwapchainCreateInfoKHR VkSwapchainCreateInfoKHR;
typedef struct VkPresentInfoKHR VkPresentInfoKHR;

typedef void (VKAPI_PTR *PFN_vkVoidFunction)(void);

typedef VkResult (VKAPI_PTR *PFN_vkCreateInstance)(const VkInstanceCreateInfo *pCreateInfo,
                                                   const VkAllocationCallbacks *pAllocator,
                                                   VkInstance *pInstance);
typedef void (VKAPI_PTR *PFN_vkDestroyInstance)(VkInstance instance,
                                                const VkAllocationCallbacks *pAllocator);
typedef VkResult (VKAPI_PTR *PFN_vkCreateDevice)(VkPhysicalDevice physicalDevice,
                                                 const VkDeviceCreateInfo *pCreateInfo,
                                                 const VkAllocationCallbacks *pAllocator,
                                                 VkDevice *pDevice);
typedef void (VKAPI_PTR *PFN_vkDestroyDevice)(VkDevice device,
                                              const VkAllocationCallbacks *pAllocator);
typedef PFN_vkVoidFunction (VKAPI_PTR *PFN_vkGetInstanceProcAddr)(VkInstance instance,
                                                                  const char *pName);
typedef PFN_vkVoidFunction (VKAPI_PTR *PFN_vkGetDeviceProcAddr)(VkDevice device,
                                                                const char *pName);
typedef VkResult (VKAPI_PTR *PFN_vkCreateSwapchainKHR)(VkDevice device,
                                                       const VkSwapchainCreateInfoKHR *pCreateInfo,
                                                       const VkAllocationCallbacks *pAllocator,
                                                       VkSwapchainKHR *pSwapchain);
typedef void (VKAPI_PTR *PFN_vkDestroySwapchainKHR)(VkDevice device,
                                                    VkSwapchainKHR swapchain,
                                                    const VkAllocationCallbacks *pAllocator);
typedef VkResult (VKAPI_PTR *PFN_vkQueuePresentKHR)(VkQueue queue,
                                                    const VkPresentInfoKHR *pPresentInfo);

#endif /* MONTRICS_CAPTURE_VK_DISPATCH_HAS_VULKAN_HEADERS */

// vkGetPhysicalDeviceProcAddr só existe no loader (não está em
// <vulkan/vulkan.h>), por isso o PFN é declarado aqui.
typedef PFN_vkVoidFunction (VKAPI_PTR *PFN_vkGetPhysicalDeviceProcAddr)(VkInstance instance,
                                                                        const char *pName);

typedef struct VkInstanceDispatchTable {
    PFN_vkCreateInstance CreateInstance;
    PFN_vkDestroyInstance DestroyInstance;
    PFN_vkGetInstanceProcAddr GetInstanceProcAddr;
    PFN_vkCreateDevice CreateDevice;
    PFN_vkGetDeviceProcAddr GetDeviceProcAddr;
    PFN_vkGetPhysicalDeviceProcAddr GetPhysicalDeviceProcAddr;
} VkInstanceDispatchTable;

typedef struct VkDeviceDispatchTable {
    PFN_vkDestroyDevice DestroyDevice;
    PFN_vkGetDeviceProcAddr GetDeviceProcAddr;
    PFN_vkCreateSwapchainKHR CreateSwapchainKHR;
    PFN_vkDestroySwapchainKHR DestroySwapchainKHR;
    PFN_vkQueuePresentKHR QueuePresentKHR;
} VkDeviceDispatchTable;

// Nomes no estilo do código do MangoHud (struct vk_*_dispatch_table).
typedef VkInstanceDispatchTable vk_instance_dispatch_table;
typedef VkDeviceDispatchTable vk_device_dispatch_table;

static inline void vk_instance_dispatch_table_load(VkInstanceDispatchTable *table,
                                                   PFN_vkGetInstanceProcAddr fpGetInstanceProcAddr,
                                                   VkInstance instance)
{
    if (!table)
        return;
    memset(table, 0, sizeof(*table));
    if (!fpGetInstanceProcAddr)
        return;

    table->CreateInstance = (PFN_vkCreateInstance)fpGetInstanceProcAddr(instance, "vkCreateInstance");
    table->DestroyInstance = (PFN_vkDestroyInstance)fpGetInstanceProcAddr(instance, "vkDestroyInstance");
    table->GetInstanceProcAddr = fpGetInstanceProcAddr;
    table->CreateDevice = (PFN_vkCreateDevice)fpGetInstanceProcAddr(instance, "vkCreateDevice");
    table->GetDeviceProcAddr =
        (PFN_vkGetDeviceProcAddr)fpGetInstanceProcAddr(instance, "vkGetDeviceProcAddr");
    table->GetPhysicalDeviceProcAddr =
        (PFN_vkGetPhysicalDeviceProcAddr)fpGetInstanceProcAddr(instance, "vkGetPhysicalDeviceProcAddr");
}

static inline void vk_device_dispatch_table_load(VkDeviceDispatchTable *table,
                                                 PFN_vkGetDeviceProcAddr fpGetDeviceProcAddr,
                                                 VkDevice device)
{
    if (!table)
        return;
    memset(table, 0, sizeof(*table));
    if (!fpGetDeviceProcAddr)
        return;

    table->DestroyDevice = (PFN_vkDestroyDevice)fpGetDeviceProcAddr(device, "vkDestroyDevice");
    table->GetDeviceProcAddr = fpGetDeviceProcAddr;
    table->CreateSwapchainKHR =
        (PFN_vkCreateSwapchainKHR)fpGetDeviceProcAddr(device, "vkCreateSwapchainKHR");
    table->DestroySwapchainKHR =
        (PFN_vkDestroySwapchainKHR)fpGetDeviceProcAddr(device, "vkDestroySwapchainKHR");
    table->QueuePresentKHR = (PFN_vkQueuePresentKHR)fpGetDeviceProcAddr(device, "vkQueuePresentKHR");
}
