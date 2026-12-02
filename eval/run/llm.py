"""OpenAI 호출. 모든 호출의 토큰 사용량을 eval/data/runs/usage.jsonl에 남긴다."""
import json
import os

from dotenv import load_dotenv

import config

_client = None


def client():
    global _client
    if _client is None:
        from openai import OpenAI

        load_dotenv(config.REPO_DIR / ".env", encoding="utf-8-sig")
        if not os.getenv("OPENAI_API_KEY"):
            raise SystemExit(f"OPENAI_API_KEY가 없습니다: {config.REPO_DIR / '.env'}")
        _client = OpenAI(max_retries=6, timeout=120)
    return _client


def _log_usage(purpose: str, model: str, usage) -> dict:
    row = {
        "purpose": purpose,
        "model": model,
        "input_tokens": getattr(usage, "prompt_tokens", 0) or 0,
        "output_tokens": getattr(usage, "completion_tokens", 0) or 0,
    }
    config.RUNS_DIR.mkdir(parents=True, exist_ok=True)
    with (config.RUNS_DIR / "usage.jsonl").open("a", encoding="utf-8") as file:
        file.write(json.dumps(row) + "\n")
    return row


def embed(texts: list[str]) -> list[list[float]]:
    response = client().embeddings.create(model=config.EMBEDDING_MODEL, input=texts)
    _log_usage("embed", config.EMBEDDING_MODEL, response.usage)
    return [item.embedding for item in sorted(response.data, key=lambda item: item.index)]


def answer(system: str, user: str, model: str = config.ANSWER_MODEL) -> str:
    response = client().chat.completions.create(
        model=model,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        **config.ANSWER_PARAMS[model],
    )
    _log_usage("answer", model, response.usage)
    content = response.choices[0].message.content or ""
    if not content and response.choices[0].finish_reason == "length":  # 추론이 출력 상한을 다 쓴 경우
        raise RuntimeError(f"답변이 비었습니다 ({model}, finish_reason=length)")
    return content


def score_candidates(user: str) -> list[dict]:
    """[{"n": 자료 번호, "score": 0~10}]"""
    item = {
        "type": "object",
        "properties": {"n": {"type": "integer"}, "score": {"type": "integer"}},
        "required": ["n", "score"],
        "additionalProperties": False,
    }
    schema = {
        "type": "object",
        "properties": {"scores": {"type": "array", "items": item}},
        "required": ["scores"],
        "additionalProperties": False,
    }
    response = client().chat.completions.create(
        model=config.ANSWER_MODEL,
        temperature=config.ANSWER_TEMPERATURE,
        max_completion_tokens=2000,
        response_format={"type": "json_schema", "json_schema": {"name": "scores", "strict": True, "schema": schema}},
        messages=[{"role": "system", "content": config.RERANK_SYSTEM}, {"role": "user", "content": user}],
    )
    _log_usage("rerank", config.ANSWER_MODEL, response.usage)
    content = response.choices[0].message.content
    if not content or response.choices[0].finish_reason == "length":
        raise RuntimeError(f"점수 응답이 비었거나 잘렸습니다 (finish_reason={response.choices[0].finish_reason})")
    return json.loads(content)["scores"]


def select_sources(user: str) -> list[int]:
    """답변을 뒷받침하는 자료 번호 목록."""
    schema = {
        "type": "object",
        "properties": {"used": {"type": "array", "items": {"type": "integer"}}},
        "required": ["used"],
        "additionalProperties": False,
    }
    response = client().chat.completions.create(
        model=config.ANSWER_MODEL,
        temperature=config.ANSWER_TEMPERATURE,
        max_completion_tokens=200,
        response_format={"type": "json_schema", "json_schema": {"name": "sources", "strict": True, "schema": schema}},
        messages=[{"role": "system", "content": config.CITE_SYSTEM}, {"role": "user", "content": user}],
    )
    _log_usage("cite", config.ANSWER_MODEL, response.usage)
    content = response.choices[0].message.content
    if not content or response.choices[0].finish_reason == "length":
        raise RuntimeError(f"인용 선택 응답이 비었거나 잘렸습니다 (finish_reason={response.choices[0].finish_reason})")
    return json.loads(content)["used"]


def plan_search(user: str) -> dict:
    """{"need_more": bool, "query": str}"""
    schema = {
        "type": "object",
        "properties": {"need_more": {"type": "boolean"}, "query": {"type": "string"}},
        "required": ["need_more", "query"],
        "additionalProperties": False,
    }
    response = client().chat.completions.create(
        model=config.ANSWER_MODEL,
        temperature=config.ANSWER_TEMPERATURE,
        max_completion_tokens=300,
        response_format={"type": "json_schema", "json_schema": {"name": "search", "strict": True, "schema": schema}},
        messages=[{"role": "system", "content": config.SECOND_SYSTEM}, {"role": "user", "content": user}],
    )
    _log_usage("plan", config.ANSWER_MODEL, response.usage)
    content = response.choices[0].message.content
    if not content or response.choices[0].finish_reason == "length":
        raise RuntimeError(f"추가 검색 판단 응답이 비었거나 잘렸습니다 (finish_reason={response.choices[0].finish_reason})")
    return json.loads(content)


def check_items(user: str, system: str = config.SECOND_ITEMS_SYSTEM) -> dict:
    """{"items": [{"item": str, "found": bool}], "query": str}"""
    item = {
        "type": "object",
        "properties": {"item": {"type": "string"}, "found": {"type": "boolean"}},
        "required": ["item", "found"],
        "additionalProperties": False,
    }
    schema = {
        "type": "object",
        "properties": {"items": {"type": "array", "items": item}, "query": {"type": "string"}},
        "required": ["items", "query"],
        "additionalProperties": False,
    }
    response = client().chat.completions.create(
        model=config.ANSWER_MODEL,
        temperature=config.ANSWER_TEMPERATURE,
        max_completion_tokens=1000,
        response_format={"type": "json_schema", "json_schema": {"name": "check", "strict": True, "schema": schema}},
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
    )
    _log_usage("plan", config.ANSWER_MODEL, response.usage)
    content = response.choices[0].message.content
    if not content or response.choices[0].finish_reason == "length":
        raise RuntimeError(f"항목 확인 응답이 비었거나 잘렸습니다 (finish_reason={response.choices[0].finish_reason})")
    return json.loads(content)


def judge(user: str) -> dict:
    schema = {
        "type": "object",
        "properties": {"reason": {"type": "string"}, "correct": {"type": "boolean"}},
        "required": ["reason", "correct"],
        "additionalProperties": False,
    }
    response = client().chat.completions.create(
        model=config.JUDGE_MODEL,
        reasoning_effort=config.JUDGE_REASONING_EFFORT,
        max_completion_tokens=3000,
        response_format={"type": "json_schema", "json_schema": {"name": "verdict", "strict": True, "schema": schema}},
        messages=[{"role": "system", "content": config.JUDGE_SYSTEM}, {"role": "user", "content": user}],
    )
    _log_usage("judge", config.JUDGE_MODEL, response.usage)
    content = response.choices[0].message.content
    if not content:
        raise RuntimeError(f"채점 응답이 비었습니다 (finish_reason={response.choices[0].finish_reason})")
    return json.loads(content)
