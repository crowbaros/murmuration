#pragma once

#include "IVulkanDynamicRHI.h"
#include "RHICommandList.h"

namespace Fjord
{
class FClock
{
    IVulkanDynamicRHI* Vulkan = GetIVulkanDynamicRHI();
    VkDevice Device = Vulkan->RHIGetVkDevice();
    VkQueryPool Pool = VK_NULL_HANDLE;
    FRenderQueryRHIRef Done = RHICreateRenderQuery(RQT_AbsoluteTime);
    double Period = 0.;

    template <class T>
    T Procedure(const char* Name)
    {
        auto Pointer = Vulkan->RHIGetVkDeviceProcAddr(Name);
        check(Pointer);
        return reinterpret_cast<T>(Pointer);
    }

    PFN_vkCmdResetQueryPool Reset = Procedure<PFN_vkCmdResetQueryPool>("vkCmdResetQueryPool");
    PFN_vkCmdWriteTimestamp Stamp = Procedure<PFN_vkCmdWriteTimestamp>("vkCmdWriteTimestamp");
    PFN_vkGetQueryPoolResults Results = Procedure<PFN_vkGetQueryPoolResults>("vkGetQueryPoolResults");

public:
    FClock();
    ~FClock();
    FClock(const FClock&) = delete;
    FClock& operator=(const FClock&) = delete;
    void Begin(FRHICommandListImmediate& Commands);
    void Submit(FRHICommandListImmediate& Commands);
    double Wait();
};
}
