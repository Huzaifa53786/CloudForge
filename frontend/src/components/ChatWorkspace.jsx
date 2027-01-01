
import { useEffect, useRef, useState } from "react";
import {
  Bot,
  FileText,
  Plus,
  Send,
  Sparkles,
  User,
} from "lucide-react";

import AudioButton from "./AudioButton";
import "./ChatWorkspace.css";

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000"
).replace(/\/$/, "");

function getApiError(payload) {
  const detail = payload?.detail;

  if (typeof detail === "string") return detail;

  if (detail && typeof detail === "object") {
    return detail.message || "CloudForge could not process your question.";
  }

  return payload?.message || "Something went wrong.";
}

function ChatWorkspace({ documents = [], pendingQuestion = null, onPendingQuestionHandled }) {
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);
  const [conversationId, setConversationId] = useState(null);

  const [selectedDocumentId, setSelectedDocumentId] = useState("all");
  const [answerLength, setAnswerLength] = useState("standard");

  const [isAsking, setIsAsking] = useState(false);

  const messagesEndRef = useRef(null);

  // Keep the latest message visible.
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({
      behavior: "smooth",
      block: "end",
    });
  }, [messages, isAsking]);

  // Start a new conversation.
  function startNewConversation() {
    if (isAsking) return;

    setMessages([]);
    setConversationId(null);
    setQuestion("");
  }

  // Send a question to FastAPI.
  async function handleSubmit(event, questionOverride) {
    event.preventDefault();

    const submittedQuestion = (questionOverride ?? question).trim();

    if (!submittedQuestion || isAsking) return;

    if (documents.length === 0) {
      return;
    }

    const userMessage = {
      id: `${Date.now()}-user`,
      role: "user",
      content: submittedQuestion,
    };

    setMessages((current) => [...current, userMessage]);
    setQuestion("");
    setIsAsking(true);

    try {
      const requestBody = {
        question: submittedQuestion,

        document_id:
          selectedDocumentId === "all"
            ? null
            : selectedDocumentId,

        conversation_id: conversationId,

        answer_length: answerLength,
      };

      const response = await fetch(
        `${API_BASE_URL}/chat/ask`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify(requestBody),
        }
      );

      const payload = await response.json().catch(() => ({}));

      if (!response.ok) {
        throw new Error(getApiError(payload));
      }

      setConversationId(payload.conversation_id || null);

      const assistantMessage = {
        id: `${Date.now()}-assistant`,
        role: "assistant",
        content: payload.answer || "No answer was returned.",
        sources: Array.isArray(payload.sources)
          ? payload.sources
          : [],
        grounded: payload.grounded,
        status: payload.status,
        passageCount: payload.retrieved_passage_count || 0,
      };

      setMessages((current) => [
        ...current,
        assistantMessage,
      ]);

    } catch (error) {
      console.error("CloudForge chat error:", error);

      setMessages((current) => [
        ...current,
        {
          id: `${Date.now()}-error`,
          role: "assistant",
          content: `Unable to process your question: ${error.message}`,
          sources: [],
          status: "error",
          grounded: false,
        },
      ]);

    } finally {
      setIsAsking(false);
    }
  }

  // Accept a question sent from the landing-page composer and use the same
  // document-grounded API path as the regular chat composer.
  const handledPendingQuestionRef = useRef(null);

  useEffect(() => {
    if (!pendingQuestion?.question || documents.length === 0) return;
    if (handledPendingQuestionRef.current === pendingQuestion.id) return;

    handledPendingQuestionRef.current = pendingQuestion.id;
    onPendingQuestionHandled?.();
    void handleSubmit({ preventDefault() {} }, pendingQuestion.question);
  }, [pendingQuestion, documents.length]);

  const canAsk =
    question.trim().length > 0 &&
    documents.length > 0 &&
    !isAsking;

  return (
    <section className="chat-workspace">

      {/* HEADER */}

      <div className="chat-header">

        <div>
          <div className="chat-eyebrow">
            <Sparkles size={15} />
            DOCUMENT-GROUNDED AI
          </div>

          <h2>Study Workspace</h2>

          <p>
            Ask questions and learn directly from your uploaded documents.
          </p>
        </div>

        <button
          className="new-chat-button"
          onClick={startNewConversation}
          disabled={isAsking}
        >
          <Plus size={16} />
          New conversation
        </button>

      </div>

      {/* CHAT CONTROLS */}

      <div className="chat-controls">

        <label>
          <span>DOCUMENT SOURCE</span>

          <select
            value={selectedDocumentId}
            onChange={(event) =>
              setSelectedDocumentId(event.target.value)
            }
            disabled={isAsking || documents.length === 0}
          >
            <option value="all">
              All uploaded documents
            </option>

            {documents.map((document) => (
              <option
                key={document.documentId}
                value={document.documentId}
              >
                {document.name}
              </option>
            ))}
          </select>
        </label>

        <label>
          <span>ANSWER LENGTH</span>

          <select
            value={answerLength}
            onChange={(event) =>
              setAnswerLength(event.target.value)
            }
            disabled={isAsking}
          >
            <option value="short">Short</option>
            <option value="standard">Standard</option>
            <option value="detailed">Detailed</option>
          </select>
        </label>

      </div>

      {/* MESSAGE AREA */}

      <div className="chat-messages">

        {messages.length === 0 ? (

          <div className="chat-empty">

            <div className="chat-empty-icon">
              <Bot size={32} />
            </div>

            <h3>What would you like to learn?</h3>

            <p>
              Ask CloudForge anything about your uploaded study material.
              Answers are generated using retrieved document evidence.
            </p>

            <div className="chat-suggestions">
              <span>Summarize my document</span>
              <span>Explain an important concept</span>
              <span>Find key information</span>
            </div>

          </div>

        ) : (

          messages.map((message) => (

            <div
              className={`chat-message ${message.role}`}
              key={message.id}
            >

              <div className="chat-message-avatar">
                {message.role === "user" ? (
                  <User size={18} />
                ) : (
                  <Bot size={19} />
                )}
              </div>

              <div className="chat-message-content">

                <div className="chat-message-author">
                  {message.role === "user"
                    ? "You"
                    : "CloudForge"}
                </div>

                <div className="chat-bubble">
                  {message.content}
                </div>

                {/* AUDIO CONTROL FOR ASSISTANT RESPONSES */}

                {message.role === "assistant" &&
                  message.status !== "error" &&
                  message.content?.trim() && (

                    <div className="chat-audio-actions">

                      <AudioButton
                        text={message.content}
                        label="CloudForge response"
                      />

                      <span>Listen to this response</span>

                    </div>

                  )}

                {/* ANSWER STATUS */}

                {message.role === "assistant" &&
                  message.status !== "error" && (

                    <div className="chat-answer-meta">

                      {message.grounded ? (
                        <span className="grounded-label">
                          <span className="online-dot" />
                          Document-grounded answer
                        </span>
                      ) : (
                        <span className="abstention-label">
                          Insufficient document evidence
                        </span>
                      )}

                    </div>
                  )}

                {/* SOURCE REFERENCES */}

                {message.role === "assistant" &&
                  message.sources?.length > 0 && (

                    <div className="chat-sources">

                      <div className="chat-sources-heading">
                        <FileText size={15} />
                        Sources used
                      </div>

                      {message.sources.map((source) => (

                        <div
                          className="chat-source-item"
                          key={`${message.id}-${source.source_id}`}
                        >

                          <span className="source-reference">
                            [{source.source_id}]
                          </span>

                          <div className="source-information">
                            <strong>{source.filename}</strong>

                            <span>{source.location}</span>
                          </div>

                        </div>

                      ))}

                    </div>
                  )}

              </div>

            </div>

          ))
        )}

        {/* LOADING INDICATOR */}

        {isAsking && (

          <div className="chat-message assistant">

            <div className="chat-message-avatar">
              <Bot size={19} />
            </div>

            <div className="chat-message-content">

              <div className="chat-message-author">
                CloudForge
              </div>

              <div className="chat-loading">
                <span />
                <span />
                <span />
                <p>Searching your documents and generating an answer...</p>
              </div>

            </div>

          </div>

        )}

        <div ref={messagesEndRef} />

      </div>

      {/* QUESTION COMPOSER */}

      <form
        className="chat-composer"
        onSubmit={handleSubmit}
      >

        <textarea
          rows={2}
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          placeholder={
            documents.length === 0
              ? "Upload a document before asking questions..."
              : "Ask a question about your documents..."
          }
          disabled={documents.length === 0 || isAsking}
          onKeyDown={(event) => {
            if (
              event.key === "Enter" &&
              !event.shiftKey &&
              !event.nativeEvent.isComposing
            ) {
              event.preventDefault();

              event.currentTarget.form?.requestSubmit();
            }
          }}
        />

        <div className="chat-composer-footer">

          <span>
            Answers are based on indexed uploaded documents.
          </span>

          <button
            type="submit"
            className="send-question-button"
            disabled={!canAsk}
            aria-label="Send question"
          >
            <Send size={17} />
            {isAsking ? "Thinking..." : "Ask CloudForge"}
          </button>

        </div>

      </form>

      <p className="chat-disclaimer">
        AI-generated answers may contain errors. Always check the cited
        passages in your original study material.
      </p>

    </section>
  );
}

export default ChatWorkspace;
