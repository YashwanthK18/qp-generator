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
  CheckCircle
} from 'lucide-react';

// Import API service
import { generatePaper } from './services/api';

// ============ HEADER COMPONENT ============
const Header = () => {
  return (
    <header style={{
      background: 'rgba(255, 255, 255, 0.1)',
      backdropFilter: 'blur(10px)',
      padding: '2rem 0',
      borderBottom: '1px solid rgba(255, 255, 255, 0.2)',
    }}>
      <div style={{
        maxWidth: '900px',
        margin: '0 auto',
        padding: '0 1rem',
        textAlign: 'center',
      }}>
        <div style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          gap: '1rem',
          marginBottom: '0.5rem',
        }}>
          <GraduationCap style={{ width: '40px', height: '40px', color: 'white' }} />
          <h1 style={{ color: 'white', fontSize: '2rem', fontWeight: '700' }}>
            Question Paper Generator
          </h1>
        </div>
        <p style={{ color: 'rgba(255, 255, 255, 0.9)', fontSize: '1.1rem' }}>
          Create professional question papers in seconds
        </p>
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
      <h3 style={{ fontSize: '1.25rem', marginBottom: '1rem', color: '#333' }}>Upload Files</h3>

      <div
        style={{
          border: '2px dashed #667eea',
          borderRadius: '12px',
          padding: '3rem 2rem',
          textAlign: 'center',
          cursor: 'pointer',
          background: '#f8f9ff',
        }}
        onClick={() => fileInputRef.current?.click()}
      >
        <Upload style={{ width: '48px', height: '48px', color: '#667eea', margin: '0 auto 1rem', display: 'block' }} />
        <p style={{ fontSize: '1.1rem', color: '#333', marginBottom: '0.5rem' }}>
          Click to upload PDF or DOCX files
        </p>
        <p style={{ color: '#666', fontSize: '0.9rem' }}>Support for multiple files</p>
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
        <div style={{ marginTop: '1rem', display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
          {files.map((file, index) => (
            <div key={index} style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.75rem',
              padding: '0.75rem',
              background: '#f8f9ff',
              borderRadius: '8px',
              border: '1px solid #e0e0e0',
            }}>
              <File style={{ width: '20px', height: '20px', color: '#667eea', flexShrink: 0 }} />
              <span style={{ flex: 1, fontSize: '0.95rem', color: '#333' }}>{file.name}</span>
              <button
                onClick={() => removeFile(index)}
                style={{
                  background: '#fee',
                  border: 'none',
                  borderRadius: '4px',
                  padding: '0.25rem',
                  cursor: 'pointer',
                  display: 'flex',
                  alignItems: 'center',
                  color: '#c33',
                }}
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
      <h3 style={{ fontSize: '1.25rem', marginBottom: '1rem', color: '#333' }}>Paper Type</h3>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(250px, 1fr))', gap: '1rem' }}>
        
        {/* Normal Paper */}
        <button
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: '1rem',
            padding: '1.25rem',
            background: paperType === 'normal' ? '#f0f4ff' : '#f8f9ff',
            border: paperType === 'normal' ? '2px solid #667eea' : '2px solid #e0e0e0',
            borderRadius: '12px',
            cursor: 'pointer',
            textAlign: 'left',
            boxShadow: paperType === 'normal' ? '0 4px 12px rgba(102, 126, 234, 0.2)' : 'none',
          }}
          onClick={() => setPaperType('normal')}
        >
          <FileText style={{ width: '32px', height: '32px', color: '#667eea', flexShrink: 0 }} />
          <div>
            <div style={{ fontSize: '1rem', fontWeight: '600', color: '#333', marginBottom: '0.25rem' }}>
              Normal Question Paper
            </div>
            <div style={{ fontSize: '0.85rem', color: '#666' }}>
              Structured questions with sub-questions
            </div>
          </div>
        </button>

        {/* MCQ Paper */}
        <button
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: '1rem',
            padding: '1.25rem',
            background: paperType === 'mcq' ? '#f0f4ff' : '#f8f9ff',
            border: paperType === 'mcq' ? '2px solid #667eea' : '2px solid #e0e0e0',
            borderRadius: '12px',
            cursor: 'pointer',
            textAlign: 'left',
            boxShadow: paperType === 'mcq' ? '0 4px 12px rgba(102, 126, 234, 0.2)' : 'none',
          }}
          onClick={() => setPaperType('mcq')}
        >
          <ListChecks style={{ width: '32px', height: '32px', color: '#667eea', flexShrink: 0 }} />
          <div>
            <div style={{ fontSize: '1rem', fontWeight: '600', color: '#333', marginBottom: '0.25rem' }}>
              MCQ Question Paper
            </div>
            <div style={{ fontSize: '0.85rem', color: '#666' }}>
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
      <h3 style={{ fontSize: '1.25rem', marginBottom: '1rem', color: '#333' }}>Configuration</h3>

      {/* Paper Name */}
      <div style={{ marginBottom: '1.5rem' }}>
        <label style={{ display: 'block', fontSize: '0.95rem', fontWeight: '600', marginBottom: '0.5rem', color: '#333' }}>
          Paper Name
        </label>
        <input
          type="text"
          value={paperName}
          onChange={(e) => setPaperName(e.target.value)}
          placeholder="e.g., Final_Exam_2024"
          style={{
            width: '100%',
            padding: '0.75rem',
            border: '2px solid #e0e0e0',
            borderRadius: '8px',
            fontSize: '1rem',
            outline: 'none',
          }}
        />
      </div>

      {/* MCQ Count */}
      {paperType === 'mcq' && (
        <div style={{ marginBottom: '1.5rem' }}>
          <label style={{ display: 'block', fontSize: '0.95rem', fontWeight: '600', marginBottom: '0.5rem', color: '#333' }}>
            Number of MCQs per Set (1-100)
          </label>
          <input
            type="number"
            value={mcqCount}
            onChange={(e) => setMcqCount(parseInt(e.target.value) || 20)}
            min="1"
            max="100"
            style={{
              width: '100%',
              padding: '0.75rem',
              border: '2px solid #e0e0e0',
              borderRadius: '8px',
              fontSize: '1rem',
              outline: 'none',
            }}
          />
        </div>
      )}

      {/* Password */}
      <div style={{ marginBottom: '1.5rem' }}>
        <label style={{ display: 'block', fontSize: '0.95rem', fontWeight: '600', marginBottom: '0.5rem', color: '#333' }}>
          Password Protection (Optional)
        </label>
        <input
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          placeholder="Leave empty for no password"
          style={{
            width: '100%',
            padding: '0.75rem',
            border: '2px solid #e0e0e0',
            borderRadius: '8px',
            fontSize: '1rem',
            outline: 'none',
          }}
        />
        <p style={{ fontSize: '0.85rem', color: '#666', marginTop: '0.5rem' }}>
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
    <div style={{
      marginTop: '2rem',
      padding: '1.5rem',
      background: '#f0fff4',
      border: '2px solid #86efac',
      borderRadius: '12px',
    }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '1rem' }}>
        <CheckCircle style={{ width: '28px', height: '28px', color: '#16a34a' }} />
        <h3 style={{ fontSize: '1.25rem', color: '#16a34a', margin: 0 }}>
          Paper Generated Successfully!
        </h3>
      </div>

      {paperType === 'mcq' && (
        <p style={{ color: '#166534', marginBottom: '1rem', fontSize: '0.95rem' }}>
          Your MCQ paper has been generated with 4 sets (A, B, C, D)
        </p>
      )}

      <a
        href={downloadUrl}
        download={filename}
        style={{
          display: 'inline-flex',
          alignItems: 'center',
          gap: '0.75rem',
          padding: '0.875rem 1.5rem',
          background: '#16a34a',
          color: 'white',
          textDecoration: 'none',
          borderRadius: '8px',
          fontWeight: '600',
        }}
      >
        <Download style={{ width: '20px', height: '20px' }} />
        Download {paperType === 'mcq' ? 'All Sets (ZIP)' : 'Paper (DOCX)'}
      </a>
    </div>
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
            {loading ? 'Generating...' : 'Generate Question Paper'}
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
    </div>
  );
}

export default App;
