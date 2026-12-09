"""Convert course PDFs into page-labelled text for local retrieval."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
import json
from pathlib import Path
import platform
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unicodedata


def pdf_pages(source):
    text = subprocess.check_output(
        ["pdftotext", "-enc", "UTF-8", "-layout", str(source), "-"],
        encoding="utf-8",
    )
    pages = text.split("\f")
    if pages[-1] == "":
        pages.pop()
    if not pages:
        raise ValueError(f"Could not read any pages in {source.name}")
    return pages


def ocr_pages(source, recognizer, page_count):
    text = subprocess.check_output([str(recognizer), str(source)], encoding="utf-8")
    pages = {}
    for line in text.splitlines():
        record = json.loads(line)
        pages[record["page"]] = record["lines"]
    if set(pages) != set(range(1, page_count + 1)):
        raise ValueError(f"OCR returned incomplete page numbers for {source.name}")
    return pages


def normalized(text):
    text = unicodedata.normalize("NFKC", text).casefold()
    return "".join(char for char in text if char.isalnum())


def additional_ocr_lines(native, recognized):
    native_lines = [normalized(line) for line in native.splitlines() if line.strip()]
    native_text = "".join(native_lines)
    seen = set()
    for line in recognized:
        key = normalized(line)
        if len(key) < 3 or key in seen or key in native_text:
            continue
        if any(
            len(key) * 0.75 <= len(other) <= len(key) * 1.3
            and SequenceMatcher(None, key, other, autojunk=False).ratio() >= 0.82
            for other in native_lines
        ):
            continue
        seen.add(key)
        yield line


def text_blocks(text, limit=720):
    lines = []
    size = 0
    for raw_line in text.splitlines():
        line = raw_line.rstrip()
        if lines and size + len(line) + 1 > limit:
            yield "\n".join(lines).strip("\n")
            lines = []
            size = 0
        if lines or line:
            lines.append(line)
            size += len(line) + 1
    if lines:
        yield "\n".join(lines).rstrip()


def output_name(source):
    return f"{source.stem}（PDF页码）.txt"


def prepare(source, staged_directory, recognizer):
    pages = pdf_pages(source)
    recognized = ocr_pages(source, recognizer, len(pages)) if recognizer else {}
    supplemented = 0
    empty = 0
    target = staged_directory / output_name(source)
    with target.open("w", encoding="utf-8") as output:
        for number, page in enumerate(pages, start=1):
            header = f"【出处：{source.name} · PDF 第 {number} 页】"
            native = re.sub(r"\n{3,}", "\n\n", page.strip("\n"))
            additions = list(additional_ocr_lines(native, recognized.get(number, [])))
            for block in text_blocks(native):
                output.write(f"{header}\n{block}\n\n")
            if additions:
                supplemented += 1
                for block in text_blocks("\n".join(additions)):
                    output.write(f"{header}\n图表、截图与补充 OCR 文字（请以原页为准）\n{block}\n\n")
            if not native.strip() and not additions:
                empty += 1
                output.write(f"{header}\n此页未提取到文字，请查看原始 PDF 页面。\n\n")
    return f"{source.name}  {len(pages)} 页，{supplemented} 页有 OCR 补充，{empty} 页未提取到文字"


def compile_recognizer(directory):
    source = Path(__file__).with_name("RecognizeSlides.swift")
    binary = directory / "recognize-slides"
    subprocess.run(
        ["swiftc", "-O", "-module-cache-path", str(directory / "swift-cache"),
         str(source), "-o", str(binary)],
        check=True,
    )
    return binary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path, help="Directory containing course PDFs")
    parser.add_argument("--output", type=Path, default=Path("course-import"),
                        help="Output directory (default: course-import)")
    parser.add_argument("--ocr", action="store_true", help="Supplement text with macOS Vision OCR")
    args = parser.parse_args()

    if not args.source_dir.is_dir():
        parser.error(f"Not a directory: {args.source_dir}")
    sources = sorted(
        path for path in args.source_dir.resolve().iterdir()
        if path.is_file() and path.suffix.lower() == ".pdf"
    )
    if not sources:
        parser.error("The source directory contains no PDFs")
    if len({output_name(source).casefold() for source in sources}) != len(sources):
        parser.error("More than one PDF would produce the same output filename")
    if not shutil.which("pdftotext"):
        parser.error("Install Poppler to make pdftotext available")
    if args.ocr and (platform.system() != "Darwin" or not shutil.which("swiftc")):
        parser.error("--ocr requires macOS and the Swift command-line tools")

    output_directory = args.output.resolve()
    try:
        output_directory.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix=".slidetrace-", dir=output_directory) as temporary:
            staging = Path(temporary)
            recognizer = compile_recognizer(staging) if args.ocr else None
            with ThreadPoolExecutor(max_workers=2) as executor:
                tasks = [executor.submit(prepare, source, staging, recognizer)
                         for source in sources]
                for task in tasks:
                    print(task.result(), flush=True)
            for source in sources:
                name = output_name(source)
                (staging / name).replace(output_directory / name)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"SlideTrace: {error}\n")
    print(f"已生成 {len(sources)} 份文本：{output_directory}")


if __name__ == "__main__":
    main()
