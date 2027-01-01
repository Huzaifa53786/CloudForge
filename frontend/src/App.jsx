import { useEffect, useRef, useState } from "react";
import {
  BookOpen,
  CheckCircle2,
  ChevronDown,
  Cloud,
  CloudUpload,
  FileText,
  GraduationCap,
  Library,
  Menu,
  MessageSquare,
  MessageSquareText,
  Paperclip,
  RefreshCw,
  Search,
  Send,
  Settings,
  X,
} from "lucide-react";

import ChatWorkspace from "./components/ChatWorkspace.jsx";
import StudyTools from "./components/StudyTools.jsx";
import "./App.css";

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000"
).replace(/\/$/, "");

const ALLOWED_EXTENSIONS = ["pdf", "docx", "txt"];
const MAX_FILE_SIZE = 15 * 1024 * 1024;

const NAV_ITEMS = [
  { label: "Overview", icon: BookOpen },
  { label: "My Documents", icon: Library },
  { label: "Study Workspace", icon: MessageSquareText },
  { label: "Study Tools", icon: GraduationCap },
];

function formatFileSize(bytes = 0) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function getApiError(payload) {
  const detail = payload?.detail;
  if (typeof detail === "string") return detail;
  if (detail && typeof detail === "object") {
    return detail.message || "The document may have been stored, but indexing failed.";
  }
  return payload?.message || "The request failed.";
}

function getFileExtension(filename = "") {
  return filename.split(".").pop().toLowerCase();
}

function AzureMark() {
  return (
    <svg className="azure-mark" viewBox="0 0 36 32" aria-hidden="true">
      <path d="M14.3 2.3h10.1L11.7 29.7H1.6L14.3 2.3Z" fill="#1473E6" />
      <path d="M23.3 2.3 34.4 29.7H13.1l5.2-8.7h5.2l-5.7-13.1 5.5-5.6Z" fill="#2463D8" />
    </svg>
  );
}

function CloudBrand() {
  return (
    <svg className="brand-cloud" viewBox="0 0 42 34" aria-hidden="true">
      <path fill="#1475ed" d="M11 27.5a9.5 9.5 0 0 1-1.4-18.9A13.2 13.2 0 0 1 33 13a7.5 7.5 0 0 1-1 14.5Z" />
      <path fill="#3897ff" d="M9.6 8.6a13.2 13.2 0 0 1 23.1 4.2c-5.2-.7-9.8 1.4-13.5 5.3-2.5-5.4-5.5-8.1-9.6-9.5Z" />
      <path fill="#1263d5" d="M11 27.5a9.5 9.5 0 0 1-1.4-18.9c4.5 1.7 7.4 4.9 9.6 9.5l-5.1 9.4Z" />
    </svg>
  );
}

function App() {
  const [activeSection, setActiveSection] = useState("Overview");
  const [documents, setDocuments] = useState([]);
  const [searchTerm, setSearchTerm] = useState("");
  const [notice, setNotice] = useState("");
  const [isDragging, setIsDragging] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [isLoadingDocuments, setIsLoadingDocuments] = useState(true);
  const [isMenuOpen, setIsMenuOpen] = useState(false);
  const [isProfileOpen, setIsProfileOpen] = useState(false);
  const [draftQuestion, setDraftQuestion] = useState("");
  const [pendingQuestion, setPendingQuestion] = useState(null);
  const pendingQuestionIdRef = useRef(0);

  const inputRef = useRef(null);
  const profileRef = useRef(null);

  async function loadDocuments({ silent = false } = {}) {
    try {
      const response = await fetch(`${API_BASE_URL}/documents`);
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(getApiError(payload));

      const loadedDocuments = (
        Array.isArray(payload.documents) ? payload.documents : []
      ).map((doc) => {
        const name = doc.filename || "Unknown document";
        return {
          id: doc.document_id,
          documentId: doc.document_id,
          name,
          extension: getFileExtension(name),
          size: doc.size_bytes || 0,
          uploadedAt: doc.last_modified
            ? new Date(doc.last_modified).toLocaleDateString()
            : "Recently uploaded",
        };
      });

      setDocuments(loadedDocuments);
      return true;
    } catch (error) {
      console.error("Document loading error:", error);
      if (!silent) setNotice(`Unable to load documents: ${error.message}`);
      return false;
    } finally {
      setIsLoadingDocuments(false);
    }
  }

  useEffect(() => {
    void loadDocuments();
  }, []);

  useEffect(() => {
    function handleKeyDown(event) {
      if (event.key === "Escape") {
        setIsMenuOpen(false);
        setIsProfileOpen(false);
      }
    }

    function handlePointerDown(event) {
      if (profileRef.current && !profileRef.current.contains(event.target)) {
        setIsProfileOpen(false);
      }
    }

    document.addEventListener("keydown", handleKeyDown);
    document.addEventListener("pointerdown", handlePointerDown);
    return () => {
      document.removeEventListener("keydown", handleKeyDown);
      document.removeEventListener("pointerdown", handlePointerDown);
    };
  }, []);

  async function handleFiles(fileList) {
    if (isUploading) return;

    const files = Array.from(fileList || []);
    if (files.length === 0) return;

    const validFiles = [];
    const rejectedFiles = [];

    for (const file of files) {
      const extension = getFileExtension(file.name);
      if (!ALLOWED_EXTENSIONS.includes(extension)) {
        rejectedFiles.push(`${file.name}: unsupported format`);
      } else if (file.size > MAX_FILE_SIZE) {
        rejectedFiles.push(`${file.name}: exceeds 15 MB`);
      } else if (file.size === 0) {
        rejectedFiles.push(`${file.name}: file is empty`);
      } else {
        validFiles.push(file);
      }
    }

    if (validFiles.length === 0) {
      setNotice(rejectedFiles.join("; ") || "No valid files selected.");
      if (inputRef.current) inputRef.current.value = "";
      return;
    }

    setIsUploading(true);
    setNotice(`Uploading ${validFiles.length} document(s)...`);

    let uploadedCount = 0;
    const failedFiles = [];

    try {
      for (const file of validFiles) {
        try {
          const formData = new FormData();
          formData.append("file", file, file.name);

          const response = await fetch(`${API_BASE_URL}/documents/upload`, {
            method: "POST",
            body: formData,
          });
          const payload = await response.json().catch(() => ({}));
          if (!response.ok) throw new Error(getApiError(payload));

          uploadedCount += 1;
          console.info(`CloudForge uploaded successfully: ${file.name}`, payload);
        } catch (error) {
          console.error(`Upload failed for ${file.name}:`, error);
          failedFiles.push(`${file.name}: ${error.message}`);
        }
      }

      const refreshed = await loadDocuments({ silent: true });
      const messages = [];

      if (uploadedCount > 0) {
        messages.push(`${uploadedCount} document(s) uploaded, extracted and indexed successfully.`);
      }
      if (failedFiles.length > 0) messages.push(`Upload failures: ${failedFiles.join("; ")}`);
      if (rejectedFiles.length > 0) messages.push(`Rejected files: ${rejectedFiles.join("; ")}`);
      if (!refreshed && uploadedCount > 0) {
        messages.push("The documents were uploaded, but the library could not be refreshed.");
      }

      setNotice(messages.join(" ") || "Upload process completed.");
    } catch (error) {
      console.error("CloudForge upload error:", error);
      setNotice(`Upload failed: ${error.message}`);
    } finally {
      setIsUploading(false);
      if (inputRef.current) inputRef.current.value = "";
    }
  }

  function openFilePicker() {
    if (!isUploading) inputRef.current?.click();
  }

  function navigateTo(label) {
    setActiveSection(label);
    setNotice("");
    setIsMenuOpen(false);
    setIsProfileOpen(false);
  }

  function handleHeroSubmit(event) {
    event.preventDefault();
    const question = draftQuestion.trim();
    if (!question) return;

    if (documents.length === 0) {
      setNotice("Upload a document before asking a document-grounded question.");
      return;
    }

    setPendingQuestion({ id: ++pendingQuestionIdRef.current, question });
    setDraftQuestion("");
    setActiveSection("Study Workspace");
    setNotice("");
  }

  const filteredDocuments = documents.filter((doc) =>
    doc.name.toLowerCase().includes(searchTerm.toLowerCase())
  );

  return (
    <div className="cloudforge-app">
      <input
        ref={inputRef}
        className="visually-hidden-file-input"
        type="file"
        accept=".pdf,.docx,.txt"
        multiple
        disabled={isUploading}
        onChange={(event) => void handleFiles(event.target.files)}
        tabIndex={-1}
        aria-hidden="true"
      />

      <header className={`site-topbar ${activeSection === "Overview" ? "site-topbar-glass" : ""}`}>
        <div className="topbar-leading">
          <button
            className="menu-trigger"
            type="button"
            aria-label="Open navigation menu"
            aria-expanded={isMenuOpen}
            onClick={() => setIsMenuOpen(true)}
          >
            <Menu size={27} strokeWidth={1.8} />
          </button>

          <span className="topbar-separator" />

          <button className="brand-lockup" type="button" onClick={() => navigateTo("Overview")}>
            <CloudBrand />
            <span>Cloud Forge</span>
          </button>
        </div>

        <div className="profile-menu-anchor" ref={profileRef}>
          <button
            className="profile-trigger"
            type="button"
            aria-label="Open profile menu"
            aria-expanded={isProfileOpen}
            onClick={() => setIsProfileOpen((open) => !open)}
          >
            <span className="profile-initials">IR</span>
            <ChevronDown size={19} strokeWidth={1.8} />
          </button>

          {isProfileOpen && (
            <div className="profile-popover">
              <div className="profile-popover-heading">
                <span className="profile-initials">IR</span>
                <div>
                  <strong>Student Account</strong>
                  <span>Personal workspace</span>
                </div>
              </div>
              <button type="button" onClick={() => { setIsProfileOpen(false); setNotice("Settings will be configured in a later stage."); }}>
                <Settings size={16} />
                Settings
              </button>
            </div>
          )}
        </div>
      </header>

      {isMenuOpen && (
        <>
          <button
            className="drawer-backdrop"
            type="button"
            aria-label="Close navigation menu"
            onClick={() => setIsMenuOpen(false)}
          />
          <aside className="navigation-drawer" aria-label="Main navigation">
            <div className="drawer-heading">
              <div className="drawer-brand">
                <Cloud size={30} strokeWidth={2.8} />
                <strong>Cloud Forge</strong>
              </div>
              <button type="button" className="drawer-close" aria-label="Close menu" onClick={() => setIsMenuOpen(false)}>
                <X size={20} />
              </button>
            </div>

            <div className="drawer-workspace">
              <span className="drawer-workspace-icon">C</span>
              <div>
                <small>WORKSPACE</small>
                <strong>My Learning Space</strong>
              </div>
            </div>

            <span className="drawer-section-label">MENU</span>
            <nav className="drawer-navigation">
              {NAV_ITEMS.map(({ label, icon: Icon }) => (
                <button
                  type="button"
                  key={label}
                  className={`drawer-nav-item ${activeSection === label ? "is-active" : ""}`}
                  onClick={() => navigateTo(label)}
                >
                  <Icon size={19} strokeWidth={1.9} />
                  <span>{label}</span>
                </button>
              ))}
            </nav>

            <div className="drawer-bottom">
              <button type="button" className="drawer-nav-item" onClick={() => { setNotice("Settings will be configured in a later stage."); setIsMenuOpen(false); }}>
                <Settings size={19} />
                <span>Settings</span>
              </button>
              <div className="drawer-account">
                <span className="profile-initials">IR</span>
                <div>
                  <strong>Student Account</strong>
                  <small>Personal workspace</small>
                </div>
              </div>
            </div>
          </aside>
        </>
      )}

      {activeSection === "Overview" && (
        <main className="landing-stage">
          <div className="landing-azure-watermark" aria-hidden="true">
            <AzureMark />
          </div>
          <section className="landing-copy" aria-labelledby="landing-title">
            <div className="azure-badge">
              <AzureMark />
              <span>Powered by Microsoft Azure</span>
            </div>

            <h1 id="landing-title">
              <span>Welcome to</span>
              <strong>Cloud Forge</strong>
            </h1>

            <p className="landing-subtitle">Your intelligent document learning companion.</p>

            <p className="landing-supporting">
              <span aria-hidden="true" />
              Upload, learn, and explore — powered by the cloud.
            </p>
          </section>

          <form className="hero-composer-shell" onSubmit={handleHeroSubmit}>
            <button
              className="composer-upload"
              type="button"
              onClick={openFilePicker}
              disabled={isUploading}
            >
              <CloudUpload size={34} strokeWidth={1.75} />
              <span className="composer-upload-copy">
                <strong>{isUploading ? "Uploading..." : "Upload Document"}</strong>
                <small>PDF, DOCX, TXT, etc.</small>
              </span>
            </button>

            <span className="composer-divider" />

            <MessageSquare className="composer-message-icon" size={31} strokeWidth={1.75} />

            <input
              className="hero-question-input"
              type="text"
              value={draftQuestion}
              onChange={(event) => setDraftQuestion(event.target.value)}
              placeholder="Ask anything about your document..."
              aria-label="Ask anything about your document"
            />

            <button
              className="composer-attach"
              type="button"
              aria-label="Attach a document"
              title="Attach a document"
              onClick={openFilePicker}
              disabled={isUploading}
            >
              <Paperclip size={23} strokeWidth={1.8} />
            </button>

            <button
              className="composer-send"
              type="submit"
              aria-label="Send question"
              disabled={!draftQuestion.trim() || isUploading}
            >
              <Send size={24} strokeWidth={1.9} />
            </button>
          </form>

          {notice && (
            <div className="landing-notice" role="status" aria-live="polite">
              <span>{notice}</span>
              <button type="button" aria-label="Dismiss notification" onClick={() => setNotice("")}>
                <X size={16} />
              </button>
            </div>
          )}
        </main>
      )}

      {activeSection !== "Overview" && (
        <main className="workspace-page">
          <div className="workspace-page-inner">
            {notice && (
              <div className="workspace-notice" role="status" aria-live="polite">
                <CheckCircle2 size={18} />
                <span>{notice}</span>
                <button type="button" aria-label="Dismiss notification" onClick={() => setNotice("")}>
                  <X size={16} />
                </button>
              </div>
            )}

            {activeSection === "My Documents" && (
              <section className="documents-view">
                <div className="workspace-page-heading">
                  <div>
                    <span className="workspace-eyebrow">YOUR LIBRARY</span>
                    <h1>My Documents</h1>
                    <p>Documents uploaded to your CloudForge workspace.</p>
                  </div>
                  <button className="primary-action" type="button" onClick={openFilePicker} disabled={isUploading}>
                    <CloudUpload size={18} />
                    {isUploading ? "Uploading..." : "Upload document"}
                  </button>
                </div>

                <div
                  className={`document-dropzone ${isDragging ? "is-dragging" : ""}`}
                  onDragOver={(event) => { event.preventDefault(); if (!isUploading) setIsDragging(true); }}
                  onDragLeave={() => setIsDragging(false)}
                  onDrop={(event) => {
                    event.preventDefault();
                    setIsDragging(false);
                    if (!isUploading) void handleFiles(event.dataTransfer.files);
                  }}
                >
                  <CloudUpload size={31} />
                  <strong>{isUploading ? "Processing your documents..." : "Drop documents here"}</strong>
                  <span>or <button type="button" onClick={openFilePicker}>browse files</button> from your computer</span>
                  <small>PDF · DOCX · TXT · MAX 15 MB / FILE</small>
                </div>

                <div className="document-list-card">
                  <div className="document-list-toolbar">
                    <div>
                      <strong>Uploaded documents</strong>
                      <span>
                        {isLoadingDocuments ? "Loading library..." : `${documents.length} file(s)`}
                      </span>
                    </div>
                    <div className="document-toolbar-actions">
                      <label className="document-search">
                        <Search size={16} />
                        <input value={searchTerm} onChange={(event) => setSearchTerm(event.target.value)} placeholder="Search documents" />
                      </label>
                      <button type="button" className="icon-action" onClick={() => void loadDocuments()} disabled={isLoadingDocuments || isUploading} aria-label="Refresh document library">
                        <RefreshCw size={17} />
                      </button>
                    </div>
                  </div>

                  {isLoadingDocuments ? (
                    <div className="documents-empty">Loading your documents...</div>
                  ) : filteredDocuments.length === 0 ? (
                    <div className="documents-empty">
                      <FileText size={30} />
                      <strong>{documents.length === 0 ? "No documents uploaded yet" : "No matching documents"}</strong>
                      <span>{documents.length === 0 ? "Upload a document to get started." : "Try another search term."}</span>
                    </div>
                  ) : (
                    <div className="document-rows">
                      {filteredDocuments.map((doc) => (
                        <div className="document-row" key={doc.id}>
                          <span className={`document-file-type ${doc.extension}`}><FileText size={21} /></span>
                          <div className="document-row-copy">
                            <strong>{doc.name}</strong>
                            <span>{doc.extension.toUpperCase()} · {formatFileSize(doc.size)} · {doc.uploadedAt}</span>
                          </div>
                          <span className="document-storage-status">Stored in Azure</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </section>
            )}

            {activeSection === "Study Workspace" && (
              <section className="chat-view">
                <ChatWorkspace
                  documents={documents}
                  pendingQuestion={pendingQuestion}
                  onPendingQuestionHandled={() => setPendingQuestion(null)}
                />
              </section>
            )}

            {activeSection === "Study Tools" && (
              <section className="study-tools-view">
                <StudyTools documents={documents} />
              </section>
            )}
          </div>
        </main>
      )}
    </div>
  );
}

export default App;
