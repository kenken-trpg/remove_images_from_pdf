import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import pikepdf
import pymupdf
from PIL import Image
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from pdf_image_remover import remove_images_from_pdf


class ImageRemovalTest(unittest.TestCase):
    def test_page_and_shared_nested_form_images(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "input.pdf"
            output = Path(directory) / "output.pdf"
            canvas = Canvas(str(source), pagesize=(160, 100))
            red = Image.new("RGB", (8, 8), "red")
            canvas.beginForm("inner")
            canvas.drawImage(ImageReader(red), 10, 10, 10, 10)
            canvas.drawInlineImage(red, 25, 10, 10, 10)
            canvas.setFillColorRGB(0, 0, 1)
            canvas.rect(40, 10, 10, 10, fill=1)
            canvas.drawString(10, 50, "Keep")
            canvas.endForm()
            canvas.beginForm("outer")
            canvas.doForm("inner")
            canvas.endForm()
            for _ in range(2):
                canvas.drawImage(ImageReader(red), 10, 70, 10, 10)
                canvas.drawInlineImage(red, 25, 70, 10, 10)
                canvas.doForm("outer")
                canvas.translate(80, 0)
                canvas.doForm("outer")
                canvas.showPage()
            canvas.save()

            remove_images_from_pdf(source, output)
            for path, count, image_color in [
                (source, 6, (255, 0, 0)),
                (output, 0, (255, 255, 255)),
            ]:
                with self.subTest(file=path.name), pymupdf.open(path) as doc:
                    self.assertEqual(len(doc), 2)
                    for page in doc:
                        self.assertEqual(len(page.get_image_info()), count)
                        self.assertEqual(page.get_text().count("Keep"), 2)
                        pixels = page.get_pixmap()
                        for point in [(15, 25), (30, 25), (15, 85), (30, 85), (95, 85), (110, 85)]:
                            self.assertEqual(pixels.pixel(*point), image_color)
                        for x in (45, 125):
                            self.assertEqual(pixels.pixel(x, 85), (0, 0, 255))
                    self.assertFalse(pymupdf.TOOLS.mupdf_warnings())


class CommandLineErrorTest(unittest.TestCase):
    def test_input_errors_preserve_output(self):
        script = Path(__file__).resolve().with_name("pdf_image_remover.py")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "入力フォルダ").mkdir()
            (root / "broken.pdf").write_bytes(b"not a PDF")
            with pikepdf.Pdf.new() as pdf:
                pdf.add_blank_page()
                pdf.save(root / "locked.pdf", encryption=pikepdf.Encryption(owner="owner", user="user"))

            for filename, message in [
                ("入力フォルダ", "変換する PDF のファイル名まで指定してください: 入力フォルダ"),
                ("missing.pdf", "見つかりません"),
                ("broken.pdf", "形式や破損"),
                ("locked.pdf", "パスワードが必要"),
            ]:
                for existing in (False, True):
                    with self.subTest(filename=filename, existing=existing):
                        output = root / (filename + ".out.pdf")
                        if existing:
                            output.write_bytes(b"previous output")
                        result = subprocess.run(
                            [sys.executable, "-X", "utf8", script, filename, output],
                            cwd=root, capture_output=True, encoding="utf-8",
                        )
                        self.assertEqual(result.returncode, 1, result.stderr)
                        self.assertIn(message, result.stderr)
                        self.assertNotIn("Traceback", result.stderr)
                        if existing:
                            self.assertEqual(output.read_bytes(), b"previous output")
                        else:
                            self.assertFalse(output.exists())

    def test_same_file_preserves_input(self):
        script = Path(__file__).resolve().with_name("pdf_image_remover.py")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "input.pdf"
            with pikepdf.Pdf.new() as pdf:
                pdf.add_blank_page()
                pdf.save(source)
            original = source.read_bytes()
            for alias in ("input.pdf", "hardlink.pdf", "symlink.pdf"):
                with self.subTest(alias=alias):
                    target = root / alias
                    if alias != source.name:
                        link = os.link if alias == "hardlink.pdf" else os.symlink
                        try:
                            link(source, target)
                        except (OSError, NotImplementedError) as exc:
                            self.skipTest(f"リンクを作成できません: {exc}")
                    result = subprocess.run(
                        [sys.executable, "-X", "utf8", script, source, target],
                        capture_output=True, encoding="utf-8",
                    )
                    self.assertEqual(result.returncode, 1, result.stderr)
                    self.assertIn("別の出力先を指定", result.stderr)
                    self.assertEqual(source.read_bytes(), original)
                    self.assertTrue(target.samefile(source))

    def test_output_directory_preserves_files(self):
        script = Path(__file__).resolve().with_name("pdf_image_remover.py")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "input.pdf"
            with pikepdf.Pdf.new() as pdf:
                pdf.add_blank_page()
                pdf.save(source)
            original = source.read_bytes()
            output = root / "保存先"
            output.mkdir()
            existing = output / "existing.txt"
            existing.write_bytes(b"keep")

            result = subprocess.run(
                [sys.executable, "-X", "utf8", script, source, output],
                capture_output=True, encoding="utf-8",
            )
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertIn("ファイル名まで指定", result.stderr)
            self.assertIn(str(output), result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            self.assertEqual(source.read_bytes(), original)
            self.assertEqual(list(output.iterdir()), [existing])
            self.assertEqual(existing.read_bytes(), b"keep")


class CommandLineSuccessTest(unittest.TestCase):
    def test_default_and_explicit_paths(self):
        script = Path(__file__).resolve().with_name("pdf_image_remover.py")
        for source_name, output_name, args in [
            ("input.pdf", "output_no_images.pdf", []),
            ("入力 原稿.pdf", "出力 結果.pdf", ["入力 原稿.pdf", "出力 結果.pdf"]),
        ]:
            with self.subTest(source=source_name), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                source = root / source_name
                canvas = Canvas(str(source))
                canvas.drawInlineImage(Image.new("RGB", (8, 8), "red"), 10, 10)
                canvas.drawString(20, 40, "Keep text")
                canvas.save()
                original = source.read_bytes()
                with pymupdf.open(source) as doc:
                    self.assertEqual(len(doc[0].get_image_info()), 1)

                result = subprocess.run(
                    [sys.executable, "-X", "utf8", script, *args],
                    cwd=root, capture_output=True, encoding="utf-8",
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(source.read_bytes(), original)
                self.assertEqual({p.name for p in root.iterdir()}, {source_name, output_name})
                with pymupdf.open(root / output_name) as doc:
                    self.assertEqual(len(doc), 1)
                    self.assertEqual(doc[0].get_image_info(), [])
                    self.assertEqual(doc[0].get_text().strip(), "Keep text")
