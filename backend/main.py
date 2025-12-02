# main.py
import os
from datetime import datetime
import msoffcrypto

# Normal question paper modules
from normal_qp import QuestionPaperGenerator

# MCQ modules (NEW)
from mcq_qp import (
    generate_mcq_sets_from_files,
    render_mcq_docx,
)

# -------------------------------------------------------------
# REAL DOCX PASSWORD PROTECTION (Microsoft Word encryption)
# -------------------------------------------------------------
def password_protect_docx(input_path, output_path, password):
    """
    Creates a real Word-encrypted DOCX using msoffcrypto.
    """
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

    if password:
        locked_path = out_docx.replace(".docx", "_locked.docx")
        password_protect_docx(out_docx, locked_path, password)


# -------------------------------------------------------------
# MCQ MODE (BLOCK / PART LOGIC)
# -------------------------------------------------------------
def run_mcq_mode(file_paths, paper_name, password):
    print("📘 Reading MCQ files and building parts (A–E)...")

    # Ask user for how many MCQs per set
    while True:
        try:
            count = int(input("How many MCQs do you want in each set? (multiple of 5): "))
            if count <= 0:
                print("❌ Enter a positive number.")
                continue
            if count % 5 != 0:
                print("❌ MCQ count must be a multiple of 5 (equal from 5 parts).")
                continue
            break
        except Exception:
            print("❌ Invalid number. Try again.")

    try:
        sets = generate_mcq_sets_from_files(file_paths, count, set_labels=("A", "B", "C", "D"), num_parts=5)
    except Exception as e:
        print("❌ Error while generating MCQ sets:", e)
        return

    outdir = "output"
    os.makedirs(outdir, exist_ok=True)

    for label, mcq_list in sets.items():
        print(f"📝 Generating Set {label} with {len(mcq_list)} MCQs...")
        outpath = os.path.join(outdir, f"{paper_name}_Set_{label}.docx")
        render_mcq_docx(mcq_list, outpath, title=f"MCQ Question Paper – Set {label}")

        print(f"✅ Saved Set {label}: {outpath}")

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
        password = input("Enter password: ").strip() or None

    if choice == "1":
        run_normal_mode(file_paths, paper_name, password)
    elif choice == "2":
        run_mcq_mode(file_paths, paper_name, password)
    else:
        print("❌ Invalid selection.")


if __name__ == "__main__":
    main()
