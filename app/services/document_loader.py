
import re
import os
import pymupdf
from langchain_text_splitters import RecursiveCharacterTextSplitter


def clean_text(text: str) -> str:
    text = re.sub(r"[ \t]+", " ", text)
    lines = [line.strip() for line in text.splitlines()]
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_text_from_pdf(file_path: str) -> list[dict]:
    extracted_pages = []

    with pymupdf.open(file_path) as doc:
        for page_number, page in enumerate(doc, start=1):
            page_text = page.get_text("text", sort=True) or ""
            page_text = clean_text(page_text)

            extracted_pages.append({
                "text": page_text,
                "metadata": {
                    "source": os.path.basename(file_path),
                    "page": page_number
                }
            })

    return extracted_pages


def is_heading(line: str) -> bool:
    line = line.strip()

    if not line or len(line) > 100:
        return False

    # Numbered headings, such as 1. Introduction or 2.1 Methodology
    if re.match(r"^\d+(\.\d+)*\.?\s+\S", line):
        return True

    # Avoid treating numeric results or data rows as headings
    if re.search(r"\d", line):
        return False

    # Short uppercase headings
    if (
        line.isupper()
        and len(line.split()) <= 10
        and len(line) >= 3
        and not line.endswith((".", ",", ";"))
    ):
        return True

    return False


def split_text_into_sections(pages: list[dict]) -> list[dict]:
    sections = []
    current_heading = "Unstructured"
    current_section = None

    for page in pages:
        page_number = page["metadata"]["page"]

        for line in page["text"].splitlines():
            line = line.strip()

            if not line:
                continue

            if is_heading(line):
                current_heading = line

                current_section = {
                    "heading": current_heading,
                    "page_segments": []
                }

                sections.append(current_section)

            else:
                if current_section is None:
                    current_section = {
                        "heading": current_heading,
                        "page_segments": []
                    }
                    sections.append(current_section)

                # Keep content grouped by its actual PDF page
                if (
                    not current_section["page_segments"]
                    or current_section["page_segments"][-1]["page"] != page_number
                ):
                    current_section["page_segments"].append({
                        "page": page_number,
                        "lines": []
                    })

                current_section["page_segments"][-1]["lines"].append(line)

    return sections


def split_text_into_chunks(
    pages: list[dict],
    chunk_size: int = 500,
    chunk_overlap: int = 50
) -> list[dict]:

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", " ", ""]
    )

    sections = split_text_into_sections(pages)
    all_chunks = []
    chunk_number = 0

    for section in sections:
        heading = section["heading"]

        for page_segment in section["page_segments"]:
            page_number = page_segment["page"]

            section_text = "\n".join(page_segment["lines"])

            if heading != "Unstructured":
                section_text = f"{heading}\n{section_text}"

            chunks = splitter.split_text(section_text)

            for chunk in chunks:
                all_chunks.append({
                    "text": chunk,
                    "metadata": {
                        "source": pages[0]["metadata"]["source"],
                        "page": page_number,
                        "chunk": chunk_number,
                        "section": heading
                    }
                })

                chunk_number += 1

    return all_chunks
