/*
 * Copyright © 2019 Intel Corporation
 *
 * Permission is hereby granted, free of charge, to any person obtaining a
 * copy of this software and associated documentation files (the "Software"),
 * to deal in the Software without restriction, including without limitation
 * the rights to use, copy, modify, merge, publish, distribute, sublicense,
 * and/or sell copies of the Software, and to permit persons to whom the
 * Software is furnished to do so, subject to the following conditions:
 *
 * The above copyright notice and this permission notice (including the next
 * paragraph) shall be included in all copies or substantial portions of the
 * Software.
 *
 * THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
 * IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
 * FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT.  IN NO EVENT SHALL
 * THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
 * LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING
 * FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS
 * IN THE SOFTWARE.
 *
 * Reduced copy of the Vulkan layer plumbing from MangoHud stable
 * (src/vulkan.cpp, tag v0.8.4). Alterations made for the frame-capture
 * reduction: all HUD rendering and statistics code was removed; the
 * present hook now calls montrics_capture_emit() once per present and
 * forwards the original VkPresentInfoKHR unchanged to the next element
 * of the chain; swapchain creation is forwarded unchanged. Emission
 * happens only when MONTRICS_CAPTURE_ENABLE=1 and is inhibited by
 * MONTRICS_CAPTURE_DISABLE.
 */

#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#include <mutex>
#include <unordered_map>

#include <vulkan/vulkan.h>
#include <vulkan/vk_layer.h>

#include "vk_dispatch_table.h"
#include "capture_emit.h"

struct instance_data {
    vk_instance_dispatch_table vtable;
    VkInstance instance;
};

struct device_data {
    vk_device_dispatch_table vtable;
    VkDevice device;
};

/* Mapped from VkSwapchainKHR; keeps the owning device so the present
 * hook can resolve the next element of the chain. */
struct swapchain_data {
    struct device_data *device;
    VkSwapchainKHR swapchain;
};

/* single global lock, for simplicity (as in the stable layer) */
static std::mutex global_lock;
typedef std::lock_guard<std::mutex> scoped_lock;
static std::unordered_map<uint64_t, void *> vk_object_to_data;

/* fallback for presents that carry no swapchain to resolve by */
static struct device_data *last_device_data = nullptr;

#define HKEY(obj) ((uint64_t)(obj))
#define FIND(type, obj) (reinterpret_cast<type *>(find_object_data(HKEY(obj))))

static void *find_object_data(uint64_t obj)
{
    ::scoped_lock lk(global_lock);
    return vk_object_to_data[obj];
}

static void map_object(uint64_t obj, void *data)
{
    ::scoped_lock lk(global_lock);
    vk_object_to_data[obj] = data;
}

static void unmap_object(uint64_t obj)
{
    ::scoped_lock lk(global_lock);
    vk_object_to_data.erase(obj);
}

static bool capture_enabled(void)
{
    const char *disable = getenv("MONTRICS_CAPTURE_DISABLE");
    if (disable && disable[0] != '\0' && strcmp(disable, "0") != 0)
        return false;

    const char *enable = getenv("MONTRICS_CAPTURE_ENABLE");
    return enable && strcmp(enable, "1") == 0;
}

/* Walk a pNext chain looking for the loader link struct of the given
 * function; returns nullptr when absent (callers then fail creation). */
static VkLayerInstanceCreateInfo *get_instance_chain_info(
    const VkInstanceCreateInfo *pCreateInfo, VkLayerFunction func)
{
    const VkBaseInStructure *item =
        reinterpret_cast<const VkBaseInStructure *>(pCreateInfo->pNext);
    while (item) {
        if (item->sType == VK_STRUCTURE_TYPE_LOADER_INSTANCE_CREATE_INFO &&
            reinterpret_cast<const VkLayerInstanceCreateInfo *>(item)->function == func)
            return const_cast<VkLayerInstanceCreateInfo *>(
                reinterpret_cast<const VkLayerInstanceCreateInfo *>(item));
        item = item->pNext;
    }
    return nullptr;
}

static VkLayerDeviceCreateInfo *get_device_chain_info(
    const VkDeviceCreateInfo *pCreateInfo, VkLayerFunction func)
{
    const VkBaseInStructure *item =
        reinterpret_cast<const VkBaseInStructure *>(pCreateInfo->pNext);
    while (item) {
        if (item->sType == VK_STRUCTURE_TYPE_LOADER_DEVICE_CREATE_INFO &&
            reinterpret_cast<const VkLayerDeviceCreateInfo *>(item)->function == func)
            return const_cast<VkLayerDeviceCreateInfo *>(
                reinterpret_cast<const VkLayerDeviceCreateInfo *>(item));
        item = item->pNext;
    }
    return nullptr;
}

/**/

static struct instance_data *new_instance_data(VkInstance instance)
{
    struct instance_data *data = new instance_data();
    data->instance = instance;
    map_object(HKEY(data->instance), data);
    return data;
}

static void destroy_instance_data(struct instance_data *data)
{
    unmap_object(HKEY(data->instance));
    delete data;
}

static struct device_data *new_device_data(VkDevice device)
{
    struct device_data *data = new device_data();
    data->device = device;
    map_object(HKEY(data->device), data);
    ::scoped_lock lk(global_lock);
    last_device_data = data;
    return data;
}

static void destroy_device_data(struct device_data *data)
{
    {
        ::scoped_lock lk(global_lock);
        if (last_device_data == data)
            last_device_data = nullptr;
    }
    unmap_object(HKEY(data->device));
    delete data;
}

static struct swapchain_data *new_swapchain_data(VkSwapchainKHR swapchain,
                                                 struct device_data *device)
{
    struct swapchain_data *data = new swapchain_data();
    data->device = device;
    data->swapchain = swapchain;
    map_object(HKEY(data->swapchain), data);
    return data;
}

static void destroy_swapchain_data(struct swapchain_data *data)
{
    unmap_object(HKEY(data->swapchain));
    delete data;
}

/**/

static VkResult layer_CreateInstance(
    const VkInstanceCreateInfo *pCreateInfo,
    const VkAllocationCallbacks *pAllocator,
    VkInstance *pInstance)
{
    VkLayerInstanceCreateInfo *chain_info =
        get_instance_chain_info(pCreateInfo, VK_LAYER_LINK_INFO);
    if (!chain_info || !chain_info->u.pLayerInfo)
        return VK_ERROR_INITIALIZATION_FAILED;

    PFN_vkGetInstanceProcAddr fpGetInstanceProcAddr =
        chain_info->u.pLayerInfo->pfnNextGetInstanceProcAddr;
    if (!fpGetInstanceProcAddr)
        return VK_ERROR_INITIALIZATION_FAILED;

    PFN_vkCreateInstance fpCreateInstance =
        (PFN_vkCreateInstance)fpGetInstanceProcAddr(NULL, "vkCreateInstance");
    if (!fpCreateInstance)
        return VK_ERROR_INITIALIZATION_FAILED;

    /* Advance the link info for the next element on the chain. */
    chain_info->u.pLayerInfo = chain_info->u.pLayerInfo->pNext;

    VkResult result = fpCreateInstance(pCreateInfo, pAllocator, pInstance);
    if (result != VK_SUCCESS)
        return result;

    struct instance_data *instance_data = new_instance_data(*pInstance);
    vk_instance_dispatch_table_load(&instance_data->vtable,
                                    fpGetInstanceProcAddr,
                                    instance_data->instance);
    instance_data->vtable.GetInstanceProcAddr = fpGetInstanceProcAddr;

    return result;
}

static void layer_DestroyInstance(
    VkInstance instance,
    const VkAllocationCallbacks *pAllocator)
{
    struct instance_data *instance_data = FIND(struct instance_data, instance);
    if (!instance_data)
        return;

    if (instance_data->vtable.DestroyInstance)
        instance_data->vtable.DestroyInstance(instance, pAllocator);
    destroy_instance_data(instance_data);
}

static VkResult layer_CreateDevice(
    VkPhysicalDevice physicalDevice,
    const VkDeviceCreateInfo *pCreateInfo,
    const VkAllocationCallbacks *pAllocator,
    VkDevice *pDevice)
{
    VkLayerDeviceCreateInfo *chain_info =
        get_device_chain_info(pCreateInfo, VK_LAYER_LINK_INFO);
    if (!chain_info || !chain_info->u.pLayerInfo)
        return VK_ERROR_INITIALIZATION_FAILED;

    PFN_vkGetInstanceProcAddr fpGetInstanceProcAddr =
        chain_info->u.pLayerInfo->pfnNextGetInstanceProcAddr;
    PFN_vkGetDeviceProcAddr fpGetDeviceProcAddr =
        chain_info->u.pLayerInfo->pfnNextGetDeviceProcAddr;
    if (!fpGetDeviceProcAddr)
        return VK_ERROR_INITIALIZATION_FAILED;

    PFN_vkCreateDevice fpCreateDevice = nullptr;
    if (fpGetInstanceProcAddr)
        fpCreateDevice =
            (PFN_vkCreateDevice)fpGetInstanceProcAddr(NULL, "vkCreateDevice");
    if (!fpCreateDevice)
        fpCreateDevice =
            (PFN_vkCreateDevice)fpGetDeviceProcAddr(NULL, "vkCreateDevice");
    if (!fpCreateDevice)
        return VK_ERROR_INITIALIZATION_FAILED;

    /* Advance the link info for the next element on the chain. */
    chain_info->u.pLayerInfo = chain_info->u.pLayerInfo->pNext;

    VkResult result = fpCreateDevice(physicalDevice, pCreateInfo, pAllocator, pDevice);
    if (result != VK_SUCCESS)
        return result;

    struct device_data *device_data = new_device_data(*pDevice);
    vk_device_dispatch_table_load(&device_data->vtable,
                                  fpGetDeviceProcAddr, *pDevice);
    device_data->vtable.GetDeviceProcAddr = fpGetDeviceProcAddr;

    return result;
}

static void layer_DestroyDevice(
    VkDevice device,
    const VkAllocationCallbacks *pAllocator)
{
    struct device_data *device_data = FIND(struct device_data, device);
    if (!device_data)
        return;

    if (device_data->vtable.DestroyDevice)
        device_data->vtable.DestroyDevice(device, pAllocator);
    destroy_device_data(device_data);
}

static VkResult layer_CreateSwapchainKHR(
    VkDevice device,
    const VkSwapchainCreateInfoKHR *pCreateInfo,
    const VkAllocationCallbacks *pAllocator,
    VkSwapchainKHR *pSwapchain)
{
    struct device_data *device_data = FIND(struct device_data, device);
    if (!device_data || !device_data->vtable.CreateSwapchainKHR)
        return VK_ERROR_INITIALIZATION_FAILED;

    VkResult result = device_data->vtable.CreateSwapchainKHR(
        device, pCreateInfo, pAllocator, pSwapchain);
    if (result != VK_SUCCESS)
        return result;

    new_swapchain_data(*pSwapchain, device_data);

    return result;
}

static void layer_DestroySwapchainKHR(
    VkDevice device,
    VkSwapchainKHR swapchain,
    const VkAllocationCallbacks *pAllocator)
{
    struct device_data *device_data = FIND(struct device_data, device);
    if (!device_data || !device_data->vtable.DestroySwapchainKHR)
        return;

    struct swapchain_data *swapchain_data =
        FIND(struct swapchain_data, swapchain);

    device_data->vtable.DestroySwapchainKHR(device, swapchain, pAllocator);

    if (swapchain_data)
        destroy_swapchain_data(swapchain_data);
}

static VkResult layer_QueuePresentKHR(
    VkQueue queue,
    const VkPresentInfoKHR *pPresentInfo)
{
    if (capture_enabled())
        montrics_capture_emit();

    struct device_data *device_data = nullptr;

    if (pPresentInfo && pPresentInfo->swapchainCount > 0 && pPresentInfo->pSwapchains) {
        for (uint32_t i = 0; i < pPresentInfo->swapchainCount && !device_data; i++) {
            struct swapchain_data *swapchain_data =
                FIND(struct swapchain_data, pPresentInfo->pSwapchains[i]);
            if (swapchain_data)
                device_data = swapchain_data->device;
        }
    }

    PFN_vkQueuePresentKHR fpQueuePresentKHR = nullptr;
    if (device_data) {
        fpQueuePresentKHR = device_data->vtable.QueuePresentKHR;
    } else {
        ::scoped_lock lk(global_lock);
        if (last_device_data)
            fpQueuePresentKHR = last_device_data->vtable.QueuePresentKHR;
    }

    if (!fpQueuePresentKHR)
        return VK_ERROR_INITIALIZATION_FAILED;

    return fpQueuePresentKHR(queue, pPresentInfo);
}

/**/

extern "C" VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL
montrics_vkGetDeviceProcAddr(VkDevice dev, const char *funcName);
extern "C" VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL
montrics_vkGetInstanceProcAddr(VkInstance instance, const char *funcName);

static PFN_vkVoidFunction layer_GetPhysicalDeviceProcAddr(VkInstance instance,
                                                          const char *funcName)
{
    if (!instance)
        return nullptr;

    struct instance_data *instance_data = FIND(struct instance_data, instance);
    if (!instance_data || !instance_data->vtable.GetPhysicalDeviceProcAddr)
        return nullptr;

    return instance_data->vtable.GetPhysicalDeviceProcAddr(instance, funcName);
}

extern "C" VKAPI_ATTR VkResult VKAPI_CALL
vkNegotiateLoaderLayerInterfaceVersion(VkNegotiateLayerInterface *pVersionStruct)
{
    if (!pVersionStruct)
        return VK_ERROR_INITIALIZATION_FAILED;

    if (pVersionStruct->loaderLayerInterfaceVersion < 2)
        return VK_ERROR_INITIALIZATION_FAILED;

    pVersionStruct->loaderLayerInterfaceVersion = 2;
    pVersionStruct->pfnGetInstanceProcAddr = montrics_vkGetInstanceProcAddr;
    pVersionStruct->pfnGetDeviceProcAddr = montrics_vkGetDeviceProcAddr;
    pVersionStruct->pfnGetPhysicalDeviceProcAddr =
        reinterpret_cast<PFN_GetPhysicalDeviceProcAddr>(
            layer_GetPhysicalDeviceProcAddr);

    return VK_SUCCESS;
}

static const struct {
    const char *name;
    void *ptr;
} name_to_funcptr_map[] = {
    { "vkGetInstanceProcAddr", (void *)montrics_vkGetInstanceProcAddr },
    { "vkGetDeviceProcAddr", (void *)montrics_vkGetDeviceProcAddr },
    { "vkGetPhysicalDeviceProcAddr", (void *)layer_GetPhysicalDeviceProcAddr },
#define ADD_HOOK(fn) { "vk" #fn, (void *)layer_##fn }
    ADD_HOOK(CreateInstance),
    ADD_HOOK(DestroyInstance),
    ADD_HOOK(CreateDevice),
    ADD_HOOK(DestroyDevice),
    ADD_HOOK(CreateSwapchainKHR),
    ADD_HOOK(DestroySwapchainKHR),
    ADD_HOOK(QueuePresentKHR),
#undef ADD_HOOK
};

static void *find_ptr(const char *name)
{
    if (!name)
        return nullptr;

    for (uint32_t i = 0; i < sizeof(name_to_funcptr_map) / sizeof(name_to_funcptr_map[0]); i++) {
        if (strcmp(name, name_to_funcptr_map[i].name) == 0)
            return name_to_funcptr_map[i].ptr;
    }

    return nullptr;
}

extern "C" VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL
montrics_vkGetDeviceProcAddr(VkDevice dev, const char *funcName)
{
    void *ptr = find_ptr(funcName);
    if (ptr)
        return reinterpret_cast<PFN_vkVoidFunction>(ptr);

    if (!dev)
        return nullptr;

    struct device_data *device_data = FIND(struct device_data, dev);
    if (!device_data || !device_data->vtable.GetDeviceProcAddr)
        return nullptr;

    return device_data->vtable.GetDeviceProcAddr(dev, funcName);
}

extern "C" VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL
montrics_vkGetInstanceProcAddr(VkInstance instance, const char *funcName)
{
    void *ptr = find_ptr(funcName);
    if (ptr)
        return reinterpret_cast<PFN_vkVoidFunction>(ptr);

    if (!instance)
        return nullptr;

    struct instance_data *instance_data = FIND(struct instance_data, instance);
    if (!instance_data || !instance_data->vtable.GetInstanceProcAddr)
        return nullptr;

    return instance_data->vtable.GetInstanceProcAddr(instance, funcName);
}
