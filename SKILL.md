---
name: zimage-generation
description: "Generate high-quality images using Z-Image through ModelScope or the optional Atlas Cloud provider. Use this skill when the user wants to generate images with Z-Image, ModelScope, or Atlas Cloud. Trigger words: 'Zimage', 'ModelScope', 'Atlas Cloud', 'generate zimage'."
---

# Z-Image Generation Skill

This skill generates images with Z-Image. ModelScope remains the default provider; Atlas Cloud is available as an explicit option.

## When to Use

Use this skill when:
- The user requests to generate an image using "Zimage", "zimage:", or "ModelScope".
- The user explicitly requests Atlas Cloud for Z-Image generation.
- The user inputs a command like `zimage: <prompt>` or `zimage <prompt>`.
- The user wants to use their configured ModelScope or Atlas Cloud API key for image generation.

## Usage

The skill provides a Python script `scripts/generate_zimage.py` to handle the API interaction.

### Prerequisites
- Python 3 with `requests` installed.
- **API Key Setup:** Create `.env` beside the script or export the provider's variable in the shell. Keep real keys out of source files and command arguments.
  - ModelScope: `MODELSCOPE_API_TOKEN="your_key_here"`
  - Atlas Cloud: `ATLASCLOUD_API_KEY="your_key_here"`

### Commands

To generate an image:

```bash
# ModelScope (default)
python3 scripts/generate_zimage.py "Your descriptive prompt here"

# Atlas Cloud
python3 scripts/generate_zimage.py "Your descriptive prompt here" --provider atlas
```

Arguments:
- `prompt`: The text description of the image (required).
- `--output`, `-o`: Specify output filename (optional).
- `--provider`: Select `modelscope` (default) or `atlas`.
- `--model`: Specify a different ModelScope model ID (optional).
- `--api-key`: Backward-compatible ModelScope key argument. Prefer `MODELSCOPE_API_TOKEN`; Atlas accepts only `ATLASCLOUD_API_KEY`.

The Atlas path uses the live catalog model ID `z-image/turbo`. It submits each requested generation once, then polls only the prediction endpoint with a five-minute bound. Supported Atlas dimensions are 512-2048 pixels per side and use the same `WIDTHxHEIGHT` CLI format.

### API Verification Note

If the script returns a 401 error mentioning "bind your Alibaba Cloud account", notify the user that they must log in to ModelScope (https://modelscope.cn/my/account) and bind their Alibaba Cloud account to enable API access. This is a one-time setup required by the platform.

## Example

```python
# To generate a cyberpunk city
python3 scripts/generate_zimage.py "cyberpunk city, neon lights, rainy street, high detail"
```
