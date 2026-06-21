import re


class DirectoryName:
    IMAGE_SOURCE = "image_source"
    CROPS = "crops"
    LAYOUT_ANALYSIS = "layout_analysis"
    OCR_RESULTS = "ocr_results"
    INTEGRATED = "integrated"
    MARKDOWN = "markdown"
    EVALUATE = "evaluate"


def sanitize_lang_code(lang_code: str) -> str:
    # 1. 小文字化
    lowered = lang_code.lower()

    # 2. 禁則文字を "_" に置換
    # \ / : * ? " < > | スペース . -
    sanitized = re.sub(r'[\\/:*?"<>| .-]+', "_", lowered)

    return sanitized


def get_page_pattern() -> re.Pattern[str]:
    """
    正規表現パターン
    - 先頭が page_ で始まる
    - 1文字以上の数字（001でも1でもOK）
    - .json で終わる
    - ^page_\\d+\\.json$
    """
    return re.compile(r"^page_\d+\.json$")


def get_markdown_pattern() -> re.Pattern[str]:
    """
    正規表現パターン
    - 00_frontmatter.md または NN_chapter.md にマッチ
    - ^\\d{2}_(frontmatter|chapter)\\.md$
    """
    return re.compile(r"^\d{2}_(frontmatter|chapter)\.md$")


def get_markdown_file_name(chapter: int) -> str:
    file_name: str = "00_frontmatter"
    if chapter > 0:
        file_name = f"{chapter:02d}_chapter"
    return file_name
