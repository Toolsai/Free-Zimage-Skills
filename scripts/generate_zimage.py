#!/usr/bin/env python3
import argparse
import json
import os
import re
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

import requests

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass  # python-dotenv is optional


DEFAULT_API_KEY = None
DEFAULT_MODELSCOPE_MODEL = "Tongyi-MAI/Z-Image-Turbo"
MODELSCOPE_BASE_URL = "https://api-inference.modelscope.cn"
ATLAS_MODEL = "z-image/turbo"
ATLAS_BASE_URL = "https://api.atlascloud.ai"
ATLAS_FAILED_STATUSES = {"failed", "cancelled", "canceled", "timeout"}


def _output_path(prompt, output_path):
    """Return an explicit output path or build a timestamped default."""
    if output_path:
        return Path(output_path)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_prompt = re.sub(r"[^A-Za-z0-9_-]+", "_", prompt[:20]).strip("_")
    return Path(f"zimage_{timestamp}_{safe_prompt or 'image'}.png")


def _save_download(image_url, output_path):
    """Download an image and atomically place it at output_path."""
    response = requests.get(image_url, timeout=60)
    if response.status_code != 200:
        print(f"Error downloading image: {response.status_code}")
        return False

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=output_path.parent,
            prefix=f".{output_path.name}.",
            suffix=".part",
            delete=False,
        ) as temp_file:
            temp_path = Path(temp_file.name)
            temp_file.write(response.content)
            temp_file.flush()
            os.fsync(temp_file.fileno())
        temp_path.replace(output_path)
    except OSError as error:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
        print(f"Error saving image: {error}")
        return False

    print(f"Image saved to: {output_path.resolve()}")
    return True


def _atlas_prediction(response):
    """Extract prediction data from an Atlas API response."""
    try:
        payload = response.json()
    except (ValueError, json.JSONDecodeError):
        print("Error: Atlas Cloud returned a non-JSON response.")
        return None
    code = payload.get("code")
    if code not in (None, 0, 200):
        print(f"Atlas Cloud error: {payload.get('msg') or payload.get('message') or code}")
        return None
    prediction = payload.get("data", payload)
    if not isinstance(prediction, dict):
        print("Error: Atlas Cloud response did not contain prediction data.")
        return None
    return prediction


def _atlas_size(size):
    """Convert WIDTHxHEIGHT to the Atlas WIDTH*HEIGHT schema format."""
    match = re.fullmatch(r"(\d+)[x*](\d+)", size.strip())
    if not match:
        raise ValueError("Atlas size must use WIDTHxHEIGHT, for example 1024x1024")
    width, height = (int(value) for value in match.groups())
    if not 512 <= width <= 2048 or not 512 <= height <= 2048:
        raise ValueError("Atlas width and height must each be between 512 and 2048")
    return f"{width}*{height}"


def generate_atlas_image(prompt, output_path=None, size="1024x1024"):
    """Generate one Z-Image through Atlas Cloud and poll its prediction."""
    token = os.environ.get("ATLASCLOUD_API_KEY")
    if not token:
        print("Error: No Atlas Cloud API key provided.")
        print("Set the ATLASCLOUD_API_KEY environment variable.")
        return False
    try:
        atlas_size = _atlas_size(size)
    except ValueError as error:
        print(f"Error: {error}")
        return False

    output_path = _output_path(prompt, output_path)
    base_url = os.environ.get("ATLASCLOUD_API_BASE", ATLAS_BASE_URL).rstrip("/")
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    data = {
        "model": ATLAS_MODEL,
        "prompt": prompt,
        "prompt_extend": False,
        "seed": -1,
        "size": atlas_size,
        "enable_base64_output": False,
        "enable_sync_mode": False,
    }

    print(f"Generating image with Z-Image ({ATLAS_MODEL}) via Atlas Cloud...")
    print(f"Prompt: {prompt}")

    # Submit once. Only the prediction GET is polled.
    response = requests.post(
        f"{base_url}/api/v1/model/generateImage",
        headers=headers,
        json=data,
        timeout=60,
    )
    if response.status_code != 200:
        print(f"Error submitting Atlas task: {response.status_code}")
        print(response.text)
        return False
    prediction = _atlas_prediction(response)
    if prediction is None:
        return False

    task_id = prediction.get("id")
    deadline = time.monotonic() + 300
    delay = 2.0
    while not prediction.get("outputs"):
        status = str(prediction.get("status", "")).lower()
        if status in ATLAS_FAILED_STATUSES:
            print(f"Atlas generation failed with status: {status}")
            return False
        if not task_id:
            print("Error: No prediction ID received from Atlas Cloud.")
            return False
        if time.monotonic() >= deadline:
            print("Timeout waiting for Atlas image generation.")
            return False

        time.sleep(delay)
        poll_response = requests.get(
            f"{base_url}/api/v1/model/prediction/{quote(str(task_id), safe='')}",
            headers=headers,
            timeout=30,
        )
        if poll_response.status_code != 200:
            print(f"Atlas polling error: {poll_response.status_code}")
            delay = min(delay * 1.5, 10.0)
            continue
        prediction = _atlas_prediction(poll_response)
        if prediction is None:
            return False
        delay = min(delay * 1.5, 10.0)

    return _save_download(prediction["outputs"][0], output_path)


def generate_modelscope_image(
    prompt,
    output_path=None,
    api_key=None,
    model=None,
    size="1024x1024",
):
    """Generate one Z-Image through ModelScope's asynchronous API."""
    token = api_key or os.environ.get("MODELSCOPE_API_TOKEN") or DEFAULT_API_KEY
    if not token:
        print("Error: No ModelScope API key provided.")
        print("Set MODELSCOPE_API_TOKEN or pass --api-key.")
        return False

    model_id = model or DEFAULT_MODELSCOPE_MODEL
    output_path = _output_path(prompt, output_path)
    print(f"Generating image with Z-Image ({model_id}) via ModelScope...")
    print(f"Prompt: {prompt}")

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-ModelScope-Async-Mode": "true",
    }
    data = {"model": model_id, "prompt": prompt, "n": 1, "size": size}

    # Submit once. Only the task GET is polled.
    response = requests.post(
        f"{MODELSCOPE_BASE_URL}/v1/images/generations",
        headers=headers,
        json=data,
        timeout=60,
    )
    if response.status_code != 200:
        print(f"Error submitting task: {response.status_code}")
        print(response.text)
        return False

    task_id = response.json().get("task_id")
    if not task_id:
        print("Error: No task_id received.")
        return False
    print(f"Task submitted successfully (ID: {task_id}). Polling for result...")

    poll_headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-ModelScope-Task-Type": "image_generation",
    }
    deadline = time.monotonic() + 300
    while time.monotonic() < deadline:
        poll_response = requests.get(
            f"{MODELSCOPE_BASE_URL}/v1/tasks/{task_id}",
            headers=poll_headers,
            timeout=30,
        )
        if poll_response.status_code != 200:
            print(f"Polling error: {poll_response.status_code}")
        else:
            task_data = poll_response.json()
            status = task_data.get("task_status")
            if status == "SUCCEED":
                images = task_data.get("output_images") or []
                if not images:
                    print("Task succeeded but no output image found.")
                    return False
                return _save_download(images[0], output_path)
            if status == "FAILED":
                print("Generation failed.")
                print(f"Details: {task_data}")
                return False
            print(f"Status: {status}...", end="\r")
        time.sleep(2)

    print("Timeout waiting for image generation.")
    return False


def generate_image(
    prompt,
    output_path=None,
    api_key=None,
    model=None,
    size="1024x1024",
    provider="modelscope",
):
    """Generate one image with the selected provider."""
    try:
        if provider == "atlas":
            return generate_atlas_image(prompt, output_path=output_path, size=size)
        if provider == "modelscope":
            return generate_modelscope_image(
                prompt,
                output_path=output_path,
                api_key=api_key,
                model=model,
                size=size,
            )
        print(f"Error: Unsupported provider: {provider}")
        return False
    except requests.RequestException as error:
        print(f"Network error during generation: {error}")
        return False
    except (ValueError, json.JSONDecodeError) as error:
        print(f"Invalid API response: {error}")
        return False


def main():
    parser = argparse.ArgumentParser(description="Generate images with Z-Image")
    parser.add_argument("prompt", help="Text prompt for image generation")
    parser.add_argument("--output", "-o", help="Output filename")
    parser.add_argument(
        "--provider",
        choices=["modelscope", "atlas"],
        default="modelscope",
        help="API provider (default: modelscope)",
    )
    parser.add_argument(
        "--model",
        "-m",
        help=f"ModelScope model ID (default: {DEFAULT_MODELSCOPE_MODEL})",
    )
    parser.add_argument(
        "--size",
        "-s",
        default="1024x1024",
        help="Image size (default: 1024x1024)",
    )
    parser.add_argument("--api-key", "-k", help="ModelScope API key")
    args = parser.parse_args()

    if args.provider == "atlas" and args.model:
        parser.error("--model applies to the ModelScope provider only")
    if args.provider == "atlas" and args.api_key:
        parser.error("Atlas credentials must be supplied via ATLASCLOUD_API_KEY")

    success = generate_image(
        args.prompt,
        args.output,
        model=args.model,
        size=args.size,
        api_key=args.api_key,
        provider=args.provider,
    )
    if not success:
        sys.exit(1)


if __name__ == "__main__":
    main()
