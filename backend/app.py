from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
import os
import random
import zipfile
from datetime import datetime
import msoffcrypto

# Normal question paper engine
from normal_qp import QuestionPaperGenerator

# NEW MCQ engines (part-based)
from mcq_qp import (
    generate_mcq_sets_from_files,
    render_mcq_docx
)

app = Flask(__name__)
CORS(app)

UPLOAD_FOLDER = 'uploads'
OUTPUT_FOLDER = 'output'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)


# -------------------------------------------------------------
# PASSWORD PROTECTION
# -------------------------------------------------------------
def password_protect_docx(input_path, output_path, password):
    with open(input_path, "rb") as f_in:
        office_file = msoffcrypto.OfficeFile(f_in)
        with open(output_path, "wb") as f_out:
            office_file.encrypt(password, f_out)
    return output_path


# -------------------------------------------------------------
# HEALTH CHECK
# -------------------------------------------------------------
@app.route('/api/health', methods=['GET'])
def health_check():
    return jsonify({"status": "ok", "message": "Backend is running"})


# -------------------------------------------------------------
# NORMAL QUESTION PAPER API
# -------------------------------------------------------------
@app.route('/api/generate-normal', methods=['POST'])
def generate_normal_paper():
    try:
        files = request.files.getlist('files')
        paper_name = request.form.get('paperName', f'qp_{datetime.now().strftime("%d%m%y")}')
        password = request.form.get('password', '')

        if not files:
            return jsonify({"error": "No files uploaded"}), 400

        # Save files
        file_paths = []
        for f in files:
            path = os.path.join(UPLOAD_FOLDER, f.filename)
            f.save(path)
            file_paths.append(path)

        # Build normal QP
        qp = QuestionPaperGenerator(file_paths)
        qp.read_all_files()
        final_seq = qp.build_final_selection()

        if not final_seq:
            return jsonify({"error": "No valid questions found"}), 400

        out_docx = os.path.join(OUTPUT_FOLDER, f"{paper_name}.docx")
        qp.generate_docx(final_seq, out_docx)

        # Password protect
        if password:
            locked = out_docx.replace(".docx", "_locked.docx")
            password_protect_docx(out_docx, locked, password)
            result_file = locked
        else:
            result_file = out_docx

        return send_file(
            result_file,
            as_attachment=True,
            download_name=os.path.basename(result_file),
            mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        )
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# -------------------------------------------------------------
# MCQ QUESTION PAPER API (BLOCK-BASED)
# -------------------------------------------------------------
@app.route('/api/generate-mcq', methods=['POST'])
def generate_mcq_paper():
    try:
        files = request.files.getlist('files')
        paper_name = request.form.get('paperName', f'mcq_{datetime.now().strftime("%d%m%y")}')
        password = request.form.get('password', '')
        mcq_count = int(request.form.get('mcqCount', 20))

        if not files:
            return jsonify({"error": "No files uploaded"}), 400

        if mcq_count <= 0 or mcq_count % 5 != 0:
            return jsonify({"error": "MCQ count must be a positive multiple of 5"}), 400

        # Save files
        file_paths = []
        for f in files:
            path = os.path.join(UPLOAD_FOLDER, f.filename)
            f.save(path)
            file_paths.append(path)

        # Generate all MCQ sets using new block-based system
        sets = generate_mcq_sets_from_files(
            file_paths,
            mcq_count,
            set_labels=("A", "B", "C", "D"),
            num_parts=5
        )

        generated = []

        for label, mcq_list in sets.items():
            outpath = os.path.join(OUTPUT_FOLDER, f"{paper_name}_Set_{label}.docx")
            render_mcq_docx(mcq_list, outpath, title=f"MCQ Question Paper – Set {label}")

            if password:
                locked = outpath.replace(".docx", "_locked.docx")
                password_protect_docx(outpath, locked, password)
                generated.append(locked)
            else:
                generated.append(outpath)

        # Zip all sets
        zip_path = os.path.join(OUTPUT_FOLDER, f"{paper_name}_All_Sets.zip")
        with zipfile.ZipFile(zip_path, "w") as z:
            for file in generated:
                z.write(file, os.path.basename(file))

        return send_file(
            zip_path,
            as_attachment=True,
            download_name=f"{paper_name}_All_Sets.zip",
            mimetype="application/zip"
        )

    except Exception as e:
        return jsonify({"error": str(e)}), 500


# -------------------------------------------------------------
# RUN SERVER
# -------------------------------------------------------------
if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
