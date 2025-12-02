# mcq_qp.py
import os
import re
import random
from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from PyPDF2 import PdfReader

# ============================================================
#                TEXT EXTRACTION HELPERS
# ============================================================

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


# ============================================================
#                REGEX HELPERS FOR MCQs
# ============================================================

# Inline options: a) optA  b) optB  c) optC  d) optD  (capture keys and text)
OPT_INLINE_RE = re.compile(
    r'([a-dA-D])[\.\)]\s*([^a-dA-D]+?)(?=(?:[a-dA-D][\.\)]\s)|$)', re.S
)

# Option lines like: (A) text  or  A. text
OPT_PAREN_RE = re.compile(r'^\s*[\(\[]?([A-Da-d])[\)\]]\s*(.*)$')

# Numbered question leading token  "12.  "  or  "12) "
QNUM_LEAD_RE = re.compile(r'^\s*\d+[\.\)]\s*')

# Detect an "option marker" at start of a line
LINE_OPTION_MARKER = re.compile(
    r'^\s*(?:[\(\[]?[A-Da-d][\)\]]|[a-dA-D][\.\)])\s+'
)


# ============================================================
#                MCQ EXTRACTION FROM TEXT
# ============================================================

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

        # --------------------------------------------------
        # 1) TRY INLINE OPTIONS ON SAME LINE
        # --------------------------------------------------
        if (re.search(r'[aA][\.\)]', line) and re.search(r'[bB][\.\)]', line)):
            raw = QNUM_LEAD_RE.sub('', line)
            opts_map = {}
            for m in OPT_INLINE_RE.finditer(raw):
                key = m.group(1).lower()
                val = re.sub(r'\s+', ' ', m.group(2).strip())
                opts_map[key] = val

            split_a = re.split(r'[aA][\.\)]', raw, maxsplit=1)
            question = split_a[0].strip() if split_a else raw.strip()

            if question and sum(1 for k in ('a', 'b', 'c', 'd') if opts_map.get(k)):
                a = opts_map.get('a', '')
                b = opts_map.get('b', '')
                c = opts_map.get('c', '')
                d = opts_map.get('d', '')
                mcqs.append({'q': question, 'opts': [a, b, c, d]})
                i += 1
                continue

        # --------------------------------------------------
        # 2) MULTI-LINE OPTIONS SEARCH
        # --------------------------------------------------
        j = i + 1
        opt_start = None
        while j < min(n, i + 8):
            if OPT_PAREN_RE.match(lines[j].strip()) or \
               re.match(r'^[A-Da-d][\.\)]\s+', lines[j].strip()):
                opt_start = j
                break
            j += 1

        if opt_start is not None:
            question_lines = [ln.strip() for ln in lines[i:opt_start] if ln.strip()]
            question = ' '.join(question_lines).strip()
            question = QNUM_LEAD_RE.sub('', question).strip()

            opts_map = {}
            k = opt_start

            while k < n and len(opts_map) < 4:
                s = lines[k].rstrip()
                m = OPT_PAREN_RE.match(s.strip()) or \
                    re.match(r'^([A-Da-d])[\.\)]\s*(.*)', s.strip())
                if m:
                    key = m.group(1).lower()
                    val = (m.group(2) or '').strip()

                    k2 = k + 1
                    while k2 < n:
                        nxt = lines[k2].rstrip()
                        if not nxt.strip():
                            k2 += 1
                            break
                        if LINE_OPTION_MARKER.match(nxt):
                            break
                        if QNUM_LEAD_RE.match(nxt):
                            break
                        val += ' ' + nxt.strip()
                        k2 += 1

                    opts_map[key] = re.sub(r'\s+', ' ', val.strip())
                    k = k2
                    continue
                else:
                    break

            a = opts_map.get('a', '')
            b = opts_map.get('b', '')
            c = opts_map.get('c', '')
            d = opts_map.get('d', '')
            if question and sum(1 for o in (a, b, c, d) if o):
                mcqs.append({'q': question, 'opts': [a, b, c, d]})
                i = k
                continue

        # --------------------------------------------------
        # 3) HEURISTIC FALLBACK (QUESTION LINE + LATER OPTIONS)
        # --------------------------------------------------
        if ('?' in line or len(line.split()) >= 6) and i + 1 < n:
            block_q = [line]
            collected = {}
            k = i + 1

            while k < min(n, i + 8):
                s = lines[k].strip()
                m = OPT_PAREN_RE.match(s) or \
                    re.match(r'^([A-Da-d])[\.\)]\s*(.*)', s)
                if m:
                    key = m.group(1).lower()
                    val = (m.group(2) or '').strip()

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
                    k += 1

            if collected and len(collected) >= 2:
                question = QNUM_LEAD_RE.sub('', ' '.join(block_q)).strip()
                a = collected.get('a', '')
                b = collected.get('b', '')
                c = collected.get('c', '')
                d = collected.get('d', '')
                mcqs.append({'q': question, 'opts': [a, b, c, d]})
                i = k
                continue

        i += 1

    return mcqs


# ============================================================
#          SPLIT MCQs INTO 5 PARTS (EVEN DISTRIBUTION)
# ============================================================

def split_into_parts(mcq_list, num_parts=5):
    """
    Even distribution – Option C style.
    Example: n=53, num_parts=5 -> [11,11,11,10,10]
    """
    n = len(mcq_list)
    base = n // num_parts
    rem = n % num_parts

    sizes = []
    for i in range(num_parts):
        size = base + (1 if i < rem else 0)
        sizes.append(size)

    parts = []
    idx = 0
    for size in sizes:
        parts.append(mcq_list[idx:idx+size])
        idx += size
    return parts


# ============================================================
#     LOAD MCQ PARTS FROM *EACH* FILE (FILE → 5 PARTS)
# ============================================================

def load_mcq_parts_from_files(file_paths, num_parts=5):
    """
    For each file:
      - extract MCQs
      - split into num_parts using split_into_parts
    Returns a list:
      [
        { 'file': 'file1.docx', 'parts': [part0_list, ..., part4_list] },
        ...
      ]
    """
    file_parts = []

    for fp in file_paths:
        if fp.lower().endswith(".pdf"):
            lines = extract_text_from_pdf(fp)
        else:
            lines = extract_text_from_docx(fp)

        mcqs = extract_mcqs_from_lines(lines)
        if not mcqs:
            continue

        parts = split_into_parts(mcqs, num_parts=num_parts)
        file_parts.append({
            'file': os.path.basename(fp),
            'parts': parts
        })

    return file_parts


# ============================================================
#       BUILD ONE MCQ SET USING BLOCKS (PARTS) LOGIC
# ============================================================

def generate_mcq_set_from_parts(file_parts, total_questions, num_parts=5):
    """
    Create ONE set (e.g. Set A):

    - total_questions must be divisible by num_parts (equal from each part).
    - For each part index j (0..4):
        * Prefer a file that has at least needed_per_part questions for that part
          AND has not been used for another part yet.
        * If none unused satisfies, allow reusing files.
        * If STILL none has enough, pick the file with MAX questions in that part,
          and take however many it has (fallback).
    - Then shuffle the order of parts (as whole blocks), but keep the
      questions INSIDE each part in their original order.
    """
    if num_parts <= 0:
        raise ValueError("num_parts must be >= 1")

    if total_questions % num_parts != 0:
        raise ValueError(
            f"Total MCQs ({total_questions}) must be divisible by {num_parts} "
            "so that each part has equal questions."
        )

    if not file_parts:
        raise ValueError("No MCQ parts available from any file.")

    needed_per_part = total_questions // num_parts
    used_files = set()
    per_part_selected = [[] for _ in range(num_parts)]

    num_files = len(file_parts)
    file_indices = list(range(num_files))

    for part_idx in range(num_parts):
        random.shuffle(file_indices)  # randomize selection order

        chosen_file_index = None
        chosen_list = None

        # ------------------------------------
        # First pass: only files NOT used yet
        # ------------------------------------
        candidates = [
            fi for fi in file_indices
            if fi not in used_files and len(file_parts[fi]['parts'][part_idx]) >= needed_per_part
        ]

        if candidates:
            chosen_file_index = random.choice(candidates)
            chosen_list = file_parts[chosen_file_index]['parts'][part_idx][:needed_per_part]
        else:
            # ------------------------------------
            # Second pass: allow reusing files
            # ------------------------------------
            candidates = [
                fi for fi in file_indices
                if len(file_parts[fi]['parts'][part_idx]) >= needed_per_part
            ]
            if candidates:
                chosen_file_index = random.choice(candidates)
                chosen_list = file_parts[chosen_file_index]['parts'][part_idx][:needed_per_part]
            else:
                # ------------------------------------
                # Fallback: no file has enough questions for this part
                # -> use file with MAX available and take all.
                # ------------------------------------
                best_fi = None
                best_len = 0
                for fi in file_indices:
                    lst = file_parts[fi]['parts'][part_idx]
                    if len(lst) > best_len:
                        best_len = len(lst)
                        best_fi = fi
                if best_len > 0:
                    chosen_file_index = best_fi
                    chosen_list = file_parts[best_fi]['parts'][part_idx][:best_len]
                else:
                    # No questions at all for this part in any file
                    chosen_file_index = None
                    chosen_list = []

        if chosen_file_index is not None:
            used_files.add(chosen_file_index)

        per_part_selected[part_idx] = chosen_list

    # ------------------------------------
    # Shuffle order of parts as *blocks*.
    # Inside each part, order is preserved.
    # ------------------------------------
    part_order = list(range(num_parts))
    random.shuffle(part_order)

    final_list = []
    for part_idx in part_order:
        final_list.extend(per_part_selected[part_idx])

    return final_list


def generate_mcq_sets_from_files(file_paths, total_questions, set_labels=("A", "B", "C", "D"), num_parts=5):
    """
    High-level helper for CLI + Flask:
      - loads parts once
      - builds one set per label
    Returns dict: { 'A': [mcqs...], 'B': [...], ... }
    """
    file_parts = load_mcq_parts_from_files(file_paths, num_parts=num_parts)
    if not file_parts:
        raise ValueError("No MCQs could be extracted from any file.")

    sets = {}
    for label in set_labels:
        sets[label] = generate_mcq_set_from_parts(
            file_parts, total_questions, num_parts=num_parts
        )
    return sets


# ============================================================
#                RENDER DOCX
# ============================================================

def render_mcq_docx(mcq_list, outpath, title="MCQ Question Paper", bold_questions=True):
    """
    Render MCQs to DOCX.
    - Inserts instruction section at the top.
    - Entire paper is one continuous numbered list for MCQs.
    - No part labels.
    """
    doc = Document()

    # ----------------------------------------------------------
    # TITLE
    # ----------------------------------------------------------
    h = doc.add_heading(title, level=1)
    h.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for r in h.runs:
        r.font.name = 'Times New Roman'
        r.font.size = Pt(14)
        r.bold = True

    # ----------------------------------------------------------
    # INSTRUCTION HEADER
    # ----------------------------------------------------------
    instr_head = doc.add_paragraph()
    instr_run = instr_head.add_run("(Instruction to all candidates)")
    instr_run.bold = True
    instr_run.font.name = "Times New Roman"
    instr_run.font.size = Pt(12)
    instr_head.alignment = WD_ALIGN_PARAGRAPH.CENTER

    doc.add_paragraph()  # blank line

    # ----------------------------------------------------------
    # INSTRUCTIONS LIST
    # ----------------------------------------------------------
    instructions = [
        "Answer all the questions; each carries one mark.",
        "Use black point pen for darkening circles.",
        "For each question after selecting the option darken the appropriate circle.",
        "Darkening 2 circles for the same question makes the answer invalid.",
        "Using whitener is strictly prohibited."
    ]

    for idx, txt in enumerate(instructions, start=1):
        p = doc.add_paragraph()
        r = p.add_run(f"{idx}) {txt}")
        r.font.name = "Times New Roman"
        r.font.size = Pt(12)

    doc.add_paragraph()  # blank line

    # ----------------------------------------------------------
    # MCQ QUESTIONS
    # ----------------------------------------------------------
    letters = ['A', 'B', 'C', 'D']

    for idx, item in enumerate(mcq_list, start=1):
        q_text = (item.get('q') or '').strip()

        # Question paragraph
        p_q = doc.add_paragraph()
        run_q = p_q.add_run(f"{idx}. {q_text}")
        run_q.font.name = 'Times New Roman'
        run_q.font.size = Pt(12)
        run_q.bold = bool(bold_questions)

        # Options
        opts = [o.strip() for o in (item.get('opts') or []) if o and o.strip()]

        if not opts:
            p_blank = doc.add_paragraph()
            rb = p_blank.add_run("(No options parsed)")
            rb.font.name = 'Times New Roman'
            rb.font.size = Pt(10)
        else:
            # single line when short
            if len(opts) <= 4 and all(len(o) <= 45 for o in opts):
                parts = []
                for j, o in enumerate(opts):
                    parts.append(f"({letters[j]}) {o}")
                p_opt = doc.add_paragraph()
                ro = p_opt.add_run("\t".join(parts))
                ro.font.name = 'Times New Roman'
                ro.font.size = Pt(11)
            else:
                # multi-line fallback
                for j, o in enumerate(opts):
                    p_opt = doc.add_paragraph()
                    ro = p_opt.add_run(f"({letters[j]}) {o}")
                    ro.font.name = 'Times New Roman'
                    ro.font.size = Pt(11)

        doc.add_paragraph()  # blank line between MCQs

    os.makedirs(os.path.dirname(outpath) or '.', exist_ok=True)
    doc.save(outpath)
    print(f"✅ MCQ DOCX saved: {outpath}")

# ============================================================
#        LEGACY HELPER (for older code / imports)
# ============================================================

def ensure_output_dir():
    out = "output"
    os.makedirs(out, exist_ok=True)
    return out
