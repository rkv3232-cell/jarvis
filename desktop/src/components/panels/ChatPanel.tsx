import React, { useMemo, useRef, useState } from 'react';
import type {
  ConversationItem,
  ConversationMessage,
  DocumentAttachment,
  TargetDevice,
} from '../../types';
import { jarvisClient } from '../../services/jarvisClient';

interface ChatPanelProps {
  messages: ConversationMessage[];
  conversations: ConversationItem[];
  activeConversationId: string | null;
  target: TargetDevice;
  sending: boolean;
  errorBanner: string | null;
  attachment: DocumentAttachment | null;
  allowCloudChat: boolean;
  onToggleCloudChat: (next: boolean) => void;
  onAttach: (doc: DocumentAttachment | null) => void;
  onSend: (text: string) => Promise<void>;
  onStopStream?: () => Promise<void>;
  streamStatus?: string | null;
  onSelectConversation: (convId: string) => Promise<void>;
  onNewConversation: () => void;
  onValidationError: (msg: string) => void;
}

export const ChatPanel: React.FC<ChatPanelProps> = ({
  messages,
  conversations,
  activeConversationId,
  target,
  sending,
  errorBanner,
  attachment,
  allowCloudChat,
  onToggleCloudChat,
  onAttach,
  onSend,
  onStopStream,
  streamStatus,
  onSelectConversation,
  onNewConversation,
  onValidationError,
}) => {
  const [draft, setDraft] = useState('');
  const [searchQuery, setSearchQuery] = useState('');
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const filteredMessages = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return messages;
    return messages.filter((m) => m.content.toLowerCase().includes(q));
  }, [messages, searchQuery]);

  const handleSubmit = async () => {
    if (sending) return;
    const trimmed = draft.trim();
    if (!trimmed) {
      onValidationError('Empty command rejected — please enter a message or question.');
      return;
    }
    setDraft('');
    await onSend(trimmed);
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
        <span className="panel-title">Chat &amp; Documents</span>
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
        </div>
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

      <div className="panel-scroll" data-testid="chat-messages">
        {errorBanner && (
          <div className="card" style={{ borderColor: 'var(--danger)', color: 'var(--danger)' }} role="alert">
            <span className="muted" style={{ color: 'var(--danger)' }}>{errorBanner}</span>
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
              <div className="msg-meta">
                {m.role === 'user' ? 'Sir' : 'JARVIS'}
                {m.provenance ? ` • ${m.provenance}` : ''}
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
