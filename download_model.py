"""
download_model.py - One-time setup script to download AI model weights.

Run this ONCE while you have internet access.
After that, Shield Desk runs 100% offline using the HuggingFace local cache.

Usage:
    python download_model.py                     # downloads CLIP (default, ~600 MB)
    python download_model.py --backend moondream # downloads Moondream2 (~1.8 GB)
    python download_model.py --backend florence2 # downloads Florence-2-base (~700 MB)
    python download_model.py --backend all       # downloads all models
"""

import argparse
import logging
import sys

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("shield_desk.downloader")


def download_clip():
    logger.info("Downloading CLIP model weights …")
    logger.info("Model: openai/clip-vit-base-patch32 | Estimated size: ~600 MB")
    from transformers import CLIPProcessor, CLIPModel
    CLIPProcessor.from_pretrained("openai/clip-vit-base-patch32")
    CLIPModel.from_pretrained("openai/clip-vit-base-patch32")
    logger.info("✅ CLIP downloaded and cached.")


def download_moondream():
    logger.info("Downloading Moondream2 weights …")
    logger.info("Model: vikhyatk/moondream2 | Revision: 2024-08-26")
    logger.info("Estimated size: ~1.8 GB")
    from transformers import AutoModelForCausalLM, AutoTokenizer
    AutoTokenizer.from_pretrained(
        "vikhyatk/moondream2", revision="2024-08-26"
    )
    AutoModelForCausalLM.from_pretrained(
        "vikhyatk/moondream2", revision="2024-08-26",
        trust_remote_code=True,
    )
    logger.info("✅ Moondream2 downloaded and cached.")


def download_florence2():
    logger.info("Downloading Florence-2-base weights …")
    logger.info("Model: microsoft/Florence-2-base | Estimated size: ~700 MB")
    from transformers import AutoProcessor, AutoModelForCausalLM
    AutoProcessor.from_pretrained("microsoft/Florence-2-base", trust_remote_code=True)
    AutoModelForCausalLM.from_pretrained(
        "microsoft/Florence-2-base", trust_remote_code=True
    )
    logger.info("✅ Florence-2-base downloaded and cached.")


def main():
    parser = argparse.ArgumentParser(description="Download Shield Desk AI models")
    parser.add_argument(
        "--backend", choices=["clip", "moondream", "florence2", "all"],
        default="clip",
        help="Which model backend to download (default: clip, ~600 MB)",
    )
    args = parser.parse_args()

    try:
        if args.backend in ("clip", "all"):
            download_clip()
        if args.backend in ("moondream", "all"):
            download_moondream()
        if args.backend in ("florence2", "all"):
            download_florence2()
        logger.info("All downloads complete. Shield Desk is ready for offline use.")
    except Exception as exc:
        logger.error("Download failed: %s", exc)
        logger.error("Make sure you have internet access and transformers installed.")
        sys.exit(1)


if __name__ == "__main__":
    main()
