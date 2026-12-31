
import { useEffect, useMemo, useState } from "react";

import {
  BookOpen,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  ClipboardList,
  FileText,
  Layers,
  LoaderCircle,
  RotateCcw,
  Sparkles,
  AlertCircle,
  Check,
  X,
} from "lucide-react";

import AudioButton from "./AudioButton";
import "./StudyTools.css";

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000"
).replace(/\/$/, "");

const tools = [
  {
    id: "summary",
    label: "Summarizer",
    description: "Understand your document",
    icon: FileText,
  },
  {
    id: "flashcards",
    label: "Flashcards",
    description: "Practice active recall",
    icon: Layers,
  },
  {
    id: "mcqs",
    label: "MCQ Quiz",
    description: "Test your understanding",
    icon: ClipboardList,
  },
];

function getApiError(payload) {
  const detail = payload?.detail;

  if (typeof detail === "string") {
    return detail;
  }

  if (detail && typeof detail === "object") {
    return detail.message || "The request could not be completed.";
  }

  return payload?.message || "Something went wrong.";
}

// Build speech text from the complete summary.
function buildSummarySpeechText(summary) {
  const parts = [
    summary?.title ? `Summary: ${summary.title}` : "",
    summary?.overview?.text
      ? `Overview. ${summary.overview.text}`
      : "",
    ...(summary?.sections || []).map(
      (section) =>
        `${section.heading || "Section"}. ${section.content || ""}`
    ),
    ...(summary?.key_points || []).map(
      (point, index) =>
        `Key takeaway ${index + 1}. ${point.text || ""}`
    ),
  ];

  return parts.filter(Boolean).join("\n\n");
}

// Build speech text from an MCQ without revealing its answer
// before the student submits the quiz.
function buildQuestionSpeechText(question, questionIndex, isSubmitted) {
  const parts = [
    `Question ${questionIndex + 1}. ${question.question}`,
    ...["A", "B", "C", "D"]
      .filter((option) => question.options?.[option])
      .map(
        (option) =>
          `Option ${option}. ${question.options[option]}`
      ),
  ];

  if (isSubmitted) {
    const correct = question.correct_answer;

    parts.push(
      `Correct answer. Option ${correct}. ${
        question.options?.[correct] || ""
      }`
    );

    if (question.explanation) {
      parts.push(`Explanation. ${question.explanation}`);
    }
  }

  return parts.join("\n\n");
}

function SourceReferences({ sourceIds = [], sourceMap }) {
  if (!sourceIds.length) {
    return null;
  }

  return (
    <div className="study-sources">
      <span className="study-source-label">
        SOURCES
      </span>

      <div className="study-source-list">
        {sourceIds.map((sourceId) => {
          const source = sourceMap[sourceId];

          if (!source) return null;

          return (
            <span
              key={sourceId}
              className="study-source-chip"
              title={`${source.filename || "Document"} · ${
                source.location || "Document content"
              }`}
            >
              {sourceId} · {source.location || "Document"}
            </span>
          );
        })}
      </div>
    </div>
  );
}

// ==================================================
// SUMMARY VIEW
// ==================================================

function SummaryResult({ result }) {
  const sourceMap = useMemo(() => {
    return Object.fromEntries(
      (result.sources || []).map((source) => [
        source.source_id,
        source,
      ])
    );
  }, [result.sources]);

  const summary = result.summary;

  const summarySpeechText = buildSummarySpeechText(summary);

  return (
    <div className="study-result">
      <div className="study-result-header">
        <div>
          <span className="study-result-eyebrow">
            DOCUMENT SUMMARY
          </span>

          <h3>{summary.title}</h3>
        </div>

        <div className="study-result-audio-actions">
          <AudioButton
            text={summarySpeechText}
            label="document summary"
          />

          <span className="study-result-count">
            {result.summary_length}
          </span>
        </div>
      </div>

      {/* OVERVIEW */}

      <section className="summary-overview">
        <div className="study-subheading">
          <Sparkles size={17} />
          <h4>Overview</h4>
        </div>

        <p>{summary.overview.text}</p>

        <SourceReferences
          sourceIds={summary.overview.source_ids}
          sourceMap={sourceMap}
        />
      </section>

      {/* SECTIONS */}

      {summary.sections?.length > 0 && (
        <section className="summary-sections">
          <div className="study-subheading">
            <BookOpen size={17} />
            <h4>Detailed concepts</h4>
          </div>

          {summary.sections.map((section, index) => (
            <article
              className="summary-section"
              key={`${section.heading}-${index}`}
            >
              <h4>{section.heading}</h4>

              <p>{section.content}</p>

              <SourceReferences
                sourceIds={section.source_ids}
                sourceMap={sourceMap}
              />
            </article>
          ))}
        </section>
      )}

      {/* KEY POINTS */}

      {summary.key_points?.length > 0 && (
        <section className="summary-key-points">
          <div className="study-subheading">
            <CheckCircle2 size={17} />
            <h4>Key takeaways</h4>
          </div>

          {summary.key_points.map((point, index) => (
            <div
              className="summary-key-point"
              key={`point-${index}`}
            >
              <div className="summary-point-icon">
                <Check size={15} />
              </div>

              <div className="summary-point-content">
                <p>{point.text}</p>

                <SourceReferences
                  sourceIds={point.source_ids}
                  sourceMap={sourceMap}
                />
              </div>
            </div>
          ))}
        </section>
      )}

      <div className="study-result-footer">
        <span>
          {result.sources?.length || 0} source passage(s) referenced
        </span>

        {result.usage && (
          <span>
            {result.usage.total_tokens || 0} tokens used
          </span>
        )}
      </div>
    </div>
  );
}

// ==================================================
// FLASHCARD VIEW
// ==================================================

function FlashcardResult({ result }) {
  const [currentIndex, setCurrentIndex] = useState(0);
  const [isFlipped, setIsFlipped] = useState(false);

  const cards = result.flashcards || [];

  const sourceMap = useMemo(() => {
    return Object.fromEntries(
      (result.sources || []).map((source) => [
        source.source_id,
        source,
      ])
    );
  }, [result.sources]);

  const currentCard = cards[currentIndex];

  useEffect(() => {
    setCurrentIndex(0);
    setIsFlipped(false);
  }, [result]);

  if (!currentCard) return null;

  function previousCard() {
    setIsFlipped(false);

    setCurrentIndex((current) =>
      Math.max(0, current - 1)
    );
  }

  function nextCard() {
    setIsFlipped(false);

    setCurrentIndex((current) =>
      Math.min(cards.length - 1, current + 1)
    );
  }

  const visibleCardText = isFlipped
    ? currentCard.answer
    : currentCard.question;

  return (
    <div className="study-result">
      <div className="study-result-header">
        <div>
          <span className="study-result-eyebrow">
            FLASHCARD DECK
          </span>

          <h3>Test your memory</h3>

          <p>
            Select the card to reveal its answer.
          </p>
        </div>

        <span className="study-result-count">
          {cards.length} Cards
        </span>
      </div>

      <div className="flashcard-progress">
        <div className="flashcard-progress-label">
          <span>
            Card {currentIndex + 1} of {cards.length}
          </span>

          <span>
            {Math.round(
              ((currentIndex + 1) / cards.length) * 100
            )}%
          </span>
        </div>

        <div className="flashcard-progress-track">
          <div
            className="flashcard-progress-fill"
            style={{
              width: `${((currentIndex + 1) / cards.length) * 100}%`,
            }}
          />
        </div>
      </div>

      <button
        type="button"
        className={`flashcard ${isFlipped ? "flipped" : ""}`}
        onClick={() => setIsFlipped((current) => !current)}
        aria-label={
          isFlipped
            ? "Show flashcard question"
            : "Reveal flashcard answer"
        }
      >
        <span className="flashcard-type">
          {isFlipped ? "ANSWER" : "QUESTION"}
        </span>

        <span className="flashcard-content">
          {visibleCardText}
        </span>

        <span className="flashcard-hint">
          {isFlipped
            ? "Click to return to question"
            : "Click anywhere to reveal answer"}
        </span>
      </button>

      <div className="study-audio-row">
        <AudioButton
          text={visibleCardText}
          label={isFlipped ? "flashcard answer" : "flashcard question"}
        />

        <span>Listen to this {isFlipped ? "answer" : "question"}</span>
      </div>

      <SourceReferences
        sourceIds={currentCard.source_ids}
        sourceMap={sourceMap}
      />

      <div className="flashcard-controls">
        <button
          type="button"
          className="study-secondary-button"
          onClick={previousCard}
          disabled={currentIndex === 0}
        >
          <ChevronLeft size={17} />
          Previous
        </button>

        <button
          type="button"
          className="study-primary-button"
          onClick={nextCard}
          disabled={currentIndex === cards.length - 1}
        >
          Next
          <ChevronRight size={17} />
        </button>
      </div>

      <div className="study-result-footer">
        <span>
          {cards.length} flashcards generated
        </span>

        <span>
          {result.usage?.total_tokens || 0} tokens used
        </span>
      </div>
    </div>
  );
}

// ==================================================
// MCQ QUIZ VIEW
// ==================================================

function MCQResult({ result }) {
  const questions = result.questions || [];

  const [selectedAnswers, setSelectedAnswers] = useState({});
  const [isSubmitted, setIsSubmitted] = useState(false);

  const sourceMap = useMemo(() => {
    return Object.fromEntries(
      (result.sources || []).map((source) => [
        source.source_id,
        source,
      ])
    );
  }, [result.sources]);

  useEffect(() => {
    setSelectedAnswers({});
    setIsSubmitted(false);
  }, [result]);

  if (!questions.length) return null;

  const answeredCount = Object.keys(selectedAnswers).length;

  const score = questions.reduce(
    (total, question, index) => (
      total +
      (selectedAnswers[index] === question.correct_answer ? 1 : 0)
    ),
    0
  );

  function selectAnswer(questionIndex, option) {
    if (isSubmitted) return;

    setSelectedAnswers((previous) => ({
      ...previous,
      [questionIndex]: option,
    }));
  }

  function resetQuiz() {
    setSelectedAnswers({});
    setIsSubmitted(false);
  }

  return (
    <div className="study-result">
      <div className="study-result-header">
        <div>
          <span className="study-result-eyebrow">
            KNOWLEDGE ASSESSMENT
          </span>

          <h3>Test your understanding</h3>

          <p>
            Select one answer for each question.
          </p>
        </div>

        <span className="study-result-count">
          {questions.length} Questions
        </span>
      </div>

      <div className="quiz-overview">
        <div className="quiz-stat">
          <strong>{questions.length}</strong>
          <span>Total questions</span>
        </div>

        <div className="quiz-stat">
          <strong>{answeredCount}</strong>
          <span>Answered</span>
        </div>

        <div className="quiz-stat">
          <strong>
            {isSubmitted ? `${score}/${questions.length}` : "—"}
          </strong>
          <span>Your score</span>
        </div>
      </div>

      {isSubmitted && (
        <div className="quiz-result-banner">
          <div className="quiz-result-icon">
            {score === questions.length
              ? <CheckCircle2 size={22} />
              : <BookOpen size={22} />}
          </div>

          <div>
            <strong>
              Quiz completed: {score} out of {questions.length}
            </strong>

            <p>
              You scored{" "}
              {Math.round((score / questions.length) * 100)}%.
              Review the explanations below to improve.
            </p>
          </div>
        </div>
      )}

      <div className="mcq-list">
        {questions.map((question, questionIndex) => {
          const selected = selectedAnswers[questionIndex];
          const correct = question.correct_answer;

          const questionSpeechText = buildQuestionSpeechText(
            question,
            questionIndex,
            isSubmitted
          );

          return (
            <article
              className="mcq-question"
              key={question.id ?? questionIndex}
            >
              <div className="mcq-question-heading">
                <span className="mcq-number">
                  QUESTION {questionIndex + 1}
                </span>

                {isSubmitted && (
                  <span className={
                    selected === correct
                      ? "mcq-status correct"
                      : "mcq-status incorrect"
                  }>
                    {selected === correct ? "Correct" : "Incorrect"}
                  </span>
                )}
              </div>

              <h4>{question.question}</h4>

              <div className="study-audio-row mcq-audio-row">
                <AudioButton
                  text={questionSpeechText}
                  label={`question ${questionIndex + 1}`}
                />

                <span>
                  Listen to question and options
                  {isSubmitted ? ", answer and explanation" : ""}
                </span>
              </div>

              <div className="mcq-options">
                {["A", "B", "C", "D"].map((option) => {
                  const isSelected = selected === option;
                  const isCorrect = correct === option;

                  let className = "mcq-option";

                  if (isSelected) {
                    className += " selected";
                  }

                  if (isSubmitted && isCorrect) {
                    className += " correct";
                  }

                  if (
                    isSubmitted &&
                    isSelected &&
                    !isCorrect
                  ) {
                    className += " incorrect";
                  }

                  return (
                    <button
                      type="button"
                      key={option}
                      className={className}
                      onClick={() =>
                        selectAnswer(questionIndex, option)
                      }
                      disabled={isSubmitted}
                    >
                      <span className="mcq-option-letter">
                        {option}
                      </span>

                      <span className="mcq-option-text">
                        {question.options[option]}
                      </span>

                      {isSubmitted && isCorrect && (
                        <CheckCircle2
                          size={18}
                          className="mcq-correct-icon"
                        />
                      )}

                      {isSubmitted && isSelected && !isCorrect && (
                        <X
                          size={18}
                          className="mcq-incorrect-icon"
                        />
                      )}
                    </button>
                  );
                })}
              </div>

              {isSubmitted && (
                <div className="mcq-explanation">
                  <strong>Explanation</strong>

                  <p>{question.explanation}</p>

                  <SourceReferences
                    sourceIds={question.source_ids}
                    sourceMap={sourceMap}
                  />
                </div>
              )}
            </article>
          );
        })}
      </div>

      <div className="quiz-actions">
        {!isSubmitted ? (
          <button
            type="button"
            className="study-primary-button"
            onClick={() => setIsSubmitted(true)}
            disabled={answeredCount !== questions.length}
          >
            <CheckCircle2 size={17} />
            Check answers
          </button>
        ) : (
          <button
            type="button"
            className="study-primary-button"
            onClick={resetQuiz}
          >
            <RotateCcw size={17} />
            Try again
          </button>
        )}

        {!isSubmitted && (
          <span>
            {questions.length - answeredCount} unanswered
          </span>
        )}
      </div>

      <div className="study-result-footer">
        <span>
          {questions.length} MCQs generated
        </span>

        <span>
          {result.usage?.total_tokens || 0} tokens used
        </span>
      </div>
    </div>
  );
}

// ==================================================
// MAIN STUDY TOOLS COMPONENT
// ==================================================

function StudyTools({ documents = [] }) {
  const [activeTool, setActiveTool] = useState("summary");
  const [selectedDocumentId, setSelectedDocumentId] = useState("");
  const [summaryLength, setSummaryLength] = useState("standard");
  const [count, setCount] = useState("10");
  const [isGenerating, setIsGenerating] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [successMessage, setSuccessMessage] = useState("");

  const selectedDocument = documents.find(
    (document) => document.documentId === selectedDocumentId
  );

  // Keep selection valid when the document library changes.
  useEffect(() => {
    if (documents.length === 0) {
      setSelectedDocumentId("");
      return;
    }

    const selectionExists = documents.some(
      (document) => document.documentId === selectedDocumentId
    );

    if (!selectionExists) {
      setSelectedDocumentId(documents[0].documentId);
    }
  }, [documents, selectedDocumentId]);

  function changeTool(toolId) {
    setActiveTool(toolId);
    setResult(null);
    setError("");
    setSuccessMessage("");
  }

  async function generateStudyMaterial() {
    if (!selectedDocumentId) {
      setError("Please select a document first.");
      return;
    }

    setIsGenerating(true);
    setResult(null);
    setError("");
    setSuccessMessage("");

    let endpoint = "";

    const requestBody = {
      document_id: selectedDocumentId,
    };

    if (activeTool === "summary") {
      endpoint = "/study/summary";
      requestBody.summary_length = summaryLength;
    } else if (activeTool === "flashcards") {
      endpoint = "/study/flashcards";
      requestBody.count = Number(count);
    } else if (activeTool === "mcqs") {
      endpoint = "/study/mcqs";
      requestBody.count = Number(count);
    }

    try {
      const response = await fetch(
        `${API_BASE_URL}${endpoint}`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Accept: "application/json",
          },
          body: JSON.stringify(requestBody),
        }
      );

      const payload = await response.json().catch(() => ({}));

      if (!response.ok) {
        throw new Error(getApiError(payload));
      }

      if (payload.status !== "success") {
        throw new Error(
          "The backend did not return a successful generation result."
        );
      }

      setResult(payload);

      if (activeTool === "summary") {
        setSuccessMessage("Your document summary is ready.");
      } else if (activeTool === "flashcards") {
        setSuccessMessage(
          `${payload.generated_count} flashcard(s) generated successfully.`
        );
      } else {
        setSuccessMessage(
          `${payload.generated_count} MCQ(s) generated successfully.`
        );
      }
    } catch (generationError) {
      console.error(
        "Study generation error:",
        generationError
      );

      setError(generationError.message || "Study generation failed.");
    } finally {
      setIsGenerating(false);
    }
  }

  function renderResult() {
    if (!result) return null;

    if (activeTool === "summary") {
      return <SummaryResult result={result} />;
    }

    if (activeTool === "flashcards") {
      return <FlashcardResult result={result} />;
    }

    if (activeTool === "mcqs") {
      return <MCQResult result={result} />;
    }

    return null;
  }

  return (
    <section className="study-tools">
      {/* HEADER */}

      <div className="study-tools-heading">
        <div>
          <div className="study-tools-eyebrow">
            <Sparkles size={14} />
            YOUR AI STUDY ASSISTANT
          </div>

          <h2>Study Tools</h2>

          <p>
            Turn your uploaded documents into personalized study resources.
          </p>
        </div>

        <div className="study-tools-heading-icon">
          <BookOpen size={29} />
        </div>
      </div>

      {/* TOOL TABS */}

      <div className="study-tool-tabs" role="tablist">
        {tools.map(({ id, label, description, icon: Icon }) => (
          <button
            type="button"
            key={id}
            role="tab"
            aria-selected={activeTool === id}
            className={`study-tool-tab ${
              activeTool === id ? "active" : ""
            }`}
            onClick={() => changeTool(id)}
          >
            <div className="study-tool-tab-icon">
              <Icon size={19} />
            </div>

            <div className="study-tool-tab-text">
              <strong>{label}</strong>
              <span>{description}</span>
            </div>
          </button>
        ))}
      </div>

      {/* GENERATION PANEL */}

      <div className="study-generator">
        <div className="study-generator-header">
          <div>
            <h3>
              {activeTool === "summary"
                ? "Generate a document summary"
                : activeTool === "flashcards"
                  ? "Create your flashcards"
                  : "Generate a practice quiz"}
            </h3>

            <p>
              Your results will be generated using the selected document.
            </p>
          </div>
        </div>

        {/* DOCUMENT SELECTION */}

        <div className="study-form-grid">
          <div className="study-form-group">
            <label htmlFor="study-document">
              Select document
            </label>

            <select
              id="study-document"
              className="study-select"
              value={selectedDocumentId}
              onChange={(event) => {
                setSelectedDocumentId(event.target.value);
                setResult(null);
                setError("");
                setSuccessMessage("");
              }}
              disabled={isGenerating || documents.length === 0}
            >
              {documents.length === 0 ? (
                <option value="">
                  No documents available
                </option>
              ) : (
                documents.map((document) => (
                  <option
                    key={document.documentId}
                    value={document.documentId}
                  >
                    {document.name}
                  </option>
                ))
              )}
            </select>

            {selectedDocument && (
              <span className="study-field-hint">
                Selected:{" "}
                {selectedDocument.extension?.toUpperCase() || "DOCUMENT"}
              </span>
            )}
          </div>

          {activeTool === "summary" ? (
            <div className="study-form-group">
              <label htmlFor="summary-length">
                Summary length
              </label>

              <select
                id="summary-length"
                className="study-select"
                value={summaryLength}
                onChange={(event) =>
                  setSummaryLength(event.target.value)
                }
                disabled={isGenerating}
              >
                <option value="short">Short</option>
                <option value="standard">Standard</option>
                <option value="detailed">Detailed</option>
              </select>

              <span className="study-field-hint">
                Choose how detailed your summary should be.
              </span>
            </div>
          ) : (
            <div className="study-form-group">
              <label htmlFor="study-count">
                Number of{" "}
                {activeTool === "flashcards" ? "flashcards" : "questions"}
              </label>

              <input
                id="study-count"
                className="study-select"
                type="number"
                min="1"
                max="30"
                value={count}
                onChange={(event) => setCount(event.target.value)}
                disabled={isGenerating}
              />

              <span className="study-field-hint">
                Generate between 1 and 30 items.
              </span>
            </div>
          )}
        </div>

        {/* GENERATE BUTTON */}

        <div className="study-generate-actions">
          <button
            type="button"
            className="study-generate-button"
            onClick={generateStudyMaterial}
            disabled={
              isGenerating ||
              !selectedDocumentId ||
              (activeTool !== "summary" && (
                !/^\d+$/.test(count) ||
                Number(count) < 1 ||
                Number(count) > 30
              ))
            }
          >
            {isGenerating ? (
              <>
                <LoaderCircle size={18} className="study-spinner" />
                Generating...
              </>
            ) : (
              <>
                <Sparkles size={18} />
                Generate{" "}
                {activeTool === "summary"
                  ? "summary"
                  : activeTool === "flashcards"
                    ? "flashcards"
                    : "MCQs"}
              </>
            )}
          </button>

          <span className="study-generation-note">
            AI-generated · Document-grounded
          </span>
        </div>

        {/* ERRORS */}

        {error && (
          <div className="study-alert study-alert-error" role="alert">
            <AlertCircle size={18} />
            <span>{error}</span>
          </div>
        )}

        {/* SUCCESS */}

        {successMessage && result && (
          <div className="study-alert study-alert-success" role="status">
            <CheckCircle2 size={18} />
            <span>{successMessage}</span>
          </div>
        )}
      </div>

      {/* GENERATED RESULT */}

      {result && (
        <div className="study-output">
          {renderResult()}
        </div>
      )}

      {/* EMPTY STATE */}

      {!result && !error && !isGenerating && (
        <div className="study-empty-state">
          <div className="study-empty-icon">
            <Sparkles size={25} />
          </div>

          <h3>Your study material will appear here.</h3>

          <p>
            Select a document, configure your preferred settings,
            and generate your learning resources.
          </p>
        </div>
      )}

      {isGenerating && (
        <div className="study-loading-state" role="status">
          <LoaderCircle size={27} className="study-spinner" />

          <strong>Processing your document</strong>

          <p>
            CloudForge is analyzing your material and preparing your
            study resources.
          </p>

          <span>
            Large documents may require several processing steps.
          </span>
        </div>
      )}
    </section>
  );
}

export default StudyTools;
