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
# More tolerant module detection: "Module – I", "Module-1", "Part B – Module V", "Unit 5", etc.
MODULE_RE = re.compile(
    r'^(?:Part\s*[A-Z]\s*)?\(?\s*(?:Module|Unit)\s*[\-\:\u2013\u2014\u2212]?\s*([IVX]+|\d+)\s*\)?',
    re.IGNORECASE
)


# Q1, Q 1, Question 1, 1., 1) and also Q1a, Q2b, 1a, etc.
QSTART_RE = re.compile(
    r'^(?:Q(?:uestion)?[\.\s]*)?(\d+)([a-zA-Z]?)',
    re.IGNORECASE
)

SUBLABEL_LINE_RE = re.compile(r'(?m)^[ \t]*([a-cA-C])(?:[\.\)]\s*|\s+)')
OR_LINE_RE = re.compile(r'^\s*OR\s*$', re.IGNORECASE)
L_RE = re.compile(r'\b(L\d+)\b', re.IGNORECASE)
CO_RE = re.compile(r'\b(CO\d+)\b', re.IGNORECASE)
NUM_RE = re.compile(r'\b(\d{1,3})\b')

# Marks patterns like: 6M, 8m, (6M), (6 Marks), 6 Marks, etc. (<= 15)
MARKS_RE = re.compile(
    r'('
    r'\b(\d{1,2})\s*[mM]\b'                         # 6M, 8m
    r'|'
    r'\(\s*(\d{1,2})\s*(?:[mM]|Marks?)\s*\)'        # (6M), (6 Marks)
    r'|'
    r'\b(\d{1,2})\s*Marks?\b'                       # 6 Marks
    r')',
    re.IGNORECASE
)

ROMAN_MAP = {
    'i': 1, 'ii': 2, 'iii': 3, 'iv': 4, 'v': 5,
    'vi': 6, 'vii': 7, 'viii': 8, 'ix': 9, 'x': 10
}

def roman_to_int(s):
    if not s:
        return None
    return ROMAN_MAP.get(s.lower())

# --------- Marks extraction helper (handles 6M / 6 Marks / plain 6) ----------
def extract_marks_and_clean(text):
    """
    Find marks in text (patterns like 6M, (6 Marks), 6 Marks, or plain 6 <=15),
    return (marks_string, cleaned_text_without_marks_chunk).
    If no marks found, returns ('-', original_text).
    """
    if not text:
        return '-', text

    marks = '-'
    # 1) Try explicit M/Marks patterns, choose the *last* match
    last_match = None
    for m in MARKS_RE.finditer(text):
        last_match = m

    if last_match:
        num = None
        # groups: whole_match, g2 (6M), g3 ((6M)/(6 Marks)), g4 (6 Marks)
        for g in last_match.groups():
            if g and g.isdigit():
                num = int(g)
                break
        if num is not None and num <= 15:
            marks = str(num)
            start, end = last_match.span()
            text = (text[:start] + ' ' + text[end:]).strip()
            # remove stray 'Marks' if anything left
            text = re.sub(r'\bMarks?\b', '', text, flags=re.IGNORECASE).strip()
            return marks, text

    # 2) Fallback: plain number <=15 (rightmost)
    nums = NUM_RE.findall(text)
    for num in reversed(nums):
        try:
            val = int(num)
        except Exception:
            continue
        if val <= 15:
            marks = str(val)
            text = re.sub(r'\b' + re.escape(num) + r'\b', '', text, count=1)
            break

    # remove stray 'Marks' if we found marks
    if marks != '-':
        text = re.sub(r'\bMarks?\b', '', text, flags=re.IGNORECASE).strip()

    return marks, text

# ---------------- Text extraction ----------------
def extract_text_from_pdf(path):
    reader = PdfReader(path)
    lines = []
    for page in reader.pages:
        text = page.extract_text() or ""
        for ln in text.splitlines():
            if ln and ln.strip():
                lines.append(ln.rstrip())
    return lines

def extract_text_from_docx(path):
    """
    Extract text lines from a .docx: paragraphs AND table cells.
    This helps when the input QP uses tables (Q.No. header etc.).
    Returns a list of lines (strings).
    """
    doc = Document(path)
    lines = []
    # paragraphs
    for p in doc.paragraphs:
        txt = p.text
        if txt and txt.strip():
            for ln in txt.splitlines():
                if ln and ln.strip():
                    lines.append(ln.rstrip())
    # tables
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                ctxt = cell.text
                if ctxt and ctxt.strip():
                    for ln in ctxt.splitlines():
                        if ln and ln.strip():
                            lines.append(ln.rstrip())
    # remove duplicate consecutive lines
    compact = []
    prev = None
    for l in lines:
        if l == prev:
            continue
        compact.append(l)
        prev = l
    return compact

# ---------------- Module detection & grouping ----------------
def _normalize_module_label(line):
    """
    Try to extract a normalized module label (Module N) from any part of the line.
    Handles arabic and simple roman numerals.
    Returns 'Module N' or None.
    """
    if not line or not line.strip():
        return None
    m = MODULE_RE.search(line)
    if not m:
        return None
    val = m.group(1)
    if not val:
        return None
    try:
        num = int(val)
    except Exception:
        num = roman_to_int(val)
    if num is None:
        return None
    if num < 1:
        return None
    return f"Module {num}"

def build_modules_from_lines(lines, source_name):
    """
    Group lines into modules. Each module is a dict with:
      { module_label, module_key, items:[ {type:'question', raw_lines:[...]} or {type:'or'} ] }
    Fully fixed version:
    - Ensures current_module is NEVER None when appending
    - Detects final module properly
    - Detects last question properly
    """

    modules = []
    current_module = None
    current_qblock = []
    i = 0
    n = len(lines)

    while i < n:
        raw = lines[i]
        line = raw.strip()

        # Ignore repeated table/header lines
        if re.match(r'^(QNo\.|TIME:|Max\.Marks:|Visvesvaraya|Model Question Paper|USN:|Reg\.No)', line, re.IGNORECASE):
            i += 1
            continue

        # ------------------ MODULE DETECTION ------------------
        mod_label = _normalize_module_label(line)
        if mod_label:

            # NEW FIX: ensure current_module exists before referencing
            if current_module is None:
                current_module = {
                    'module_label': mod_label,
                    'module_key': mod_label.lower(),
                    'items': []
                }
            else:
                # Flush current question block
                if current_qblock:
                    current_module['items'].append({
                        'type': 'question',
                        'raw_lines': current_qblock.copy(),
                        'source': source_name
                    })
                    current_qblock = []

                # close previous module
                modules.append(current_module)

                # start new
                current_module = {
                    'module_label': mod_label,
                    'module_key': mod_label.lower(),
                    'items': []
                }

            i += 1
            continue

        # ------------------ OR LINE ------------------
        if OR_LINE_RE.match(line):

            if current_module is None:     # FIX
                current_module = {
                    'module_label': 'Module 1',
                    'module_key': 'module 1',
                    'items': []
                }

            if current_qblock:
                current_module['items'].append({
                    'type': 'question',
                    'raw_lines': current_qblock.copy(),
                    'source': source_name
                })
                current_qblock = []

            current_module['items'].append({'type': 'or'})
            i += 1
            continue

        # ------------------ QUESTION START ------------------
        if QSTART_RE.match(line):

            if current_module is None:     # FIX
                current_module = {
                    'module_label': 'Module 1',
                    'module_key': 'module 1',
                    'items': []
                }

            # flush previous question
            if current_qblock:
                current_module['items'].append({
                    'type': 'question',
                    'raw_lines': current_qblock.copy(),
                    'source': source_name
                })

            current_qblock = [line]
            i += 1

            # continuation lines
            while i < n:
                nxt = lines[i].strip()
                if _normalize_module_label(nxt) or OR_LINE_RE.match(nxt) or QSTART_RE.match(nxt):
                    break
                if re.match(r'^(QNo\.|TIME:|Max\.Marks:)', nxt, re.IGNORECASE):
                    i += 1
                    continue
                current_qblock.append(nxt)
                i += 1

            continue

        # ------------------ NORMAL LINE ------------------
        if current_qblock is not None:
            current_qblock.append(line)

        i += 1

    # ------------------ FINAL FLUSH (CRITICAL FIX) ------------------

    if current_qblock:
        if current_module is None:     # FIX
            current_module = {
                'module_label': 'Module 1',
                'module_key': 'module 1',
                'items': []
            }
        current_module['items'].append({
            'type': 'question',
            'raw_lines': current_qblock.copy(),
            'source': source_name
        })

    if current_module:
        modules.append(current_module)

    if len(modules) > MAX_MODULES:
        modules = modules[:MAX_MODULES]

    return modules

# ---------------- Parsing question block into subquestions ----------------
def parse_question_block(raw_lines):
    """
    Returns (main_q_or_None, subqs_list).
    subq: {label:'a', text:'...', marks:'8', L:'L1' or '-', CO:'CO1' or '-'}
    Ensures sublabels renumbered starting at 'a'. If subq count not in allowed range, returns empty list.
    """
    if not raw_lines:
        return None, []

    # detect main q number
    main_q = None
    m0 = QSTART_RE.match(raw_lines[0])
    if m0:
        try:
            main_q = int(m0.group(1))
        except Exception:
            main_q = None

    joined = "\n".join(raw_lines).strip()
    # remove leading "Q1", "Question 1", etc.
    joined = re.sub(r'^\s*Q(?:uestion)?[\.\s]*\d+\s*', '', joined, flags=re.IGNORECASE)

    matches = list(SUBLABEL_LINE_RE.finditer(joined))
    subqs = []

    if matches:
        # multiline a), b), c) style
        for idx, mm in enumerate(matches):
            lab = mm.group(1).lower()
            start = mm.end()
            end = matches[idx + 1].start() if idx + 1 < len(matches) else len(joined)
            content = joined[start:end].strip()
            content = re.sub(r'^[\:\-\–\—\s]+', '', content)

            # strip L / CO first
            mL = L_RE.search(content)
            mCO = CO_RE.search(content)
            L = mL.group(1).upper() if mL else '-'
            CO = mCO.group(1).upper() if mCO else '-'
            content = L_RE.sub('', content)
            content = CO_RE.sub('', content)

            # extract marks (supports 6M / 6 Marks / 6)
            marks, content = extract_marks_and_clean(content)

            text_part = re.sub(r'\s+', ' ', content).strip()
            subqs.append({'label': lab, 'text': text_part, 'marks': marks, 'L': L, 'CO': CO})
    else:
        # fallback line-by-line scanning
        lines = [ln.strip() for ln in raw_lines if ln.strip()]
        if lines:
            lines[0] = re.sub(r'^\s*Q(?:uestion)?[\.\s]*\d+\s*', '', lines[0], flags=re.IGNORECASE)
        current = None
        for ln in lines:
            msub = re.match(r'^([a-cA-C])(?:[\.\)]\s*|\s+)(.*)', ln)
            if msub:
                label = msub.group(1).lower()
                rest = msub.group(2).strip()

                # strip L / CO first
                mL = L_RE.search(rest)
                mCO = CO_RE.search(rest)
                L = mL.group(1).upper() if mL else '-'
                CO = mCO.group(1).upper() if mCO else '-'
                rest = L_RE.sub('', rest)
                rest = CO_RE.sub('', rest)

                marks, rest = extract_marks_and_clean(rest)

                current = {'label': label, 'text': rest.strip(), 'marks': marks, 'L': L, 'CO': CO}
                subqs.append(current)
            else:
                # continuation
                if current:
                    current['text'] = (current['text'] + ' ' + ln).strip()
                else:
                    # unlabeled -> treat as 'a'
                    mL = L_RE.search(ln)
                    mCO = CO_RE.search(ln)
                    L = mL.group(1).upper() if mL else '-'
                    CO = mCO.group(1).upper() if mCO else '-'
                    ln2 = L_RE.sub('', ln)
                    ln2 = CO_RE.sub('', ln2)

                    marks, ln2 = extract_marks_and_clean(ln2)

                    current = {'label': 'a', 'text': ln2.strip(), 'marks': marks, 'L': L, 'CO': CO}
                    subqs.append(current)

    # renumber a,b,c
    if subqs:
        for idx, sq in enumerate(subqs):
            sq['label'] = chr(97 + idx)

    # keep only first MAX_SUBQS
    if len(subqs) > MAX_SUBQS:
        subqs = subqs[:MAX_SUBQS]

    # must have at least MIN_SUBQS
    if len(subqs) < MIN_SUBQS:
        return main_q, []

    # final cleanup
    for sq in subqs:
        sq['text'] = re.sub(r'\s+', ' ', (sq.get('text') or '').strip())
        sq['L'] = sq.get('L', '-') or '-'
        sq['CO'] = sq.get('CO', '-') or '-'
        if not sq.get('marks') or sq.get('marks') == '':
            sq['marks'] = '-'

    return main_q, subqs

# ---------------- Generator class ----------------
class QuestionPaperGenerator:
    def __init__(self, file_paths):
        self.file_paths = file_paths
        self.per_file_modules = {}  # basename -> list of modules
        self.output_dir = "output"
        os.makedirs(self.output_dir, exist_ok=True)

    def read_all_files(self):
        """
        Parse each input file into modules and parse question/subquestion structure.
        Also merges duplicate modules with same key inside each file.
        """
        for fp in self.file_paths:
            basename = os.path.basename(fp)
            if fp.lower().endswith('.pdf'):
                lines = extract_text_from_pdf(fp)
            else:
                lines = extract_text_from_docx(fp)

            raw_modules = build_modules_from_lines(lines, basename)

            # ---- merge modules with same key in this file ----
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

            modules = [merged[k] for k in order]

            parsed_modules = []
            for m in modules:
                parsed_items = []
                pos = 0
                for it in m.get('items', []):
                    if it.get('type') == 'or':
                        parsed_items.append({'type': 'or'})
                        continue
                    pos += 1
                    mainnum, subqs = parse_question_block(it.get('raw_lines', []))
                    valid = (len(subqs) >= MIN_SUBQS and len(subqs) <= MAX_SUBQS)
                    parsed_items.append({
                        'type': 'question',
                        'subqs': subqs,
                        'source': it.get('source', basename),
                        'position_in_module': pos,
                        'is_first_in_module': (pos == 1),
                        'valid': valid
                    })
                parsed_modules.append({
                    'module_label': m.get('module_label'),
                    'module_key': (m.get('module_key') or m.get('module_label')).lower(),
                    'items': parsed_items
                })

            if len(parsed_modules) > MAX_MODULES:
                parsed_modules = parsed_modules[:MAX_MODULES]
            self.per_file_modules[basename] = parsed_modules

    def build_final_selection(self):
        """
        Use first input file's modules to define module order & main-question counts.
        For each module: select exactly MAIN_PER_MODULE main questions from different files when possible.
        First slot prefers a question that was first-in-module in its source file (if available).

        (This is the same logic as before – only module parsing/marks got smarter.)
        """
        if not self.per_file_modules:
            raise RuntimeError("No files parsed. Call read_all_files() first.")

        first_file = os.path.basename(self.file_paths[0])
        first_modules = self.per_file_modules.get(first_file, [])
        if not first_modules:
            raise RuntimeError("No modules found in inputs.")

        # build file->module_key->list(question items)
        file_map = {}
        for fname, mods in self.per_file_modules.items():
            fmap = {}
            for m in mods:
                key = m.get('module_key', '').lower()
                qlist = [it for it in m.get('items', [])
                         if it.get('type') == 'question' and it.get('valid')]
                fmap[key] = qlist[:]
            file_map[fname] = fmap

        final_sequence = []
        seen_modkeys = set()

        for mod in first_modules:
            modkey = (mod.get('module_key') or '').lower()
            if modkey in seen_modkeys:
                # avoid duplicating same Module 1 twice if it appears twice in first file
                continue
            seen_modkeys.add(modkey)

            availability = sum(len(file_map[f].get(modkey, []) or []) for f in file_map)
            if availability < MAIN_PER_MODULE:
                print(
                    f"⚠️ Skipping {mod.get('module_label')} — insufficient valid questions across inputs ({availability} found)."
                )
                continue

            final_sequence.append(
                {'type': 'module', 'label': mod.get('module_label')}
            )
            prev_file = None
            selected = []
            for slot in range(MAIN_PER_MODULE):
                candidate_files = [f for f in file_map.keys()
                                   if file_map[f].get(modkey)]
                if not candidate_files:
                    break
                available_files = [f for f in candidate_files if f != prev_file] or candidate_files

                chosen_file = None
                chosen_item = None

                # prefer first-in-module for first slot
                if slot == 0:
                    first_cands = []
                    for f in available_files:
                        for q in (file_map[f].get(modkey) or []):
                            if q.get('is_first_in_module'):
                                first_cands.append((f, q))
                    if first_cands:
                        chosen_file, chosen_item = random.choice(first_cands)
                        file_map[chosen_file][modkey].remove(chosen_item)

                if chosen_item is None:
                    pools = []
                    for f in available_files:
                        qlist = file_map[f].get(modkey) or []
                        if qlist:
                            pools.append((f, qlist))
                    if not pools:
                        for f in candidate_files:
                            qlist = file_map[f].get(modkey) or []
                            if qlist:
                                pools.append((f, qlist))
                    if not pools:
                        break
                    f, qlist = random.choice(pools)
                    chosen_item = random.choice(qlist)
                    chosen_file = f
                    file_map[chosen_file][modkey].remove(chosen_item)

                if chosen_item:
                    selected.append({
                        'type': 'question',
                        'subqs': chosen_item.get('subqs', []),
                        'source': chosen_file
                    })
                    prev_file = chosen_file

            if len(selected) != MAIN_PER_MODULE:
                print(
                    f"⚠️ Could not select {MAIN_PER_MODULE} questions for {mod.get('module_label')} — selected {len(selected)}. Skipping module."
                )
                continue

            for idx, s in enumerate(selected):
                final_sequence.append(s)
                if idx < len(selected) - 1:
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
