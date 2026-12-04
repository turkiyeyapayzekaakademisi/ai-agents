"""Download only native Safetensors weights and required tokenizer/config files."""
from main import INPUT_GUARD_MODEL, OUTPUT_GUARD_MODEL, INPUT_GUARD_PATH, OUTPUT_GUARD_PATH


def main():
    from huggingface_hub import snapshot_download
    for repo, path in [(INPUT_GUARD_MODEL, INPUT_GUARD_PATH), (OUTPUT_GUARD_MODEL, OUTPUT_GUARD_PATH)]:
        print(f'[DOWNLOAD] {repo} -> {path}', flush=True)
        snapshot_download(repo_id=repo, local_dir=path, allow_patterns=['*.json', '*.safetensors', '*.model', 'README.md', 'LICENSE*'], ignore_patterns=['onnx/*', '*.bin'], max_workers=2)
        if not (path / 'config.json').is_file() or not list(path.glob('*.safetensors')):
            raise RuntimeError(f'Model download incomplete: {path}')
        print(f'[READY] {path}', flush=True)


if __name__ == '__main__':
    main()
