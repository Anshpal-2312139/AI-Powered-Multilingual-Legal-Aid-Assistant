/**
 * Client-side file validation — mirrors the backend rules so the user
 * gets immediate feedback before the network round-trip.
 */

const ALLOWED_EXTENSIONS = [".pdf"];
const MAX_SIZE_BYTES = 10 * 1024 * 1024; // 10 MB

/**
 * @param {File} file
 * @returns {string|null} error message, or null if valid
 */
export function validateFile(file) {
  if (!file) return "No file selected.";

  // Extension check
  const ext = "." + file.name.split(".").pop().toLowerCase();
  if (!ALLOWED_EXTENSIONS.includes(ext)) {
    return `Unsupported file type "${ext}". Please upload a PDF file.`;
  }

  // Size check
  if (file.size === 0) {
    return "The selected file is empty.";
  }
  if (file.size > MAX_SIZE_BYTES) {
    return `File is too large (${(file.size / (1024 * 1024)).toFixed(1)} MB). Maximum allowed size is 10 MB.`;
  }

  return null;
}

/** Human-readable file size */
export function formatBytes(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}
