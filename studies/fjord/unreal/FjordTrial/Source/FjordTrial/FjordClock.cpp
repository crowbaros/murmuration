#include "FjordClock.h"

namespace Fjord
{
FClock::FClock()
{
    auto Properties = reinterpret_cast<PFN_vkGetPhysicalDeviceProperties>(
        Vulkan->RHIGetVkInstanceProcAddr("vkGetPhysicalDeviceProperties"));
    VkPhysicalDeviceProperties Info;
    Properties(Vulkan->RHIGetVkPhysicalDevice(), &Info);
    check(Info.limits.timestampComputeAndGraphics);
    Period = Info.limits.timestampPeriod / 1e6;
    VkQueryPoolCreateInfo Spec{};
    Spec.sType = VK_STRUCTURE_TYPE_QUERY_POOL_CREATE_INFO;
    Spec.queryType = VK_QUERY_TYPE_TIMESTAMP;
    Spec.queryCount = 2;
    auto Create = Procedure<PFN_vkCreateQueryPool>("vkCreateQueryPool");
    VERIFYVULKANRESULT_EXTERNAL(Create(Device, &Spec, nullptr, &Pool));
}

FClock::~FClock()
{
    Procedure<PFN_vkDestroyQueryPool>("vkDestroyQueryPool")(Device, Pool, nullptr);
}

void FClock::Begin(FRHICommandListImmediate& Commands)
{
    Commands.EnqueueLambda([this](FRHICommandListBase& List)
    {
        auto Buffer = Vulkan->RHIGetVkCommandBuffer(List);
        Reset(Buffer, Pool, 0, 2);
        Stamp(Buffer, VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT, Pool, 0);
    });
}

void FClock::Submit(FRHICommandListImmediate& Commands)
{
    Commands.EnqueueLambda([this](FRHICommandListBase& List)
    {
        Stamp(Vulkan->RHIGetVkCommandBuffer(List), VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT, Pool, 1);
    });
    Commands.EndRenderQuery(Done);
    Commands.ImmediateFlush(EImmediateFlushType::DispatchToRHIThread);
}

double FClock::Wait()
{
    uint64 Ready = 0;
    verify(RHIGetRenderQueryResult(Done, Ready, true));
    uint64 Ticks[2] = {};
    VERIFYVULKANRESULT_EXTERNAL(Results(Device, Pool, 0, 2, sizeof(Ticks), Ticks, sizeof(uint64),
        VK_QUERY_RESULT_64_BIT | VK_QUERY_RESULT_WAIT_BIT));
    check(Ticks[1] >= Ticks[0]);
    return double(Ticks[1] - Ticks[0]) * Period;
}
}
