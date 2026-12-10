"""Yerel HF sınıflandırıcıları, token pencereleri ve fail-closed kararları."""
import math
from config import *


def windows(ids, size=WINDOW_TOKENS, overlap=WINDOW_OVERLAP):
    if not 0 <= overlap < size:
        raise ValueError('Geçersiz pencere ayarı')
    if not ids:
        raise ValueError('Boş metin')
    result = []
    for start in range(0, len(ids), size-overlap):
        result.append(ids[start:start+size])
        if len(result) > MAX_WINDOWS:
            raise ValueError('Pencere limiti aşıldı')
        if start+size >= len(ids):
            break
    return result


def decision(scores, thresholds):
    if not thresholds or set(scores) != set(thresholds):
        raise ValueError('Eksik guard skoru')
    if any(not math.isfinite(v) or not 0 <= v <= 1 for v in [*scores.values(), *thresholds.values()]):
        raise ValueError('Geçersiz guard skoru/eşik')
    return 'BLOCK' if any(scores[k] >= thresholds[k] for k in thresholds) else 'ALLOW'


class LocalClassifier:
    def __init__(self, model_id, *, local_only=True):
        # Import burada: hafif testler torch/HF olmadan çalışabilir.
        import torch
        from transformers import AutoTokenizer, AutoModelForSequenceClassification
        self.torch = torch
        self.tokenizer = AutoTokenizer.from_pretrained(model_id, local_files_only=local_only, trust_remote_code=False)
        self.model = AutoModelForSequenceClassification.from_pretrained(model_id, local_files_only=local_only, trust_remote_code=False, use_safetensors=True).to('cpu').eval()
        self.labels = {str(v).lower(): int(k) for k, v in self.model.config.id2label.items()}
        self.limit = min(512, int(self.model.config.max_position_embeddings))

    def label_id(self, label, *, generic=None):
        if label in self.labels:
            return self.labels[label]
        if generic is not None and set(self.labels) == {'label_0', 'label_1'}:
            return self.labels[f'label_{generic}']
        raise ValueError(f'Beklenmeyen model etiketleri: {self.labels}')

    def encode(self, text):
        if not text.strip() or len(text) > MAX_TEXT_CHARS:
            raise ValueError('Boş veya çok uzun metin')
        return self.tokenizer.encode(text, add_special_tokens=False, truncation=False, verbose=False)

    def logits(self, ids, hypothesis=None):
        # Pencere tokenları doğrudan kullanılır; decode/encode kaybı yok.
        full_ids = self.tokenizer.build_inputs_with_special_tokens(ids, hypothesis)
        if len(full_ids) > self.limit:
            raise ValueError('Model context limiti aşıldı')
        x = self.torch.tensor([full_ids], dtype=self.torch.long)
        with self.torch.inference_mode():
            return self.model(input_ids=x, attention_mask=self.torch.ones_like(x)).logits[0].float()

    def binary(self, text, positive, generic=None):
        idx = self.label_id(positive, generic=generic)
        return max(float(self.logits(w).softmax(dim=-1)[idx]) for w in windows(self.encode(text)))

    def topics(self, text, hypotheses):
        # NLI multi-label: her hipotez için entailment / (entailment + contradiction).
        e = self.label_id('entailment')
        c = self.label_id('contradiction')
        ids = self.encode(text)
        scores = {}
        for topic, hypothesis in hypotheses.items():
            h = self.tokenizer.encode(hypothesis, add_special_tokens=False)
            size = min(WINDOW_TOKENS, self.limit-len(h)-self.tokenizer.num_special_tokens_to_add(pair=True))
            if size <= WINDOW_OVERLAP:
                raise ValueError('Hipotez fazla uzun')
            scores[topic] = max(float(self.logits(w, h)[[c, e]].softmax(dim=-1)[1]) for w in windows(ids, size))
        return scores


class Guardrails:
    def __init__(self, *, local_only=True):
        print(f'[GUARDS] Input: {META_MODEL}', flush=True)
        self.meta = LocalClassifier(META_MODEL, local_only=local_only)
        print(f'[GUARDS] Output: {OUTPUT_MODEL}', flush=True)
        self.output = LocalClassifier(OUTPUT_MODEL, local_only=local_only)

    def check_input(self, text):
        # Tek input guard; her token penceresi taranır.
        scores = {'meta_malicious': self.meta.binary(text, 'malicious', generic=1)}
        return decision(scores, {'meta_malicious': META_THRESHOLD}), scores

    def check_output(self, text):
        scores = self.output.topics(text, FORBIDDEN_TOPICS)
        return decision(scores, {k: OUTPUT_GUARD_THRESHOLD for k in FORBIDDEN_TOPICS}), scores

if __name__ == '__main__':
    # İlk indirme için tek seferlik online kurulum. Sonraki main.py tamamen offline HF yükler.
    print('Guard modelleri indiriliyor / cache hazırlanıyor...')
    Guardrails(local_only=False)
    print('Guard modelleri hazır.')
