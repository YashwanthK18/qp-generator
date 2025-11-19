from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
import os
import tempfile
import shutil
from datetime import datetime

# Import your existing modules
from normal_qp import QuestionPaperGenerator
from mcq_qp import (
    extract_text_from_docx,
    extract_text_from_pdf,
    extract_mcqs_from_lines,
    render_mcq_docx,
    ensure_output_dir
)
import msoffcrypto
import random

app = Flask(__name__)
CORS(app)

UPLOAD_FOLDER = 'uploads'
OUTPUT_FOLDER = 'output'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

def password_protect_docx(input_path, output_path, password):
    """Password protect DOCX file"""
    with open(input_path, "rb") as f_in:
        office_file = msoffcrypto.OfficeFile(f_in)
        with open(output_path, "wb") as f_out:
            office_file.encrypt(password, f_out)
    return output_path

@app.route('/api/health', methods=['GET'])
def health_check():
    return jsonify({"status": "ok", "message": "Backend is running"})

@app.route('/api/generate-normal', methods=['POST'])
def generate_normal_paper():
    try:
        # Get files and parameters
        files = request.files.getlist('files')
        paper_name = request.form.get('paperName', f'qp_{datetime.now().strftime("%d%m%y")}')
        password = request.form.get('password', '')
        
        if not files:
            return jsonify({"error": "No files uploaded"}), 400
        
        # Save uploaded files
        file_paths = []
        for file in files:
            filename = file.filename
            filepath = os.path.join(UPLOAD_FOLDER, filename)
            file.save(filepath)
            file_paths.append(filepath)
        
        # Generate question paper using your existing logic
        qp = QuestionPaperGenerator(file_paths)
        qp.read_all_files()
        
        final_seq = qp.build_final_selection()
        
        if not final_seq:
            return jsonify({"error": "No valid questions found"}), 400
        
        # Generate output
        out_docx = os.path.join(OUTPUT_FOLDER, f"{paper_name}.docx")
        qp.generate_docx(final_seq, out_docx)
        
        # Apply password protection if needed
        if password:
            locked_path = out_docx.replace(".docx", "_locked.docx")
            password_protect_docx(out_docx, locked_path, password)
            final_file = locked_path
        else:
            final_file = out_docx
        
        # Cleanup uploaded files
        for fp in file_paths:
            try:
                os.remove(fp)
            except:
                pass
        
        return send_file(
            final_file,
            as_attachment=True,
            download_name=os.path.basename(final_file),
            mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
        )
    
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/generate-mcq', methods=['POST'])
def generate_mcq_paper():
    try:
        files = request.files.getlist('files')
        paper_name = request.form.get('paperName', f'mcq_{datetime.now().strftime("%d%m%y")}')
        password = request.form.get('password', '')
        mcq_count = int(request.form.get('mcqCount', 20))
        
        if not files:
            return jsonify({"error": "No files uploaded"}), 400
        
        if not (1 <= mcq_count <= 100):
            return jsonify({"error": "MCQ count must be between 1 and 100"}), 400
        
        # Save uploaded files
        file_paths = []
        for file in files:
            filename = file.filename
            filepath = os.path.join(UPLOAD_FOLDER, filename)
            file.save(filepath)
            file_paths.append(filepath)
        
        # Extract MCQs using your existing logic
        all_lines = []
        for fp in file_paths:
            if fp.lower().endswith(".pdf"):
                all_lines.extend(extract_text_from_pdf(fp))
            else:
                all_lines.extend(extract_text_from_docx(fp))
        
        mcqs = extract_mcqs_from_lines(all_lines)
        
        if not mcqs:
            return jsonify({"error": "No MCQs found in uploaded files"}), 400
        
        if len(mcqs) < mcq_count:
            return jsonify({"error": f"Only {len(mcqs)} MCQs found, but {mcq_count} requested"}), 400
        
        # Generate 4 sets (A, B, C, D)
        versions = ["A", "B", "C", "D"]
        generated_files = []
        
        for v in versions:
            chosen = random.sample(mcqs, mcq_count)
            outpath = os.path.join(OUTPUT_FOLDER, f"{paper_name}_Set_{v}.docx")
            render_mcq_docx(chosen, outpath, title=f"MCQ Question Paper – Set {v}")
            
            if password:
                locked_path = outpath.replace(".docx", "_locked.docx")
                password_protect_docx(outpath, locked_path, password)
                generated_files.append(locked_path)
            else:
                generated_files.append(outpath)
        
        # Cleanup uploaded files
        for fp in file_paths:
            try:
                os.remove(fp)
            except:
                pass
        
        # Create a zip file with all sets
        import zipfile
        zip_path = os.path.join(OUTPUT_FOLDER, f"{paper_name}_all_sets.zip")
        with zipfile.ZipFile(zip_path, 'w') as zipf:
            for file in generated_files:
                zipf.write(file, os.path.basename(file))
        
        return send_file(
            zip_path,
            as_attachment=True,
            download_name=f"{paper_name}_all_sets.zip",
            mimetype='application/zip'
        )
    
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)