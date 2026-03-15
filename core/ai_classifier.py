"""
ai_classifier.py - Offline AI vision backend for Shield Desk.

Supported backends
──────────────────
  "clip"       – OpenAI CLIP (~600 MB, zero-shot, fastest on CPU, RECOMMENDED)
  "moondream"  – Moondream2 (~1.8 GB, runs on CPU, VQA-based)
  "florence2"  – Microsoft Florence-2-base (~700 MB, caption-based)
  "mock"       – Pure keyword/heuristic classifier (zero dependencies)

The public API is the single function:

    result = classify_screen(image, window_title)
    # result = {"label": "focused"|"distracted",
    #            "confidence": float 0-1,
    #            "reason": str}

Architecture
────────────
Models are loaded ONCE at startup (load_model()) and kept in module-level
globals so repeated calls don't reload weights.  Loading is done in a
background thread by the Session controller – never on the GUI thread.
"""

import logging
import re
from PIL import Image

from core.config import (
    AI_BACKEND,
    CLIP_MODEL_ID,
    CLIP_FOCUS_LABELS,
    CLIP_DISTRACTION_LABELS,
    MOONDREAM_MODEL_ID,
    MOONDREAM_REVISION,
    FLORENCE2_MODEL_ID,
    FOCUS_CONFIDENCE_THRESHOLD,
    DISTRACTION_KEYWORDS,
)

logger = logging.getLogger("shield_desk.ai_classifier")

# ── Module-level model state ───────────────────────────────────────────────────
_model  = None
_tokenizer = None
_processor = None
_backend_loaded: str = ""


# ══════════════════════════════════════════════════════════════════════════════
#  Public API
# ══════════════════════════════════════════════════════════════════════════════

def load_model(backend: str = AI_BACKEND) -> str:
    """
    Load the AI model into memory.  Call this ONCE from a background thread
    before the capture loop starts.

    Returns the backend name that was successfully loaded.
    """
    global _model, _tokenizer, _processor, _backend_loaded

    if _backend_loaded == backend:
        return backend  # already loaded

    logger.info("Loading AI backend: %s …", backend)

    if backend == "clip":
        _load_clip()
    elif backend == "moondream":
        _load_moondream()
    elif backend == "florence2":
        _load_florence2()
    else:
        logger.info("Using mock (keyword-based) classifier.")
        _backend_loaded = "mock"

    logger.info("AI backend ready: %s", _backend_loaded)
    return _backend_loaded


def classify_screen(image: Image.Image, window_title: str = "") -> dict:
    """
    Analyse a screenshot and return a classification dict.

    Parameters
    ----------
    image        : PIL.Image (RGB) – the current screen capture
    window_title : str             – title of the active window

    Returns
    -------
    {
        "label":      "focused" | "distracted",
        "confidence": float (0-1),
        "reason":     str
    }
    """
    # 1. Fast keyword pre-check on window title (no model needed)
    kw_result = _keyword_check(window_title)
    if kw_result["label"] == "distracted":
        logger.debug("Keyword hit: %s", kw_result["reason"])
        return kw_result

    # 2. AI vision analysis
    backend = _backend_loaded or "mock"
    if backend == "clip":
        return _classify_clip(image, window_title)
    elif backend == "moondream":
        return _classify_moondream(image, window_title)
    elif backend == "florence2":
        return _classify_florence2(image, window_title)
    else:
        return _classify_mock(image, window_title)


# ══════════════════════════════════════════════════════════════════════════════
#  CLIP backend (RECOMMENDED)
# ══════════════════════════════════════════════════════════════════════════════

_clip_text_inputs = None   # pre-tokenized text inputs (cached)
_clip_num_focus = 0

def _load_clip():
    global _model, _processor, _backend_loaded, _clip_text_inputs, _clip_num_focus
    try:
        from transformers import CLIPProcessor, CLIPModel

        logger.info("Loading CLIP model: %s (this takes ~15-30s first time)…", CLIP_MODEL_ID)
        _processor = CLIPProcessor.from_pretrained(CLIP_MODEL_ID)
        _model = CLIPModel.from_pretrained(CLIP_MODEL_ID)
        _model.eval()

        # Pre-tokenize text labels ONCE (saves time per frame)
        all_labels = CLIP_FOCUS_LABELS + CLIP_DISTRACTION_LABELS
        _clip_num_focus = len(CLIP_FOCUS_LABELS)
        _clip_text_inputs = _processor(
            text=all_labels, return_tensors="pt", padding=True
        )

        _backend_loaded = "clip"
        logger.info("CLIP ready! %d labels pre-tokenized.", len(all_labels))
    except Exception as exc:
        logger.error("Failed to load CLIP: %s – falling back to mock.", exc)
        _backend_loaded = "mock"


def _classify_clip(image: Image.Image, window_title: str) -> dict:
    """
    Use CLIP zero-shot classification.
    Text inputs are pre-tokenized at load time; only image changes per frame.
    """
    try:
        import torch

        # Build inputs: cached text tokens + fresh image
        image_inputs = _processor(images=image, return_tensors="pt")
        inputs = {
            "input_ids": _clip_text_inputs["input_ids"],
            "attention_mask": _clip_text_inputs["attention_mask"],
            "pixel_values": image_inputs["pixel_values"],
        }

        with torch.no_grad():
            outputs = _model(**inputs)
            probs = outputs.logits_per_image[0].softmax(dim=0)

        # Sum probabilities for focus vs distraction categories
        focus_prob = probs[:_clip_num_focus].sum().item()
        distract_prob = probs[_clip_num_focus:].sum().item()

        # Best matching label
        all_labels = CLIP_FOCUS_LABELS + CLIP_DISTRACTION_LABELS
        best_idx = probs.argmax().item()
        best_label = all_labels[best_idx]

        if focus_prob > distract_prob:
            label = "focused"
            confidence = min(0.5 + focus_prob * 0.5, 0.95)
            reason = f"CLIP: productive ({focus_prob:.0%} vs {distract_prob:.0%}) — '{best_label}'"
        else:
            label = "distracted"
            confidence = min(0.5 + distract_prob * 0.5, 0.95)
            reason = f"CLIP: distraction ({distract_prob:.0%} vs {focus_prob:.0%}) — '{best_label}'"

        logger.debug("CLIP: %s (%.2f) — %s", label, confidence, reason)
        return {"label": label, "confidence": confidence, "reason": reason}


    except Exception as exc:
        logger.error("CLIP inference error: %s", exc)
        return _classify_mock(image, window_title)


# ══════════════════════════════════════════════════════════════════════════════
#  Moondream2 backend
# ══════════════════════════════════════════════════════════════════════════════

_FOCUS_PROMPT = (
    "Look at this screenshot. Is the person using this computer for studying, "
    "reading, writing, coding, or other productive work? "
    "Answer with ONLY one word: 'yes' if it is productive work, 'no' if it is "
    "social media, games, video streaming, or other distraction."
)

def _load_moondream():
    global _model, _tokenizer, _backend_loaded
    try:
        from transformers import AutoModelForCausalLM, AutoTokenizer
        import torch

        _tokenizer = AutoTokenizer.from_pretrained(
            MOONDREAM_MODEL_ID,
            revision=MOONDREAM_REVISION,
        )
        _model = AutoModelForCausalLM.from_pretrained(
            MOONDREAM_MODEL_ID,
            revision=MOONDREAM_REVISION,
            trust_remote_code=True,
            # Use CPU if no GPU – fp32 is fine for inference
            torch_dtype=torch.float32,
        )
        _model.eval()
        _backend_loaded = "moondream"
    except Exception as exc:
        logger.error(
            "Failed to load Moondream: %s – falling back to mock.\n"
            "TIP: If you see a pyvips error, run: pip install pyvips-binary pyvips",
            exc,
        )
        _backend_loaded = "mock"


def _classify_moondream(image: Image.Image, window_title: str) -> dict:
    try:
        enc_image = _model.encode_image(image)
        answer = _model.query(enc_image, _FOCUS_PROMPT)["answer"].strip().lower()
        logger.debug("Moondream raw answer: %r", answer)

        focused = answer.startswith("yes")
        confidence = 0.85 if focused else 0.80
        label = "focused" if focused else "distracted"
        reason = f"Moondream answered '{answer}'"
        return {"label": label, "confidence": confidence, "reason": reason}
    except Exception as exc:
        logger.error("Moondream inference error: %s", exc)
        return _classify_mock(image, window_title)


# ══════════════════════════════════════════════════════════════════════════════
#  Florence-2 backend
# ══════════════════════════════════════════════════════════════════════════════

def _load_florence2():
    global _model, _processor, _backend_loaded
    try:
        from transformers import AutoProcessor, AutoModelForCausalLM
        import torch

        _processor = AutoProcessor.from_pretrained(
            FLORENCE2_MODEL_ID, trust_remote_code=True
        )
        _model = AutoModelForCausalLM.from_pretrained(
            FLORENCE2_MODEL_ID,
            trust_remote_code=True,
            torch_dtype=torch.float32,
        )
        _model.eval()
        _backend_loaded = "florence2"
    except Exception as exc:
        logger.error("Failed to load Florence-2: %s – falling back to mock.", exc)
        _backend_loaded = "mock"


def _classify_florence2(image: Image.Image, window_title: str) -> dict:
    """
    Florence-2 doesn't do free-form VQA out-of-the-box in the base model,
    so we use its image captioning task and then classify the caption.
    """
    try:
        import torch
        task = "<MORE_DETAILED_CAPTION>"
        inputs = _processor(text=task, images=image, return_tensors="pt")
        with torch.no_grad():
            output_ids = _model.generate(
                input_ids=inputs["input_ids"],
                pixel_values=inputs["pixel_values"],
                max_new_tokens=100,
                num_beams=1,
            )
        caption = _processor.batch_decode(output_ids, skip_special_tokens=True)[0]
        logger.debug("Florence-2 caption: %r", caption)
        return _classify_caption(caption)
    except Exception as exc:
        logger.error("Florence-2 inference error: %s", exc)
        return _classify_mock(image, window_title)


def _classify_caption(caption: str) -> dict:
    """Classify a textual image caption using keyword heuristics."""
    caption_lower = caption.lower()

    distraction_terms = [
        "social media", "facebook", "instagram", "twitter", "tiktok",
        "youtube", "video game", "gaming", "netflix", "streaming",
        "chat", "messaging", "shopping", "reddit", "discord", "music player",
    ]
    focus_terms = [
        "code", "programming", "text editor", "document", "spreadsheet",
        "book", "pdf", "lecture", "notes", "study", "research", "browser.*search",
        "terminal", "ide", "compiler",
    ]

    distraction_score = sum(1 for t in distraction_terms if t in caption_lower)
    focus_score = sum(1 for t in focus_terms if re.search(t, caption_lower))

    if distraction_score > focus_score:
        return {
            "label": "distracted",
            "confidence": min(0.5 + distraction_score * 0.1, 0.95),
            "reason": f"Caption contained distraction terms: {caption[:80]}",
        }
    return {
        "label": "focused",
        "confidence": min(0.5 + focus_score * 0.1, 0.95),
        "reason": f"Caption suggests productive work: {caption[:80]}",
    }


# ══════════════════════════════════════════════════════════════════════════════
#  Mock (keyword / heuristic) backend
# ══════════════════════════════════════════════════════════════════════════════

def _classify_mock(image: Image.Image, window_title: str) -> dict:
    """
    Fallback when no AI model is available.
    Uses window title keyword matching + dominant colour heuristic.
    """
    kw = _keyword_check(window_title)
    if kw["label"] == "distracted":
        return kw

    # Colour heuristic: very bright / saturated images often = media/games
    try:
        import numpy as np
        arr = np.array(image.resize((64, 64)))
        mean_sat = float(np.std(arr))   # rough proxy for saturation variance
        if mean_sat > 70:
            return {
                "label": "distracted",
                "confidence": 0.55,
                "reason": "High colour variance (possible media/game)",
            }
    except Exception:
        pass

    return {
        "label": "focused",
        "confidence": 0.60,
        "reason": "No distraction signals detected (mock mode)",
    }


# ══════════════════════════════════════════════════════════════════════════════
#  Shared helpers
# ══════════════════════════════════════════════════════════════════════════════

def _keyword_check(window_title: str) -> dict:
    title_lower = window_title.lower()
    for kw in DISTRACTION_KEYWORDS:
        if kw in title_lower:
            return {
                "label": "distracted",
                "confidence": 0.95,
                "reason": f"Window title contains '{kw}': {window_title}",
            }
    return {"label": "focused", "confidence": 0.60, "reason": "No keyword match"}
