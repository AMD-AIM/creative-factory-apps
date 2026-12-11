"""Doodle-to-art engine: SDXL-Lightning 4-step + scribble ControlNet on one Radeon GPU."""

import os
import threading
import time
from pathlib import Path

import torch
from diffusers import (
    AutoencoderKL,
    ControlNetModel,
    EulerDiscreteScheduler,
    StableDiffusionXLControlNetPipeline,
    UNet2DConditionModel,
)
from PIL import Image, ImageDraw, ImageFilter, ImageOps
from safetensors.torch import load_file
from transformers import CLIPModel, CLIPProcessor

from labels import LABELS

MODELS = Path(os.environ.get("MODELS_DIR", "/models"))
SDXL_BASE = os.environ.get("SDXL_BASE", str(MODELS / "sdxl-base"))
LIGHTNING_FILE = os.environ.get("LIGHTNING_FILE", str(MODELS / "sdxl_lightning_4step_unet.safetensors"))
CONTROLNET = os.environ.get("CONTROLNET", str(MODELS / "controlnet-scribble-sdxl"))
VAE_FIX = os.environ.get("VAE_FIX", str(MODELS / "sdxl-vae-fp16-fix"))

SIZE = 768
STEPS = 4
CN_SCALE = 0.5

STYLES = {
    "watercolor": ("水彩", "soft watercolor illustration of {}, children's book art, paper texture"),
    "cyberpunk": ("赛博朋克", "{}, cyberpunk neon city style, glowing magenta and cyan lights, highly detailed"),
    "ink": ("水墨", "traditional chinese ink wash painting of {}, sumi-e, rice paper, elegant brush strokes"),
    "ghibli": ("吉卜力", "{}, studio ghibli anime style, lush colors, hand-painted background, cinematic light"),
}

GENERIC_SUBJECT = "a whimsical scene"

CLIP_MODEL = os.environ.get("CLIP_MODEL", str(MODELS / "clip-vit-large-patch14"))
CLIP_TEMPLATE = "a child's line drawing of a {}"
# On real booth doodles, right guesses scored >= 0.31 and wrong ones <= 0.21.
CLIP_CONFIDENT = 0.3


def pick_device():
    """Use DOODLE_GPU if set, otherwise the visible GPU with the least VRAM in use.

    Asks amdsmi rather than torch.cuda.mem_get_info, which would open a context on every
    GPU, including ones colleagues are using.
    """
    if "DOODLE_GPU" in os.environ:
        return int(os.environ["DOODLE_GPU"])
    from gpu import vram_used_by_bus
    used = vram_used_by_bus()
    buses = [torch.cuda.get_device_properties(i).pci_bus_id for i in range(torch.cuda.device_count())]
    return min(range(len(buses)), key=lambda i: used[buses[i]])


def scribble_map(sketch):
    """Dark strokes on a white canvas -> white strokes on black, as the scribble ControlNet expects.

    Returns None when the canvas is empty.
    """
    gray = ImageOps.invert(sketch.convert("L"))
    strokes = gray.point(lambda v: 255 if v > 40 else 0)
    if strokes.getbbox() is None:
        return None
    return strokes.filter(ImageFilter.MaxFilter(3)).resize((SIZE, SIZE), Image.BILINEAR).convert("RGB")


class Engine:
    def __init__(self, device_index):
        torch.cuda.set_device(device_index)
        self.device_index = device_index
        self.device_name = torch.cuda.get_device_name(device_index)
        self.pci_bus = torch.cuda.get_device_properties(device_index).pci_bus_id
        self.lock = threading.Lock()

        unet = UNet2DConditionModel.from_config(UNet2DConditionModel.load_config(SDXL_BASE, subfolder="unet"))
        unet.load_state_dict(load_file(LIGHTNING_FILE))
        pipe = StableDiffusionXLControlNetPipeline.from_pretrained(
            SDXL_BASE,
            unet=unet,
            vae=AutoencoderKL.from_pretrained(VAE_FIX),
            controlnet=ControlNetModel.from_pretrained(CONTROLNET),
            variant="fp16",
        )
        pipe.scheduler = EulerDiscreteScheduler.from_config(pipe.scheduler.config, timestep_spacing="trailing")
        pipe.set_progress_bar_config(disable=True)
        # Standalone-loaded components stay fp32 unless the whole pipeline is cast; fp32 here is ~15x slower.
        self.pipe = pipe.to(f"cuda:{device_index}", torch.float16)

        self.clip = CLIPModel.from_pretrained(CLIP_MODEL).to(f"cuda:{device_index}", torch.float16).eval()
        self.clip_proc = CLIPProcessor.from_pretrained(CLIP_MODEL)
        self.label_keys = list(LABELS)
        with torch.no_grad():
            tok = self.clip_proc(text=[CLIP_TEMPLATE.format(k) for k in self.label_keys],
                                 return_tensors="pt", padding=True).to(f"cuda:{device_index}")
            text = self.clip.text_projection(self.clip.text_model(**tok).pooler_output)
            self.label_features = text / text.norm(dim=-1, keepdim=True)

    def classify(self, sketch, k=3):
        """Top-k (label key, probability) guesses for what the doodle shows."""
        with self.lock, torch.no_grad():
            px = self.clip_proc(images=sketch, return_tensors="pt")["pixel_values"]
            px = px.to(f"cuda:{self.device_index}", torch.float16)
            img = self.clip.visual_projection(self.clip.vision_model(pixel_values=px).pooler_output)
            img = img / img.norm(dim=-1, keepdim=True)
            top = (100 * img @ self.label_features.T).softmax(-1)[0].topk(k)
        return [(self.label_keys[i], p) for p, i in zip(top.values.tolist(), top.indices.tolist())]

    def generate(self, control, subject, style, seed):
        """subject is English prompt text, or None to let the model interpret the lines freely."""
        prompt = STYLES[style][1].format(f"a {subject}" if subject else GENERIC_SUBJECT)
        with self.lock:
            gen = torch.Generator(f"cuda:{self.device_index}").manual_seed(seed)
            torch.cuda.synchronize()
            started = time.perf_counter()
            image = self.pipe(
                prompt=prompt,
                image=control,
                width=SIZE,
                height=SIZE,
                num_inference_steps=STEPS,
                guidance_scale=0.0,
                controlnet_conditioning_scale=CN_SCALE,
                generator=gen,
            ).images[0]
            torch.cuda.synchronize()
            return image, time.perf_counter() - started

    def warmup(self):
        """First call per process compiles / searches MIOpen kernels; do it before visitors arrive."""
        sketch = Image.new("RGB", (SIZE, SIZE), "white")
        ImageDraw.Draw(sketch).ellipse((200, 200, 560, 560), outline="black", width=10)
        control = scribble_map(sketch)
        self.classify(sketch)
        return [round(self.generate(control, "cat", style, 0)[1], 2) for style in STYLES]
