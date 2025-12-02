import React, { useState } from 'react';
import './App.css';

// Import icons from lucide-react
import {
  FileText,
  Upload,
  Settings,
  Download,
  GraduationCap,
  X,
  File,
  ListChecks,
  CheckCircle,
  Sparkles
} from 'lucide-react';

// Import API service
import { generatePaper } from './services/api';

// ============ HEADER COMPONENT ============
const Header = () => {
  return (
    <header className="header-gradient">
      <div style={{
        maxWidth: '1200px',
        margin: '0 auto',
        padding: '0 1rem',
        position: 'relative',
      }}>
        {/* Logo positioned at top-left */}
        <div style={{
          position: 'absolute',
          left: '1rem',
          top: '1.5rem',
        }}>
          <div className="logo-container">
            <img 
              src="https://upload.wikimedia.org/wikipedia/en/d/d7/Bangalore_Institute_of_Technology_logo.png" 
              alt="BIT Logo"
              className="logo-image"
            />
          </div>
        </div>

        {/* Centered College Information */}
        <div style={{ 
          textAlign: 'center',
          paddingTop: '2rem',
          paddingBottom: '2rem',
        }}>
          <h1 className="college-name">
            Bangalore Institute of Technology
          </h1>
          <div className="department-info">
            <GraduationCap className="grad-icon" />
            <span>Department of Computer Science & Engineering</span>
          </div>
          <p className="motto">
            "Technology for Prosperity"
          </p>
          
          {/* Decorative line */}
          <div className="decorative-line"></div>
          
          {/* Title Section */}
          <div style={{ marginTop: '1.5rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '0.75rem', marginBottom: '0.5rem' }}>
              <Sparkles style={{ width: '28px', height: '28px', color: '#ffd700' }} />
              <h2 className="main-title">
                Question Paper Generator
              </h2>
              <Sparkles style={{ width: '28px', height: '28px', color: '#ffd700' }} />
            </div>
            <p className="subtitle">
              Create professional question papers in seconds
            </p>
          </div>
        </div>
      </div>
    </header>
  );
};

// ============ FILE UPLOAD COMPONENT ============
const FileUpload = ({ files, setFiles }) => {
  const fileInputRef = React.useRef(null);

  const handleFileChange = (e) => {
    const newFiles = Array.from(e.target.files);
    setFiles([...files, ...newFiles]);
  };

  const removeFile = (index) => {
    setFiles(files.filter((_, i) => i !== index));
  };

  return (
    <div style={{ marginBottom: '2rem' }}>
      <h3 className="section-title">
        <Upload style={{ width: '24px', height: '24px' }} />
        Upload Files
      </h3>

      <div
        className="upload-box"
        onClick={() => fileInputRef.current?.click()}
      >
        <div className="upload-icon-wrapper">
          <Upload className="upload-icon" />
        </div>
        <p className="upload-primary-text">
          Click to upload PDF or DOCX files
        </p>
        <p className="upload-secondary-text">Support for multiple files</p>
        <input
          ref={fileInputRef}
          type="file"
          multiple
          accept=".pdf,.docx"
          onChange={handleFileChange}
          style={{ display: 'none' }}
        />
      </div>

      {files.length > 0 && (
        <div className="files-list">
          {files.map((file, index) => (
            <div key={index} className="file-item">
              <File className="file-icon" />
              <span className="file-name">{file.name}</span>
              <button
                onClick={() => removeFile(index)}
                className="remove-btn"
              >
                <X size={16} />
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

// ============ PAPER TYPE SELECTOR ============
const PaperTypeSelector = ({ paperType, setPaperType }) => {
  return (
    <div style={{ marginBottom: '2rem' }}>
      <h3 className="section-title">
        <FileText style={{ width: '24px', height: '24px' }} />
        Paper Type
      </h3>
      <div className="paper-type-grid">
        
        {/* Normal Paper */}
        <button
          className={`paper-type-card ${paperType === 'normal' ? 'selected' : ''}`}
          onClick={() => setPaperType('normal')}
        >
          <FileText className="paper-type-icon" />
          <div>
            <div className="paper-type-title">
              Normal Question Paper
            </div>
            <div className="paper-type-desc">
              Structured questions with sub-questions
            </div>
          </div>
        </button>

        {/* MCQ Paper */}
        <button
          className={`paper-type-card ${paperType === 'mcq' ? 'selected' : ''}`}
          onClick={() => setPaperType('mcq')}
        >
          <ListChecks className="paper-type-icon" />
          <div>
            <div className="paper-type-title">
              MCQ Question Paper
            </div>
            <div className="paper-type-desc">
              Multiple choice questions with 4 sets
            </div>
          </div>
        </button>

      </div>
    </div>
  );
};

// ============ CONFIG FORM ============
const GeneratorForm = ({ paperType, paperName, setPaperName, password, setPassword, mcqCount, setMcqCount }) => {
  return (
    <div style={{ marginBottom: '1.5rem' }}>
      <h3 className="section-title">
        <Settings style={{ width: '24px', height: '24px' }} />
        Configuration
      </h3>

      {/* Paper Name */}
      <div style={{ marginBottom: '1.5rem' }}>
        <label className="form-label">
          Paper Name
        </label>
        <input
          type="text"
          value={paperName}
          onChange={(e) => setPaperName(e.target.value)}
          placeholder="e.g., Final_Exam_2025"
          className="form-input"
        />
      </div>

      {/* MCQ Count */}
      {paperType === 'mcq' && (
        <div style={{ marginBottom: '1.5rem' }}>
          <label className="form-label">
            Number of MCQs per Set (1-100)
          </label>
          <input
            type="number"
            value={mcqCount}
            onChange={(e) => setMcqCount(parseInt(e.target.value) || 20)}
            min="1"
            max="100"
            className="form-input"
          />
        </div>
      )}

      {/* Password */}
      <div style={{ marginBottom: '1.5rem' }}>
        <label className="form-label">
          Password Protection (Optional)
        </label>
        <input
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          placeholder="Leave empty for no password"
          className="form-input"
        />
        <p className="form-helper-text">
          Enter a password to protect the generated file
        </p>
      </div>
    </div>
  );
};

// ============ DOWNLOAD SECTION ============
const DownloadSection = ({ downloadUrl, paperName, paperType }) => {
  const filename =
    paperType === 'mcq'
      ? `${paperName || 'mcq_paper'}_all_sets.zip`
      : `${paperName || 'question_paper'}.docx`;

  return (
    <div className="success-box">
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '1rem' }}>
        <CheckCircle className="success-icon" />
        <h3 className="success-title">
          Paper Generated Successfully!
        </h3>
      </div>

      {paperType === 'mcq' && (
        <p className="success-text">
          Your MCQ paper has been generated with 4 sets (A, B, C, D)
        </p>
      )}

      <a
        href={downloadUrl}
        download={filename}
        className="download-btn"
      >
        <Download style={{ width: '20px', height: '20px' }} />
        Download {paperType === 'mcq' ? 'All Sets (ZIP)' : 'Paper (DOCX)'}
      </a>
    </div>
  );
};

// ============ FOOTER COMPONENT ============
const Footer = () => {
  return (
    <footer className="footer-gradient">
      <div style={{
        maxWidth: '900px',
        margin: '0 auto',
        padding: '0 1rem',
        textAlign: 'center',
        color: 'white',
      }}>
        <div style={{ marginBottom: '1rem' }}>
          <h3 style={{ fontSize: '1.25rem', fontWeight: '700', marginBottom: '0.5rem' }}>
            Bangalore Institute of Technology
          </h3>
          <p style={{ fontSize: '0.95rem', opacity: 0.95 }}>
            Department of Computer Science & Engineering
          </p>
        </div>
        <div style={{ 
          fontSize: '0.9rem', 
          opacity: 0.9,
          lineHeight: '1.6'
        }}>
          <p style={{ marginBottom: '0.5rem' }}>
            K.R. Road, V.V. Puram, Bangalore - 560004
          </p>
          <p style={{ marginBottom: '0.5rem' }}>
            Affiliated to VTU | Approved by AICTE | Accredited by NBA
          </p>
          <p style={{ 
            marginTop: '1rem', 
            fontStyle: 'italic',
            fontSize: '0.95rem',
            opacity: 0.95 
          }}>
            "Technology for Prosperity"
          </p>
        </div>
        <div style={{
          marginTop: '1.5rem',
          paddingTop: '1.5rem',
          borderTop: '1px solid rgba(255, 255, 255, 0.2)',
          fontSize: '0.85rem',
          opacity: 0.85
        }}>
          <p>© 2025 BIT CSE Department | Student Project</p>
        </div>
      </div>
    </footer>
  );
};

// ============ MAIN APP ============

function App() {
  const [paperType, setPaperType] = useState('normal');
  const [files, setFiles] = useState([]);
  const [paperName, setPaperName] = useState('');
  const [password, setPassword] = useState('');
  const [mcqCount, setMcqCount] = useState(20);
  const [loading, setLoading] = useState(false);
  const [downloadUrl, setDownloadUrl] = useState(null);
  const [error, setError] = useState('');

  const handleGenerate = async () => {
    if (files.length === 0) {
      setError('Please upload at least one file');
      return;
    }

    setLoading(true);
    setError('');
    setDownloadUrl(null);

    try {
      const blob = await generatePaper({
        paperType,
        files,
        paperName,
        password,
        mcqCount
      });

      const url = window.URL.createObjectURL(blob);
      setDownloadUrl(url);
    } catch (err) {
      setError(err.message || 'Failed to generate paper');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="app">
      <Header />

      <main className="container">
        <div className="card">
          <div className="card-header">
            <FileText className="icon" />
            <h2>Generate Question Paper</h2>
          </div>

          <PaperTypeSelector
            paperType={paperType}
            setPaperType={setPaperType}
          />

          <FileUpload
            files={files}
            setFiles={setFiles}
          />

          <GeneratorForm
            paperType={paperType}
            paperName={paperName}
            setPaperName={setPaperName}
            password={password}
            setPassword={setPassword}
            mcqCount={mcqCount}
            setMcqCount={setMcqCount}
          />

          {error && (
            <div className="error-message">
              {error}
            </div>
          )}

          <button
            className="generate-btn"
            onClick={handleGenerate}
            disabled={loading || files.length === 0}
          >
            {loading ? (
              <>
                <div className="spinner"></div>
                Generating...
              </>
            ) : (
              'Generate Question Paper'
            )}
          </button>

          {downloadUrl && (
            <DownloadSection
              downloadUrl={downloadUrl}
              paperName={paperName}
              paperType={paperType}
            />
          )}
        </div>

        <div className="features">
          <div className="feature-card">
            <Upload className="feature-icon" />
            <h3>Easy Upload</h3>
            <p>Upload PDF or DOCX files containing questions</p>
          </div>
          <div className="feature-card">
            <Settings className="feature-icon" />
            <h3>Flexible Options</h3>
            <p>Normal or MCQ papers with customizable settings</p>
          </div>
          <div className="feature-card">
            <Download className="feature-icon" />
            <h3>Instant Download</h3>
            <p>Get professionally formatted DOCX files</p>
          </div>
        </div>
      </main>

      <Footer />
    </div>
  );
}

export default App;