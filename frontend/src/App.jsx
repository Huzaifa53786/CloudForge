
import { useEffect, useRef, useState } from "react";

import {
  ArrowRight,
  ArrowUpRight,
  BrainCircuit,
  CheckCircle2,
  ChevronDown,
  CircleHelp,
  FileText,
  FolderOpen,
  GraduationCap,
  Headphones,
  LayoutDashboard,
  Library,
  MessageSquareText,
  Plus,
  Search,
  Settings,
  ShieldCheck,
  Sparkles,
  UploadCloud,
  X,
  Zap,
} from "lucide-react";

import ChatWorkspace from "./components/ChatWorkspace.jsx";
import StudyTools from "./components/StudyTools.jsx";

import "./App.css";

// ==================================================
// CONFIGURATION
// ==================================================

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000"
).replace(/\/$/, "");

const allowedExtensions = ["pdf", "docx", "txt"];
const maxFileSize = 15 * 1024 * 1024;


// ==================================================
// NAVIGATION
// ==================================================

const navItems = [
  { label: "Overview", icon: LayoutDashboard },
  { label: "My Documents", icon: Library },
  { label: "Study Workspace", icon: MessageSquareText },
  { label: "Study Tools", icon: GraduationCap },
];


// ==================================================
// HELPER FUNCTIONS
// ==================================================

function formatFileSize(bytes) {
  if (bytes < 1024) return `${bytes} B`;

  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`;
  }

  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}


function getApiError(payload) {
  const detail = payload?.detail;

  if (typeof detail === "string") {
    return detail;
  }

  if (detail && typeof detail === "object") {
    return (
      detail.message ||
      "The document may have been stored, but indexing failed."
    );
  }

  return payload?.message || "The request failed.";
}


function getFileExtension(filename) {
  return filename.split(".").pop().toLowerCase();
}


// ==================================================
// MAIN APPLICATION
// ==================================================

function App() {

  // ==================================================
  // STATE MANAGEMENT
  // ==================================================

  const [activeSection, setActiveSection] = useState("Overview");

  const [documents, setDocuments] = useState([]);

  const [searchTerm, setSearchTerm] = useState("");

  const [notice, setNotice] = useState("");

  const [isDragging, setIsDragging] = useState(false);

  const [isUploading, setIsUploading] = useState(false);

  const [isLoadingDocuments, setIsLoadingDocuments] = useState(true);


  // ==================================================
  // REFERENCES
  // ==================================================

  const inputRef = useRef(null);

  const documentsRef = useRef(null);

  const chatRef = useRef(null);

  const studyToolsRef = useRef(null);


  // ==================================================
  // LOAD DOCUMENTS FROM AZURE
  // ==================================================

  async function loadDocuments({ silent = false } = {}) {

    try {

      const response = await fetch(
        `${API_BASE_URL}/documents`
      );

      const payload = await response.json().catch(() => ({}));

      if (!response.ok) {
        throw new Error(getApiError(payload));
      }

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

      if (!silent) {
        setNotice(
          `Unable to load documents: ${error.message}`
        );
      }

      return false;

    } finally {

      setIsLoadingDocuments(false);

    }
  }


  // ==================================================
  // INITIAL DOCUMENT LOADING
  // ==================================================

  useEffect(() => {
    void loadDocuments();
  }, []);


  // ==================================================
  // DOCUMENT UPLOAD
  // ==================================================

  async function handleFiles(fileList) {

    if (isUploading) return;

    const files = Array.from(fileList || []);

    if (files.length === 0) return;

    const validFiles = [];

    const rejectedFiles = [];

    // Browser-side validation.
    for (const file of files) {

      const extension = getFileExtension(file.name);

      if (!allowedExtensions.includes(extension)) {
        rejectedFiles.push(
          `${file.name}: unsupported format`
        );
        continue;
      }

      if (file.size > maxFileSize) {
        rejectedFiles.push(
          `${file.name}: exceeds 15 MB`
        );
        continue;
      }

      if (file.size === 0) {
        rejectedFiles.push(
          `${file.name}: file is empty`
        );
        continue;
      }

      validFiles.push(file);
    }

    if (validFiles.length === 0) {

      setNotice(
        rejectedFiles.join("; ") || "No valid files selected."
      );

      if (inputRef.current) {
        inputRef.current.value = "";
      }

      return;
    }

    setIsUploading(true);

    setNotice(
      `Uploading ${validFiles.length} document(s)...`
    );

    let uploadedCount = 0;

    const failedFiles = [];

    try {

      // Upload sequentially to control backend workload.
      for (const file of validFiles) {

        try {

          const formData = new FormData();

          formData.append("file", file, file.name);

          const response = await fetch(
            `${API_BASE_URL}/documents/upload`,
            {
              method: "POST",
              body: formData,
            }
          );

          const payload = await response.json().catch(() => ({}));

          if (!response.ok) {
            throw new Error(getApiError(payload));
          }

          uploadedCount += 1;

          console.info(
            `CloudForge uploaded successfully: ${file.name}`,
            payload
          );

        } catch (error) {

          console.error(
            `Upload failed for ${file.name}:`,
            error
          );

          failedFiles.push(
            `${file.name}: ${error.message}`
          );

        }
      }

      // Refresh the library from Azure.
      const refreshed = await loadDocuments({
        silent: true,
      });

      // Prepare notifications.
      const messages = [];

      if (uploadedCount > 0) {
        messages.push(
          `${uploadedCount} document(s) uploaded, extracted and indexed successfully.`
        );
      }

      if (failedFiles.length > 0) {
        messages.push(
          `Upload failures: ${failedFiles.join("; ")}`
        );
      }

      if (rejectedFiles.length > 0) {
        messages.push(
          `Rejected files: ${rejectedFiles.join("; ")}`
        );
      }

      if (!refreshed && uploadedCount > 0) {
        messages.push(
          "The documents were uploaded, but the library could not be refreshed."
        );
      }

      setNotice(
        messages.join(" ") || "Upload process completed."
      );

    } catch (error) {

      console.error("CloudForge upload error:", error);

      setNotice(
        `Upload failed: ${error.message}`
      );

    } finally {

      setIsUploading(false);

      if (inputRef.current) {
        inputRef.current.value = "";
      }

    }
  }


  // ==================================================
  // NAVIGATION
  // ==================================================

  function handleNavigation(label) {

    setActiveSection(label);

    setNotice("");

    if (label === "My Documents") {

      documentsRef.current?.scrollIntoView({
        behavior: "smooth",
        block: "start",
      });

    } else if (label === "Study Workspace") {

      chatRef.current?.scrollIntoView({
        behavior: "smooth",
        block: "start",
      });

    } else if (label === "Study Tools") {

      studyToolsRef.current?.scrollIntoView({
        behavior: "smooth",
        block: "start",
      });

    }
  }


  // ==================================================
  // DOCUMENT SEARCH
  // ==================================================

  const filteredDocuments = documents.filter((doc) =>
    doc.name.toLowerCase().includes(searchTerm.toLowerCase())
  );


  // ==================================================
  // RENDER APPLICATION
  // ==================================================

  return (

    <div className="app-shell">

      {/* =========================================
          LEFT SIDEBAR
      ========================================= */}

      <aside className="sidebar">

        <div className="brand">

          <div className="brand-icon">
            <Sparkles size={21} />
          </div>

          <span className="brand-name">
            Cloud<span>Forge</span>
          </span>

          <span className="brand-version">AI</span>

        </div>

        <div className="workspace-selector">

          <div className="workspace-avatar">C</div>

          <div className="workspace-info">

            <span className="workspace-caption">
              WORKSPACE
            </span>

            <strong>My Learning Space</strong>

          </div>

          <ChevronDown size={16} />

        </div>

        <div className="sidebar-label">
          MENU
        </div>

        <nav className="sidebar-nav">

          {navItems.map(({ label, icon: Icon }) => (

            <button
              key={label}
              className={`nav-item ${
                activeSection === label ? "active" : ""
              }`}
              onClick={() => handleNavigation(label)}
              aria-current={
                activeSection === label ? "page" : undefined
              }
            >

              <Icon size={19} strokeWidth={1.8} />

              <span>{label}</span>

              {label === "Study Tools" && (
                <span className="nav-new">NEW</span>
              )}

            </button>

          ))}

        </nav>

        <div className="sidebar-label secondary-label">
          PREFERENCES
        </div>

        <button
          className="nav-item"
          onClick={() =>
            setNotice(
              "Settings will be configured in a later stage."
            )
          }
        >

          <Settings size={19} strokeWidth={1.8} />

          <span>Settings</span>

        </button>

        <div className="sidebar-spacer" />

        <div className="sidebar-help">

          <div className="help-icon">
            <CircleHelp size={20} />
          </div>

          <div>
            <strong>Need help?</strong>
            <p>Your learning journey starts here.</p>
          </div>

        </div>

        <div className="profile">

          <div className="profile-avatar">
            H
          </div>

          <div className="profile-info">
            <strong>Student Account</strong>
            <span>Personal workspace</span>
          </div>

          <Settings size={17} />

        </div>

      </aside>


      {/* =========================================
          MAIN CONTENT
      ========================================= */}

      <main className="main-area">

        {/* TOPBAR */}

        <header className="topbar">

          <div className="breadcrumb">
            Workspace <span>/</span>{" "}
            <strong>{activeSection}</strong>
          </div>

          <div className="topbar-actions">

            <label className="search-box">

              <Search size={18} />

              <input
                type="search"
                placeholder="Search documents..."
                value={searchTerm}
                onChange={(event) =>
                  setSearchTerm(event.target.value)
                }
              />

              <kbd>⌘ K</kbd>

            </label>

            <button
              className="topbar-help"
              title="Help"
              onClick={() =>
                setNotice(
                  "Help documentation will be added later."
                )
              }
            >
              <CircleHelp size={19} />
            </button>

            <div className="topbar-avatar">
              H
            </div>

          </div>

        </header>


        {/* PAGE BODY */}

        <div className="content-container">

          {/* =====================================
              PAGE INTRODUCTION
          ===================================== */}

          <section className="page-heading">

            <div>

              <div className="welcome-label">

                <span className="online-dot" />

                YOUR PERSONAL LEARNING SPACE

              </div>

              <h1>
                Good morning, Student <span>✦</span>
              </h1>

              <p>
                Your knowledge, your documents, your own AI
                study companion.
              </p>

            </div>

            <button
              className="outline-button"
              disabled={isUploading}
              onClick={() => inputRef.current?.click()}
            >

              <Plus size={17} />

              {isUploading ? "Uploading..." : "Add document"}

            </button>

          </section>


          {/* =====================================
              HERO BANNER
          ===================================== */}

          <section className="hero-banner">

            <div className="hero-content">

              <div className="hero-eyebrow">

                <Sparkles size={15} />

                LEARN SMARTER WITH CLOUDFORGE

              </div>

              <h2>
                Turn your documents
                <br />
                into <span>understanding.</span>
              </h2>

              <p>
                Upload your study material, ask questions,
                create study resources and listen to what matters.
              </p>

              <button
                className="hero-button"
                disabled={isUploading}
                onClick={() => inputRef.current?.click()}
              >

                <UploadCloud size={18} />

                Upload your first document

                <ArrowRight size={17} />

              </button>

            </div>

            <div className="hero-art" aria-hidden="true">

              <div className="hero-orbit orbit-one" />

              <div className="hero-orbit orbit-two" />

              <div className="art-document">

                <FileText size={45} strokeWidth={1.3} />

                <span />
                <span />
                <span />

              </div>

              <div className="art-sparkle sparkle-one">
                <Sparkles size={24} />
              </div>

              <div className="art-sparkle sparkle-two">
                <BrainCircuit size={30} />
              </div>

              <div className="art-tag">
                AI POWERED LEARNING
              </div>

            </div>

          </section>


          {/* =====================================
              STATUS NOTICE
          ===================================== */}

          {notice && (

            <div
              className="notice"
              role="status"
              aria-live="polite"
            >

              <CheckCircle2 size={18} />

              <span>{notice}</span>

              <button
                onClick={() => setNotice("")}
                title="Dismiss"
                aria-label="Dismiss notification"
              >
                <X size={16} />
              </button>

            </div>

          )}


          {/* =====================================
              FEATURE CARDS
          ===================================== */}

          <section className="feature-section">

            <div className="section-heading">

              <div>
                <h3>Explore your workspace</h3>
                <p>Everything you need to study effectively.</p>
              </div>

              <span className="section-note">
                YOUR STUDY TOOLS
              </span>

            </div>

            <div className="feature-grid">

              {/* CHAT FEATURE */}

              <button
                className="feature-card"
                onClick={() =>
                  handleNavigation("Study Workspace")
                }
              >

                <div className="feature-icon purple">
                  <MessageSquareText size={21} />
                </div>

                <div>
                  <h4>Ask your documents</h4>
                  <p>
                    Get answers grounded in your study material.
                  </p>
                </div>

                <ArrowUpRight
                  className="feature-arrow"
                  size={18}
                />

              </button>


              {/* STUDY TOOLS FEATURE */}

              <button
                className="feature-card"
                onClick={() =>
                  handleNavigation("Study Tools")
                }
              >

                <div className="feature-icon green">
                  <BrainCircuit size={22} />
                </div>

                <div>
                  <h4>Study materials</h4>
                  <p>
                    Create summaries, flashcards and practice questions.
                  </p>
                </div>

                <ArrowUpRight
                  className="feature-arrow"
                  size={18}
                />

              </button>


              {/* AUDIO FEATURE */}

              <button
                className="feature-card"
                onClick={() =>
                  setNotice(
                    "Text-to-speech will be implemented in a later stage."
                  )
                }
              >

                <div className="feature-icon orange">
                  <Headphones size={21} />
                </div>

                <div>
                  <h4>Listen and learn</h4>
                  <p>
                    Listen to answers and study notes instead of reading.
                  </p>
                </div>

                <ArrowUpRight
                  className="feature-arrow"
                  size={18}
                />

              </button>

            </div>

          </section>


          {/* =====================================
              DOCUMENTS AND UPLOAD
          ===================================== */}

          <div className="dashboard-grid">

            <section
              className="documents-section"
              ref={documentsRef}
            >

              <div className="section-heading">

                <div>

                  <h3>Your documents</h3>

                  <p>

                    {isLoadingDocuments
                      ? "Loading your document library..."
                      : documents.length === 0
                        ? "Your study library starts here."
                        : `${documents.length} document(s) stored in Azure.`}

                  </p>

                </div>

                <button
                  className="text-button"
                  onClick={() => void loadDocuments()}
                  disabled={isLoadingDocuments || isUploading}
                >

                  Refresh library

                  <ArrowRight size={15} />

                </button>

              </div>


              {/* UPLOAD AREA */}

              <div
                className={`upload-area ${
                  isDragging ? "dragging" : ""
                }`}

                onDragOver={(event) => {

                  event.preventDefault();

                  if (!isUploading) {
                    setIsDragging(true);
                  }

                }}

                onDragLeave={() => setIsDragging(false)}

                onDrop={(event) => {

                  event.preventDefault();

                  setIsDragging(false);

                  if (!isUploading) {
                    void handleFiles(event.dataTransfer.files);
                  }

                }}
              >

                <input
                  ref={inputRef}
                  type="file"
                  accept=".pdf,.docx,.txt"
                  multiple
                  hidden
                  disabled={isUploading}
                  onChange={(event) =>
                    void handleFiles(event.target.files)
                  }
                />

                <div className="upload-icon">
                  <UploadCloud size={25} />
                </div>

                <h4>

                  {isUploading
                    ? "Processing your documents..."
                    : "Drop your documents here"}

                </h4>

                <p>

                  {isUploading ? (

                    "Uploading, extracting and indexing through CloudForge."

                  ) : (

                    <>
                      or{" "}

                      <button
                        className="browse-link"
                        onClick={() =>
                          inputRef.current?.click()
                        }
                      >
                        browse files
                      </button>

                      {" "}from your computer
                    </>

                  )}

                </p>

                <div className="file-support">

                  <span>PDF</span>
                  <span>DOCX</span>
                  <span>TXT</span>
                  <span>MAX 15 MB / FILE</span>

                </div>

              </div>


              {/* DOCUMENT LIST HEADING */}

              <div className="document-list-heading">

                <span>RECENTLY UPLOADED</span>

                <span>{documents.length} FILES</span>

              </div>


              {/* DOCUMENT LIST */}

              <div className="document-list">

                {isLoadingDocuments ? (

                  <div className="empty-documents">

                    <FolderOpen size={29} />

                    <p>Loading your documents...</p>

                    <span>
                      Connecting to CloudForge API.
                    </span>

                  </div>

                ) : filteredDocuments.length === 0 ? (

                  <div className="empty-documents">

                    <FolderOpen size={29} />

                    <p>

                      {documents.length === 0
                        ? "No documents uploaded yet."
                        : "No matching documents found."}

                    </p>

                    <span>

                      {documents.length === 0
                        ? "Upload a document to get started."
                        : "Try another search term."}

                    </span>

                  </div>

                ) : (

                  filteredDocuments.map((doc) => (

                    <div
                      className="document-row"
                      key={doc.id}
                    >

                      <div
                        className={`document-file-icon ${doc.extension}`}
                      >
                        <FileText size={21} />
                      </div>

                      <div className="document-details">

                        <strong>{doc.name}</strong>

                        <span>
                          {doc.extension.toUpperCase()} ·{" "}
                          {formatFileSize(doc.size)} ·{" "}
                          {doc.uploadedAt}
                        </span>

                      </div>

                      <span className="local-status">
                        Stored in Azure
                      </span>

                    </div>

                  ))

                )}

              </div>

            </section>


            {/* =================================
                RIGHT INFORMATION PANEL
            ================================= */}

            <aside className="right-panel">

              <section className="progress-card">

                <div className="progress-top">

                  <div className="progress-icon">
                    <Zap size={19} />
                  </div>

                  <span>YOUR WORKSPACE</span>

                </div>

                <h3>Built for focused learning.</h3>

                <p>
                  Keep your study material organized and turn
                  it into meaningful learning resources.
                </p>

                <div className="progress-divider" />

                <div className="progress-stat">

                  <span>Uploaded documents</span>

                  <strong>{documents.length}</strong>

                </div>

                <div className="progress-stat">

                  <span>Supported formats</span>

                  <strong>03</strong>

                </div>

              </section>


              {/* HOW IT WORKS */}

              <section className="steps-card">

                <div className="section-heading compact">
                  <h3>How it works</h3>
                </div>

                <div className="step-item">

                  <div className="step-number">01</div>

                  <div>
                    <strong>Upload your material</strong>

                    <p>
                      Add PDFs, Word documents or text files.
                    </p>
                  </div>

                </div>

                <div className="step-connector" />

                <div className="step-item">

                  <div className="step-number">02</div>

                  <div>
                    <strong>Ask and explore</strong>

                    <p>
                      Find answers from your own documents.
                    </p>
                  </div>

                </div>

                <div className="step-connector" />

                <div className="step-item">

                  <div className="step-number">03</div>

                  <div>
                    <strong>Study your way</strong>

                    <p>
                      Generate resources and listen to answers.
                    </p>
                  </div>

                </div>

              </section>


              {/* PRIVACY */}

              <div className="privacy-note">

                <ShieldCheck size={18} />

                <span>
                  Documents are stored in private Azure containers.
                  This local demo has no user accounts.
                </span>

              </div>

            </aside>

          </div>


          {/* =====================================
              AI CHAT WORKSPACE
          ===================================== */}

          <section
            ref={chatRef}
            className="chat-section"
          >

            <ChatWorkspace
              documents={documents}
            />

          </section>


          {/* =====================================
              STUDY TOOLS WORKSPACE
          ===================================== */}

          <section
            ref={studyToolsRef}
            className="study-tools-section"
          >

            <StudyTools
              documents={documents}
            />

          </section>


          {/* =====================================
              FOOTER
          ===================================== */}

          <footer className="footer">

            <span>© 2027 CloudForge</span>

            <span>AI-powered document learning</span>

          </footer>

        </div>

      </main>

    </div>

  );
}

export default App;
