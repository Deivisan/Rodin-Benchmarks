/* SPDX-License-Identifier: MIT
 * Rodin GS v1. Original silent PS2 homebrew: three geometry bands. No SDK,
 * system ROM, textures or external assets. $4 is the GIF packet cursor.
 */
.set noreorder
.set noat
.section .text.start,"ax",@progbits
.globl _start
_start:
  addiu $4,$0,0                 # non-interlaced NTSC
  addiu $5,$0,2
  addiu $6,$0,0
  addiu $3,$0,2                 # SetGsCrt (HLE)
  syscall
  lui $8,0x1200
  ori $9,$0,0x0062              # PMODE: read circuit 2
  sd $9,0($8)
  lui $9,0x0000
  ori $9,$9,0x0a00              # DISPFB2: FBW=5, 320 pixels
  sd $9,0x90($8)
  lui $9,%hi(display)
  addiu $9,$9,%lo(display)
  ld $10,0($9)
  sd $10,0xa0($8)               # DISPLAY2
  lui $4,%hi(packet)
  addiu $4,$4,%lo(packet)
  lui $5,%hi(packet_end)
  addiu $5,$5,%lo(packet_end)
  lui $9,0x1000
  ori $9,$9,0x6000              # GIF FIFO
emit:
  .word 0x78880000             # lq $8,0($4) (R5900)
  .word 0x7d280000             # sq $8,0($9)
  addiu $4,$4,16
  bne $4,$5,emit
  nop
  lui $9,0x0011               # CPU witness after submission, separate from rendering
  lui $8,0x5244
  ori $8,$8,0x4e31
  sw $8,0($9)
  addiu $3,$0,0x32             # SleepThread, do not spin
  syscall
idle:
  b idle
  nop
.section .rodata,"a",@progbits
.balign 16
display:
  .quad ((223 << 12) | 1279) << 32 | (3 << 23) | (25 << 12) | 636
.balign 16
packet:
  .quad ((1 << 60) | (1 << 15) | (packet_end - packet - 16) / 16)
  .quad 0x0e
.macro ad data, reg
  .quad \data, \reg
.endm
  ad (5 << 16),0x4c            # FRAME_1
  ad (1 << 32),0x4e           # ZBUF: no writes
  ad 0,0x18                   # XYOFFSET_1
  ad ((223 << 48) | (319 << 16)),0x40 # SCISSOR_1
  ad 0,0x47                   # TEST_1
  ad 6,0x00                   # PRIM: sprite
  ad 0x800e48dc,0x01          # RGBAQ, coral
  ad 0,0x05                   # XYZ2 origin
  ad ((3584 << 16) | 1536),0x05
  ad 0x80e8b72c,0x01          # turquoise
  ad 1536,0x05
  ad ((3584 << 16) | 3584),0x05
  ad 0x80ce347b,0x01          # violet
  ad 3584,0x05
  ad ((3584 << 16) | 5120),0x05
packet_end:
