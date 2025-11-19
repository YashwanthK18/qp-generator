# mcq_qp.py
import os
import re
import itertools
from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from PyPDF2 import PdfReader

# ---------------- Text extract helpers ----------------
def extract_text_from_pdf(path):
    reader = PdfReader(path)
    lines = []
    for p in reader.pages:
        text = p.extract_text() or ""
        for ln in text.splitlines():
            if ln is None:
                continue
            ln = ln.rstrip()
            if ln.strip():
                lines.append(ln)
    return lines

def extract_text_from_docx(path):
    doc = Document(path)
    return [p.text.rstrip() for p in doc.paragraphs if p.text and p.text.strip()]

# ---------------- Regex helpers ----------------
# Inline options: a) optA  b) optB  c) optC  d) optD  (capture keys and text)
OPT_INLINE_RE = re.compile(r'([a-dA-D])[\.\)]\s*([^a-dA-D]+?)(?=(?:[a-dA-D][\.\)]\s)|$)', re.S)
# Option lines like: (A) text  or  A. text
OPT_PAREN_RE = re.compile(r'^\s*[\(\[]?([A-Da-d])[\)\]]\s*(.*)$')
# Numbered question leading token
QNUM_LEAD_RE = re.compile(r'^\s*\d+[\.\)]\s*')
# Detect an "option marker" at start of a line
LINE_OPTION_MARKER = re.compile(r'^\s*(?:[\(\[]?[A-Da-d][\)\]]|[a-dA-D][\.\)])\s+')

# ---------------- Extraction ----------------
def extract_mcqs_from_lines(lines):
    """
    Robust extraction of MCQs from text lines.
    Returns list of dicts: {'q': question_text, 'opts': [a,b,c,d]}
    Heuristics:
      - prefer inline a) b) c) d) in same line
      - prefer multi-line options starting with (A)/A. etc
      - avoid taking a line as option unless it begins with an option marker
      - stops option collection when next question/blank/irrelevant marker found
    """
    mcqs = []
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i].strip()
        if not line:
            i += 1
            continue

        # 1) TRY inline options on same line (strong pattern)
        # ensure there are at least two option markers in the same line
        if (re.search(r'[aA][\.\)]', line) and re.search(r'[bB][\.\)]', line)):
            # remove leading number if present
            raw = QNUM_LEAD_RE.sub('', line)
            # find options by OPT_INLINE_RE which stops at next option marker
            opts_map = {}
            for m in OPT_INLINE_RE.finditer(raw):
                key = m.group(1).lower()
                val = re.sub(r'\s+', ' ', m.group(2).strip())
                opts_map[key] = val
            # question is text before first a) (if any)
            split_a = re.split(r'[aA][\.\)]', raw, maxsplit=1)
            question = split_a[0].strip() if split_a else raw.strip()
            # only accept if we found at least 2 options and a non-empty question
            if question and sum(1 for k in ('a','b','c','d') if opts_map.get(k)):
                a = opts_map.get('a',''); b = opts_map.get('b',''); c = opts_map.get('c',''); d = opts_map.get('d','')
                mcqs.append({'q': question, 'opts': [a,b,c,d]})
                i += 1
                continue

        # 2) LOOK AHEAD for multi-line options starting at some next line (A)/A.
        # Find nearest next line within a window that starts with an option marker.
        j = i + 1
        opt_start = None
        while j < min(n, i + 8):
            if OPT_PAREN_RE.match(lines[j].strip()) or re.match(r'^[A-Da-d][\.\)]\s+', lines[j].strip()):
                opt_start = j
                break
            j += 1

        if opt_start is not None:
            # question composed of lines i..opt_start-1
            question_lines = [ln.strip() for ln in lines[i:opt_start] if ln.strip()]
            question = ' '.join(question_lines).strip()
            question = QNUM_LEAD_RE.sub('', question).strip()
            opts_map = {}
            k = opt_start
            # collect option blocks, but only lines that start with option markers
            while k < n and len(opts_map) < 4:
                s = lines[k].rstrip()
                m = OPT_PAREN_RE.match(s.strip()) or re.match(r'^([A-Da-d])[\.\)]\s*(.*)', s.strip())
                if m:
                    key = m.group(1).lower()
                    val = (m.group(2) or '').strip()
                    # append continuation lines that do NOT start with an option marker nor look like a question start
                    k2 = k + 1
                    while k2 < n:
                        nxt = lines[k2].rstrip()
                        if not nxt.strip():
                            # stop on blank line (reasonable break)
                            k2 += 1
                            break
                        # stop if next line begins with another option marker
                        if LINE_OPTION_MARKER.match(nxt):
                            break
                        # stop if next line looks like a new question (leading number)
                        if QNUM_LEAD_RE.match(nxt):
                            break
                        # otherwise treat as continuation of current option
                        val += ' ' + nxt.strip()
                        k2 += 1
                    opts_map[key] = re.sub(r'\s+', ' ', val.strip())
                    k = k2
                    continue
                else:
                    # if we hit a non-option line, break to avoid collecting garbage
                    break
            # normalize options order and ensure at least 2 present
            a = opts_map.get('a',''); b = opts_map.get('b',''); c = opts_map.get('c',''); d = opts_map.get('d','')
            if question and sum(1 for o in (a,b,c,d) if o):
                mcqs.append({'q': question, 'opts': [a,b,c,d]})
                # advance i to after consumed options (k) to continue
                i = k
                continue

        # 3) HEURISTIC fallback: if current line looks like a question (has ? or long) and the next few lines contain labeled options,
        # attempt to collect options but enforce that option lines begin with markers.
        if ('?' in line or len(line.split()) >= 6) and i + 1 < n:
            block_q = [line]
            collected = {}
            k = i + 1
            # scan up to next 8 lines for option markers
            while k < min(n, i + 8):
                s = lines[k].strip()
                m = OPT_PAREN_RE.match(s) or re.match(r'^([A-Da-d])[\.\)]\s*(.*)', s)
                if m:
                    key = m.group(1).lower()
                    val = (m.group(2) or '').strip()
                    # gather continuation lines not starting with option marker or question number
                    k2 = k + 1
                    while k2 < n:
                        nxt = lines[k2].strip()
                        if not nxt:
                            k2 += 1
                            break
                        if LINE_OPTION_MARKER.match(nxt) or QNUM_LEAD_RE.match(nxt):
                            break
                        val += ' ' + nxt
                        k2 += 1
                    collected[key] = re.sub(r'\s+', ' ', val.strip())
                    k = k2
                    continue
                else:
                    # if hit a plain long line that doesn't start with option marker, keep scanning
                    k += 1
            if collected and len(collected) >= 2:
                question = QNUM_LEAD_RE.sub('', ' '.join(block_q)).strip()
                a = collected.get('a',''); b = collected.get('b',''); c = collected.get('c',''); d = collected.get('d','')
                mcqs.append({'q': question, 'opts': [a,b,c,d]})
                i = k
                continue

        # Nothing matched — move to next line
        i += 1

    return mcqs

# ---------------- dedupe helper ----------------
def normalize_text_for_dedupe(s):
    if not s:
        return ""
    return re.sub(r'\s+', ' ', s.strip().lower())

# ---------------- Render DOCX ----------------
def render_mcq_docx(mcq_list, outpath, title="MCQ Question Paper", bold_questions=True):
    """
    Render MCQs to DOCX.
    - Inserts one blank line between questions.
    - Questions are bold (if bold_questions True).
    """
    doc = Document()
    # Title
    h = doc.add_heading(title, level=1)
    h.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for r in h.runs:
        r.font.name = 'Times New Roman'
        r.font.size = Pt(14)

    letters = ['A','B','C','D']
    for idx, item in enumerate(mcq_list, start=1):
        # Question paragraph
        p_q = doc.add_paragraph()
        qtext = f"{idx}. {item.get('q','').strip()}"
        run_q = p_q.add_run(qtext)
        run_q.font.name = 'Times New Roman'
        run_q.font.size = Pt(12)
        run_q.bold = True if bold_questions else False

        # Options: use single-line if short, else 2-per-line else one-per-line
        opts = [o.strip() for o in (item.get('opts') or []) if o and o.strip()]
        if not opts:
            # add a blank options placeholder line
            p_blank = doc.add_paragraph()
            p_blank.add_run("(No options parsed)").font.size = Pt(10)
        else:
            # try one-line if all short
            if len(opts) <= 4 and all(len(o) <= 45 for o in opts):
                opt_line = []
                for j,o in enumerate(opts):
                    opt_line.append(f"({letters[j]}) {o}")
                p_opt = doc.add_paragraph()
                r_opt = p_opt.add_run("\t".join(opt_line))
                r_opt.font.name = 'Times New Roman'
                r_opt.font.size = Pt(11)
            else:
                # try 2-per-line
                if len(opts) <= 4:
                    for s in range(0, len(opts), 2):
                        left = opts[s]
                        right = opts[s+1] if s+1 < len(opts) else None
                        labl = letters[s]
                        labr = letters[s+1] if s+1 < len(opts) else ''
                        p_line = doc.add_paragraph()
                        if right:
                            text = f"({labl}) {left}\t({labr}) {right}"
                        else:
                            text = f"({labl}) {left}"
                        r_line = p_line.add_run(text)
                        r_line.font.name = 'Times New Roman'
                        r_line.font.size = Pt(11)
                else:
                    # one-per-line fallback
                    for j,o in enumerate(opts):
                        p_opt = doc.add_paragraph()
                        r_opt = p_opt.add_run(f"({letters[j]}) {o}")
                        r_opt.font.name = 'Times New Roman'
                        r_opt.font.size = Pt(11)
        # Add one blank paragraph between questions
        doc.add_paragraph()

    # final font tidy (best-effort)
    for paragraph in doc.paragraphs:
        for run in paragraph.runs:
            try:
                run.font.name = 'Times New Roman'
            except Exception:
                pass

    os.makedirs(os.path.dirname(outpath) or '.', exist_ok=True)
    doc.save(outpath)
    print("✅ MCQ DOCX saved:", outpath)

# ---------------- Output dir helper ----------------
def ensure_output_dir():
    out = "output"
    os.makedirs(out, exist_ok=True)
    return out
