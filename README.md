# ☁️ CloudForge — AI-Powered Document Study Assistant

**Turn your documents into an interactive learning experience.**

CloudForge is an AI-powered document study assistant that helps students understand, explore, and revise their study materials. Upload documents, ask questions, generate structured study resources, and listen to AI-generated responses using text-to-speech.

Built with **Python, FastAPI, React, and Microsoft Azure AI services**, CloudForge combines document processing, vector search, generative AI, and speech synthesis in one application.

---

## ✨ Key Features

### 📄 Document Management
- Upload PDF, DOCX, and TXT documents.
- Extract and process document content.
- Preserve document structure and source locations.
- Store original documents and extracted content in Azure Blob Storage.

### 💬 Document-Grounded AI Chat
- Ask questions about uploaded documents.
- Retrieve relevant passages using vector search.
- Generate context-aware answers grounded in document content.
- Receive source references with AI responses.
- Support contextual follow-up questions.

### 📚 AI Study Tools

**Smart Summarizer**
- Generate short, standard, and detailed summaries.
- Organize content into overviews, detailed concepts, and key takeaways.
- Retain source references.

**Interactive Flashcards**
- Automatically generate flashcards from uploaded documents.
- Flip cards to reveal answers.
- Navigate through generated cards.
- Listen to questions and answers.

**MCQ Generator**
- Generate multiple-choice questions.
- Select answers and submit quizzes.
- Automatically calculate scores.
- Reveal correct answers and explanations.
- Listen to questions, options, and explanations.

### 🔊 Text-to-Speech (TTS)
- Convert AI-generated text into natural-sounding speech.
- Listen to chat responses and study materials.
- Play, pause, resume, and stop audio.
- Generate browser-compatible MP3 audio through Azure AI Speech.

---

## 🏗️ System Architecture

CloudForge uses a modular frontend/backend architecture.

```text
                 STUDENT
                    |
                    v
           React + Vite Frontend
                    |
             HTTP REST API
                    |
                    v
              FastAPI Backend
                    |
       +------------+-------------+
       |            |             |
       v            v             v
  Document       Retrieval     AI Generation
  Processing     Service        Service
       |            |             |
       v            v             v
  Azure Blob    Azure AI       Azure OpenAI
  Storage       Search
                                    |
                         +----------+----------+
                         |                     |
                         v                     v
                  Study Generation       Query Rewriting
                         |
                         v
                    TTS Service
                         |
                         v
                   Azure AI Speech
                         |
                         v
                    MP3 Audio
                         |
                         v
                  Browser Playback
```

### Document Processing Workflow

1. The user uploads a supported document.
2. FastAPI processes and extracts its content.
3. Extracted content is divided into overlapping chunks.
4. Document metadata and extracted content are stored in Azure Blob Storage.
5. Embeddings are generated for document chunks.
6. Chunks are indexed in Azure AI Search for vector retrieval.

### Question Answering Workflow

1. The user submits a question.
2. The backend processes contextual follow-up questions when required.
3. Relevant document passages are retrieved.
4. Azure OpenAI generates a document-grounded response.
5. The answer and applicable source references are returned to the frontend.

---

## 🛠️ Technology Stack

| Category | Technologies |
|---|---|
| Frontend | React, JavaScript, Vite |
| UI Icons | Lucide React |
| Backend | Python, FastAPI |
| API | REST API, Pydantic |
| Cloud Platform | Microsoft Azure |
| Object Storage | Azure Blob Storage |
| Vector Search | Azure AI Search |
| Language Models | Azure OpenAI |
| Embeddings | text-embedding-3-small |
| Speech Synthesis | Azure AI Speech |
| Testing | Pytest |
| Version Control | Git, GitHub |

---

## 📁 Project Structure

```text
CloudForge/
│
├── backend/
│   ├── app/
│   │   ├── services/
│   │   │   ├── chunking.py
│   │   │   ├── document_content_service.py
│   │   │   ├── document_extractor.py
│   │   │   ├── document_indexing.py
│   │   │   ├── document_ingestion.py
│   │   │   ├── embedding_service.py
│   │   │   ├── generation_service.py
│   │   │   ├── query_rewriter.py
│   │   │   ├── retrieval_service.py
│   │   │   ├── search_index_service.py
│   │   │   ├── speech_service.py
│   │   │   └── study_generation_service.py
│   │   │
│   │   ├── storage/
│   │   │   └── blob_storage.py
│   │   │
│   │   └── main.py
│   │
│   ├── tests/
│   ├── requirements.txt
│   └── requirements-dev.txt
│
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── components/
│   │   │   ├── AudioButton.jsx
│   │   │   ├── ChatWorkspace.jsx
│   │   │   └── StudyTools.jsx
│   │   ├── App.jsx
│   │   ├── App.css
│   │   ├── index.css
│   │   └── main.jsx
│   │
│   ├── package.json
│   └── vite.config.js
│
├── .gitignore
└── README.md
```

---

## 🚀 Running Locally

### Prerequisites

- Python 3.13+
- Node.js and npm
- Git
- An Azure subscription
- Configured Azure Blob Storage, Azure AI Search, Azure OpenAI, and Azure AI Speech resources

### 1. Clone the repository

```bash
git clone https://github.com/Huzaifa53786/CloudForge.git

cd CloudForge
```

### 2. Backend Setup

Navigate to the backend:

```bash
cd backend
```

Create a virtual environment:

```bash
python -m venv .venv
```

Activate it on Windows:

```powershell
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Configure your Azure service credentials and deployment settings in:

```text
backend/.env
```

For Azure Speech, configure:

```env
AZURE_SPEECH_KEY=your_speech_key
AZURE_SPEECH_REGION=your_speech_region
```

Start the backend:

```bash
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Backend API:

`http://127.0.0.1:8000`

Interactive API documentation:

`http://127.0.0.1:8000/docs`

### 3. Frontend Setup

Open a separate terminal:

```bash
cd frontend
```

Install dependencies:

```bash
npm install
```

Create a `.env.local` file:

```env
VITE_API_BASE_URL=http://127.0.0.1:8000
```

Start the development server:

```bash
npm run dev
```

Frontend:

`http://localhost:5173`

---

## 🔌 Backend API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health` | Backend health check |
| POST | `/documents/upload` | Upload a document |
| GET | `/documents` | List uploaded documents |
| POST | `/chat/ask` | Ask document-grounded questions |
| POST | `/study/summary` | Generate summaries |
| POST | `/study/flashcards` | Generate flashcards |
| POST | `/study/mcqs` | Generate MCQs |
| POST | `/speech/synthesize` | Generate MP3 speech |

Interactive documentation is available through FastAPI Swagger at `/docs`.

---

## 🔐 Security

- Azure credentials are maintained on the backend.
- Environment files containing secrets are excluded from Git.
- Frontend configuration contains only non-sensitive settings.
- Document processing and AI service access are handled by backend services.
- Never commit API keys, connection strings, or passwords.

---

## 🧪 Testing

CloudForge uses Pytest for backend testing.

Run the test suite:

```bash
cd backend

python -m pytest -q
```

Run Python syntax checks where needed:

```bash
python -m py_compile app/main.py
```

Build the frontend:

```bash
cd frontend

npm run build
```

---

## ☁️ Deployment

CloudForge uses Microsoft Azure services for its AI and storage infrastructure.

Cloud deployment is currently being prepared.

The planned hosting architecture includes:
- Azure App Service for the FastAPI backend.
- Azure Static Web Apps for the React frontend.
- Existing Azure Blob Storage for document storage.
- Existing Azure AI Search for vector retrieval.
- Azure OpenAI for language generation and embeddings.
- Azure AI Speech for text-to-speech.

A production deployment URL will be added here after deployment and end-to-end verification.

---

## 🗺️ Future Improvements

- Improved document parsing and structured extraction.
- More advanced learning and revision features.
- Expanded speech controls and voice customization.
- Improved document-level analytics.
- Production deployment, monitoring, and performance optimization.

---

## 👨‍💻 Author

**Huzaifa Asghar Ali**

Computer Science Undergraduate | AI Engineering | Generative AI | Agentic AI

- GitHub: [@Huzaifa53786](https://github.com/Huzaifa53786)
- Project Repository: [CloudForge](https://github.com/Huzaifa53786/CloudForge)

---

## 📄 License

Add a license before redistributing or using this project under an open-source license.

---

**CloudForge — Learn smarter. Understand deeper. Study better.**
