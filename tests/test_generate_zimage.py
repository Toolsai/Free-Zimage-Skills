import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


SCRIPT = Path(__file__).parents[1] / "scripts" / "generate_zimage.py"
SPEC = importlib.util.spec_from_file_location("generate_zimage", SCRIPT)
generate_zimage = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(generate_zimage)


class FakeResponse:
    def __init__(self, status_code=200, payload=None, content=b"", text=""):
        self.status_code = status_code
        self._payload = payload
        self.content = content
        self.text = text or (json.dumps(payload) if payload is not None else "")

    def json(self):
        return self._payload


class AtlasProviderTests(unittest.TestCase):
    def test_submits_once_then_polls_and_downloads(self):
        post_calls = []
        get_calls = []

        def fake_post(url, **kwargs):
            post_calls.append((url, kwargs))
            return FakeResponse(
                payload={
                    "code": 200,
                    "data": {
                        "id": "pred-1",
                        "status": "created",
                        "outputs": [],
                    },
                }
            )

        def fake_get(url, **kwargs):
            get_calls.append((url, kwargs))
            if url.endswith("/prediction/pred-1"):
                return FakeResponse(
                    payload={
                        "code": 200,
                        "data": {
                            "id": "pred-1",
                            "status": "completed",
                            "outputs": ["https://media.example/image.png"],
                        },
                    }
                )
            return FakeResponse(content=b"png-bytes")

        with tempfile.TemporaryDirectory() as directory, patch.dict(
            os.environ,
            {
                "ATLASCLOUD_API_KEY": "test-key",
                "ATLASCLOUD_API_BASE": "https://api.example",
            },
            clear=False,
        ), patch.object(
            generate_zimage.requests, "post", side_effect=fake_post
        ), patch.object(
            generate_zimage.requests, "get", side_effect=fake_get
        ), patch.object(generate_zimage.time, "sleep", return_value=None):
            output = Path(directory) / "result.png"
            self.assertTrue(
                generate_zimage.generate_atlas_image(
                    "test prompt", output, "1024x1536"
                )
            )
            self.assertEqual(output.read_bytes(), b"png-bytes")

        self.assertEqual(len(post_calls), 1)
        self.assertEqual(
            post_calls[0][0], "https://api.example/api/v1/model/generateImage"
        )
        self.assertEqual(
            post_calls[0][1]["json"],
            {
                "model": "z-image/turbo",
                "prompt": "test prompt",
                "prompt_extend": False,
                "seed": -1,
                "size": "1024*1536",
                "enable_base64_output": False,
                "enable_sync_mode": False,
            },
        )
        self.assertEqual(
            post_calls[0][1]["headers"]["Authorization"], "Bearer test-key"
        )
        self.assertEqual(
            [call[0] for call in get_calls],
            [
                "https://api.example/api/v1/model/prediction/pred-1",
                "https://media.example/image.png",
            ],
        )

    def test_rejects_invalid_atlas_size_before_post(self):
        with patch.dict(
            os.environ, {"ATLASCLOUD_API_KEY": "test-key"}
        ), patch.object(generate_zimage.requests, "post") as post:
            self.assertFalse(
                generate_zimage.generate_atlas_image("test", size="4096x4096")
            )
            post.assert_not_called()


class ModelScopeProviderTests(unittest.TestCase):
    def test_default_provider_keeps_modelscope_request_shape(self):
        post_calls = []
        get_calls = []

        def fake_post(url, **kwargs):
            post_calls.append((url, kwargs))
            return FakeResponse(payload={"task_id": "task-1"})

        def fake_get(url, **kwargs):
            get_calls.append((url, kwargs))
            if url.endswith("/tasks/task-1"):
                return FakeResponse(
                    payload={
                        "task_status": "SUCCEED",
                        "output_images": ["https://media.example/modelscope.png"],
                    }
                )
            return FakeResponse(content=b"modelscope-bytes")

        with tempfile.TemporaryDirectory() as directory, patch.dict(
            os.environ, {"MODELSCOPE_API_TOKEN": "modelscope-key"}, clear=False
        ), patch.object(
            generate_zimage.requests, "post", side_effect=fake_post
        ), patch.object(generate_zimage.requests, "get", side_effect=fake_get):
            output = Path(directory) / "result.png"
            self.assertTrue(generate_zimage.generate_image("test", output))
            self.assertEqual(output.read_bytes(), b"modelscope-bytes")

        self.assertEqual(len(post_calls), 1)
        self.assertEqual(
            post_calls[0][0],
            "https://api-inference.modelscope.cn/v1/images/generations",
        )
        self.assertEqual(
            post_calls[0][1]["json"],
            {
                "model": "Tongyi-MAI/Z-Image-Turbo",
                "prompt": "test",
                "n": 1,
                "size": "1024x1024",
            },
        )
        self.assertEqual(
            post_calls[0][1]["headers"]["X-ModelScope-Async-Mode"], "true"
        )
        self.assertEqual(
            [call[0] for call in get_calls],
            [
                "https://api-inference.modelscope.cn/v1/tasks/task-1",
                "https://media.example/modelscope.png",
            ],
        )


if __name__ == "__main__":
    unittest.main()
