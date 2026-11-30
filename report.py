import os
from datetime import datetime

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from docx.shared import Inches, Pt, RGBColor

GREEN = RGBColor(46, 204, 113)
RED = RGBColor(231, 76, 60)


def _shade(cell, color):
    cell._tc.get_or_add_tcPr().append(parse_xml(r'<w:shd {} w:fill="{}"/>'.format(nsdecls("w"), color)))


def generate_report(results, filename="API_Test_Report.docx"):
    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Arial"
    style.font.size = Pt(10)

    title = doc.add_paragraph()
    run = title.add_run("Отчёт о тестировании Library API (FastAPI)")
    run.bold = True
    run.font.size = Pt(16)
    run.font.color.rgb = RGBColor(44, 62, 80)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER

    passed = sum(r["outcome"] == "PASSED" for r in results)
    failed = len(results) - passed
    meta = doc.add_paragraph()
    meta.add_run("Дата: ").bold = True
    meta.add_run(datetime.now().strftime("%d.%m.%Y %H:%M") + "\n")
    meta.add_run("Инструменты: ").bold = True
    meta.add_run("FastAPI, pytest, TestClient, python-docx\n")
    meta.add_run("Всего тестов: ").bold = True
    meta.add_run(f"{len(results)}  |  пройдено: {passed}  |  упало: {failed}\n")
    meta.add_run("Статус: ").bold = True
    st = meta.add_run("СТАБИЛЕН (все тесты пройдены)" if failed == 0 else "ЕСТЬ ОШИБКИ")
    st.bold = True
    st.font.color.rgb = GREEN if failed == 0 else RED

    captions = {
        "01_docs_overview.jpg": "Swagger-документация /docs: все эндпоинты API",
        "02_list_books.jpg": "LIST: GET /books — ответ 200, список книг",
        "03_detail_book.jpg": "DETAIL: GET /books/2 — ответ 200, одна книга",
    }
    for fname, caption in captions.items():
        path = os.path.join("screenshots", fname)
        if os.path.exists(path):
            doc.add_paragraph().add_run(caption).bold = True
            doc.add_picture(path, width=Inches(4.8))

    doc.add_paragraph().add_run("Результаты тестов").bold = True
    table = doc.add_table(rows=1, cols=5)
    table.style = "Table Grid"
    for i, h in enumerate(["№", "Тест", "Что проверяется", "Время, с", "Результат"]):
        cell = table.rows[0].cells[i]
        cell.text = h
        for r in cell.paragraphs[0].runs:
            r.font.bold = True
            r.font.color.rgb = RGBColor(255, 255, 255)
        _shade(cell, "2980B9")

    for n, res in enumerate(results, 1):
        cells = table.add_row().cells
        cells[0].text = str(n)
        cells[1].text = res["name"]
        cells[2].text = res["doc"]
        cells[3].text = f"{res['duration']:.3f}"
        cells[4].text = res["outcome"]
        for r in cells[4].paragraphs[0].runs:
            r.font.bold = True
            r.font.color.rgb = GREEN if res["outcome"] == "PASSED" else RED

    widths = [Inches(0.4), Inches(2.0), Inches(3.0), Inches(0.7), Inches(0.9)]
    for row in table.rows:
        for i, w in enumerate(widths):
            row.cells[i].width = w

    doc.save(filename)
    return os.path.abspath(filename)
