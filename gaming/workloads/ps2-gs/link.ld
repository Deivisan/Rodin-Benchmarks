ENTRY(_start)
PHDRS { code PT_LOAD FLAGS(5); }
SECTIONS {
 . = 0x00100000; .text : { *(.text.start) *(.text*) } :code
 .rodata : ALIGN(16) { *(.rodata*) } :code
 /DISCARD/ : { *(.reginfo) *(.MIPS.abiflags) *(.comment) *(.pdr) *(.got*) *(.data*) *(.bss*) }
}
