from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from parser.core import DATA_DIR, PARSER_DIR, read_config

Model = TypeVar("Model", bound=BaseModel)
LLM_STAGE_VERSION = "ollama-json-v1"


class OllamaFailure(RuntimeError):
    pass


def prompt_text(name: str) -> str:
    path = PARSER_DIR / "prompts" / f"{name}.md"
    return path.read_text(encoding="utf-8")


def generate_json(
    *, pdf_hash: str, stage: str, model: type[Model], prompt: str,
    images: list[Path] | None = None, model_override: str | None = None,
) -> tuple[Model, dict]:
    """Schema constrained local generation with a content-addressed result cache and one repair retry."""
    config = read_config()
    model_name = model_override or (config["vision_model"] if images else config["text_model"])
    think = config.get("think")
    options: dict = {"temperature": config["temperature"], "num_ctx": config["num_ctx"]}
    if config.get("num_predict") is not None:
        options["num_predict"] = config["num_predict"]
    image_hashes = [hashlib.sha256(path.read_bytes()).hexdigest() for path in images or []]
    cache_key = hashlib.sha256(json.dumps({
        "version": LLM_STAGE_VERSION, "pdf": pdf_hash, "stage": stage,
        "model": model_name, "prompt": prompt, "images": image_hashes,
        "think": think, "options": options,
    }, sort_keys=True).encode()).hexdigest()
    cache_path = DATA_DIR / "work" / pdf_hash / "llm" / f"{stage}-{cache_key}.json"
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    if cache_path.is_file():
        cached = json.loads(cache_path.read_text(encoding="utf-8"))
        return model.model_validate(cached["result"]), cached["metadata"]

    schema = model.model_json_schema()
    content = f"{prompt}\n\nOutput schema (JSON):\n{json.dumps(schema, ensure_ascii=False)}"
    request: dict = {
        "model": model_name, "prompt": content, "format": schema, "stream": False, "keep_alive": "5m",
        "options": options,
    }
    if think is not None:
        request["think"] = think
    if images:
        import base64
        request["images"] = [base64.b64encode(path.read_bytes()).decode("ascii") for path in images]
    endpoint = config["ollama_host"].rstrip("/") + "/api/generate"
    started = time.monotonic()
    last_error = ""
    for attempt in range(2):
        if attempt:
            request["prompt"] = content + f"\n\nYour previous response failed schema validation: {last_error}. Return corrected JSON only."
        try:
            response = httpx.post(endpoint, json=request, timeout=config["request_timeout_s"])
            if response.status_code == 400 and "think" in request:
                request.pop("think", None)
                response = httpx.post(endpoint, json=request, timeout=config["request_timeout_s"])
            response.raise_for_status()
            body = response.json()
            if body.get("done_reason") == "length":
                raise ValueError(
                    f"Ollama response truncated at num_predict during stage '{stage}' "
                    f"(eval_count={body.get('eval_count')})"
                )
            parsed = json.loads(body.get("response", ""))
            result = model.model_validate(parsed)
            metadata = {
                "model": model_name, "temperature": config["temperature"], "num_ctx": config["num_ctx"],
                "num_predict": options.get("num_predict"), "think": request.get("think"),
                "attempts": attempt + 1, "used_vision": bool(images),
                "elapsed_seconds": round(time.monotonic() - started, 3),
                "prompt_eval_count": body.get("prompt_eval_count"),
                "eval_count": body.get("eval_count"),
            }
            cache_path.write_text(json.dumps({"result": result.model_dump(mode="json"), "metadata": metadata},
                                             ensure_ascii=False, indent=2), encoding="utf-8")
            return result, metadata
        except (httpx.HTTPError, json.JSONDecodeError, ValidationError, TypeError) as exc:
            last_error = str(exc)[:1000]
    raise OllamaFailure(
        f"Local Ollama generation failed for {model_name} after 2 attempts. "
        f"Check Ollama is running and the model is installed (`ollama pull {model_name}`). {last_error}"
    )
