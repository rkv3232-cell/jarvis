import React, { useEffect, useMemo, useRef, useState } from 'react';
import type {
  ConversationItem,
  ConversationMessage,
  DocumentAttachment,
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
  allowCloudChat: boolean;
  providers?: ProviderCapItem[];
  lastResponseAt?: string | null;
  onToggleCloudChat: (next: boolean) => void;
  onAttach: (doc: DocumentAttachment | null) => void;
  onSend: (text: string) => Promise<void>;
  onRetryLast?: () => Promise<void>;
  onStopStream?: () => Promise<void>;
  streamStatus?: string | null;
  onSelectConversation: (convId: string) => Promise<void>;
  onRenameConversation?: (convId: string, title: string) => Promise<boolean>;
  onNewConversation: () => void;
  onValidationError: (msg: string) => void;
}

function provenanceBadge(prov?: string): string {
  if (!prov) return '';
  if (prov.includes('qa_fixture')) return `🧪 QA FIXTURE • ${prov}`;
  if (prov.includes('mocked')) return `🧪 MOCKED • ${prov}`;
  if (prov.includes('model_generated')) return `☁️ LIVE CLOUD • ${prov}`;
  if (prov.includes('document_content')) return '📄 DOCUMENT RETRIEVAL';
  if (prov.includes('provider_error') || prov.includes('partial_error')) return '⚠️ PROVIDER UNAVAILABLE';
  if (prov.includes('cancelled')) return '⏹ CANCELLED';
  if (prov.includes('memory')) return '🧠 MEMORY';
  return `⚡ LOCAL DETERMINISTIC • ${prov}`;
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
  allowCloudChat,
  providers = [],
  lastResponseAt,
  onToggleCloudChat,
  onAttach,
  onSend,
  onRetryLast,
  onStopStream,
  streamStatus,
  onSelectConversation,
  onRenameConversation,
  onNewConversation,
  onValidationError,
}) => {
  const [draft, setDraft] = useState('');
  const [searchQuery, setSearchQuery] = useState('');
  const [copiedIdx, setCopiedIdx] = useState<number | null>(null);
  const [renaming, setRenaming] = useState(false);
  const [renameDraft, setRenameDraft] = useState('');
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
  const qaFixtureProviders = useMemo(
    () => providers.filter((p) => p.source_kind && p.source_kind !== 'live_cloud' && p.configured),
    [providers],
  );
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

  return (
    <>
      <div className="panel-header">
        <span className="panel-title">Chat &amp; Docs</span>
        <div className="toolbar-group">
          <button type="button" className="btn" onClick={onNewConversation}>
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
                {c.title.slice(0, 22)}
              </option>
            ))}
          </select>
          {activeConversationId && onRenameConversation && !renaming && (
            <button
              type="button"
              className="btn"
              data-testid="conv-rename-open-btn"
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

      {renaming && activeConversationId && (
        <div style={{ padding: '6px 12px', borderBottom: '1px solid var(--border)', display: 'flex', gap: 6 }}>
          <input
            type="text"
            className="input"
            aria-label="New conversation title"
            data-testid="conv-rename-input"
            placeholder="Enter conversation title..."
            value={renameDraft}
            onChange={(e) => setRenameDraft(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') void handleSaveRename();
              if (e.key === 'Escape') setRenaming(false);
            }}
          />
          <button type="button" className="btn btn-active" data-testid="conv-rename-save-btn" onClick={() => void handleSaveRename()}>
            Save
          </button>
          <button type="button" className="btn" onClick={() => setRenaming(false)}>
            Cancel
          </button>
        </div>
      )}

      <div style={{ padding: '6px 12px', borderBottom: '1px solid var(--border)', display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 6, flexWrap: 'wrap' }}>
        <span
          className={`pill mono ${liveReadyProviders.length > 0 ? 'pill-ok' : 'pill-warn'}`}
          data-testid="provider-status-pill"
        >
          {liveReadyProviders.length > 0
            ? `LIVE CLOUD: ${liveReadyProviders[0].provider_id}${liveReadyProviders[0].model ? ` / ${liveReadyProviders[0].model}` : ''}`
            : qaFixtureProviders.length > 0
              ? `QA FIXTURE (${qaFixtureProviders[0].provider_id}) • NO LIVE KEY`
              : 'AI Configuration Required'}
        </span>
        {lastResponseAt && (
          <span className="muted mono" data-testid="last-response-time">
            Last OK: {lastResponseAt}
          </span>
        )}
      </div>

      <div style={{ padding: '8px 12px', borderBottom: '1px solid var(--border)', display: 'flex', gap: 6 }}>
        <input
          type="text"
          className="input"
          aria-label="Search chat history"
          placeholder="Search chat history..."
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
        />
        {searchQuery && (
          <button type="button" className="btn" onClick={() => setSearchQuery('')}>
            Clear
          </button>
        )}
      </div>

      <div
        className="panel-scroll"
        data-testid="chat-messages"
        ref={scrollRef}
        onScroll={handleScroll}
      >
        {errorBanner && (
          <div className="card" style={{ borderColor: 'var(--danger)', color: 'var(--danger)' }} role="alert">
            <div className="card-row">
              <span className="muted" style={{ color: 'var(--danger)' }}>{errorBanner}</span>
              {onRetryLast && messages.some((m) => m.role === 'user') && !sending && (
                <button
                  type="button"
                  className="btn"
                  data-testid="retry-last-btn"
                  onClick={() => void onRetryLast()}
                >
                  Retry
                </button>
              )}
            </div>
          </div>
        )}

        {processingAttachment && (
          <div className="card" data-testid="doc-processing-indicator">
            <span className="mono muted">⏳ Extracting &amp; analyzing document content...</span>
          </div>
        )}

        {searchQuery.trim() && filteredMessages.length === 0 ? (
          <div className="card" data-testid="chat-no-match">
            <strong>No matching messages found</strong>
            <span className="muted">Query "{searchQuery.trim()}" se koi chat history match nahi hui.</span>
          </div>
        ) : filteredMessages.length === 0 ? (
          <div className="card">
            <strong>Ready, Sir.</strong>
            <span className="muted">
              Hindi, Hinglish ya English mein command dein (target: {target}), ya document attach karke Q&amp;A poochhein.
            </span>
          </div>
        ) : (
          filteredMessages.map((m, idx) => (
            <div key={m.message_id ?? idx} className={`msg-bubble ${m.role === 'user' ? 'msg-user' : 'msg-assistant'}`}>
              <div>{m.content}</div>
              <div className="msg-meta" style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}>
                <span>
                  {m.role === 'user' ? 'Sir' : 'JARVIS'}
                  {m.provenance ? ` • ${provenanceBadge(m.provenance)}` : ''}
                </span>
                {m.role === 'assistant' && m.content && (
                  <button
                    type="button"
                    className="btn"
                    style={{ padding: '1px 6px', fontSize: 10, whiteSpace: 'nowrap', flexShrink: 0 }}
                    data-testid={`copy-msg-${idx}`}
                    onClick={() => void handleCopy(m.content, idx)}
                  >
                    {copiedIdx === idx ? 'Copied' : 'Copy'}
                  </button>
                )}
              </div>
            </div>
          ))
        )}
      </div>

      <div style={{ padding: '10px 12px', borderTop: '1px solid var(--border)', display: 'flex', flexDirection: 'column', gap: 6 }}>
        {attachment && (
          <div className="card-row pill pill-ok" data-testid="attached-doc-chip">
            <span>{attachment.filename} ({Math.max(1, Math.round(attachment.sizeBytes / 1024))} KB)</span>
            <button type="button" className="btn" style={{ padding: '1px 6px' }} onClick={() => onAttach(null)}>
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

        <div className="card-row">
          <div className="toolbar-group">
            <button type="button" className="btn" onClick={() => (window.jarvisApi?.isElectron ? void handlePickNative() : fileInputRef.current?.click())}>
              Attach Doc
            </button>
            <input
              ref={fileInputRef}
              type="file"
              data-testid="doc-file-input"
              accept=".txt,.md,.csv,.json,.pdf,.docx,.xlsx"
              style={{ display: 'none' }}
              onChange={handleFileInput}
            />
            <label className="muted" style={{ display: 'inline-flex', alignItems: 'center', gap: 4, cursor: 'pointer' }}>
              <input
                type="checkbox"
                data-testid="cloud-chat-toggle"
                checked={allowCloudChat}
                onChange={(e) => onToggleCloudChat(e.target.checked)}
              />
              Cloud AI
            </label>
          </div>
          <div className="toolbar-group">
            {sending && onStopStream && (
              <button
                type="button"
                className="btn btn-danger"
                data-testid="stop-generation-btn"
                onClick={() => void onStopStream()}
              >
                Stop Gen
              </button>
            )}
            <button
              type="button"
              className="btn btn-active"
              data-testid="chat-send-btn"
              disabled={sending}
              onClick={() => void handleSubmit()}
            >
              {sending ? (streamStatus || 'Streaming...') : 'Send'}
            </button>
          </div>
        </div>
      </div>
    </>
  );
};
