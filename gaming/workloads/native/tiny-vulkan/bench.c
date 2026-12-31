/* SPDX-License-Identifier: MIT
 * One deterministic offscreen triangle, one frame in flight. No swapchain,
 * input, simulation or queue flooding. Times are host monotonic wall clocks.
 * Hard bounds: 3 seconds/count per mode, 300 ms per fence, 50,000 frames.
 */
#define _POSIX_C_SOURCE 200809L
#include <vulkan/vulkan.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <errno.h>
#include "shader.h"
enum { W=128,H=128,LIMIT=50000 };
#define VK(call) do { VkResult r=(call); if(r!=VK_SUCCESS) {fprintf(stderr,"%s failed %d\n",#call,r);_Exit(2);} } while(0)
#define REQUIRE(test) do { if (!(test)) { fprintf(stderr,"requirement failed: %s\n",#test); _Exit(3); } } while(0)
static uint64_t nsec(void) { struct timespec t; REQUIRE(clock_gettime(CLOCK_MONOTONIC,&t)==0); return (uint64_t)t.tv_sec*1000000000ull+t.tv_nsec; }
static void until(uint64_t t) { struct timespec v={t/1000000000ull,t%1000000000ull}; int r; do {r=clock_nanosleep(CLOCK_MONOTONIC,TIMER_ABSTIME,&v,NULL);} while(r==EINTR); REQUIRE(r==0); }
static uint32_t memtype(VkPhysicalDeviceMemoryProperties p, uint32_t bits,VkMemoryPropertyFlags req) {
    for(uint32_t i=0;i<p.memoryTypeCount;i++) if ((bits&(1u<<i))&&(p.memoryTypes[i].propertyFlags&req)==req) return i;
    REQUIRE(0); return 0;
}
int main(int argc, char **argv) {
    REQUIRE(argc==4);
    int gpu=!strcmp(argv[1],"mali"), paced=!strcmp(argv[2],"pace60");
    REQUIRE(gpu||!strcmp(argv[1],"software")); REQUIRE(paced||!strcmp(argv[2],"uncapped"));
    FILE *out=fopen(argv[3],"wx"); REQUIRE(out); setvbuf(out,NULL,_IOFBF,65536);
    VkInstance in;
    VkApplicationInfo app={.sType=VK_STRUCTURE_TYPE_APPLICATION_INFO,.pApplicationName="Rodin Tiny Triangle v1",.apiVersion=VK_API_VERSION_1_0};
    VK(vkCreateInstance(&(VkInstanceCreateInfo){.sType=VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO,.pApplicationInfo=&app},NULL,&in));
    uint32_t count=0; VK(vkEnumeratePhysicalDevices(in,&count,NULL)); REQUIRE(count==1);
    VkPhysicalDevice pd; VK(vkEnumeratePhysicalDevices(in,&count,&pd));
    VkPhysicalDeviceProperties prop; vkGetPhysicalDeviceProperties(pd,&prop);
    printf("device=%s vendor=0x%x driverVersion=0x%x api=%u.%u.%u type=%d\n",prop.deviceName,prop.vendorID,prop.driverVersion,VK_VERSION_MAJOR(prop.apiVersion),VK_VERSION_MINOR(prop.apiVersion),VK_VERSION_PATCH(prop.apiVersion),prop.deviceType);
    fflush(stdout);
    if (gpu) { REQUIRE(prop.vendorID==0x13b5 && strstr(prop.deviceName,"G720") && prop.deviceType!=VK_PHYSICAL_DEVICE_TYPE_CPU); }
    else { REQUIRE(prop.deviceType==VK_PHYSICAL_DEVICE_TYPE_CPU && strstr(prop.deviceName,"llvmpipe")); }
    uint32_t qn=0; vkGetPhysicalDeviceQueueFamilyProperties(pd,&qn,NULL); REQUIRE(qn>0 && qn<64);
    VkQueueFamilyProperties qp[64]; vkGetPhysicalDeviceQueueFamilyProperties(pd,&qn,qp);
    uint32_t qf=0; while(qf<qn && !(qp[qf].queueFlags&VK_QUEUE_GRAPHICS_BIT)) qf++; REQUIRE(qf<qn);
    float prio=1.f; VkDeviceQueueCreateInfo qci={.sType=VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO,.queueFamilyIndex=qf,.queueCount=1,.pQueuePriorities=&prio};
    VkDevice d; VK(vkCreateDevice(pd,&(VkDeviceCreateInfo){.sType=VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO,.queueCreateInfoCount=1,.pQueueCreateInfos=&qci},NULL,&d));
    VkQueue queue; vkGetDeviceQueue(d,qf,0,&queue);
    VkPhysicalDeviceMemoryProperties mp; vkGetPhysicalDeviceMemoryProperties(pd,&mp);
    VkFormat format=VK_FORMAT_R8G8B8A8_UNORM;
    VkImage image; VK(vkCreateImage(d,&(VkImageCreateInfo){.sType=VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO,.imageType=VK_IMAGE_TYPE_2D,.format=format,.extent={W,H,1},.mipLevels=1,.arrayLayers=1,.samples=VK_SAMPLE_COUNT_1_BIT,.tiling=VK_IMAGE_TILING_OPTIMAL,.usage=VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT|VK_IMAGE_USAGE_TRANSFER_SRC_BIT,.sharingMode=VK_SHARING_MODE_EXCLUSIVE,.initialLayout=VK_IMAGE_LAYOUT_UNDEFINED},NULL,&image));
    VkMemoryRequirements mr; vkGetImageMemoryRequirements(d,image,&mr);
    VkDeviceMemory imem; VK(vkAllocateMemory(d,&(VkMemoryAllocateInfo){.sType=VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO,.allocationSize=mr.size,.memoryTypeIndex=memtype(mp,mr.memoryTypeBits,VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT)},NULL,&imem)); VK(vkBindImageMemory(d,image,imem,0));
    VkImageSubresourceRange range={VK_IMAGE_ASPECT_COLOR_BIT,0,1,0,1};
    VkImageView view; VK(vkCreateImageView(d,&(VkImageViewCreateInfo){.sType=VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO,.image=image,.viewType=VK_IMAGE_VIEW_TYPE_2D,.format=format,.subresourceRange=range},NULL,&view));
    VkAttachmentDescription at={.format=format,.samples=VK_SAMPLE_COUNT_1_BIT,.loadOp=VK_ATTACHMENT_LOAD_OP_CLEAR,.storeOp=VK_ATTACHMENT_STORE_OP_STORE,.stencilLoadOp=VK_ATTACHMENT_LOAD_OP_DONT_CARE,.stencilStoreOp=VK_ATTACHMENT_STORE_OP_DONT_CARE,.initialLayout=VK_IMAGE_LAYOUT_UNDEFINED,.finalLayout=VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL};
    VkAttachmentReference ar={0,VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL}; VkSubpassDescription sub={.pipelineBindPoint=VK_PIPELINE_BIND_POINT_GRAPHICS,.colorAttachmentCount=1,.pColorAttachments=&ar};
    VkSubpassDependency deps[]={ {.srcSubpass=VK_SUBPASS_EXTERNAL,.dstSubpass=0,.srcStageMask=VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT,.dstStageMask=VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT,.dstAccessMask=VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT}, {.srcSubpass=0,.dstSubpass=VK_SUBPASS_EXTERNAL,.srcStageMask=VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT,.dstStageMask=VK_PIPELINE_STAGE_TRANSFER_BIT,.srcAccessMask=VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT,.dstAccessMask=VK_ACCESS_TRANSFER_READ_BIT} };
    VkRenderPass rp; VK(vkCreateRenderPass(d,&(VkRenderPassCreateInfo){.sType=VK_STRUCTURE_TYPE_RENDER_PASS_CREATE_INFO,.attachmentCount=1,.pAttachments=&at,.subpassCount=1,.pSubpasses=&sub,.dependencyCount=2,.pDependencies=deps},NULL,&rp));
    VkFramebuffer fb; VK(vkCreateFramebuffer(d,&(VkFramebufferCreateInfo){.sType=VK_STRUCTURE_TYPE_FRAMEBUFFER_CREATE_INFO,.renderPass=rp,.attachmentCount=1,.pAttachments=&view,.width=W,.height=H,.layers=1},NULL,&fb));
    VkShaderModule vs,fs;
    VK(vkCreateShaderModule(d,&(VkShaderModuleCreateInfo){.sType=VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO,.codeSize=sizeof(vert),.pCode=vert},NULL,&vs));
    VK(vkCreateShaderModule(d,&(VkShaderModuleCreateInfo){.sType=VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO,.codeSize=sizeof(frag),.pCode=frag},NULL,&fs));
    VkPipelineShaderStageCreateInfo stages[]={ {.sType=VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO,.stage=VK_SHADER_STAGE_VERTEX_BIT,.module=vs,.pName="main"}, {.sType=VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO,.stage=VK_SHADER_STAGE_FRAGMENT_BIT,.module=fs,.pName="main"} };
    VkPipelineVertexInputStateCreateInfo vi={.sType=VK_STRUCTURE_TYPE_PIPELINE_VERTEX_INPUT_STATE_CREATE_INFO};
    VkPipelineInputAssemblyStateCreateInfo ia={.sType=VK_STRUCTURE_TYPE_PIPELINE_INPUT_ASSEMBLY_STATE_CREATE_INFO,.topology=VK_PRIMITIVE_TOPOLOGY_TRIANGLE_LIST};
    VkViewport vp={0,0,W,H,0,1}; VkRect2D sc={{0,0},{W,H}};
    VkPipelineViewportStateCreateInfo vps={.sType=VK_STRUCTURE_TYPE_PIPELINE_VIEWPORT_STATE_CREATE_INFO,.viewportCount=1,.pViewports=&vp,.scissorCount=1,.pScissors=&sc};
    VkPipelineRasterizationStateCreateInfo rs={.sType=VK_STRUCTURE_TYPE_PIPELINE_RASTERIZATION_STATE_CREATE_INFO,.polygonMode=VK_POLYGON_MODE_FILL,.cullMode=VK_CULL_MODE_NONE,.frontFace=VK_FRONT_FACE_COUNTER_CLOCKWISE,.lineWidth=1};
    VkPipelineMultisampleStateCreateInfo ms={.sType=VK_STRUCTURE_TYPE_PIPELINE_MULTISAMPLE_STATE_CREATE_INFO,.rasterizationSamples=VK_SAMPLE_COUNT_1_BIT};
    VkPipelineColorBlendAttachmentState cb={.colorWriteMask=VK_COLOR_COMPONENT_R_BIT|VK_COLOR_COMPONENT_G_BIT|VK_COLOR_COMPONENT_B_BIT|VK_COLOR_COMPONENT_A_BIT};
    VkPipelineColorBlendStateCreateInfo cbs={.sType=VK_STRUCTURE_TYPE_PIPELINE_COLOR_BLEND_STATE_CREATE_INFO,.attachmentCount=1,.pAttachments=&cb};
    VkPipelineLayout pl; VK(vkCreatePipelineLayout(d,&(VkPipelineLayoutCreateInfo){.sType=VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO},NULL,&pl));
    VkPipeline pipe; VK(vkCreateGraphicsPipelines(d,VK_NULL_HANDLE,1,&(VkGraphicsPipelineCreateInfo){.sType=VK_STRUCTURE_TYPE_GRAPHICS_PIPELINE_CREATE_INFO,.stageCount=2,.pStages=stages,.pVertexInputState=&vi,.pInputAssemblyState=&ia,.pViewportState=&vps,.pRasterizationState=&rs,.pMultisampleState=&ms,.pColorBlendState=&cbs,.layout=pl,.renderPass=rp,.subpass=0},NULL,&pipe));
    VkBuffer readback; VK(vkCreateBuffer(d,&(VkBufferCreateInfo){.sType=VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO,.size=W*H*4,.usage=VK_BUFFER_USAGE_TRANSFER_DST_BIT,.sharingMode=VK_SHARING_MODE_EXCLUSIVE},NULL,&readback));
    vkGetBufferMemoryRequirements(d,readback,&mr);
    VkDeviceMemory bmem; VK(vkAllocateMemory(d,&(VkMemoryAllocateInfo){.sType=VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO,.allocationSize=mr.size,.memoryTypeIndex=memtype(mp,mr.memoryTypeBits,VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT|VK_MEMORY_PROPERTY_HOST_COHERENT_BIT)},NULL,&bmem));
    VK(vkBindBufferMemory(d,readback,bmem,0));
    VkCommandPool cp; VK(vkCreateCommandPool(d,&(VkCommandPoolCreateInfo){.sType=VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO,.queueFamilyIndex=qf},NULL,&cp));
    VkCommandBuffer cmds[2]; VK(vkAllocateCommandBuffers(d,&(VkCommandBufferAllocateInfo){.sType=VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO,.commandPool=cp,.level=VK_COMMAND_BUFFER_LEVEL_PRIMARY,.commandBufferCount=2},cmds));
    VK(vkBeginCommandBuffer(cmds[0],&(VkCommandBufferBeginInfo){.sType=VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO}));
    VkClearValue clear={.color.float32={0,0,1,1}}; vkCmdBeginRenderPass(cmds[0],&(VkRenderPassBeginInfo){.sType=VK_STRUCTURE_TYPE_RENDER_PASS_BEGIN_INFO,.renderPass=rp,.framebuffer=fb,.renderArea=sc,.clearValueCount=1,.pClearValues=&clear},VK_SUBPASS_CONTENTS_INLINE);
    vkCmdBindPipeline(cmds[0],VK_PIPELINE_BIND_POINT_GRAPHICS,pipe); vkCmdDraw(cmds[0],3,1,0,0); vkCmdEndRenderPass(cmds[0]); VK(vkEndCommandBuffer(cmds[0]));
    VK(vkBeginCommandBuffer(cmds[1],&(VkCommandBufferBeginInfo){.sType=VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO,.flags=VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT}));
    VkBufferImageCopy copy={.imageSubresource={VK_IMAGE_ASPECT_COLOR_BIT,0,0,1},.imageExtent={W,H,1}};
    vkCmdCopyImageToBuffer(cmds[1],image,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,readback,1,&copy); VK(vkEndCommandBuffer(cmds[1]));
    VkFence fence; VK(vkCreateFence(d,&(VkFenceCreateInfo){.sType=VK_STRUCTURE_TYPE_FENCE_CREATE_INFO},NULL,&fence));
    VkSubmitInfo submit={.sType=VK_STRUCTURE_TYPE_SUBMIT_INFO,.commandBufferCount=1,.pCommandBuffers=&cmds[0]};
    /* Two warmup frames and one in-flight frame maximum, no GPU queue flooding. */
    for(int w=0;w<2;w++){ VK(vkQueueSubmit(queue,1,&submit,fence)); VK(vkWaitForFences(d,1,&fence,VK_TRUE,300000000)); VK(vkResetFences(d,1,&fence)); }
    static uint64_t starts[LIMIT], ends[LIMIT]; uint64_t zero=nsec(); unsigned frames=0;
    while(frames<LIMIT) {
        if(paced) until(zero+(uint64_t)frames*1000000000ull/60);
        if(nsec()-zero>=3000000000ull) break;
        starts[frames]=nsec()-zero;
        VK(vkQueueSubmit(queue,1,&submit,fence)); VK(vkWaitForFences(d,1,&fence,VK_TRUE,300000000));
        ends[frames]=nsec()-zero; VK(vkResetFences(d,1,&fence)); frames++;
    }
    REQUIRE(frames>=2); uint64_t elapsed=nsec()-zero;
    REQUIRE(elapsed<=3350000000ull && (elapsed>=2900000000ull || frames==LIMIT));
    /* Readback only after measurement: ensure at least the final real draw yielded expected pixels. */
    submit.pCommandBuffers=&cmds[1]; VK(vkQueueSubmit(queue,1,&submit,fence)); VK(vkWaitForFences(d,1,&fence,VK_TRUE,300000000));
    uint8_t *mapped=NULL; VK(vkMapMemory(d,bmem,0,W*H*4,0,(void**)&mapped));
    static const uint8_t green[]={0,255,0,255}, blue[]={0,0,255,255};
    REQUIRE(!memcmp(mapped+(W*(H/2)+W/2)*4,green,4)); REQUIRE(!memcmp(mapped,blue,4));
    unsigned greenpix=0,bluepix=0;
    for(unsigned i=0;i<W*H;i++){ if(!memcmp(mapped+4*i,green,4))greenpix++; if(!memcmp(mapped+4*i,blue,4))bluepix++;}
    REQUIRE(greenpix>=4000 && greenpix<=5200 && greenpix+bluepix==W*H);
    printf("frames=%u elapsed_ns=%llu scene_green=%u scene_blue=%u mode=%s stop=%s\n",frames,(unsigned long long)elapsed,greenpix,bluepix,argv[2],frames==LIMIT?"frame_budget":"time_budget");
    fprintf(out,"frame,start_ns,end_ns\n");
    for(unsigned i=0;i<frames;i++) fprintf(out,"%u,%llu,%llu\n",i,(unsigned long long)starts[i],(unsigned long long)ends[i]);
    REQUIRE(fclose(out)==0); fflush(stdout);
    vkUnmapMemory(d,bmem); vkDestroyFence(d,fence,NULL); vkDestroyCommandPool(d,cp,NULL); vkDestroyBuffer(d,readback,NULL); vkFreeMemory(d,bmem,NULL); vkDestroyPipeline(d,pipe,NULL); vkDestroyPipelineLayout(d,pl,NULL); vkDestroyShaderModule(d,vs,NULL); vkDestroyShaderModule(d,fs,NULL); vkDestroyFramebuffer(d,fb,NULL); vkDestroyRenderPass(d,rp,NULL); vkDestroyImageView(d,view,NULL); vkDestroyImage(d,image,NULL); vkFreeMemory(d,imem,NULL); vkDestroyDevice(d,NULL); vkDestroyInstance(in,NULL);
    return 0;
}
