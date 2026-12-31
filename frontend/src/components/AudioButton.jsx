
import { useEffect, useId, useRef, useState } from "react";
import "./AudioButton.css";

// Keep only one audio session active across the application.
let activeSession = null;

function stopSession(session, notify = true) {
  if (!session) return;

  session.controller?.abort();

  if (session.audio) {
    session.audio.pause();
    session.audio.onended = null;
    session.audio.onerror = null;
    session.audio.removeAttribute("src");
    session.audio.load();
  }

  if (session.objectUrl) {
    URL.revokeObjectURL(session.objectUrl);
  }

  if (activeSession === session) {
    activeSession = null;
  }

  if (notify) {
    session.onStateChange?.("idle", "");
  }
}

function SpeakerIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M11 5 6 9H3v6h3l5 4V5Z" />
      <path d="M15.5 8.5a5 5 0 0 1 0 7" />
      <path d="M18.5 5.5a9 9 0 0 1 0 13" />
    </svg>
  );
}

function PauseIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M8 5h3v14H8zM15 5h3v14h-3z" />
    </svg>
  );
}

function PlayIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="m7 4 13 8-13 8V4Z" />
    </svg>
  );
}

function StopIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <rect x="6" y="6" width="12" height="12" rx="1" />
    </svg>
  );
}

export default function AudioButton({
  text,
  label = "content",
  className = "",
}) {
  const instanceId = useId();
  const mounted = useRef(true);

  const [status, setStatus] = useState("idle");
  const [message, setMessage] = useState("");

  const speechText =
    typeof text === "string" ? text.trim() : "";

  useEffect(() => {
    mounted.current = true;

    return () => {
      mounted.current = false;

      if (activeSession?.owner === instanceId) {
        stopSession(activeSession, false);
      }
    };
  }, [instanceId]);

  function updateState(nextStatus, nextMessage = "") {
    if (!mounted.current) return;

    setStatus(nextStatus);
    setMessage(nextMessage);
  }

  async function handleClick() {
    if (!speechText) return;

    // Control an existing session owned by this button.
    if (activeSession?.owner === instanceId) {
      const session = activeSession;

      if (status === "loading") {
        stopSession(session);
        return;
      }

      if (session.audio?.paused) {
        try {
          await session.audio.play();
          updateState("playing");
        } catch {
          updateState("paused", "Click play again to resume.");
        }
      } else if (session.audio) {
        session.audio.pause();
        updateState("paused");
      }

      return;
    }

    // Stop any previously active audio.
    if (activeSession) {
      stopSession(activeSession);
    }

    const controller = new AbortController();

    const session = {
      owner: instanceId,
      controller,
      audio: null,
      objectUrl: null,
      onStateChange: (nextStatus, nextMessage) => {
        updateState(nextStatus, nextMessage);
      },
    };

    activeSession = session;
    updateState("loading");

    try {
      const apiBase = (
        import.meta.env.VITE_API_BASE_URL ||
        "http://127.0.0.1:8000"
      ).replace(/\/+$/, "");

      const response = await fetch(
        `${apiBase}/speech/synthesize`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({ text: speechText }),
          signal: controller.signal,
        }
      );

      if (!response.ok) {
        let detail = "Could not generate speech.";

        try {
          const data = await response.json();
          detail = data.detail || detail;
        } catch {
          // Use the default message.
        }

        throw new Error(detail);
      }

      const blob = await response.blob();

      if (!blob.size) {
        throw new Error("The speech service returned empty audio.");
      }

      if (activeSession !== session) return;

      session.objectUrl = URL.createObjectURL(blob);
      session.audio = new Audio(session.objectUrl);

      session.audio.onended = () => {
        if (activeSession === session) {
          stopSession(session, false);
          updateState("idle");
        }
      };

      session.audio.onerror = () => {
        if (activeSession === session) {
          stopSession(session, false);
          updateState("error", "Audio playback failed.");
        }
      };

      try {
        await session.audio.play();
        updateState("playing");
      } catch {
        updateState(
          "paused",
          "Audio is ready. Click play to start."
        );
      }
    } catch (error) {
      if (error.name === "AbortError") {
        updateState("idle");
        return;
      }

      if (activeSession === session) {
        stopSession(session, false);
      }

      updateState(
        "error",
        error.message || "Speech generation failed."
      );
    }
  }

  function handleStop() {
    if (activeSession?.owner === instanceId) {
      stopSession(activeSession);
    }

    updateState("idle");
  }

  const buttonLabel =
    status === "loading"
      ? `Cancel audio for ${label}`
      : status === "playing"
        ? `Pause ${label}`
        : status === "paused"
          ? `Resume ${label}`
          : `Play ${label}`;

  return (
    <div className={`audio-control ${className}`}>
      <button
        type="button"
        className={`audio-play-button ${status}`}
        onClick={handleClick}
        disabled={!speechText}
        title={buttonLabel}
        aria-label={buttonLabel}
      >
        {status === "loading" ? (
          <span className="audio-spinner" />
        ) : status === "playing" ? (
          <PauseIcon />
        ) : status === "paused" ? (
          <PlayIcon />
        ) : (
          <SpeakerIcon />
        )}
      </button>

      {status !== "idle" && status !== "error" && (
        <button
          type="button"
          className="audio-stop-button"
          onClick={handleStop}
          title="Stop audio"
          aria-label="Stop audio"
        >
          <StopIcon />
        </button>
      )}

      {message && (
        <span className="audio-button-message" role="status">
          {message}
        </span>
      )}
    </div>
  );
}
