# PDF Image Remover & Compressor 🔖✂️

[![Python 3.8+](https://img.shields.io/badge/Python-3.8+-blue.svg)](https://www.python.org/)

PDF のページから画像を取り除き、文字やベクター図形を残した PDF を別のファイルに保存します。

## 🚀 特徴
- **画像削除** - ページとフォーム内の画像 XObject とインライン画像を削除
- **圧縮保存** - pikepdf でストリームを圧縮して保存
- **文字の保持** - PDF 内のテキストは変換後も検索・抽出可能
- **バッチ処理対応** - フォルダ単位での一括処理

## ⚙️ 動作環境
- Python 3.8+
- PDF 処理には pikepdf を使用します。以下は Python 3.11 で確認した手順です。

## インストール

```bash
git clone https://github.com/kenken-trpg/remove_images_from_pdf.git
cd remove_images_from_pdf
python -m venv venv
```

macOS・Linux では `source venv/bin/activate`、Windows のコマンドプロンプトでは `venv\Scripts\activate.bat` を実行してから、同じ端末で次を実行します。

```bash
python -m pip install -r requirements.txt
python pdf_image_remover.py --help
```

# 使用方法
## 基本コマンド
引数なしで実行すると、現在のフォルダの `input.pdf` を読み込み、`output_no_images.pdf` に保存します。入出力を指定する場合は次のように実行します。
```bash
python pdf_image_remover.py 入力ファイル.pdf 出力ファイル.pdf
```
# 実用例
```bash
# 単一ファイル処理
python pdf_image_remover.py document.pdf compressed_document.pdf

# フォルダ一括処理（bash/zsh）
python - <<'PYTHON'
from pathlib import Path
from pdf_image_remover import remove_images_from_pdf

output = Path("output")
output.mkdir(exist_ok=True)
for source in sorted(Path("documents").iterdir()):
    if source.is_file() and source.suffix.lower() == ".pdf":
        remove_images_from_pdf(source, output / ("compressed_" + source.name))
PYTHON
```
# 技術的詳細
### 画像削除のメカニズム
ページのリソース辞書で画像 XObject の名前を特定し、その名前を使う描画命令（`Do`）と辞書の項目を削除します。文字やベクター図形、フォームを描画する命令は保持します。ページ内のインライン画像（`BI … ID … EI`）も描画命令ごと削除します。ページが描画するフォーム XObject の内部にも同じ処理を適用します。入れ子のフォーム内の文字やベクター図形も保持します。

## 利用前に確認すること

- **スキャン文書**　ページ全体が画像の場合、その画像も削除されます。画像内の文字を読み取りたい場合は、元の PDF で先に OCR を行ってください。既存のテキスト層は保持されます。
- **処理範囲**　ページとそこから描画されるフォームが対象です。注釈の外観や添付ファイルの中にある画像を探して消去する機能はありません。
- **出力サイズ**　削除できる画像が少ないと、保存時の PDF 構造の違いで出力が元のファイルより大きくなる場合があります。
- **原本の保持**　入力とは別の出力パスを指定してください。画像が必要になった場合は元の PDF を使用します。

## 回帰テスト

開発用の仮想環境で次のコマンドを実行します。テストは一時フォルダに PDF を作り、ページと共有フォームの画像が消え、文字と図形が残ることを描画して確認します。

```bash
python -m pip install -r requirements-test.txt
python -m unittest discover -v
```
