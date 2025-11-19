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
    r'^(?:Part\s*[A-Z]\s*)?\(?\s*(?:Module|Unit)\s*[-:\–\—]?\s*([IVX]+|\d+)\s*\)?',
    re.IGNORECASE
)

# Accept "Module – I", "Module-1", "Module 1", "Unit 2", "Part A (Module I)" etc.
# Q1, Q 1, 1., 1) AND ALSO Q1a, Q2b, 1a, etc.
QSTART_RE = re.compile(
    r'^(?:Q(?:uestion)?[\.\s]*)?(\d+)([a-zA-Z]?)',
    re.IGNORECASE
)
SUBLABEL_LINE_RE = re.compile(r'(?m)^[ \t]*([a-cA-C])(?:[\.\)]\s*|\s+)')
OR_LINE_RE = re.compile(r'^\s*OR\s*$', re.IGNORECASE)
L_RE = re.compile(r'\b(L\d+)\b', re.IGNORECASE)
CO_RE = re.compile(r'\b(CO\d+)\b', re.IGNORECASE)
NUM_RE = re.compile(r'\b(\d{1,3})\b')

ROMAN_MAP = {
    'i': 1, 'ii': 2, 'iii': 3, 'iv': 4, 'v': 5,
    'vi': 6, 'vii': 7, 'viii': 8, 'ix': 9, 'x': 10
}

def roman_to_int(s):
    if not s:
        return None
    return ROMAN_MAP.get(s.lower())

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
            # sometimes docx paragraphs contain multiple logical lines separated by '\n'
            for ln in txt.splitlines():
                if ln and ln.strip():
                    lines.append(ln.rstrip())
    # tables: iterate cells and preserve order row-by-row
    for table in doc.tables:
        for row in table.rows:
            # combine cell texts with a separator if desired, but better to push each cell text as its own line
            for cell in row.cells:
                ctxt = cell.text
                if ctxt and ctxt.strip():
                    for ln in ctxt.splitlines():
                        if ln and ln.strip():
                            lines.append(ln.rstrip())
    # final pass: remove obvious duplicate consecutive lines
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
    # limit to MAX_MODULES range sanity
    if num < 1:
        return None
    return f"Module {num}"

def build_modules_from_lines(lines, source_name):
    """
    Group lines into modules. Each module is dict:
      { module_label, module_key, items: [ {type:'question', raw_lines: [...] } | {type:'or'} ] }
    Keeps order of appearance. Limits to MAX_MODULES.
    More tolerant to QNo./table headings and duplicated sections.
    """
    modules = []
    current_module = None
    current_qblock = []
    i = 0
    n = len(lines)

    while i < n:
        raw = lines[i]
        line = raw.strip()

        # Skip common header lines such as QNo. or TIME: or Max.Marks
        if re.match(r'^(QNo\.|TIME:|Max\.Marks:|Visvesvaraya|Model Question Paper|USN:)', line, re.IGNORECASE):
            i += 1
            continue

        # module heading anywhere in the line
        mod_label = _normalize_module_label(line)
        if mod_label:
            # avoid duplicated adjacent module headings
            last_label = None
            if modules:
                last_label = modules[-1]['module_label']
            elif current_module:
                last_label = current_module['module_label']
            if last_label and last_label.strip().lower() == mod_label.strip().lower():
                i += 1
                continue

            # flush any qblock into current_module (if present)
            if current_qblock:
                if current_module is None:
                    current_module = {'module_label': mod_label, 'module_key': mod_label.lower(), 'items': []}
                current_module['items'].append({'type':'question', 'raw_lines': current_qblock.copy(), 'source': source_name})
                current_qblock = []

            # finish previous module
            if current_module:
                modules.append(current_module)

            current_module = {'module_label': mod_label, 'module_key': mod_label.lower(), 'items': []}
            i += 1
            continue

        # OR line (exact OR)
        if OR_LINE_RE.match(line):
            # flush qblock into module items
            if current_qblock:
                if current_module is None:
                    current_module = {'module_label': 'Module 1', 'module_key': 'module 1', 'items': []}
                current_module['items'].append({'type':'question', 'raw_lines': current_qblock.copy(), 'source': source_name})
                current_qblock = []
            if current_module is None:
                current_module = {'module_label': 'Module 1', 'module_key': 'module 1', 'items': []}
            current_module['items'].append({'type':'or'})
            i += 1
            continue

        # question start (Q1, Q 1, 1., 1) etc.)
        if QSTART_RE.match(line):
            if current_qblock:
                if current_module is None:
                    current_module = {'module_label': 'Module 1', 'module_key': 'module 1', 'items': []}
                current_module['items'].append({'type':'question', 'raw_lines': current_qblock.copy(), 'source': source_name})
            current_qblock = [line]
            i += 1
            # gather continuation until next module/or/question start
            while i < n:
                nxt = lines[i].strip()
                if _normalize_module_label(nxt) or OR_LINE_RE.match(nxt) or QSTART_RE.match(nxt):
                    break
                # skip extraneous headers repetitively present in some files
                if re.match(r'^(QNo\.|TIME:|Max\.Marks:)', nxt, re.IGNORECASE):
                    i += 1
                    continue
                current_qblock.append(nxt)
                i += 1
            continue

        # continuation -> attach to current qblock if any
        if current_qblock is not None:
            current_qblock.append(line)
        i += 1

    # flush last qblock & module
    if current_qblock:
        if current_module is None:
            current_module = {'module_label': 'Module 1', 'module_key': 'module 1', 'items': []}
        current_module['items'].append({'type':'question', 'raw_lines': current_qblock.copy(), 'source': source_name})
        current_qblock = []
    if current_module:
        modules.append(current_module)

    # fallback: if no modules detected, group entire doc as Module 1 using Q starts
    if not modules:
        mod = {'module_label': 'Module 1', 'module_key': 'module 1', 'items': []}
        cur = []
        for line in lines:
            l = line.strip()
            if OR_LINE_RE.match(l):
                if cur:
                    mod['items'].append({'type':'question', 'raw_lines': cur.copy(), 'source': source_name})
                    cur = []
                mod['items'].append({'type':'or'})
                continue
            if QSTART_RE.match(l):
                if cur:
                    mod['items'].append({'type':'question', 'raw_lines': cur.copy(), 'source': source_name})
                cur = [l]
                continue
            if cur is not None:
                cur.append(l)
        if cur:
            mod['items'].append({'type':'question', 'raw_lines': cur.copy(), 'source': source_name})
        modules.append(mod)

    # limit modules count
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
        except:
            main_q = None

    # join block to use multiline sublabel detection
    joined = "\n".join(raw_lines).strip()
    # remove leading Qn token if present
    joined = re.sub(r'^\s*Q(?:uestion)?[\.\s]*\d+\s*', '', joined, flags=re.IGNORECASE)

    # find sublabel positions (line starts)
    matches = list(SUBLABEL_LINE_RE.finditer(joined))
    subqs = []

    if matches:
        for idx, mm in enumerate(matches):
            lab = mm.group(1).lower()
            start = mm.end()
            end = matches[idx + 1].start() if idx + 1 < len(matches) else len(joined)
            content = joined[start:end].strip()
            # cleanup leading punctuation
            content = re.sub(r'^[\:\-\–\—\s]+', '', content)
            # extract L / CO
            mL = L_RE.search(content)
            mCO = CO_RE.search(content)
            L = mL.group(1).upper() if mL else '-'
            CO = mCO.group(1).upper() if mCO else '-'
            content = L_RE.sub('', content)
            content = CO_RE.sub('', content)
            # detect marks: rightmost number <=15
            marks = '-'
            nums = NUM_RE.findall(content)
            for num in reversed(nums):
                try:
                    val = int(num)
                except:
                    continue
                if val <= 15:
                    marks = str(val)
                    # remove only this numeric occurrence
                    content = re.sub(r'\b' + re.escape(num) + r'\b', '', content, count=1)
                    break
            text_part = re.sub(r'\s+', ' ', content).strip()
            subqs.append({'label': lab, 'text': text_part, 'marks': marks, 'L': L, 'CO': CO})
    else:
        # fallback: parse line-by-line
        lines = [ln.strip() for ln in raw_lines if ln.strip()]
        if lines:
            lines[0] = re.sub(r'^\s*Q(?:uestion)?[\.\s]*\d+\s*', '', lines[0], flags=re.IGNORECASE)
        current = None
        for ln in lines:
            msub = re.match(r'^([a-cA-C])(?:[\.\)]\s*|\s+)(.*)', ln)
            if msub:
                label = msub.group(1).lower()
                rest = msub.group(2).strip()
                # extract marks
                marks = '-'
                nums = NUM_RE.findall(rest)
                for num in reversed(nums):
                    try:
                        val = int(num)
                    except:
                        continue
                    if val <= 15:
                        marks = str(val)
                        rest = re.sub(r'\b' + re.escape(num) + r'\b', '', rest, count=1)
                        break
                mL = L_RE.search(rest)
                mCO = CO_RE.search(rest)
                L = mL.group(1).upper() if mL else '-'
                CO = mCO.group(1).upper() if mCO else '-'
                rest = L_RE.sub('', rest)
                rest = CO_RE.sub('', rest)
                current = {'label': label, 'text': rest.strip(), 'marks': marks, 'L': L, 'CO': CO}
                subqs.append(current)
            else:
                # continuation or unlabeled -> attach to previous or create 'a'
                if current:
                    current['text'] = (current['text'] + ' ' + ln).strip()
                else:
                    # create initial 'a'
                    marks = '-'
                    nums = NUM_RE.findall(ln)
                    for num in reversed(nums):
                        try:
                            val = int(num)
                        except:
                            continue
                        if val <= 15:
                            marks = str(val)
                            ln = re.sub(r'\b' + re.escape(num) + r'\b', '', ln, count=1)
                            break
                    mL = L_RE.search(ln)
                    mCO = CO_RE.search(ln)
                    L = mL.group(1).upper() if mL else '-'
                    CO = mCO.group(1).upper() if mCO else '-'
                    ln = L_RE.sub('', ln)
                    ln = CO_RE.sub('', ln)
                    current = {'label': 'a', 'text': ln.strip(), 'marks': marks, 'L': L, 'CO': CO}
                    subqs.append(current)

    # renumber sequentially starting at 'a' to guarantee order a,b,c
    if subqs:
        for idx, sq in enumerate(subqs):
            sq['label'] = chr(97 + idx)

    # keep only first MAX_SUBQS subquestions
    if len(subqs) > MAX_SUBQS:
        subqs = subqs[:MAX_SUBQS]

    # must have at least MIN_SUBQS
    if len(subqs) < MIN_SUBQS:
        return main_q, []

    # final cleanup whitespaces and defaults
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
        """
        for fp in self.file_paths:
            basename = os.path.basename(fp)
            if fp.lower().endswith('.pdf'):
                lines = extract_text_from_pdf(fp)
            else:
                lines = extract_text_from_docx(fp)
            modules = build_modules_from_lines(lines, basename)
            parsed_modules = []
            for m in modules:
                parsed_items = []
                pos = 0
                for it in m.get('items', []):
                    if it.get('type') == 'or':
                        parsed_items.append({'type':'or'})
                        continue
                    pos += 1
                    mainnum, subqs = parse_question_block(it.get('raw_lines', []))
                    valid = (len(subqs) >= MIN_SUBQS and len(subqs) <= MAX_SUBQS)
                    parsed_items.append({
                        'type':'question',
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
                qlist = [it for it in m.get('items', []) if it.get('type') == 'question' and it.get('valid')]
                fmap[key] = qlist[:]
            file_map[fname] = fmap

        final_sequence = []
        for mod in first_modules:
            modkey = (mod.get('module_key') or '').lower()
            # check availability across files
            availability = sum(len(file_map[f].get(modkey, []) or []) for f in file_map)
            if availability < MAIN_PER_MODULE:
                # skip this module if insufficient valid questions
                print(f"⚠️ Skipping {mod.get('module_label')} — insufficient valid questions across inputs ({availability} found).")
                continue

            final_sequence.append({'type':'module', 'label': mod.get('module_label')})
            prev_file = None
            selected = []
            for slot in range(MAIN_PER_MODULE):
                candidate_files = [f for f in file_map.keys() if file_map[f].get(modkey)]
                if not candidate_files:
                    break
                available_files = [f for f in candidate_files if f != prev_file] or candidate_files

                chosen_file = None
                chosen_item = None
                # prefer first-in-module items for slot 0
                if slot == 0:
                    first_cands = []
                    for f in available_files:
                        for q in (file_map[f].get(modkey) or []):
                            if q.get('is_first_in_module'):
                                first_cands.append((f,q))
                    if first_cands:
                        chosen_file, chosen_item = random.choice(first_cands)
                        file_map[chosen_file][modkey].remove(chosen_item)

                if chosen_item is None:
                    # pick random from available files
                    pools = []
                    for f in available_files:
                        qlist = file_map[f].get(modkey) or []
                        if qlist:
                            pools.append((f, qlist))
                    if not pools:
                        # fallback to any candidate files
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
                    selected.append({'type':'question', 'subqs': chosen_item.get('subqs', []), 'source': chosen_file})
                    prev_file = chosen_file

            # ensure exactly MAIN_PER_MODULE selected
            if len(selected) != MAIN_PER_MODULE:
                print(f"⚠️ Could not select {MAIN_PER_MODULE} questions for {mod.get('module_label')} — selected {len(selected)}. Skipping module.")
                continue

            # append selected with OR between them
            for idx, s in enumerate(selected):
                final_sequence.append(s)
                if idx < len(selected) - 1:
                    final_sequence.append({'type':'or'})

        return final_sequence

    def has_duplicate_questions(self, final_seq):
        """
        True if any main-question (combined subq texts) repeats exactly.
        """
        seen = set()
        for elem in final_seq:
            if elem.get('type') != 'question':
                continue
            combined = " || ".join([re.sub(r'\s+', ' ', sq.get('text','').strip().lower()) for sq in elem.get('subqs', [])])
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
                    # inside-row spacing after each subquestion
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
