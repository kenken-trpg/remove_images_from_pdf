import argparse
from copy import copy
from pathlib import Path

from pikepdf import (
    Dictionary, Name, ObjectStreamMode, Operator, PasswordError, Pdf, PdfError,
    parse_content_stream, unparse_content_stream,
)


def clean_content(content, resources, page_resources, forms):
    xobjects = resources.get("/XObject", Dictionary())
    objects = Dictionary(xobjects)
    for name, obj in xobjects.items():
        if obj.get("/Subtype") == Name.Image:
            del objects[name]

    instructions = parse_content_stream(content)
    remaining = []
    for item in instructions:
        if item.operator == Operator("INLINE IMAGE"):
            continue
        if item.operator == Operator("Do"):
            name = str(item.operands[0])
            target = xobjects.get(name)
            if target is not None:
                if target.get("/Subtype") == Name.Image:
                    continue
                if target.get("/Subtype") == Name.Form:
                    # リソース辞書を持たないフォームでは呼び出し元ページの名前を解決する。
                    key = target.objgen
                    if key not in forms:
                        form = copy(target)
                        forms[key] = form
                        data, local = clean_content(
                            target, target.get("/Resources", page_resources),
                            page_resources, forms,
                        )
                        if data is not None:
                            form.write(data)
                        form.Resources = local
                    objects[name] = forms[key]
        remaining.append(item)

    local = Dictionary(resources)
    if "/XObject" in resources:
        local.XObject = objects
    data = unparse_content_stream(remaining) if len(remaining) != len(instructions) else None
    return data, local


def remove_images_from_pdf(input_path, output_path):
    with Pdf.open(input_path) as pdf:
        for page in pdf.pages:
            if "/Contents" not in page.obj:
                continue
            resources = page.obj.get("/Resources", Dictionary())
            data, local = clean_content(page, resources, resources, {})
            if data is not None:
                page.Contents = pdf.make_stream(data)
            page.Resources = local

        pdf.save(output_path, compress_streams=True, object_stream_mode=ObjectStreamMode.generate)

    try:
        print(f"画像を削除し、圧縮したPDFを {output_path} に保存しました。")
    except UnicodeEncodeError:
        print(f"Saved PDF: {ascii(str(output_path))}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="PDF の画像を削除して保存します。")
    parser.add_argument("input_path", nargs="?", default="input.pdf", help="入力 PDF（既定: input.pdf）")
    parser.add_argument("output_path", nargs="?", default="output_no_images.pdf", help="出力 PDF（既定: output_no_images.pdf）")
    args = parser.parse_args()
    try:
        if Path(args.input_path).is_dir():
            parser.exit(1, f"入力がフォルダです。変換する PDF のファイル名まで指定してください: {args.input_path}\n")
        output = Path(args.output_path)
        if output.is_dir():
            parser.exit(1, f"出力先がフォルダです。保存する PDF のファイル名まで指定してください: {output}\n")
        if output.exists() and output.samefile(args.input_path):
            parser.exit(1, "入力と出力が同じファイルです。別の出力先を指定してください。\n")
        remove_images_from_pdf(args.input_path, args.output_path)
    except FileNotFoundError as exc:
        parser.exit(1, f"ファイルまたはフォルダが見つかりません: {exc.filename or exc}\n")
    except PasswordError:
        parser.exit(1, f"入力 PDF を開くにはパスワードが必要です: {args.input_path}\n")
    except PdfError as exc:
        parser.exit(1, f"PDF を処理できません。ファイルの形式や破損を確認してください: {exc}\n")
