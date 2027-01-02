import React, { useEffect, useMemo, useRef, useState } from 'react';
import { SafeMarkdown } from '../chat/SafeMarkdown';
import type {
  ConversationItem,
  ConversationMessage,
  DocumentAttachment,
  PrivacyMode,
  ProviderCapItem,
  TargetDevice,
} from '../../types';
import { jarvisClient } from '../../services/jarvisClient';

interface ChatPanelProps {
  messages: ConversationMessage[];
  conversations: ConversationItem[];
  activeConversationId: string | null;
  target: TargetDevice;
  sending: boolean;
  processingAttachment?: boolean;
  errorBanner: string | null;
  attachment: DocumentAttachment | null;
  privacyMode: PrivacyMode;
  includeSafeHistory: boolean;
  manualModel?: string;
  providers?: ProviderCapItem[];
  lastResponseAt?: string | null;
  onChangePrivacyMode: (mode: PrivacyMode) => void;
  onToggleSafeHistory: (next: boolean) => void;
  onAttach: (doc: DocumentAttachment | null) => void;
  onSend: (text: string) => Promise<void>;
  onRetryLast?: () => Promise<void>;
  onRegenerateLast?: () => Promise<void>;
  onStopStream?: () => Promise<void>;
  streamStatus?: string | null;
  onSelectConversation: (convId: string) => Promise<void>;
  onRenameConversation?: (convId: string, title: string) => Promise<boolean>;
  onNewConversation: () => void;
  onValidationError: (msg: string) => void;
  voiceState?: string;
  micActive?: boolean;
  micLevel?: number;
  audioLevel?: number;
  playbackActive?: boolean;
  playbackPaused?: boolean;
  explicitAudioConsent?: boolean;
  transcriptDraft?: string;
  voiceError?: string | null;
  onChangeTranscriptDraft?: (val: string) => void;
  onClearTranscript?: () => void;
  onStartMic?: () => Promise<void>;
  onStopMic?: () => Promise<void>;
  onCancelMic?: () => void;
  onSpeakMessage?: (text: string) => Promise<void>;
  onStopPlayback?: () => void;
  onTogglePausePlayback?: () => void;
  micPermissionDenied?: boolean;
  sttReady?: boolean;
  ttsReady?: boolean;
}

function shortSourceLabel(m: ConversationMessage): string {
  const prov = m.provenance || '';
  if (prov.includes('privacy_block')) return 'Blocked (Privacy)';
  if (prov.includes('document_content')) return 'Document Q&A';
  if (prov.includes('provider_error') || prov.includes('partial_error')) return 'Provider Unavailable';
  if (prov.includes('cancelled')) return 'Cancelled';
  if (prov.includes('memory')) return 'Local Memory';
  if (prov.includes('model_generated')) return m.model ? `Cloud • ${m.model.split('/').pop()}` : 'Cloud AI';
  return 'Local Core';
}

export const ChatPanel: React.FC<ChatPanelProps> = ({
  messages,
  conversations,
  activeConversationId,
  target,
  sending,
  processingAttachment = false,
  errorBanner,
  attachment,
  privacyMode,
  includeSafeHistory,
  manualModel,
  providers = [],
  lastResponseAt,
  onChangePrivacyMode,
  onToggleSafeHistory,
  onAttach,
  onSend,
  onRetryLast,
  onRegenerateLast,
  onStopStream,
  streamStatus,
  onSelectConversation,
  onRenameConversation,
  onNewConversation,
  onValidationError,
  voiceState = 'idle',
  micActive = false,
  micLevel = 0,
  audioLevel = 0,
  playbackActive = false,
  playbackPaused = false,
  explicitAudioConsent = false,
  transcriptDraft = '',
  voiceError = null,
  onChangeTranscriptDraft,
  onClearTranscript,
  onStartMic,
  onStopMic,
  onCancelMic,
  onSpeakMessage,
  onStopPlayback,
  onTogglePausePlayback,
  micPermissionDenied = false,
  sttReady = false,
  ttsReady = false,
}) => {
  const [draft, setDraft] = useState('');
  const [searchQuery, setSearchQuery] = useState('');
  const [copiedIdx, setCopiedIdx] = useState<number | null>(null);
  const [renaming, setRenaming] = useState(false);
  const [renameDraft, setRenameDraft] = useState('');
  const [expandedDiag, setExpandedDiag] = useState<number | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const scrollRef = useRef<HTMLDivElement | null>(null);
  const stickToBottomRef = useRef(true);

  const filteredMessages = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return messages;
    return messages.filter((m) => m.content.toLowerCase().includes(q));
  }, [messages, searchQuery]);

  const liveReadyProviders = useMemo(
    () =>
      providers.filter(
        (p) =>
          p.source_kind === 'live_cloud' &&
          p.enabled !== false &&
          p.configured &&
          p.model_configured &&
          p.model_eligibility === 'verified_free' &&
          p.last_error_code !== 'INVALID_CREDENTIALS',
      ),
    [providers],
  );
  const activeProv = liveReadyProviders[0];
  const effectiveModelLabel = manualModel?.trim() || activeProv?.model || 'none';
  const activeConv = useMemo(
    () => conversations.find((c) => c.conversation_id === activeConversationId) || null,
    [conversations, activeConversationId],
  );

  useEffect(() => {
    const el = scrollRef.current;
    if (!el || !stickToBottomRef.current) return;
    el.scrollTop = el.scrollHeight;
  }, [filteredMessages, sending]);

  const handleScroll = () => {
    const el = scrollRef.current;
    if (!el) return;
    stickToBottomRef.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80;
  };

  const handleSubmit = async () => {
    if (sending) return;
    const trimmed = draft.trim();
    if (!trimmed) {
      onValidationError('Empty command rejected — please enter a message or question.');
      return;
    }
    stickToBottomRef.current = true;
    setDraft('');
    await onSend(trimmed);
  };

  const handleCopy = async (content: string, idx: number) => {
    try {
      await navigator.clipboard.writeText(content);
      setCopiedIdx(idx);
      setTimeout(() => setCopiedIdx((prev) => (prev === idx ? null : prev)), 1500);
    } catch {
      onValidationError('Clipboard copy permission unavailable.');
    }
  };

  const handleSaveRename = async () => {
    if (!activeConversationId || !onRenameConversation) return;
    const trimmed = renameDraft.trim();
    if (!trimmed) {
      onValidationError('Conversation name cannot be empty.');
      return;
    }
    const ok = await onRenameConversation(activeConversationId, trimmed);
    if (ok) {
      setRenaming(false);
      setRenameDraft('');
    }
  };

  const handlePickNative = async () => {
    const res = await jarvisClient.pickDocument();
    if (res.cancelled) return;
    if (!res.ok || !res.contentBase64 || !res.filename) {
      onValidationError(res.message || res.errorCode || 'Document attach failed.');
      return;
    }
    onAttach({ filename: res.filename, sizeBytes: res.sizeBytes || 0, contentBase64: res.contentBase64 });
  };

  const handleFileInput = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    if (file.size > 5 * 1024 * 1024) {
      onValidationError('Document exceeds 5 MB limit.');
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      const raw = String(reader.result || '');
      const b64 = raw.includes(',') ? raw.split(',')[1] : raw;
      onAttach({ filename: file.name, sizeBytes: file.size, contentBase64: b64 });
    };
    reader.onerror = () => onValidationError('Could not read selected file.');
    reader.readAsDataURL(file);
  };

  const egressSummary =
    privacyMode === 'local_only'
      ? 'Local Only — cloud ko kuch bhi nahi bheja jayega'
      : privacyMode === 'private_session'
        ? 'Private Session — content local rahega (no cloud upload)'
        : activeProv
          ? `${includeSafeHistory ? 'Current + safe history' : 'Current prompt only'} → ${activeProv.display_name || activeProv.provider_id} (${effectiveModelLabel})`
          : 'Cloud Chat selected — no verified_free provider ready';

  return (
    <>
      <div className="panel-header">
        <span className="panel-title">Chat &amp; Docs</span>
        <div className="toolbar-group">
          <button type="button" className="btn btn-xs" onClick={onNewConversation}>
            + New
          </button>
          <select
            aria-label="Conversation switcher"
            className="select-sm"
            value={activeConversationId || ''}
            onChange={(e) => {
              if (e.target.value) void onSelectConversation(e.target.value);
            }}
          >
            <option value="">Current Session</option>
            {conversations.map((c) => (
              <option key={c.conversation_id} value={c.conversation_id}>
                {c.title}
              </option>
            ))}
          </select>
          {activeConversationId && onRenameConversation && !renaming && (
            <button
              type="button"
              className="btn btn-xs"
              data-testid="rename-conv-btn"
              onClick={() => {
                setRenameDraft(activeConv?.title || '');
                setRenaming(true);
              }}
            >
              Rename
            </button>
          )}
        </div>
      </div>

      {renaming && (
        <div style={{ padding: '6px 12px', borderBottom: '1px solid var(--border)', display: 'flex', gap: 6 }}>
          <input
            type="text"
            className="input"
            aria-label="New conversation title"
            data-testid="rename-conv-input"
            placeholder="Conversation title..."
            value={renameDraft}
            onChange={(e) => setRenameDraft(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') void handleSaveRename();
              else if (e.key === 'Escape') setRenaming(false);
            }}
          />
          <button type="button" className="btn btn-xs btn-active" data-testid="rename-conv-save" onClick={() => void handleSaveRename()}>
            Save
          </button>
          <button type="button" className="btn btn-xs" onClick={() => setRenaming(false)}>
            Cancel
          </button>
        </div>
      )}

      {/* Explicit Privacy & Outbound Context Bar */}
      <div className="chat-privacy-bar" data-testid="chat-privacy-bar">
        <div className="card-row" style={{ gap: 6 }}>
          <span
            className={`pill mono ${privacyMode === 'cloud_chat' && activeProv ? 'pill-ok' : privacyMode === 'private_session' ? 'pill-warn' : ''}`}
            data-testid="provider-status-pill"
          >
            {privacyMode === 'local_only'
              ? 'LOCAL ONLY'
              : privacyMode === 'private_session'
                ? 'PRIVATE SESSION'
                : activeProv
                  ? `CLOUD: ${effectiveModelLabel.split('/').pop()}`
                  : 'CLOUD: UNCONFIGURED'}
          </span>
          {lastResponseAt && (
            <span className="muted mono" data-testid="last-response-time">
              Last OK: {lastResponseAt}
            </span>
          )}
        </div>
        <div className="muted" style={{ fontSize: 11 }} data-testid="egress-summary">
          {egressSummary}
        </div>
      </div>

      <div style={{ padding: '7px 12px', borderBottom: '1px solid var(--border)', display: 'flex', gap: 6 }}>
        <input
          type="text"
          className="input"
          aria-label="Search chat history"
          placeholder="Search chat history..."
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
        />
        {searchQuery && (
          <button type="button" className="btn btn-xs" onClick={() => setSearchQuery('')}>
            Clear
          </button>
        )}
      </div>

      <div className="panel-scroll" data-testid="chat-messages" ref={scrollRef} onScroll={handleScroll}>
        {errorBanner && (
          <div className="card" style={{ borderColor: 'var(--danger)', color: 'var(--danger)' }} role="alert">
            <div className="card-row">
              <span className="muted" style={{ color: 'var(--danger)' }}>{errorBanner}</span>
              {onRetryLast && messages.some((m) => m.role === 'user') && !sending && (
                <button type="button" className="btn btn-xs" data-testid="retry-last-btn" onClick={() => void onRetryLast()}>
                  Retry
                </button>
              )}
            </div>
          </div>
        )}

        {processingAttachment && (
          <div className="card" data-testid="doc-processing-indicator">
            <span className="mono muted">Extracting &amp; analyzing document content locally...</span>
          </div>
        )}

        {searchQuery.trim() && filteredMessages.length === 0 ? (
          <div className="card" data-testid="chat-no-match">
            <strong>No matching messages found</strong>
            <span className="muted">Query &quot;{searchQuery.trim()}&quot; se koi chat history match nahi hui.</span>
          </div>
        ) : filteredMessages.length === 0 ? (
          <div className="card">
            <strong>Ready</strong>
            <span className="muted">
              Hinglish, Hindi ya English mein sawaal poochhein (target: {target}), ya document attach karke local Q&amp;A karein.
            </span>
          </div>
        ) : (
          filteredMessages.map((m, idx) => {
            const isLastAssistant = m.role === 'assistant' && idx === filteredMessages.length - 1;
            const hasDiag = Boolean(m.model || m.ttftMs !== undefined || m.routeReason || m.privacyMode);
            return (
              <div key={m.message_id ?? idx} className={`msg-bubble ${m.role === 'user' ? 'msg-user' : 'msg-assistant'}`}>
                {m.role === 'assistant' ? (
                  <SafeMarkdown text={m.content} />
                ) : (
                  <div className="msg-user-text">{m.content}</div>
                )}

                <div className="msg-meta-row">
                  <span className="msg-label">
                    {m.role === 'user' ? 'You' : shortSourceLabel(m)}
                  </span>
                  <div className="msg-actions">
                    {m.role === 'user' && !sending && (
                      <button
                        type="button"
                        className="msg-act-btn"
                        data-testid={`edit-resend-${idx}`}
                        onClick={() => setDraft(m.content)}
                      >
                        Edit
                      </button>
                    )}
                    {m.role === 'assistant' && hasDiag && (
                      <button
                        type="button"
                        className="msg-act-btn"
                        data-testid={`diag-toggle-${idx}`}
                        onClick={() => setExpandedDiag((prev) => (prev === idx ? null : idx))}
                      >
                        {expandedDiag === idx ? 'Hide info' : 'Details'}
                      </button>
                    )}
                    {isLastAssistant && onRegenerateLast && !sending && (
                      <button
                        type="button"
                        className="msg-act-btn"
                        data-testid="regenerate-last-btn"
                        onClick={() => void onRegenerateLast()}
                      >
                        Regen
                      </button>
                    )}
                    {m.role === 'assistant' && m.content && onSpeakMessage && (
                      <button
                        type="button"
                        className="msg-act-btn"
                        data-testid={`speak-msg-${idx}`}
                        onClick={() => void onSpeakMessage(m.content)}
                      >
                        Speak
                      </button>
                    )}
                    {m.role === 'assistant' && m.content && (
                      <button
                        type="button"
                        className="msg-act-btn"
                        data-testid={`copy-msg-${idx}`}
                        onClick={() => void handleCopy(m.content, idx)}
                      >
                        {copiedIdx === idx ? 'Copied' : 'Copy'}
                      </button>
                    )}
                  </div>
                </div>

                {m.role === 'assistant' && expandedDiag === idx && (
                  <div className="msg-diag mono" data-testid={`msg-diag-${idx}`}>
                    <div>provenance: {m.provenance || 'jarvis_core'} • mode: {m.privacyMode || privacyMode}</div>
                    {m.providerId && <div>provider: {m.providerId} • model: {m.model || 'default'}</div>}
                    {m.ttftMs !== undefined && <div>ttft: {m.ttftMs} ms • {m.buffered ? 'buffered' : 'incremental stream'}</div>}
                    {m.sentCount !== undefined && (
                      <div>sent_msgs: {m.sentCount} • excluded: {(m.excludedSources || []).join(', ') || 'none'}</div>
                    )}
                    {m.routeReason && <div>route: {m.routeReason}</div>}
                  </div>
                )}
              </div>
            );
          })
        )}
      </div>

      <div className="chat-composer">
        {(onStartMic || onStopPlayback) && (
          <div className="voice-bar" data-testid="voice-bar">
            <div className="toolbar-group" style={{ gap: 5 }}>
              {onStartMic && !micActive && (
                <button
                  type="button"
                  className="btn btn-xs"
                  data-testid="mic-record-btn"
                  onClick={() => void onStartMic()}
                >
                  Mic
                </button>
              )}
              {onStopMic && micActive && (
                <button
                  type="button"
                  className="btn btn-xs btn-danger"
                  data-testid="mic-stop-btn"
                  onClick={() => void onStopMic()}
                >
                  Stop Mic
                </button>
              )}
              {onCancelMic && micActive && (
                <button
                  type="button"
                  className="btn btn-xs"
                  data-testid="mic-cancel-btn"
                  onClick={onCancelMic}
                >
                  Cancel
                </button>
              )}
              {playbackActive && onTogglePausePlayback && (
                <button
                  type="button"
                  className="btn btn-xs"
                  data-testid="voice-pause-btn"
                  onClick={onTogglePausePlayback}
                >
                  {playbackPaused ? 'Resume' : 'Pause'}
                </button>
              )}
              {playbackActive && onStopPlayback && (
                <button
                  type="button"
                  className="btn btn-xs btn-danger"
                  data-testid="voice-stop-btn"
                  onClick={onStopPlayback}
                >
                  Stop Voice
                </button>
              )}
            </div>

            <div className="voice-meter-track" title="Live RMS level (mic or playback)">
              <div
                className={`voice-meter-fill ${micActive ? 'meter-mic' : playbackActive ? 'meter-tts' : ''}`}
                data-testid="voice-rms-meter"
                style={{ width: `${Math.round(Math.min(1, micActive ? micLevel : audioLevel) * 100)}%` }}
              />
            </div>

            <span className="muted mono" style={{ fontSize: 10 }} data-testid="voice-privacy-chip">
              {micPermissionDenied
                ? 'MIC_PERMISSION_REQUIRED'
                : micActive
                  ? 'LISTENING'
                  : voiceState === 'transcribing'
                    ? 'TRANSCRIBING'
                    : playbackActive
                      ? 'SPEAKING'
                      : voiceState === 'synthesizing'
                        ? 'SYNTH...'
                        : voiceState === 'interrupted'
                          ? 'INTERRUPTED'
                          : sending
                            ? 'THINKING'
                            : `${ttsReady ? 'SAPI' : 'NO-TTS'} • ${
                                privacyMode === 'local_only' || privacyMode === 'private_session'
                                  ? 'Audio:Local'
                                  : explicitAudioConsent && sttReady
                                    ? 'STT:Cloud'
                                    : sttReady
                                      ? 'Consent:OFF'
                                      : 'STT:OFF'
                              }`}
            </span>
          </div>
        )}

        {voiceError && (
          <div className="muted mono" style={{ color: 'var(--warn)', fontSize: 11 }} data-testid="chat-voice-error">
            {voiceError}
          </div>
        )}

        {transcriptDraft && onChangeTranscriptDraft && (
          <div className="transcript-card" data-testid="transcript-preview-card">
            <div className="card-row">
              <span className="mono" style={{ fontSize: 10, color: 'var(--accent)' }}>Edit transcript before sending:</span>
              {onClearTranscript && (
                <button type="button" className="btn btn-xs" onClick={onClearTranscript}>
                  Discard
                </button>
              )}
            </div>
            <input
              type="text"
              className="input"
              aria-label="Editable voice transcript"
              data-testid="transcript-edit-input"
              value={transcriptDraft}
              onChange={(e) => onChangeTranscriptDraft(e.target.value)}
            />
            <button
              type="button"
              className="btn btn-xs btn-active"
              data-testid="transcript-send-btn"
              disabled={sending}
              onClick={() => {
                const txt = transcriptDraft.trim();
                if (!txt) return;
                onClearTranscript?.();
                void onSend(txt);
              }}
            >
              Send Transcript
            </button>
          </div>
        )}

        {attachment && (
          <div className="card-row pill pill-ok" data-testid="attached-doc-chip">
            <span>{attachment.filename} ({Math.max(1, Math.round(attachment.sizeBytes / 1024))} KB) — local Q&amp;A</span>
            <button type="button" className="btn btn-xs" style={{ padding: '1px 6px' }} onClick={() => onAttach(null)}>
              ✕
            </button>
          </div>
        )}

        <textarea
          className="textarea"
          aria-label="Command input"
          data-testid="chat-input"
          placeholder="Ask JARVIS or give a command... (Enter to send, Shift+Enter newline)"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault();
              void handleSubmit();
            }
          }}
        />

        <div className="card-row" style={{ gap: 6 }}>
          <div className="toolbar-group">
            <button type="button" className="btn btn-xs" onClick={() => (window.jarvisApi?.isElectron ? void handlePickNative() : fileInputRef.current?.click())}>
              Attach
            </button>
            <input
              ref={fileInputRef}
              type="file"
              data-testid="doc-file-input"
              accept=".txt,.md,.csv,.json,.pdf,.docx,.xlsx"
              style={{ display: 'none' }}
              onChange={handleFileInput}
            />
            <select
              aria-label="Privacy mode"
              data-testid="privacy-mode-select"
              className="select-sm"
              style={{ fontSize: 11, padding: '3px 6px' }}
              value={privacyMode}
              onChange={(e) => onChangePrivacyMode(e.target.value as PrivacyMode)}
            >
              <option value="local_only">Local Only</option>
              <option value="cloud_chat">Cloud Chat</option>
              <option value="private_session">Private Session</option>
            </select>
            {privacyMode === 'cloud_chat' && (
              <label className="muted" style={{ display: 'inline-flex', alignItems: 'center', gap: 3, fontSize: 10, cursor: 'pointer' }} title="Include clean same-session cloud turns only (never memory/telemetry/docs)">
                <input
                  type="checkbox"
                  data-testid="safe-history-toggle"
                  checked={includeSafeHistory}
                  onChange={(e) => onToggleSafeHistory(e.target.checked)}
                />
                Safe history
              </label>
            )}
          </div>
          <div className="toolbar-group">
            {sending && onStopStream && (
              <button type="button" className="btn btn-xs btn-danger" data-testid="stop-generation-btn" onClick={() => void onStopStream()}>
                Stop
              </button>
            )}
            <button type="button" className="btn btn-active" data-testid="chat-send-btn" disabled={sending} onClick={() => void handleSubmit()}>
              {sending ? (streamStatus || '...') : 'Send'}
            </button>
          </div>
        </div>
      </div>
    </>
  );
};
