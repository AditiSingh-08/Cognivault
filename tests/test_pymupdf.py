
import pymupdf

doc = pymupdf.open("data/sample.pdf")

print("Total pages:", len(doc))

for page_number, page in enumerate(doc, start=1):
    words = page.get_text("words", sort=True)

    blocks = {}

    for word in words:
        block_number = word[5]
        line_number = word[6]

        key = (block_number, line_number)
        blocks.setdefault(key, []).append(word)

    page_lines = []

    for line_words in blocks.values():
        line_words.sort(key=lambda word: word[0])

        line_text = ""

        for index, word in enumerate(line_words):
            if index == 0:
                line_text = word[4]
            else:
                previous_word = line_words[index - 1]
                gap = word[0] - previous_word[2]

                if gap > 1:
                    line_text += " "

                line_text += word[4]

        page_lines.append(line_text)

    final_text = "\n".join(page_lines)

    print(f"\n--- PAGE {page_number} ---")
    print(final_text)

doc.close()
