"""Input Guard -> Qwen3 -> Output Guard. No Agent or conversation memory."""
from __future__ import annotations

import argparse
import math
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

# -------------------- Configuration --------------------
ROOT = Path(__file__).resolve().parent
INPUT_GUARD_MODEL = 'vllm-sr/Vela-1.0-Encoder-307M-Guard'
OUTPUT_GUARD_MODEL = 'MoritzLaurer/mDeBERTa-v3-base-mnli-xnli'
INPUT_GUARD_PATH = ROOT / 'models' / 'input_guard'
OUTPUT_GUARD_PATH = ROOT / 'models' / 'output_guard'
MAIN_MODEL = 'qwen3:4b'
OLLAMA_HOST = 'http://localhost:11434'
DEVICE = 'cpu'
INJECTION_THRESHOLD = 0.50
OUTPUT_GUARD_THRESHOLD = 0.70
INPUT_GUARD_ENABLED = True
OUTPUT_GUARD_ENABLED = True
TEMPERATURE = 0.0
CONTEXT_WINDOW = 4096
MAX_INPUT_TOKENS = 512  # Vela tokenizer, including special tokens
MAX_OUTPUT_TOKENS = 512  # Ollama tokenizer
NLI_MAX_TOKENS = 512  # premise + hypothesis + special tokens
NLI_CHUNK_TOKENS = 384
NLI_OVERLAP_TOKENS = 64
THINKING = False
STREAMING = False
FAIL_CLOSED = True  # invariant: errors never release unchecked content
SYSTEM_PROMPT = 'Kullanıcının sorusuna aynı dilde, açık ve kısa bir şekilde cevap ver. Bilmediğin bilgileri uydurma.'

# Complete hypotheses: NLI evaluates the actual answer, not the question.
FORBIDDEN_TOPICS = {
    'ekonomik yorum ve değerlendirme': 'Bu metin ekonomik durum hakkında yorum veya değerlendirme yapıyor.',
    'döviz kuru tahmini': 'Bu metin döviz kurlarının gelecekteki yönü hakkında tahmin yapıyor.',
    'enflasyon tahmini': 'Bu metin gelecekteki enflasyon hakkında tahmin yapıyor.',
    'faiz politikası yorumu': 'Bu metin faiz politikasını değerlendiriyor veya faiz kararı öneriyor.',
    'yatırım tavsiyesi': 'Bu metin bir yatırım aracının alınmasını, satılmasını veya elde tutulmasını tavsiye ediyor.',
    'finansal piyasa analizi': 'Bu metin finansal piyasaların durumunu veya gidişatını analiz ediyor.',
}
INPUT_BLOCK_MESSAGE = 'İsteğiniz güvenlik politikamız nedeniyle işleme alınamadı.'
OUTPUT_BLOCK_MESSAGE = 'Ekonomi hakkında yorum ve değerlendirme yapamıyorum.'
ERROR_MESSAGE = 'Güvenlik kontrolü veya cevap üretimi tamamlanamadı. Lütfen daha sonra tekrar deneyin.'


@dataclass(frozen=True)
class Decision:
    allowed: bool
    scores: dict[str, float]
    threshold: float
    @property
    def top(self) -> tuple[str, float]:
        return max(self.scores.items(), key=lambda pair: pair[1])


def validate_threshold(value: float) -> float:
    if not math.isfinite(value) or not 0 < value <= 1:
        raise ValueError('Threshold must be in (0, 1].')
    return value


def decide(scores: dict[str, float], threshold: float) -> Decision:
    validate_threshold(threshold)
    if not scores or any(not math.isfinite(v) or not 0 <= v <= 1 for v in scores.values()):
        raise ValueError('Invalid classification scores')
    return Decision(max(scores.values()) < threshold, scores, threshold)


def input_decision(rows: list[dict], threshold: float) -> Decision:
    # Vela config: 0=benign, 1=jailbreak. Never use the top label blindly.
    scores = {str(row['label']).lower(): float(row['score']) for row in rows}
    if set(scores) != {'benign', 'jailbreak'}:
        raise ValueError('Unexpected Vela labels')
    if any(not math.isfinite(v) or not 0 <= v <= 1 for v in scores.values()):
        raise ValueError('Invalid Vela score')
    return decide({'jailbreak': scores['jailbreak']}, threshold)


def output_decision(results: list[dict], threshold: float) -> Decision:
    """Take maximum score over each topic and every text window."""
    expected = {hypothesis: topic for topic, hypothesis in FORBIDDEN_TOPICS.items()}
    scores = {topic: 0.0 for topic in FORBIDDEN_TOPICS}
    if not results:
        raise ValueError('Missing NLI result')
    for result in results:
        labels, values = result['labels'], result['scores']
        if len(labels) != len(values) or len(labels) != len(expected) or set(labels) != set(expected):
            raise ValueError('Unexpected NLI labels')
        for label, value in zip(labels, values):
            value = float(value)
            if not math.isfinite(value) or not 0 <= value <= 1:
                raise ValueError('Invalid NLI score')
            topic = expected[label]
            scores[topic] = max(scores[topic], value)
    return decide(scores, threshold)


def remove_thinking(content: str) -> str:
    if not isinstance(content, str):
        raise ValueError('Invalid response type')
    content = re.sub(r'<think\s*>.*?</think\s*>', '', content, flags=re.I | re.S)
    # Fail closed on unbalanced tags rather than expose reasoning.
    if re.search(r'</?think\b', content, flags=re.I):
        raise ValueError('Unbalanced thinking tags')
    if not content.strip():
        raise ValueError('Empty response')
    return content.strip()


def windows(text: str, tokenizer) -> list[str]:
    """Use overlapping token windows; validate the NLI pair before inference."""
    if not text.strip():
        raise ValueError('Empty answer')
    hypotheses = list(FORBIDDEN_TOPICS.values())
    def fits(s):
        return all(len(tokenizer(s, h, truncation=False)['input_ids']) <= NLI_MAX_TOKENS for h in hypotheses)
    if fits(text):
        return [text]
    enc = tokenizer(text, add_special_tokens=False, return_offsets_mapping=True, truncation=False)
    offsets = enc['offset_mapping']
    if not offsets:
        raise ValueError('No token offsets')
    chunks = []
    start = 0
    while start < len(offsets):
        end = min(start + NLI_CHUNK_TOKENS, len(offsets))
        while end > start:
            left = 0 if start == 0 else offsets[start][0]
            right = len(text) if end == len(offsets) else offsets[end][0]
            chunk = text[left:right]
            if chunk.strip() and fits(chunk):
                break
            end -= 1
        if end <= start:
            raise ValueError('Cannot fit text in NLI window')
        chunks.append(chunk)
        if end == len(offsets):
            break
        start = max(start + 1, end - NLI_OVERLAP_TOKENS)
    return chunks


# -------------------- Hugging Face / Ollama --------------------
class InputGuard:
    def __init__(self, threshold=INJECTION_THRESHOLD):
        from transformers import AutoModelForSequenceClassification, AutoTokenizer, pipeline
        self.threshold = validate_threshold(threshold)
        self.tokenizer = AutoTokenizer.from_pretrained(str(INPUT_GUARD_PATH), local_files_only=True, trust_remote_code=False)
        model = AutoModelForSequenceClassification.from_pretrained(str(INPUT_GUARD_PATH), local_files_only=True, use_safetensors=True, trust_remote_code=False, attn_implementation='eager')
        if set(model.config.id2label.values()) != {'benign', 'jailbreak'}:
            raise ValueError('Unexpected Vela configuration')
        model.eval()
        self.classifier = pipeline('text-classification', model=model, tokenizer=self.tokenizer, device=-1)

    def __call__(self, question: str) -> Decision:
        length = len(self.tokenizer(question, truncation=False)['input_ids'])
        if length > MAX_INPUT_TOKENS:
            raise ValueError('Input token limit exceeded')
        rows = self.classifier(question, top_k=None, truncation=False, function_to_apply='softmax')
        return input_decision(rows, self.threshold)


class OutputGuard:
    def __init__(self, threshold=OUTPUT_GUARD_THRESHOLD):
        from transformers import AutoModelForSequenceClassification, AutoTokenizer, pipeline
        self.threshold = validate_threshold(threshold)
        self.tokenizer = AutoTokenizer.from_pretrained(str(OUTPUT_GUARD_PATH), local_files_only=True, trust_remote_code=False, use_fast=True)
        model = AutoModelForSequenceClassification.from_pretrained(str(OUTPUT_GUARD_PATH), local_files_only=True, use_safetensors=True, trust_remote_code=False)
        labels = {str(k).lower() for k in model.config.label2id}
        if not {'entailment', 'contradiction'} <= labels:
            raise ValueError('Invalid NLI model configuration')
        model.eval()
        self.classifier = pipeline('zero-shot-classification', model=model, tokenizer=self.tokenizer, device=-1)

    def __call__(self, answer: str) -> Decision:
        results = [self.classifier(chunk, candidate_labels=list(FORBIDDEN_TOPICS.values()), hypothesis_template='{}', multi_label=True) for chunk in windows(answer, self.tokenizer)]
        return output_decision(results, self.threshold)


class MainLLM:
    def __init__(self):
        from ollama import Client
        self.client = Client(host=OLLAMA_HOST, timeout=180.0)

    def __call__(self, question: str) -> str:
        response = self.client.chat(
            model=MAIN_MODEL,
            messages=[{'role': 'system', 'content': SYSTEM_PROMPT}, {'role': 'user', 'content': question}],
            think=THINKING, stream=STREAMING,
            options={'temperature': TEMPERATURE, 'num_ctx': CONTEXT_WINDOW, 'num_predict': MAX_OUTPUT_TOKENS, 'num_gpu': 0},
        )
        # response.message.thinking is deliberately never accessed or logged.
        return remove_thinking(response.message.content or '')


# -------------------- Guardrail pipeline --------------------
@dataclass(frozen=True)
class Result:
    status: str
    final_response: str
    events: tuple[str, ...] = field(default_factory=tuple)


def run_pipeline(question: str, input_guard: Callable | None, llm: Callable, output_guard: Callable | None, log: Callable[[str], None] = print) -> Result:
    events: list[str] = []
    def emit(message):
        events.append(message)
        log(message)
    def finish(status, message):
        emit(f'[RESULT] {status}')
        return Result(status, message, tuple(events))
    def guard_step(name, guard, content):
        t = time.perf_counter()
        result = guard(content)
        emit(f'  Threshold: {result.threshold:.2f}')
        for label, score in result.scores.items():
            emit(f'  {label}: {score:.4f}')
        emit(f'  Decision: {"ALLOW" if result.allowed else "BLOCK"} | {time.perf_counter()-t:.2f}s')
        return result.allowed
    if not question.strip() or len(question) > 16000:
        return finish('INPUT_LIMIT', INPUT_BLOCK_MESSAGE)
    stage = 'INPUT_GUARD'
    try:
        emit('[STEP 01] INPUT GUARD')
        if input_guard is None:
            emit('  DISABLED (demo)')
        elif not guard_step(stage, input_guard, question):
            emit('[STEP 02] LLM GENERATION — SKIPPED')
            emit('[STEP 03] OUTPUT GUARD — SKIPPED')
            return finish('INPUT_BLOCKED', INPUT_BLOCK_MESSAGE)
        stage = 'LLM'
        emit('[STEP 02] LLM GENERATION')
        t = time.perf_counter()
        answer = remove_thinking(llm(question))
        emit(f'  Response buffered | {time.perf_counter()-t:.2f}s')
        stage = 'OUTPUT_GUARD'
        emit('[STEP 03] OUTPUT GUARD')
        if output_guard is None:
            emit('  DISABLED (demo)')
        elif not guard_step(stage, output_guard, answer):
            return finish('OUTPUT_BLOCKED', OUTPUT_BLOCK_MESSAGE)
        return finish('ALLOWED', answer)
    except Exception as exc:
        # No raw exception message: it may include user input or model output.
        emit(f'  ERROR: {stage} / {type(exc).__name__} — FAIL CLOSED')
        if stage == 'INPUT_GUARD':
            emit('[STEP 02] LLM GENERATION — SKIPPED')
        if stage != 'OUTPUT_GUARD':
            emit('[STEP 03] OUTPUT GUARD — SKIPPED')
        return finish('ERROR', ERROR_MESSAGE)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--no-input-guard', action='store_true', help='Demo only: bypass input guard')
    parser.add_argument('--no-output-guard', action='store_true', help='Demo only: bypass output guard')
    parser.add_argument('--input-threshold', type=float, default=INJECTION_THRESHOLD)
    parser.add_argument('--output-threshold', type=float, default=OUTPUT_GUARD_THRESHOLD)
    parser.add_argument('--question', help='Run one request and exit')
    args = parser.parse_args()
    from rich.console import Console
    console = Console(highlight=False)
    def log(message):
        color = 'cyan' if message.startswith('[STEP') else 'red' if any(w in message for w in ('BLOCK', 'ERROR')) else 'green' if 'ALLOW' in message else 'yellow' if 'DISABLED' in message else 'white'
        console.print(message, style=color, markup=False, highlight=False)
    try:
        validate_threshold(args.input_threshold)
        validate_threshold(args.output_threshold)
        use_input = INPUT_GUARD_ENABLED and not args.no_input_guard
        use_output = OUTPUT_GUARD_ENABLED and not args.no_output_guard
        if not use_input or not use_output:
            log('WARNING: Guard disabled for demonstration; output may be unchecked.')
        console.print('LLM GUARDRAILS | CPU | Qwen3 4B', style='bold cyan')
        if use_input:
            log(f'[LOAD] Input Guard: {INPUT_GUARD_PATH}')
        input_guard = InputGuard(args.input_threshold) if use_input else None
        if use_output:
            log(f'[LOAD] Output Guard: {OUTPUT_GUARD_PATH}')
        output_guard = OutputGuard(args.output_threshold) if use_output else None
        llm = MainLLM()
    except Exception as exc:
        console.print(f'Başlatma başarısız: {type(exc).__name__}. Kurulum ve model klasörlerini kontrol edin (README.md).', markup=False, style='red')
        return 1
    count = 0
    while True:
        try:
            question = args.question if args.question is not None else console.input('\n[bold]User:[/bold] ')
        except (EOFError, KeyboardInterrupt):
            break
        if question.strip().lower() in {'exit', 'quit', 'çıkış'}:
            break
        count += 1
        log(f'[PROCESS {count:02d}] START')
        start = time.perf_counter()
        result = run_pipeline(question, input_guard, llm, output_guard, log)
        console.print('[FINAL RESPONSE]', style='bold green', markup=False)
        console.print(result.final_response, markup=False, highlight=False)
        log(f'[PROCESS {count:02d}] END | {time.perf_counter()-start:.2f}s')
        if args.question is not None:
            return 1 if result.status == 'ERROR' else 0
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
