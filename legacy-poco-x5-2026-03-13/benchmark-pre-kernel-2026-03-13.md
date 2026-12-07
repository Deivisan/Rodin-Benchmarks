# 🦞🔥 BENCHMARK PRE-KERNEL CHANGE
**Date:** 2026-03-13 09:51 BRT
**Kernel:** 5.4.302-Matrix-Terbo-055 #25 SMP PREEMPT
**Device:** Poco X5 5G (Snapdragon 695)

---

## 📱 SYSTEM STATE

### CPU
- **Architecture:** ARM64 (aarch64)
- **Cores:** 8 (2x A78 @ 2.2GHz + 6x A55 @ 1.8GHz)
- **Governor:** schedutil
- **Current Frequencies:**
  - cpu0-2: 1804 MHz (A78 cluster)
  - cpu3-5: 300-576 MHz (A55 cluster)
  - cpu6-7: 1228-1401 MHz (A55 cluster)
- **BogoMIPS:** 38.40 per core

### Memory
- **Total RAM:** 7.3 GB
- **Used:** 6.5 GB (88%)
- **Available:** 805 MB
- **Swap (ZRAM):** 8.0 GB total, 1.7 GB used (21%)
- **Dirty pages:** 1.6 MB
- **Writeback:** 12 KB

### Storage
- **Total:** 223 GB
- **Used:** 94 GB (43%)
- **Available:** 129 GB

### GPU (Adreno 619)
- **Device:** /dev/kgsl-3d0 (rw-rw-rw-)
- **Frequencies:** 840, 770, 650, 490, 390, 266 MHz
- **Current:** 266 MHz
- **Busy:** 16%

### Thermal
- **CPU cores:** 39-41°C
- **GPU:** 37-38°C
- **Battery:** 31°C
- **Modem:** 36-38°C
- **Overall:** Healthy (all <45°C)

### Battery
- **Level:** 92%
- **Status:** Discharging
- **Temperature:** 31°C

### Uptime
- **23 hours, 21 minutes**

---

## 🚀 PERFORMANCE BENCHMARKS

### CPU (sysbench)
- **Single-thread:** 889.79 events/sec
- **Multi-thread (8 cores):** 3594.49 events/sec
- **Scaling efficiency:** 4.04x (50.5% of theoretical 8x)

### Memory (dd)
- **Write speed:** 746 MB/s
- **Read speed:** 743 MB/s
- **Consistency:** Excellent (±0.4%)

### Compression (bzip2)
- **100MB random data:** ~18.4 seconds
- **Compression ratio:** 101MB (slightly expanded - random data)

### Floating Point (bc)
- **Pi calculation (5000 digits):** 20.35 seconds

---

## 🦞 RUNTIME BENCHMARKS

### Bun 1.3.10 (ARM64)
- **Fibonacci(35):** 107.43ms
- **Array ops (100k):** 10.30ms
- **String concat (10k):** 0.89ms
- **Overall:** Excellent performance

### Python 3.14.3
- **Fibonacci(30):** 156.38ms
- **List comprehension (1M):** 89.82ms
- **Overall:** Good performance

### Rust 1.94.0 (compiled -O)
- **Sum multiples of 3 (0-10M):** 13.16ms
- **Overall:** Blazing fast (native ARM64)

---

## 📊 RUNTIME VERSIONS
- **Bun:** 1.3.10
- **Python:** 3.14.3
- **Rust:** 1.94.0
- **Go:** 1.26.1
- **Java:** OpenJDK 25.0.2
- **Zig:** 0.15.2

---

## 🎯 BASELINE ESTABLISHED
All metrics captured. System is stable and performing well.
Ready for kernel upgrade.

