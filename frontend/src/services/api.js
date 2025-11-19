import axios from 'axios';

const API_URL = process.env.REACT_APP_API_URL || 'http://localhost:5000/api';

export const generatePaper = async ({ paperType, files, paperName, password, mcqCount }) => {
  const formData = new FormData();
  
  files.forEach(file => {
    formData.append('files', file);
  });
  
  formData.append('paperName', paperName || (paperType === 'mcq' ? 'mcq_paper' : 'question_paper'));
  
  if (password) {
    formData.append('password', password);
  }
  
  if (paperType === 'mcq') {
    formData.append('mcqCount', mcqCount.toString());
  }
  
  const endpoint = paperType === 'mcq' ? '/generate-mcq' : '/generate-normal';
  
  try {
    const response = await axios.post(`${API_URL}${endpoint}`, formData, {
      responseType: 'blob',
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    
    return response.data;
  } catch (error) {
    if (error.response && error.response.data instanceof Blob) {
      const text = await error.response.data.text();
      try {
        const errorData = JSON.parse(text);
        throw new Error(errorData.error || 'Failed to generate paper');
      } catch {
        throw new Error('Failed to generate paper');
      }
    }
    throw new Error(error.message || 'Network error occurred');
  }
};