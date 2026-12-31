// SPDX-License-Identifier: MIT
// Original deterministic GE workload: no game/BIOS/media dependency.
#include <pspdisplay.h>
#include <pspgu.h>
#include <pspkernel.h>
#include <stdint.h>

PSP_MODULE_INFO("Rodin GE 1", PSP_MODULE_USER, 1, 0);
PSP_MAIN_THREAD_ATTR(PSP_THREAD_ATTR_USER | PSP_THREAD_ATTR_VFPU);

enum { W = 480, H = 272, PITCH = 512, TEX = 64, N = 256 };
static uint32_t commands[262144] __attribute__((aligned(16)));
static uint32_t texture[TEX*TEX] __attribute__((aligned(64)));
typedef struct { uint16_t u, v; int16_t x, y, z; } Vertex;

static int exit_cb(int a, int b, void *c) {
    (void)a; (void)b; (void)c;
    sceKernelExitGame();
    return 0;
}
static int callback_thread(SceSize argc, void *argp) {
    (void)argc; (void)argp;
    sceKernelRegisterExitCallback(sceKernelCreateCallback("exit", exit_cb, 0));
    sceKernelSleepThreadCB();
    return 0;
}
int main(void) {
    int thread = sceKernelCreateThread("callbacks", callback_thread, 0x13, 0x1000, 0, 0);
    if (thread >= 0) sceKernelStartThread(thread, 0, 0);
    for (unsigned y=0; y<TEX; ++y)
        for (unsigned x=0; x<TEX; ++x) {
            unsigned pattern = (((x>>3) ^ (y>>3)) & 1) ? 95 : 170;
            texture[y*TEX+x] = (pattern << 24) | ((x*4u) << 16) |
                ((y*4u) << 8) | ((x ^ y)*4u);
        }
    sceKernelDcacheWritebackRange(texture, sizeof(texture));
    sceGuInit();
    sceGuStart(GU_DIRECT, commands);
    sceGuDrawBuffer(GU_PSM_8888, (void *)0, PITCH);
    sceGuDispBuffer(W,H,(void *)(PITCH*H*4),PITCH);
    sceGuOffset(2048-W/2,2048-H/2);
    sceGuViewport(2048,2048,W,H);
    sceGuScissor(0,0,W,H);
    sceGuEnable(GU_SCISSOR_TEST);
    sceGuDisable(GU_DEPTH_TEST);
    sceGuEnable(GU_TEXTURE_2D);
    sceGuEnable(GU_BLEND);
    sceGuBlendFunc(GU_ADD, GU_SRC_ALPHA, GU_ONE_MINUS_SRC_ALPHA, 0, 0);
    sceGuTexMode(GU_PSM_8888,0,0,0);
    sceGuTexImage(0,TEX,TEX,TEX,texture);
    sceGuTexFunc(GU_TFX_REPLACE,GU_TCC_RGBA);
    sceGuTexFilter(GU_LINEAR,GU_LINEAR);
    sceGuTexWrap(GU_CLAMP,GU_CLAMP);
    sceGuFinish();
    sceGuSync(GU_SYNC_FINISH,GU_SYNC_WHAT_DONE);
    sceDisplayWaitVblankStart();
    sceGuDisplay(GU_TRUE);
    for (unsigned frame = 0; ; ++frame) {
        sceGuStart(GU_DIRECT,commands);
        sceGuClearColor(0xff231811);
        sceGuClear(GU_COLOR_BUFFER_BIT);
        for (unsigned i=0; i<N; ++i) {
            int x=(int)((i*73u+frame*(1u+i%5u))%W)-42;
            int y=(int)((i*37u+frame*(1u+i%3u))%H)-42;
            Vertex *v=sceGuGetMemory(2*sizeof(*v));
            v[0]=(Vertex){0,0,x,y,0};
            v[1]=(Vertex){TEX,TEX,x+84,y+84,0};
            sceGuDrawArray(GU_SPRITES,GU_TEXTURE_16BIT|GU_VERTEX_16BIT|GU_TRANSFORM_2D,2,0,v);
        }
        sceGuFinish();
        sceGuSync(GU_SYNC_FINISH,GU_SYNC_WHAT_DONE);
        sceDisplayWaitVblankStart();
        sceGuSwapBuffers();
    }
}
