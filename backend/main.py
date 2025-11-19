# main.py
import os
from datetime import datetime
import msoffcrypto

# import normal question paper modules
from normal_qp import QuestionPaperGenerator

# import MCQ modules
from mcq_qp import (
    extract_text_from_docx,
    extract_text_from_pdf,
    extract_mcqs_from_lines,
    render_mcq_docx,
    ensure_output_dir
)

# -------------------------------------------------------------
# REAL DOCX PASSWORD PROTECTION (Microsoft Word encryption)
# -------------------------------------------------------------
def password_protect_docx(input_path, output_path, password):
    """
    Creates a real Word-encrypted DOCX using msoffcrypto.
    No AES files. No renaming. Fully Word-compatible.
    """
    import msoffcrypto

    with open(input_path, "rb") as f_in:
        office_file = msoffcrypto.OfficeFile(f_in)

        with open(output_path, "wb") as f_out:
            office_file.encrypt(password, f_out)

    print(f"🔐 DOCX password protected: {output_path}")
    return output_path



# -------------------------------------------------------------
# NORMAL QUESTION PAPER MODE
# -------------------------------------------------------------
def run_normal_mode(file_paths, paper_name, password):
    qp = QuestionPaperGenerator(file_paths)
    qp.read_all_files()

    print("📄 Building Question Paper...")
    final_seq = qp.build_final_selection()

    if not final_seq:
        print("❌ No valid questions found. Exiting.")
        return

    outdir = "output"
    os.makedirs(outdir, exist_ok=True)

    out_docx = os.path.join(outdir, f"{paper_name}.docx")
    qp.generate_docx(final_seq, out_docx)

    print(f"✅ Normal QP saved: {out_docx}")

    # Password protect if required
    if password:
        locked_path = out_docx.replace(".docx", "_locked.docx")
        password_protect_docx(out_docx, locked_path, password)


# -------------------------------------------------------------
# MCQ MODE
# -------------------------------------------------------------
def run_mcq_mode(file_paths, paper_name, password):
    print("📘 Reading MCQ files...")
    all_lines = []

    # Read multiple input files
    for fp in file_paths:
        if fp.lower().endswith(".pdf"):
            all_lines.extend(extract_text_from_pdf(fp))
        else:
            all_lines.extend(extract_text_from_docx(fp))

    print("🔍 Extracting MCQs...")
    mcqs = extract_mcqs_from_lines(all_lines)
    print(f"✅ Total MCQs extracted: {len(mcqs)}")

    if not mcqs:
        print("❌ No MCQs found. Exiting.")
        return

    # Ask user quantity
    while True:
        try:
            count = int(input("How many MCQs do you want in each set? (1–100): "))
            if 1 <= count <= 100:
                break
            print("❌ Enter a number between 1 and 100.")
        except:
            print("❌ Invalid number.")

    outdir = ensure_output_dir()

    import random

    versions = ["A", "B", "C", "D"]

    for v in versions:
        print(f"📝 Generating Set {v}...")
        chosen = random.sample(mcqs, count)

        outpath = os.path.join(outdir, f"{paper_name}_Set_{v}.docx")

        render_mcq_docx(chosen, outpath, title=f"MCQ Question Paper – Set {v}")

        print(f"✅ Saved Set {v}: {outpath}")

        # Apply password if chosen
        if password:
            locked_path = outpath.replace(".docx", "_locked.docx")
            password_protect_docx(outpath, locked_path, password)


# -------------------------------------------------------------
# MAIN MENU
# -------------------------------------------------------------
def main():
    print("=== Question Paper Generator ===")

    paper_name = input("Enter paper name (without extension): ").strip()
    if not paper_name:
        today = datetime.now().strftime("%d%m%y")
        paper_name = f"qp_{today}"

    print("Select paper type:")
    print("1. Normal Question Paper")
    print("2. MCQ Question Paper")

    choice = input("Enter 1 or 2: ").strip()

    # read files one by one
    print("\n📘 Enter input files one by one (PDF or DOCX). Leave blank to finish.")
    file_paths = []
    while True:
        fp = input(f"File {len(file_paths)+1}: ").strip()
        if not fp:
            break
        if not os.path.exists(fp):
            print("❌ File not found. Try again.")
            continue
        file_paths.append(fp)

    if not file_paths:
        print("❌ No files provided. Exiting.")
        return

    # ask for password
    password = None
    ask = input("Do you want to password-protect the output? (yes/no): ").strip().lower()
    if ask in ("yes", "y"):
        password = input("Enter password: ").strip()

    # run
    if choice == "1":
        run_normal_mode(file_paths, paper_name, password)
    elif choice == "2":
        run_mcq_mode(file_paths, paper_name, password)
    else:
        print("❌ Invalid selection.")


if __name__ == "__main__":
    main()
