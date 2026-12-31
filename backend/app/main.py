
"""
CloudForge - FastAPI Backend

API responsibilities:
- Health checks
- Document uploads and ingestion
- Document listing
- Document-grounded questions
- Basic conversation history
- Document summarization
- Flashcard generation
- MCQ generation

Designed for the local single-user showcase.
"""
import os
import logging
import tempfile

from pathlib import Path
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

from app.services.speech_service import (
    AzureSpeechService,
    SpeechServiceError,
)
from pydantic import BaseModel, Field
class SpeechRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=12000)
from starlette.concurrency import run_in_threadpool

from app.services.query_rewriter import QueryRewriter

from app.services.document_extractor import (
    DocumentValidationError,
    DocumentExtractionError,
)

from app.services.document_ingestion import (
    ingest_document,
    DocumentIngestionError,
)

from app.services.document_indexing import (
    DocumentIndexingService,
)

from app.services.retrieval_service import RetrievalService
from app.services.generation_service import GenerationService

from app.services.document_content_service import (
    DocumentContentService,
    DocumentContentServiceError,
)

from app.services.study_generation_service import (
    StudyGenerationService,
    StudyGenerationServiceError,
)

from app.storage.blob_storage import BlobStorageService


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

logging.basicConfig(level=logging.INFO)

logger = logging.getLogger("cloudforge")

MAX_UPLOAD_SIZE = 15 * 1024 * 1024

SUPPORTED_EXTENSIONS = {
    ".pdf",
    ".docx",
    ".txt",
}

MAX_HISTORY_MESSAGES = 12
MAX_CONVERSATIONS = 100


# --------------------------------------------------
# APPLICATION
# --------------------------------------------------

app = FastAPI(
    title="CloudForge API",
    description=(
        "Document-grounded AI study assistant "
        "powered by Azure."
    ),
    version="1.1.0",
)



# --------------------------------------------------
# CORS
# --------------------------------------------------

local_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]

production_origins = [
    origin.strip().rstrip("/")
    for origin in os.getenv("CORS_ALLOWED_ORIGINS", "").split(",")
    if origin.strip()
]

allowed_origins = list(dict.fromkeys(
    local_origins + production_origins
))

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

# --------------------------------------------------
# IN-MEMORY CONVERSATION STORE
# --------------------------------------------------

# Suitable for the local demonstration.
# Conversation history disappears when the backend restarts.

conversations: dict[str, list[dict[str, str]]] = {}


# --------------------------------------------------
# REQUEST MODELS
# --------------------------------------------------

class AskRequest(BaseModel):

    question: str = Field(
        min_length=1,
        max_length=4000,
    )

    document_id: str | None = Field(
        default=None,
        min_length=1,
        max_length=100,
    )

    conversation_id: str | None = Field(
        default=None,
        min_length=1,
        max_length=100,
    )

    answer_length: Literal[
        "short",
        "standard",
        "detailed",
    ] = "standard"


# --------------------------------------------------
# STUDY TOOL REQUEST MODELS
# --------------------------------------------------

class StudyDocumentRequest(BaseModel):
    """
    Common document selection model.

    Document IDs must use the format generated
    by CloudForge ingestion.
    """

    document_id: str = Field(
        min_length=1,
        max_length=128,
        pattern=r"^[A-Za-z0-9_-]{1,128}$",
    )


class SummaryRequest(StudyDocumentRequest):

    summary_length: Literal[
        "short",
        "standard",
        "detailed",
    ] = "standard"


class FlashcardRequest(StudyDocumentRequest):

    count: int = Field(
        default=10,
        ge=1,
        le=30,
    )


class MCQRequest(StudyDocumentRequest):

    count: int = Field(
        default=10,
        ge=1,
        le=30,
    )


# --------------------------------------------------
# INTERNAL SERVICE HELPERS
# --------------------------------------------------

def index_uploaded_document(document_id: str):
    """Index an already-ingested document."""

    service = DocumentIndexingService()

    try:

        return service.index_document(document_id)

    finally:

        service.close()


# --------------------------------------------------
# CHAT RETRIEVAL AND GENERATION
# --------------------------------------------------

def retrieve_and_generate(
    question: str,
    document_id: str | None,
    answer_length: str,
    history: list[dict[str, str]],
):
    """
    Resolve contextual references, retrieve document evidence,
    and generate an answer using the original question.
    """

    query_rewriter = QueryRewriter()
    retrieval = RetrievalService()
    generation = GenerationService()

    try:

        # Step 1: Resolve conversational references.
        retrieval_query = query_rewriter.rewrite(
            question=question,
            conversation_history=history,
        )

        # Step 2: Retrieve using the rewritten query.
        passages = retrieval.search(
            question=retrieval_query,
            top_k=5,
            document_id=document_id,
        )

        # Step 3: Generate using the original question.
        result = generation.generate_answer(
            question=question,
            retrieved_passages=passages,
            answer_length=answer_length,
            conversation_history=history,
        )

        return passages, result, retrieval_query

    finally:

        query_rewriter.close()
        retrieval.close()
        generation.close()


# --------------------------------------------------
# STUDY GENERATION HELPER
# --------------------------------------------------

def generate_study_material(
    document_id: str,
    operation: str,
    options: dict,
) -> dict:
    """
    Load the complete selected document and generate
    the requested study material.

    Unlike ordinary chat retrieval, this loads every
    extracted chunk from Blob Storage.

    Supported operations:
    - summary
    - flashcards
    - mcqs

    This function runs inside a worker thread.
    """

    content_service = DocumentContentService()

    generation_service = None

    try:

        # Step 1: Load the complete document.
        document = content_service.load_document(
            document_id=document_id,
        )

        # Step 2: Initialize the generation engine.
        generation_service = StudyGenerationService()

        # Step 3: Generate the requested material.
        if operation == "summary":

            return generation_service.generate_summary(
                document=document,
                summary_length=options["summary_length"],
            )

        if operation == "flashcards":

            return generation_service.generate_flashcards(
                document=document,
                count=options["count"],
            )

        if operation == "mcqs":

            return generation_service.generate_mcqs(
                document=document,
                count=options["count"],
            )

        raise ValueError(
            "Unsupported study generation operation."
        )

    finally:

        # Close Azure OpenAI client.
        if generation_service is not None:
            generation_service.close()

        # Close Blob Storage client.
        content_service.close()


# --------------------------------------------------
# STUDY GENERATION ERROR HANDLING
# --------------------------------------------------

def has_cause_with_status(
    exception: Exception,
    status_code: int,
) -> bool:
    """
    Inspect chained exceptions for an Azure HTTP status code.
    """

    current = exception

    while current is not None:

        if getattr(current, "status_code", None) == status_code:
            return True

        current = current.__cause__

    return False


async def execute_study_generation(
    document_id: str,
    operation: str,
    options: dict,
):
    """
    Execute document loading and study generation
    in a worker thread.

    Keeps blocking Azure/OpenAI operations away
    from the asynchronous event loop.
    """

    try:

        result = await run_in_threadpool(
            generate_study_material,
            document_id,
            operation,
            options,
        )

        return result

    except ValueError as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except DocumentContentServiceError as exc:

        logger.exception(
            "Unable to load document %s for study generation.",
            document_id,
        )

        if has_cause_with_status(exc, 404):

            raise HTTPException(
                status_code=404,
                detail="The selected document was not found.",
            ) from exc

        if exc.__cause__ is None:

            raise HTTPException(
                status_code=422,
                detail=(
                    "The selected document has invalid or "
                    "unusable extracted content."
                ),
            ) from exc

        raise HTTPException(
            status_code=502,
            detail="Unable to load the selected document.",
        ) from exc

    except StudyGenerationServiceError as exc:

        logger.exception(
            "Study generation failed for document %s.",
            document_id,
        )

        raise HTTPException(
            status_code=502,
            detail=(
                "Study material generation failed. "
                "Please try again."
            ),
        ) from exc

    except Exception as exc:

        logger.exception(
            "Unexpected study generation error for document %s.",
            document_id,
        )

        raise HTTPException(
            status_code=500,
            detail="An unexpected study generation error occurred.",
        ) from exc


# --------------------------------------------------
# HEALTH CHECK
# --------------------------------------------------

@app.get("/")
def root():

    return {
        "service": "CloudForge",
        "message": "CloudForge API is running.",
    }


@app.get("/health")
def health():

    return {
        "status": "healthy",
        "service": "CloudForge API",
    }


# --------------------------------------------------
# DOCUMENT UPLOAD
# --------------------------------------------------

@app.post("/documents/upload", status_code=201)
async def upload_document(
    file: Annotated[UploadFile, File()],
):
    """
    Upload a document and automatically:

    1. Validate it.
    2. Extract its text.
    3. Generate chunks.
    4. Save original and extracted content.
    5. Generate embeddings.
    6. Index chunks in Azure AI Search.
    """

    filename = (
        (file.filename or "")
        .replace("\\", "/")
        .split("/")[-1]
        .strip()
    )

    if not filename or filename in {".", ".."}:

        raise HTTPException(
            status_code=400,
            detail="Invalid filename.",
        )

    extension = Path(filename).suffix.lower()

    if extension not in SUPPORTED_EXTENSIONS:

        raise HTTPException(
            status_code=400,
            detail="Only PDF, DOCX and TXT files are supported.",
        )

    try:

        with tempfile.TemporaryDirectory(
            prefix="cloudforge-"
        ) as temporary_directory:

            temporary_path = (
                Path(temporary_directory) / filename
            )

            total_size = 0

            with temporary_path.open("wb") as output:

                while True:

                    chunk = await file.read(1024 * 1024)

                    if not chunk:
                        break

                    total_size += len(chunk)

                    if total_size > MAX_UPLOAD_SIZE:

                        raise HTTPException(
                            status_code=413,
                            detail="Maximum upload size is 15 MB.",
                        )

                    output.write(chunk)

            if total_size == 0:

                raise HTTPException(
                    status_code=400,
                    detail="The uploaded file is empty.",
                )

            # Step 1: Extract, chunk and upload.
            try:

                ingestion_result = await run_in_threadpool(
                    ingest_document,
                    temporary_path,
                )

            except DocumentValidationError as exc:

                raise HTTPException(
                    status_code=400,
                    detail=str(exc),
                ) from exc

            except DocumentExtractionError as exc:

                raise HTTPException(
                    status_code=422,
                    detail=str(exc),
                ) from exc

            except DocumentIngestionError as exc:

                logger.exception(
                    "Document ingestion failed."
                )

                raise HTTPException(
                    status_code=502,
                    detail="Document storage failed.",
                ) from exc

            # Step 2: Generate embeddings and index.
            document_id = ingestion_result["document_id"]

            try:

                indexing_result = await run_in_threadpool(
                    index_uploaded_document,
                    document_id,
                )

            except Exception as exc:

                logger.exception(
                    "Document indexing failed for %s.",
                    document_id,
                )

                raise HTTPException(
                    status_code=502,
                    detail={
                        "message": (
                            "Document was stored, but search indexing failed."
                        ),
                        "document_id": document_id,
                        "retry_required": True,
                    },
                ) from exc

            return {
                "status": "success",
                "message": (
                    "Document uploaded, extracted and indexed successfully."
                ),
                "document": ingestion_result,
                "indexing": indexing_result,
            }

    finally:

        await file.close()


# --------------------------------------------------
# LIST DOCUMENTS
# --------------------------------------------------

@app.get("/documents")
def list_documents():
    """List original documents stored in Azure Blob Storage."""

    storage = BlobStorageService()

    try:

        blobs = storage.list_documents()

        documents = {}

        for blob in blobs:

            blob_name = blob["name"]

            if "/" not in blob_name:
                continue

            document_id, stored_filename = blob_name.split("/", 1)

            documents[document_id] = {
                "document_id": document_id,
                "filename": stored_filename,
                "size_bytes": blob["size"],
                "last_modified": blob["last_modified"],
            }

        return {
            "count": len(documents),
            "documents": list(documents.values()),
        }

    except Exception as exc:

        logger.exception(
            "Unable to list documents."
        )

        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve uploaded documents.",
        ) from exc

    finally:

        storage.close()


# --------------------------------------------------
# DOCUMENT-GROUNDED CHAT
# --------------------------------------------------

@app.post("/chat/ask")
async def ask_question(request: AskRequest):
    """
    Answer a question using indexed uploaded documents.

    Optional document_id restricts retrieval to one document.
    If omitted, retrieval searches all indexed CloudForge documents.
    """

    question = request.question.strip()

    if not question:

        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty.",
        )

    if request.document_id and (
        "/" in request.document_id
        or "\\" in request.document_id
    ):

        raise HTTPException(
            status_code=400,
            detail="Invalid document ID.",
        )

    conversation_id = (
        request.conversation_id or uuid4().hex
    )

    if conversation_id not in conversations:

        if len(conversations) >= MAX_CONVERSATIONS:

            oldest_id = next(iter(conversations))

            conversations.pop(oldest_id)

        conversations[conversation_id] = []

    history = conversations[conversation_id]

    try:

        passages, result, retrieval_query = await run_in_threadpool(
            retrieve_and_generate,
            question,
            request.document_id,
            request.answer_length,
            history.copy(),
        )

        # Save this exchange for subsequent turns.
        history.extend([
            {
                "role": "user",
                "content": question,
            },
            {
                "role": "assistant",
                "content": result["answer"],
            },
        ])

        conversations[conversation_id] = (
            history[-MAX_HISTORY_MESSAGES:]
        )

        return {
            "conversation_id": conversation_id,
            "question": question,
            "answer": result["answer"],
            "status": result["status"],
            "grounded": result["grounded"],
            "sources": result["sources"],
            "retrieved_passage_count": len(passages),
            "answer_length": request.answer_length,
            "usage": result.get("usage"),
            "retrieval_query": retrieval_query,
        }

    except Exception as exc:

        logger.exception(
            "CloudForge question processing failed."
        )

        raise HTTPException(
            status_code=502,
            detail="CloudForge could not process this question.",
        ) from exc


# --------------------------------------------------
# STUDY TOOL 1: DOCUMENT SUMMARIZATION
# --------------------------------------------------

@app.post("/study/summary")
async def generate_document_summary(
    request: SummaryRequest,
):
    """
    Generate a complete document summary.

    Supported lengths:
    - short
    - standard
    - detailed

    Uses the complete extracted document,
    not just semantically retrieved chunks.
    """

    return await execute_study_generation(
        document_id=request.document_id,
        operation="summary",
        options={
            "summary_length": request.summary_length,
        },
    )


# --------------------------------------------------
# STUDY TOOL 2: FLASHCARD GENERATION
# --------------------------------------------------

@app.post("/study/flashcards")
async def generate_document_flashcards(
    request: FlashcardRequest,
):
    """
    Generate document-grounded flashcards.

    Requested count: 1–30.
    """

    return await execute_study_generation(
        document_id=request.document_id,
        operation="flashcards",
        options={
            "count": request.count,
        },
    )


# --------------------------------------------------
# STUDY TOOL 3: MCQ GENERATION
# --------------------------------------------------

@app.post("/study/mcqs")
async def generate_document_mcqs(
    request: MCQRequest,
):
    """
    Generate document-grounded multiple-choice questions.

    Requested count: 1–30.
    Each question must contain four options.
    """

    return await execute_study_generation(
        document_id=request.document_id,
        operation="mcqs",
        options={
            "count": request.count,
        },
    )
@app.post(
    "/speech/synthesize",
    response_class=Response,
    tags=["Speech"],
)
async def synthesize_speech(payload: SpeechRequest):
    try:
        speech_service = AzureSpeechService()

        audio_bytes = await run_in_threadpool(
            speech_service.synthesize_mp3,
            payload.text,
        )

        return Response(
            content=audio_bytes,
            media_type="audio/mpeg",
            headers={
                "Content-Disposition": 'inline; filename="cloudforge-speech.mp3"',
                "Cache-Control": "no-store",
            },
        )

    except SpeechServiceError as exc:
        raise HTTPException(
            status_code=502,
            detail=str(exc),
        ) from exc
