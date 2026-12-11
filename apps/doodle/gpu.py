"""VRAM in use per Radeon GPU, via amdsmi, for picking a free card when DOODLE_GPU is unset."""

import amdsmi


def _bus(bdf):
    return int(bdf.split(":")[1], 16)


def vram_used_by_bus():
    amdsmi.amdsmi_init()
    return {_bus(amdsmi.amdsmi_get_gpu_device_bdf(h)): amdsmi.amdsmi_get_gpu_vram_usage(h)["vram_used"]
            for h in amdsmi.amdsmi_get_processor_handles()}
