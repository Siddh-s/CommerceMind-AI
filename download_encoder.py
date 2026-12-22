"""Download public model files only. No customer data is read."""
from huggingface_hub import snapshot_download
from pathlib import Path
path=snapshot_download('intfloat/multilingual-e5-small',revision='614241f622f53c4eeff9890bdc4f31cfecc418b3',allow_patterns=['*.json','sentencepiece.bpe.model','model.safetensors','1_Pooling/config.json','README.md'],ignore_patterns=['onnx/*','openvino/*'],max_workers=3)
Path('local/e5_path.txt').write_text(path)
print(Path(path).name)
