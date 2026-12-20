/**
 * API service layer — centralises all fetch calls to the backend.
 * The Vite dev server proxies /api/* → http://127.0.0.1:8000
 */

const BASE_URL = (import.meta.env.VITE_API_BASE_URL || "/api").replace(/\/+$/, "");

/**
 * Upload a legal document (PDF) to the backend.
 *
 * @param {File} file - The file chosen by the user.
 * @param {(pct: number) => void} onProgress - Called with 0-100 progress values.
 * @returns {Promise<{document_id, original_filename, status, file_type}>}
 */
export async function uploadDocument(file, onProgress) {
  return new Promise((resolve, reject) => {
    const formData = new FormData();
    formData.append("file", file);

    const xhr = new XMLHttpRequest();

    xhr.upload.addEventListener("progress", (e) => {
      if (e.lengthComputable) {
        onProgress(Math.round((e.loaded / e.total) * 100));
      }
    });

    xhr.addEventListener("load", () => {
      if (xhr.status === 201) {
        resolve(JSON.parse(xhr.responseText));
      } else {
        let message = "Upload failed.";
        try {
          message = JSON.parse(xhr.responseText).detail || message;
        } catch (_) {}
        reject(new Error(message));
      }
    });

    xhr.addEventListener("error", () => reject(new Error("Network error during upload.")));
    xhr.addEventListener("abort", () => reject(new Error("Upload cancelled.")));

    xhr.open("POST", `${BASE_URL}/documents`);
    xhr.send(formData);
  });
}

/**
 * Check that the backend is reachable.
 * @returns {Promise<{status: string}>}
 */
export async function getHealth() {
  const res = await fetch(`${BASE_URL}/health`);
  return res.json();
}

/**
 * Extract text from a previously uploaded PDF.
 * 
 * @param {string} documentId - The UUID of the uploaded document.
 * @returns {Promise<Object>} The extraction response containing pages and full_text.
 */
export async function extractDocument(documentId) {
  const res = await fetch(`${BASE_URL}/documents/${documentId}/extract`, {
    method: "POST"
  });
  if (!res.ok) {
    let message = "Extraction failed.";
    try {
      const data = await res.json();
      message = data.detail || message;
    } catch (_) {}
    throw new Error(message);
  }
  return res.json();
}

/**
 * Trigger LLM Analysis pipeline for an extracted document.
 * 
 * @param {string} documentId - The UUID of the uploaded document.
 * @returns {Promise<Object>} The DocumentAnalysisResponse structure.
 */
export async function analyzeDocument(documentId) {
  // We use an extended timeout signal here because local LLM generation takes a while.
  const controller = new AbortController();
  // 5 minute timeout (just a safeguard)
  const timeoutId = setTimeout(() => controller.abort(), 300000);
  
  try {
    const res = await fetch(`${BASE_URL}/documents/${documentId}/analyze`, {
      method: "POST",
      signal: controller.signal
    });
    
    if (!res.ok) {
      let message = "Analysis failed.";
      try {
        const data = await res.json();
        message = data.detail || message;
      } catch (_) {}
      throw new Error(message);
    }
    return await res.json();
  } finally {
    clearTimeout(timeoutId);
  }
}

/**
 * Translates the generated analysis into the target language.
 *
 * @param {Object} analysisData - The original JSON analysis response.
 * @param {string} targetLanguage - Language code/name (e.g., 'Hindi', 'Tamil').
 * @returns {Promise<Object>} The translated DocumentAnalysisResponse structure.
 */
export async function translateAnalysis(analysisData, targetLanguage) {
  const response = await fetch(`${BASE_URL}/translation/translate`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      analysis: analysisData,
      target_language: targetLanguage
    }),
  });

  if (!response.ok) {
    throw new Error(`Failed to translate document to ${targetLanguage}`);
  }

  return response.json();
}

export async function askAssistant(documentId, mode, query = "", language = "English") {
  const response = await fetch(`${BASE_URL}/assistant/chat`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      document_id: documentId,
      mode: mode,
      query: query,
      language: language
    }),
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => null);
    throw new Error(errorData?.detail || `Failed to process assistant request in mode: ${mode}`);
  }

  return response.json();
}

/**
 * Ask the AI legal assistant a standalone question in any language.
 *
 * @param {string} query - The user's problem or question.
 * @param {string} language - Target language or "Auto" to reply in the same language.
 * @returns {Promise<{answer: string, language: string, sources: Array}>}
 */
export async function askGeneralQuestion(query, language = "Auto", history = []) {
  const response = await fetch(`${BASE_URL}/assistant/ask-general`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ query, language, history }),
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => null);
    throw new Error(errorData?.detail || 'Failed to get an answer from the AI assistant.');
  }

  return response.json();
}

export const generateQuiz = async (documentId, language = "English") => {
  const response = await fetch(`${BASE_URL}/quiz/generate`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ document_id: documentId, language })
  });
  if (!response.ok) {
    throw new Error('Failed to generate understanding check');
  }
  return response.json();
};

export const evaluateQuiz = async (documentId, answers) => {
  const response = await fetch(`${BASE_URL}/quiz/evaluate`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ document_id: documentId, answers })
  });
  if (!response.ok) {
    throw new Error('Failed to evaluate understanding check');
  }
  return response.json();
};

export const transcribeAudio = async (audioBlob) => {
  const formData = new FormData();
  formData.append('audio', audioBlob, 'recording.wav');

  const response = await fetch(`${BASE_URL}/voice/transcribe`, {
    method: 'POST',
    body: formData,
  });

  if (!response.ok) {
    throw new Error('Failed to transcribe audio');
  }

  return response.json();
};

export const synthesizeAudio = async (text, language) => {
  const response = await fetch(`${BASE_URL}/voice/synthesize`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ text, language }),
  });

  if (!response.ok) {
    throw new Error('Failed to synthesize audio');
  }

  return response.blob();
};

export const generateLawyerQuestions = async (documentId, language = "English") => {
  const response = await fetch(`${BASE_URL}/lawyer-questions/generate`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ document_id: documentId, language })
  });
  
  if (!response.ok) {
    throw new Error('Failed to generate lawyer questions');
  }
  
  return response.json();
};

/**
 * Fetch the latest saved Legal RAG benchmark report.
 */
export async function getLatestBenchmark() {
  const response = await fetch(`${BASE_URL}/benchmark/latest`);
  if (!response.ok) {
    throw new Error('Failed to load benchmark report');
  }
  return response.json();
}

/**
 * Run the Legal RAG benchmark comparing baseline vs iterative retrieval correction.
 */
export async function runBenchmark(backend = "chroma", topK = 3) {
  const params = new URLSearchParams({ backend, top_k: String(topK) });
  const response = await fetch(`${BASE_URL}/benchmark/run?${params.toString()}`, {
    method: 'POST',
  });
  if (!response.ok) {
    const errorData = await response.json().catch(() => null);
    throw new Error(errorData?.detail || 'Failed to run benchmark');
  }
  return response.json();
}
