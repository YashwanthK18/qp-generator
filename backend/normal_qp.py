# normal_qp.py
import os
import re
import random
from docx import Document
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from PyPDF2 import PdfReader

# ---------------- CONFIG ----------------
MAX_MODULES = 5
MAIN_PER_MODULE = 2
MIN_SUBQS = 2
MAX_SUBQS = 3

# ---------------- REGEX ----------------
MODULE_RE = re.compile(
    r'^(?:Part\s*[A-Z]\s*)?\(?\s*(?:Module|Unit)\s*[\-\:\u2013\u2014\u2212]?\s*([IVX]+|\d+)\s*\)?',
    re.IGNORECASE
)

QSTART_RE = re.compile(
    r'^(?:Q(?:uestion)?[\.\s]*)?(\d+)([a-zA-Z]?)',
    re.IGNORECASE
)

SUBLABEL_LINE_RE = re.compile(r'(?m)^[ \t]*([a-cA-C])(?:[\.\)]\s*|\s+)')
OR_LINE_RE = re.compile(r'^\s*OR\s*$', re.IGNORECASE)
L_RE = re.compile(r'\b(L\d+)\b', re.IGNORECASE)
CO_RE = re.compile(r'\b(CO\d+)\b', re.IGNORECASE)
NUM_RE = re.compile(r'\b(\d{1,3})\b')

MARKS_RE = re.compile(
    r'('
    r'\b(\d{1,2})\s*[mM]\b'
    r'|'
    r'\(\s*(\d{1,2})\s*(?:[mM]|Marks?)\s*\)'
    r'|'
    r'\b(\d{1,2})\s*Marks?\b'
    r')',
    re.IGNORECASE
)

ROMAN_MAP = {
    'i': 1, 'ii': 2, 'iii': 3, 'iv': 4, 'v': 5,
    'vi': 6, 'vii': 7, 'viii': 8, 'ix': 9, 'x': 10
}

def roman_to_int(s):
    return ROMAN_MAP.get(s.lower()) if s else None

# ---------------- MARKS ----------------
def extract_marks_and_clean(text):
    if not text:
        return '-', text

    marks = '-'
    last_match = None
    for m in MARKS_RE.finditer(text):
        last_match = m

    if last_match:
        for g in last_match.groups():
            if g and g.isdigit() and int(g) <= 15:
                marks = str(g)
                start, end = last_match.span()
                text = (text[:start] + ' ' + text[end:]).strip()
                text = re.sub(r'\bMarks?\b', '', text, flags=re.IGNORECASE)
                return marks, text.strip()

    nums = NUM_RE.findall(text)
    for num in reversed(nums):
        if int(num) <= 15:
            marks = num
            text = re.sub(r'\b' + re.escape(num) + r'\b', '', text, count=1)
            break

    return marks, text.strip()

# ---------------- TEXT EXTRACTION ----------------
def extract_text_from_pdf(path):
    reader = PdfReader(path)
    lines = []
    for page in reader.pages:
        text = page.extract_text() or ""
        for ln in text.splitlines():
            if ln.strip():
                lines.append(ln.rstrip())
    return lines

def preprocess_pdf_lines(lines):
    """
    Normalize PDF-extracted text into a structure compatible with
    build_modules_from_lines() WITHOUT changing logic.
    """
    out = []
    current_q = None
    current_sub = None

    for ln in lines:
        ln = ln.strip()
        if not ln:
            continue

        # Module
        mod = _normalize_module_label(ln)
        if mod:
            out.append(mod)
            current_q = None
            current_sub = None
            continue

        # OR
        if OR_LINE_RE.match(ln):
            out.append("OR")
            current_q = None
            current_sub = None
            continue

        # Q1a / Q2b lines
        m = re.match(r'^Q(\d+)([a-cA-C])\s*(.*)', ln)
        if m:
            qnum = m.group(1)
            sub = m.group(2).lower()
            text = m.group(3).strip()

            if current_q != qnum:
                out.append(f"Q{qnum}")
                current_q = qnum

            out.append(f"{sub}) {text}")
            current_sub = len(out) - 1
            continue

        # Continuation lines (marks, L, CO, wrapped text)
        if current_sub is not None:
            out[current_sub] = out[current_sub] + " " + ln
            continue

        # Fallback: ignore junk
        continue

    return out

def extract_text_from_docx(path):
    doc = Document(path)
    lines = []

    for p in doc.paragraphs:
        if p.text.strip():
            lines.append(p.text.rstrip())

    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                if cell.text.strip():
                    lines.append(cell.text.rstrip())

    compact = []
    prev = None
    for l in lines:
        if l != prev:
            compact.append(l)
        prev = l
    return compact


# ---------------- TABLE PREPROCESSOR (FIXED) ----------------
def preprocess_table_qp_docx(path):
    doc = Document(path)
    lines = []
    current_main_q = None
    buffer = []

    def flush():
        nonlocal current_main_q, buffer
        if current_main_q and buffer:
            lines.append(f"Q{current_main_q}")
            lines.extend(buffer)
        current_main_q = None
        buffer = []

    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells]
            if not any(cells):
                continue

            mod = _normalize_module_label(cells[0])
            if mod:
                flush()
                lines.append(mod)
                continue

            qno = cells[0]
            question = cells[1] if len(cells) > 1 else ""
            marks = cells[2] if len(cells) > 2 else ""
            L_val = cells[3] if len(cells) > 3 else ""
            CO_val = cells[4] if len(cells) > 4 else ""

            if qno.upper() == "OR":
                flush()
                lines.append("OR")
                continue

            m = re.match(r'Q(\d+)([a-cA-C])', qno)
            if m:
                main_q = m.group(1)
                sub = m.group(2).lower()

                if current_main_q != main_q:
                    flush()
                    current_main_q = main_q

                question = question.rstrip(" .,")

                def _valid_field(val):
                    if not val:
                        return False
                    val = val.strip()
                    if val in ["", "-", ","]:
                        return False
                    return True

                suffix_parts = []

                if _valid_field(marks):
                    suffix_parts.append(f"{marks.strip()} Marks")

                if _valid_field(L_val):
                    suffix_parts.append(L_val.strip())

                if _valid_field(CO_val):
                    suffix_parts.append(CO_val.strip())

                suffix = ""
                if len(suffix_parts) > 0:
                    suffix = " (" + ", ".join(suffix_parts) + ")"

                buffer.append(f"{sub}) {question}{suffix}")

    flush()
    return lines

def has_tables(path):
    return len(Document(path).tables) > 0

# ---------------- MODULE NORMALIZATION ----------------
def _normalize_module_label(line):
    if not line or not line.strip():
        return None
    m = MODULE_RE.search(line)
    if not m:
        return None
    val = m.group(1)
    try:
        num = int(val)
    except:
        num = roman_to_int(val)
    return f"Module {num}" if num else None

# ---------------- MODULE BUILDER ----------------
def build_modules_from_lines(lines, source_name):
    modules = []
    current_module = None
    current_qblock = []
    i = 0
    n = len(lines)

    while i < n:
        raw = lines[i]
        line = raw.strip()

        if re.match(r'^(QNo\.|TIME:|Max\.Marks:|USN:|Reg\.No)', line, re.IGNORECASE):
            i += 1
            continue

        mod_label = _normalize_module_label(line)
        if mod_label:
            if current_qblock and current_module:
                current_module['items'].append({
                    'type': 'question',
                    'raw_lines': current_qblock.copy(),
                    'source': source_name
                })
                current_qblock = []
            if current_module:
                modules.append(current_module)
            current_module = {
                'module_label': mod_label,
                'module_key': mod_label.lower(),
                'items': []
            }
            i += 1
            continue

        if OR_LINE_RE.match(line):
            if current_qblock and current_module:
                current_module['items'].append({
                    'type': 'question',
                    'raw_lines': current_qblock.copy(),
                    'source': source_name
                })
                current_qblock = []
            if current_module:
                current_module['items'].append({'type': 'or'})
            i += 1
            continue

        if QSTART_RE.match(line):
            if current_qblock and current_module:
                current_module['items'].append({
                    'type': 'question',
                    'raw_lines': current_qblock.copy(),
                    'source': source_name
                })
            current_qblock = [line]
            i += 1
            continue

        if current_qblock is not None:
            current_qblock.append(line)

        i += 1

    if current_qblock and current_module:
        current_module['items'].append({
            'type': 'question',
            'raw_lines': current_qblock.copy(),
            'source': source_name
        })

    if current_module:
        modules.append(current_module)

    return modules[:MAX_MODULES]

# ---------------- QUESTION PARSER ----------------
def parse_question_block(raw_lines):
    if not raw_lines:
        return None, []

    joined = "\n".join(raw_lines)
    joined = re.sub(r'^\s*Q(?:uestion)?[\.\s]*\d+\s*', '', joined, flags=re.IGNORECASE)

    matches = list(SUBLABEL_LINE_RE.finditer(joined))
    subqs = []

    for i, m in enumerate(matches):
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(joined)
        content = joined[start:end].strip()

        mL = L_RE.search(content)
        mCO = CO_RE.search(content)
        L = mL.group(1).upper() if mL else '-'
        CO = mCO.group(1).upper() if mCO else '-'

        content = L_RE.sub('', content)
        content = CO_RE.sub('', content)

        marks, content = extract_marks_and_clean(content)

        # -------- REMOVE EMPTY BRACKETS --------
        content = re.sub(r'\(\s*,\s*,\s*\)', '', content)
        content = re.sub(r'\(\s*,\s*\)', '', content)
        content = re.sub(r'\(\s*\)', '', content)

        content = content.strip()

        subqs.append({
            'label': chr(97 + i),
            'text': content,
            'marks': marks,
            'L': L,
            'CO': CO
        })

    if len(subqs) < MIN_SUBQS:
        return None, []

    return None, subqs[:MAX_SUBQS]



# ---------------- GENERATOR CLASS ----------------
class QuestionPaperGenerator:
    def __init__(self, file_paths):
        self.file_paths = file_paths
        self.per_file_modules = {}
        self.output_dir = "output"
        os.makedirs(self.output_dir, exist_ok=True)

    def read_all_files(self):
        for fp in self.file_paths:
            basename = os.path.basename(fp)

            if fp.lower().endswith('.pdf'):
                raw_lines = extract_text_from_pdf(fp)
                lines = preprocess_pdf_lines(raw_lines)
            else:
                # 🔴 ONLY CHANGE MADE HERE
                if has_tables(fp):
                    lines = preprocess_table_qp_docx(fp)
                else:
                    lines = extract_text_from_docx(fp)

            raw_modules = build_modules_from_lines(lines, basename)

            merged = {}
            order = []
            for m in raw_modules:
                key = (m.get('module_key') or m.get('module_label')).lower()
                if key not in merged:
                    merged[key] = {
                        'module_label': m.get('module_label'),
                        'module_key': key,
                        'items': []
                    }
                    order.append(key)
                merged[key]['items'].extend(m.get('items', []))

            parsed_modules = []
            for k in order:
                m = merged[k]
                parsed_items = []
                pos = 0
                for it in m.get('items', []):
                    if it.get('type') == 'or':
                        parsed_items.append({'type': 'or'})
                        continue
                    pos += 1
                    _, subqs = parse_question_block(it.get('raw_lines', []))
                    parsed_items.append({
                        'type': 'question',
                        'subqs': subqs,
                        'source': it.get('source', basename),
                        'position_in_module': pos,
                        'is_first_in_module': (pos == 1),
                        'valid': len(subqs) >= MIN_SUBQS
                    })
                parsed_modules.append({
                    'module_label': m.get('module_label'),
                    'module_key': m.get('module_key'),
                    'items': parsed_items
                })

            self.per_file_modules[basename] = parsed_modules

    def build_final_selection(self):
        if not self.per_file_modules:
            raise RuntimeError("No files parsed.")

        final_sequence = []

        for module_index in range(1, MAX_MODULES + 1):
            modkey = f"module {module_index}"
            paper_modules = []

            for paper_name, modules in self.per_file_modules.items():
                for m in modules:
                    if m['module_key'].lower() == modkey:
                        valid_questions = [
                            it for it in m['items']
                            if it.get('type') == 'question' and it.get('valid')
                        ]
                        if len(valid_questions) >= MAIN_PER_MODULE:
                            paper_modules.append({
                                'paper': paper_name,
                                'module': m,
                                'questions': valid_questions
                            })

            if not paper_modules:
                print(f"⚠️ Skipping Module {module_index}")
                continue

            chosen = random.choice(paper_modules)

            selected = random.sample(
                chosen['questions'],
                MAIN_PER_MODULE
            )

            final_sequence.append({
                'type': 'module',
                'label': chosen['module']['module_label']
            })

            for idx, q in enumerate(selected):
                final_sequence.append({
                    'type': 'question',
                    'subqs': q['subqs'],
                    'source': q.get('source')
                })

                if idx < MAIN_PER_MODULE - 1:
                    final_sequence.append({'type': 'or'})

        return final_sequence

    def has_duplicate_questions(self, final_seq):
        seen = set()
        for elem in final_seq:
            if elem.get('type') != 'question':
                continue
            combined = " || ".join([
                re.sub(r'\s+', ' ', sq.get('text', '').strip().lower())
                for sq in elem.get('subqs', [])
            ])
            if combined in seen:
                return True
            seen.add(combined)
        return False

    def set_font_everywhere(self, doc, font_name="Times New Roman", size=12):
        for p in doc.paragraphs:
            for r in p.runs:
                r.font.name = font_name
                r.font.size = Pt(size)
                try:
                    r._element.rPr.rFonts.set(qn('w:eastAsia'), font_name)
                except Exception:
                    pass
        for t in doc.tables:
            for row in t.rows:
                for cell in row.cells:
                    for p in cell.paragraphs:
                        for r in p.runs:
                            r.font.name = font_name
                            r.font.size = Pt(size)
                            try:
                                r._element.rPr.rFonts.set(qn('w:eastAsia'), font_name)
                            except Exception:
                                pass

    def generate_docx(self, final_seq, out_docx, paper_title="Generated Question Paper"):
        """
        Writes a single continuous table DOCX with headings:
        Q.No. | Question | M | L | CO
        """
        doc = Document()
        heading = doc.add_heading(paper_title, level=1)
        heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for r in heading.runs:
            r.font.name = "Times New Roman"
            r.font.size = Pt(14)
            r.bold = True

        table = doc.add_table(rows=1, cols=5)
        table.style = "Table Grid"
        widths = [Inches(0.7), Inches(5.0), Inches(0.6), Inches(0.5), Inches(0.5)]
        for i, w in enumerate(widths):
            try:
                table.columns[i].width = w
            except Exception:
                pass

        hdr = table.rows[0].cells
        hdr[0].text = "Q.No."
        hdr[1].text = "Question"
        hdr[2].text = "M"
        hdr[3].text = "L"
        hdr[4].text = "CO"
        for c in hdr:
            p = c.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for run in p.runs:
                run.font.name = "Times New Roman"
                run.font.size = Pt(12)
                run.bold = True

        q_counter = 1
        for elem in final_seq:
            if elem.get('type') == 'module':
                row = table.add_row().cells
                row[0].merge(row[4])
                p = row[0].paragraphs[0]
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                run = p.add_run(elem.get('label'))
                run.bold = True
                run.font.name = "Times New Roman"
                run.font.size = Pt(12)
                continue
            if elem.get('type') == 'or':
                row = table.add_row().cells
                row[0].merge(row[4])
                p = row[0].paragraphs[0]
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                run = p.add_run("OR")
                run.bold = True
                run.font.name = "Times New Roman"
                run.font.size = Pt(12)
                continue
            if elem.get('type') == 'question':
                for sq in elem.get('subqs', []):
                    row = table.add_row().cells
                    row[0].text = f"Q{q_counter}{sq.get('label')}"
                    row[1].text = sq.get('text', '')
                    row[2].text = sq.get('marks', '-')
                    row[3].text = sq.get('L', '-')
                    row[4].text = sq.get('CO', '-')
                    for cell in row:
                        for p in cell.paragraphs:
                            for run in p.runs:
                                run.font.name = "Times New Roman"
                                run.font.size = Pt(12)
                    # add blank line after each subquestion
                    row[1].paragraphs[0].add_run("\n")
                q_counter += 1

        self.set_font_everywhere(doc, "Times New Roman", 12)
        try:
            doc.save(out_docx)
            print(f"✅ Saved: {out_docx}")
        except PermissionError:
            alt = out_docx.replace(".docx", f"_{random.randint(1000,9999)}.docx")
            doc.save(alt)
            print(f"⚠️ Could not save to {out_docx} (open). Saved as {alt}")
