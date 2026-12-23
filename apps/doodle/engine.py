"""Doodle-to-art on Radeon: SDXL-Lightning 4-step (every stroke) and FLUX.2 [klein] 4B 4-step (after a pause)."""

import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import torch
from diffusers import (
    AutoencoderKL,
    ControlNetModel,
    EulerDiscreteScheduler,
    Flux2KleinPipeline,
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
    "christmas": ("圣诞", ("{}, cozy christmas holiday illustration, snowy night, warm fairy lights, "
                           "red and green, festive storybook art")),
}

# Seasonal styles leave /api/options after their last day (China time). Requests that still name one are served,
# so pages opened before the cutoff keep working.
SEASONAL_UNTIL = {"christmas": date(2026, 12, 31)}
CHINA_TZ = timezone(timedelta(hours=8))


def listed_styles(now=None):
    today = (now or datetime.now(CHINA_TZ)).astimezone(CHINA_TZ).date()
    return [k for k in STYLES if today <= SEASONAL_UNTIL.get(k, date.max)]


GENERIC_SUBJECT = "a whimsical scene"

KLEIN_ENABLED = os.environ.get("DOODLE_KLEIN", "1") == "1"
KLEIN_BASE = os.environ.get("KLEIN_BASE", str(MODELS / "flux2-klein-4b"))
KLEIN_SIZE = 768
KLEIN_STEPS = 4
# Prompt embeddings are padded to this many tokens; the longest style x label prompt is under 100.
KLEIN_MAX_TOKENS = 160
KLEIN_GENERIC_SUBJECT = "a whimsical scene"
# Without it, ink paintings get fake calligraphy and seals, and some pictures a signature.
KLEIN_NO_TEXT = " No text, no letters, no calligraphy, no signature, no seal."
# With "traditional chinese" or "rice paper" in the prompt, klein adds a poem and a red seal to most ink paintings
# whatever KLEIN_NO_TEXT says, so its ink style names neither.
KLEIN_INK = "ink wash painting of {}, monochrome sumi-e brushwork, soft grey washes on plain white paper"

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


def gpu_thread(device_index):
    """One worker thread for all of an engine's GPU calls.

    Each thread that runs GPU work gets its own BLAS and MIOpen handles and workspaces. Served from the web
    server's thread pool, those added up to over a gigabyte and starved the VAE decode on a 32 GB card.
    """
    return ThreadPoolExecutor(1, initializer=torch.cuda.set_device, initargs=(device_index,))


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
        self.gpu = gpu_thread(device_index)
        self.release_cache = False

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
        return self.gpu.submit(self._classify, sketch, k).result()

    def _classify(self, sketch, k):
        with torch.no_grad():
            px = self.clip_proc(images=sketch, return_tensors="pt")["pixel_values"]
            px = px.to(f"cuda:{self.device_index}", torch.float16)
            img = self.clip.visual_projection(self.clip.vision_model(pixel_values=px).pooler_output)
            img = img / img.norm(dim=-1, keepdim=True)
            top = (100 * img @ self.label_features.T).softmax(-1)[0].topk(k)
        return [(self.label_keys[i], p) for p, i in zip(top.values.tolist(), top.indices.tolist())]

    def generate(self, control, subject, style, seed):
        """subject is English prompt text, or None to let the model interpret the lines freely."""
        return self.gpu.submit(self._generate, control, subject, style, seed).result()

    def _generate(self, control, subject, style, seed):
        prompt = STYLES[style][1].format(f"a {subject}" if subject else GENERIC_SUBJECT)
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
        seconds = time.perf_counter() - started
        if self.release_cache:
            torch.cuda.empty_cache()
        return image, seconds

    def warmup(self):
        """First call per process compiles / searches MIOpen kernels; do it before visitors arrive."""
        sketch = Image.new("RGB", (SIZE, SIZE), "white")
        ImageDraw.Draw(sketch).ellipse((200, 200, 560, 560), outline="black", width=10)
        control = scribble_map(sketch)
        self.classify(sketch)
        return [round(self.generate(control, "cat", style, 0)[1], 2) for style in STYLES]


def klein_prompt(style, subject):
    """klein repaints the doodle as an edit, so the prompt also says what becomes of the visitor's lines.

    Asked only for a style, it keeps the black lines on top of the painting. A free doodle has no subject to
    paint the lines into, so each line is asked to become something; asked for a landscape instead, it drops
    the doodle altogether.
    """
    template = KLEIN_INK if style == "ink" else STYLES[style][1]
    if subject is None:
        return (f"Turn this rough line doodle into {template.format(KLEIN_GENERIC_SUBJECT)}. Keep where "
                "every line is and the shape it makes, but turn each line into something in the scene, such as a "
                "creature, a building, a hill, a cloud or a moon, painted in that style, so no black outlines "
                "remain." + KLEIN_NO_TEXT)
    return (f"Repaint this rough line doodle as {template.format(f'a {subject}')}. Keep its shapes and "
            "layout, but paint over the black outlines so no sketch lines remain." + KLEIN_NO_TEXT)


class KleinEngine:
    """FLUX.2 [klein] 4B, 4 steps, editing the doodle itself (no ControlNet). About 2.7 s per image on an R9700.

    Every prompt is a style template times a label (or free), so all of them are encoded at start and the 8 GB
    text encoder is dropped. The embeddings, about 1.7 GB, wait in host memory until a request needs one.
    """

    def __init__(self, device_index):
        self.device = f"cuda:{device_index}"
        self.device_name = torch.cuda.get_device_name(device_index)
        self.pci_bus = torch.cuda.get_device_properties(device_index).pci_bus_id
        self.gpu = gpu_thread(device_index)
        self.release_cache = False
        pipe = Flux2KleinPipeline.from_pretrained(KLEIN_BASE, torch_dtype=torch.bfloat16)
        pipe.set_progress_bar_config(disable=True)

        prompts = [klein_prompt(style, subject) for style in STYLES for subject in (None, *LABELS)]
        pipe.text_encoder.to(self.device)
        self.prompt_embeds = {}
        with torch.no_grad():
            for i in range(0, len(prompts), 16):
                batch = prompts[i:i + 16]
                embeds, _ = pipe.encode_prompt(list(batch), device=self.device, max_sequence_length=KLEIN_MAX_TOKENS)
                self.prompt_embeds.update(zip(batch, embeds.cpu()))
        pipe.text_encoder = None
        torch.cuda.empty_cache()
        self.pipe = pipe.to(self.device)

    def generate(self, control, subject, style, seed):
        return self.gpu.submit(self._generate, control, subject, style, seed).result()

    def _generate(self, control, subject, style, seed):
        embeds = self.prompt_embeds[klein_prompt(style, subject)][None].to(self.device)
        gen = torch.Generator(self.device).manual_seed(seed)
        torch.cuda.synchronize(self.device)
        started = time.perf_counter()
        image = self.pipe(
            # klein repaints a picture, so it gets the doodle back as dark lines on white.
            image=ImageOps.invert(control),
            prompt=None,
            prompt_embeds=embeds,
            width=KLEIN_SIZE,
            height=KLEIN_SIZE,
            num_inference_steps=KLEIN_STEPS,
            guidance_scale=1.0,
            generator=gen,
        ).images[0]
        torch.cuda.synchronize(self.device)
        seconds = time.perf_counter() - started
        if self.release_cache:
            torch.cuda.empty_cache()
        return image, seconds

    def warmup(self):
        sketch = Image.new("RGB", (SIZE, SIZE), "white")
        ImageDraw.Draw(sketch).ellipse((200, 200, 560, 560), outline="black", width=10)
        return round(self.generate(scribble_map(sketch), "cat", "watercolor", 0)[1], 2)
