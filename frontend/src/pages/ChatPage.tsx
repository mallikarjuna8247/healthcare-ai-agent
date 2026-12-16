import { useState, useEffect, useRef, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { api } from '../lib/api';
import { Button, Input } from '../components/ui';
import { LoadingDots } from '../components/ui/LoadingSpinner';
import { Modal } from '../components/ui/Modal';
import { cn, formatRelativeTime } from '../lib/utils';
import type { ChatStreamChunk, Conversation, Message } from '../types';
import {
  Send,
  Bot,
  User,
  ChevronLeft,
  ChevronRight,
  Copy,
  Check,
  Paperclip,
  Mic,
  RefreshCw,
  Trash2,
  Edit3,
  Download,
  Share2,
  Plus,
} from 'lucide-react';

export function ChatPage() {
  const { user, isAuthenticated } = useAuth();
  const { conversationId } = useParams<{ conversationId?: string }>();
  const navigate = useNavigate();

  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [messages, setMessages] = useState<Message[]>([]);
  const [currentConversation, setCurrentConversation] = useState<Conversation | null>(null);
  const [inputValue, setInputValue] = useState('');
  const [isStreaming, setIsStreaming] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [showSidebar, setShowSidebar] = useState(true);
  const [showNewChatModal, setShowNewChatModal] = useState(false);
  const [newChatTitle, setNewChatTitle] = useState('');
  const [agentType, setAgentType] = useState<string>('patient_assistant');
  const [sidebarWidth, setSidebarWidth] = useState(320);
  const [editingConversationId, setEditingConversationId] = useState<string | null>(null);
  const [editTitle, setEditTitle] = useState('');

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const sidebarResizeRef = useRef<HTMLDivElement>(null);
  const isResizing = useRef(false);

  // Scroll to bottom
  const scrollToBottom = useCallback(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, []);

  useEffect(() => {
    scrollToBottom();
  }, [messages, scrollToBottom]);

  // Load conversations on mount
  useEffect(() => {
    loadConversations();
  }, []);

  // Load specific conversation if ID provided
  useEffect(() => {
    if (conversationId) {
      loadConversation(conversationId);
    }
  }, [conversationId]);

  const loadConversations = async () => {
    try {
      const data = await api.listConversations({ limit: 50 });

      console.log('[Chat Debug] API response:', data);
      console.log('[Chat Debug] Is array:', Array.isArray(data));
      console.log('[Chat Debug] Conversation count:', data?.length);

      setConversations(data);
    } catch (error) {
      console.error('Failed to load conversations:', error);
    } finally {
      setIsLoading(false);
    }
  };

  const loadConversation = async (id: string) => {
    try {
      const [conv, msgs] = await Promise.all([
        api.getConversation(id),
        api.listMessages(id, { limit: 100 }),
      ]);
      setCurrentConversation(conv);
      setMessages(msgs);
    } catch (error) {
      console.error('Failed to load conversation:', error);
    }
  };

  const createConversation = async () => {
    if (!newChatTitle.trim()) return;
    try {
      const conv = await api.createConversation({
        title: newChatTitle,
        agent_type: agentType,
      });
      setConversations((prev) => [conv, ...prev]);
      setCurrentConversation(conv);
      setMessages([]);
      setShowNewChatModal(false);
      setNewChatTitle('');
      navigate(`/chat/${conv.id}`, { replace: true });
    } catch (error) {
      console.error('Failed to create conversation:', error);
    }
  };

  const handleSendMessage = async (e?: React.FormEvent) => {
    e?.preventDefault();
    if (!inputValue.trim() || isStreaming) return;

    let assistantMessageId = '';

    const userMessage: Message = {
      id: `temp-${Date.now()}`,
      conversation_id: currentConversation?.id || '',
      user_id: user?.id || '',
      role: 'user',
      content: inputValue,
      tool_calls: null,
      tool_call_id: null,
      metadata: {},
      token_count: null,
      model_used: null,
      created_at: new Date().toISOString(),
    };

    setMessages((prev) => [...prev, userMessage]);
    const sentMessage = inputValue;
    setInputValue('');
    setIsStreaming(true);

    try {
      let conversationId = currentConversation?.id;

      if (!conversationId) {
        // Create new conversation
        const conv = await api.createConversation({
          agent_type: agentType,
        });
        conversationId = conv.id;
        setCurrentConversation(conv);
        setConversations((prev) => [conv, ...prev]);
        navigate(`/chat/${conv.id}`, { replace: true });
      }

      // Stream response
      assistantMessageId = `temp-${Date.now() + 1}`;

      const assistantMessage: Message = {
        id: assistantMessageId,
        conversation_id: conversationId,
        user_id: user?.id || '',
        role: 'assistant',
        content: '',
        tool_calls: null,
        tool_call_id: null,
        metadata: { citations: [] },
        token_count: null,
        model_used: null,
        created_at: new Date().toISOString(),
      };

      setMessages((prev) => [...prev, assistantMessage]);

      if (isAuthenticated) {
        for await (const chunk of api.chatStream({ message: sentMessage, conversation_id: conversationId, agent_type: agentType })) {
          handleStreamChunk(chunk, assistantMessageId);
        }
      } else {
        for await (const chunk of api.chatStreamAnonymous({ message: sentMessage, conversation_id: conversationId, agent_type: agentType })) {
          handleStreamChunk(chunk, assistantMessageId);
        }
      }

      // Update conversation in list
      if (currentConversation) {
        setConversations((prev) =>
          prev.map((c) => (c.id === currentConversation.id ? { ...c, updated_at: new Date().toISOString() } : c))
        );
      }
    } catch (error) {
      console.error('Chat error:', error);
      setMessages((prev) =>
        prev.map((m) =>
          m.id === assistantMessageId
            ? { ...m, content: 'Sorry, I encountered an error. Please try again.' }
            : m
        )
      );
    } finally {
      setIsStreaming(false);
    }
  };

  const handleStreamChunk = (chunk: ChatStreamChunk, messageId: string) => {
    if (chunk.type === 'content' && chunk.content) {
      setMessages((prev) =>
        prev.map((m) =>
          m.id === messageId ? { ...m, content: m.content + chunk.content } : m
        )
      );
    } else if (chunk.type === 'tool_call' && Array.isArray(chunk.tool_calls)) {
      const newToolCalls = chunk.tool_calls ?? [];
      setMessages((prev) =>
        prev.map((m) =>
          m.id === messageId
            ? { ...m, tool_calls: [...(m.tool_calls || []), ...newToolCalls] }
            : m
        )
      );
    } else if (chunk.type === 'done') {
      setMessages((prev) =>
        prev.map((m) =>
          m.id === messageId
            ? {
                ...m,
                metadata: {
                  ...m.metadata,
                  ...chunk.metadata,
                  token_count: chunk.metadata?.token_count,
                  citations: chunk.metadata?.citations ?? m.metadata?.citations,
                },
              }
            : m
        )
      );
    }
  };

  const deleteConversation = async (id: string) => {
    try {
      await api.deleteConversation(id);
      setConversations((prev) => prev.filter((c) => c.id !== id));
      if (currentConversation?.id === id) {
        setCurrentConversation(null);
        setMessages([]);
        navigate('/chat', { replace: true });
      }
    } catch (error) {
      console.error('Failed to delete conversation:', error);
    }
  };

  const updateConversationTitle = async (id: string, title: string) => {
    try {
      await api.updateConversation(id, { title });
      setConversations((prev) => prev.map((c) => (c.id === id ? { ...c, title } : c)));
      if (currentConversation?.id === id) {
        setCurrentConversation((prev) => (prev ? { ...prev, title } : null));
      }
      setEditingConversationId(null);
    } catch (error) {
      console.error('Failed to update conversation:', error);
    }
  };

  const startNewChat = () => {
    setCurrentConversation(null);
    setMessages([]);
    setShowNewChatModal(true);
    navigate('/chat', { replace: true });
  };

  const handleSidebarResize = (e: React.MouseEvent) => {
    isResizing.current = true;
    const startX = e.clientX;
    const startWidth = sidebarWidth;

    const onMouseMove = (moveEvent: MouseEvent) => {
      if (!isResizing.current) return;
      const newWidth = Math.max(240, Math.min(500, startWidth + (moveEvent.clientX - startX)));
      setSidebarWidth(newWidth);
    };

    const onMouseUp = () => {
      isResizing.current = false;
      document.removeEventListener('mousemove', onMouseMove);
      document.removeEventListener('mouseup', onMouseUp);
    };

    document.addEventListener('mousemove', onMouseMove);
    document.addEventListener('mouseup', onMouseUp);
  };

  return (
    <div className="h-full min-h-0 flex">
      {/* Sidebar */}
      <aside
        className={cn(
          'bg-slate-950 border-r border-slate-800 flex flex-col min-h-0 relative transition-all duration-200',
          !showSidebar && 'w-16'
        )}
        style={{
          width: showSidebar ? `${sidebarWidth}px` : '4rem',
          flexShrink: 0,
        }}
      >
        <div className="h-16 flex items-center justify-between px-4 border-b border-slate-800">
          {showSidebar && (
            <h2 className="text-lg font-bold text-white">Conversations</h2>
          )}
          <button
            onClick={() => setShowSidebar(!showSidebar)}
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition-colors"
            aria-label={showSidebar ? 'Collapse sidebar' : 'Expand sidebar'}
          >
            {showSidebar ? <ChevronLeft className="w-5 h-5" /> : <ChevronRight className="w-5 h-5" />}
          </button>
        </div>

        {showSidebar && (
          <>
            <div className="p-4 border-b border-slate-800">
              <Button variant="emerald" className="w-full" onClick={startNewChat} icon={<Plus className="w-4 h-4" />}>
                New Chat
              </Button>
            </div>

            <div className="flex-1 min-h-0 overflow-y-auto p-3 space-y-1">
              {conversations.length === 0 ? (
                <div className="text-center py-8 text-slate-500">
                  <Bot className="w-12 h-12 mx-auto mb-3 text-slate-700" />
                  <p className="text-sm">No conversations yet</p>
                  <p className="text-xs">Start a new chat to begin</p>
                </div>
              ) : (
                conversations.map((conv) => (
                  <div
                    key={conv.id}
                    className={cn(
                      'relative group',
                      currentConversation?.id === conv.id && 'bg-brand-500/10'
                    )}
                  >
                    <button
                      onClick={() => loadConversation(conv.id)}
                      className={cn(
                        'w-full min-h-[56px] px-3 py-2.5 rounded-lg text-left transition-colors',
                        'hover:bg-slate-800/50',
                        currentConversation?.id === conv.id ? 'bg-brand-500/10 text-white' : 'text-slate-300'
                      )}
                    >
                      <div className="flex items-center gap-2 mb-1">
                        <Bot className="w-4 h-4 text-brand-400 flex-shrink-0" />
                        <span className="text-sm font-medium truncate">
                          {conv.title || 'Untitled Conversation'}
                        </span>
                      </div>
                      <div className="flex items-center gap-2 text-xs text-slate-400">
                        <span className="truncate">{formatRelativeTime(conv.updated_at)}</span>
                        {conv.agent_type && (
                          <span className="px-1.5 py-0.5 bg-slate-800 rounded text-[0.6rem] uppercase">
                            {conv.agent_type.replace('_', ' ')}
                          </span>
                        )}
                      </div>
                    </button>

                    {/* Hover actions */}
                    <div className="absolute right-2 top-1/2 -translate-y-1/2 flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          setEditingConversationId(conv.id);
                          setEditTitle(conv.title || '');
                        }}
                        className="p-1.5 rounded text-slate-400 hover:text-white hover:bg-slate-800"
                        aria-label="Rename"
                      >
                        <Edit3 className="w-3.5 h-3.5" />
                      </button>
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          if (confirm('Delete this conversation?')) deleteConversation(conv.id);
                        }}
                        className="p-1.5 rounded text-slate-400 hover:text-red-400 hover:bg-slate-800"
                        aria-label="Delete"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>

                    {/* Inline edit */}
                    {editingConversationId === conv.id && (
                      <div className="absolute inset-0 flex items-center p-2 bg-slate-900 border border-brand-500 rounded-lg z-10">
                        <input
                          type="text"
                          value={editTitle}
                          onChange={(e) => setEditTitle(e.target.value)}
                          onKeyDown={(e) => {
                            if (e.key === 'Enter') updateConversationTitle(conv.id, editTitle);
                            if (e.key === 'Escape') setEditingConversationId(null);
                          }}
                          onBlur={() => updateConversationTitle(conv.id, editTitle)}
                          autoFocus
                          className="flex-1 bg-slate-800 border-none text-white text-sm px-2 py-1 rounded outline-none"
                        />
                      </div>
                    )}
                  </div>
                ))
              )}
            </div>
          </>
        )}

        {/* Resize handle */}
        {showSidebar && (
          <div
            ref={sidebarResizeRef}
            onMouseDown={handleSidebarResize}
            className="absolute right-0 top-0 h-full w-1 cursor-col-resize bg-slate-800 hover:bg-brand-500/50 transition-colors z-10"
            aria-label="Resize sidebar"
          />
        )}
      </aside>

      {/* Main Chat Area */}
      <main className="flex-1 flex flex-col min-w-0">
        {/* Chat Header */}
        <header className="h-16 border-b border-slate-800 bg-slate-950/80 backdrop-blur-md flex items-center justify-between px-6">
          <div className="flex items-center gap-4">
            {showSidebar && (
              <button
                onClick={() => setShowSidebar(false)}
                className="md:hidden p-2 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800"
              >
                <ChevronLeft className="w-5 h-5" />
              </button>
            )}
            <div>
              <h1 className="text-lg font-bold text-white">
                {currentConversation?.title || 'New Conversation'}
              </h1>
              <p className="text-xs text-slate-400">
                {currentConversation ? `${messages.length} messages • ${currentConversation.agent_type?.replace('_', ' ')}` : 'Start a new conversation'}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <select
              value={agentType}
              onChange={(e) => setAgentType(e.target.value)}
              className="glass-input px-3 py-1.5 text-sm rounded-lg w-48"
            >
              <option value="patient_assistant">Patient Assistant</option>
              <option value="doctor_assistant">Doctor Assistant</option>
              <option value="hospital_assistant">Hospital Assistant</option>
              <option value="document_intelligence">Document Intelligence</option>
            </select>

            {currentConversation && (
              <>
                <Button variant="ghost" size="sm" icon={<Download className="w-4 h-4" />} aria-label="Export" />
                <Button variant="ghost" size="sm" icon={<Share2 className="w-4 h-4" />} aria-label="Share" />
                <Button variant="ghost" size="sm" icon={<RefreshCw className="w-4 h-4" />} onClick={startNewChat} aria-label="New chat" />
              </>
            )}
          </div>
        </header>

        {/* Messages */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          {messages.length === 0 && !isStreaming && (
            <div className="flex-1 flex flex-col items-center justify-center text-center">
              <div className="w-20 h-20 rounded-full bg-brand-500/10 flex items-center justify-center mb-6">
                <Bot className="w-10 h-10 text-brand-400" />
              </div>
              <h2 className="text-xl font-semibold text-white mb-2">How can I help you today?</h2>
              <p className="text-slate-400 max-w-md mx-auto mb-8">
                Ask me about health conditions, medications, appointments, or any health-related questions.
                I'll provide evidence-based information with citations from medical literature.
              </p>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 max-w-md w-full">
                {[
                  'What are the symptoms of type 2 diabetes?',
                  'How does lisinopril work for high blood pressure?',
                  'When should I see a doctor for chest pain?',
                  'What are the side effects of metformin?',
                ].map((suggestion) => (
                  <button
                    key={suggestion}
                    onClick={() => {
                      setInputValue(suggestion);
                      handleSendMessage();
                    }}
                    className="glass-panel p-4 rounded-lg text-left hover:border-brand-500/50 transition-colors text-sm"
                  >
                    {suggestion}
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((message) => (
            <MessageBubble
              key={message.id}
              message={message}
              isStreaming={isStreaming && message.id.startsWith('temp-') && message.role === 'assistant'}
            />
          ))}

          {isStreaming && (
            <div className="flex items-end gap-3">
              <div className="w-8 h-8 rounded-full bg-brand-500/20 flex items-center justify-center flex-shrink-0">
                <Bot className="w-5 h-5 text-brand-400" />
              </div>
              <div className="glass-panel p-4 rounded-2xl rounded-br-md max-w-[70%]">
                <LoadingDots />
              </div>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>

        {/* Input Area */}
        <div className="border-t border-slate-800 p-4 bg-slate-950/50">
          <form onSubmit={handleSendMessage} className="flex items-end gap-3">
            <div className="flex-1 relative">
              <textarea
                ref={textareaRef}
                value={inputValue}
                onChange={(e) => setInputValue(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    handleSendMessage();
                  }
                }}
                placeholder={isStreaming ? 'Waiting for response...' : 'Type your message... (Shift+Enter for new line)'}
                disabled={isStreaming}
                className="w-full glass-input px-4 py-3 rounded-2xl resize-none min-h-[52px] max-h-48 pr-12"
                rows={1}
                aria-label="Chat message"
              />
              <div className="absolute bottom-2 right-2 flex items-center gap-1">
                <Button variant="ghost" size="sm" icon={<Paperclip className="w-4 h-4" />} aria-label="Attach file" disabled />
                <Button variant="ghost" size="sm" icon={<Mic className="w-4 h-4" />} aria-label="Voice input" disabled />
              </div>
            </div>
            <Button
              type="submit"
              variant="brand"
              size="lg"
              disabled={!inputValue.trim() || isStreaming}
              className="h-12 w-12 !p-0 rounded-xl flex-shrink-0"
              aria-label="Send message"
            >
              <Send className="w-5 h-5" />
            </Button>
          </form>
          <p className="text-xs text-slate-500 text-center mt-2">
            Powered by Healthcare AI Agent • Responses are for informational purposes only
          </p>
        </div>
      </main>

      {/* New Chat Modal */}
      <Modal
        isOpen={showNewChatModal}
        onClose={() => setShowNewChatModal(false)}
        title="Start New Conversation"
        size="sm"
      >
        <div className="space-y-4">
          <Input
            label="Conversation Title (optional)"
            value={newChatTitle}
            onChange={(e: React.ChangeEvent<HTMLInputElement>) => setNewChatTitle(e.target.value)}
            placeholder="e.g., Diabetes management questions"
          />
          <div>
            <label className="block text-sm font-medium text-slate-300 mb-2">Agent Type</label>
            <select
              value={agentType}
              onChange={(e) => setAgentType(e.target.value)}
              className="w-full glass-input px-3 py-2 rounded-lg text-sm"
            >
              <option value="patient_assistant">Patient Assistant</option>
              <option value="doctor_assistant">Doctor Assistant</option>
              <option value="hospital_assistant">Hospital Assistant</option>
              <option value="document_intelligence">Document Intelligence</option>
            </select>
          </div>
          <div className="flex justify-end gap-2 pt-4 border-t border-slate-800">
            <Button variant="ghost" onClick={() => setShowNewChatModal(false)}>Cancel</Button>
            <Button variant="emerald" onClick={createConversation} disabled={isLoading}>
              Start Chat
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}

// Message Bubble Component
function MessageBubble({ message, isStreaming }: { message: Message; isStreaming?: boolean }) {
  const [showCitations, setShowCitations] = useState(false);
  const [copied, setCopied] = useState(false);

  const copyToClipboard = async () => {
    await navigator.clipboard.writeText(message.content);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const formatContent = (content: string) => {
    // Simple markdown-like formatting
    return content
      .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
      .replace(/\*(.*?)\*/g, '<em>$1</em>')
      .replace(/`(.*?)`/g, '<code class="px-1.5 py-0.5 bg-slate-800 rounded text-brand-400 text-sm">$1</code>')
      .replace(/\n/g, '<br/>');
  };

  if (message.role === 'user') {
    return (
      <div className="flex justify-end">
        <div className="flex items-end gap-3 max-w-[70%]">
          <div className="glass-panel p-4 rounded-2xl rounded-bl-md bg-brand-500/10 border-brand-500/20">
            <div dangerouslySetInnerHTML={{ __html: formatContent(message.content) }} />
          </div>
          <div className="w-8 h-8 rounded-full bg-brand-500/20 flex items-center justify-center flex-shrink-0">
            <User className="w-5 h-5 text-brand-400" />
          </div>
        </div>
      </div>
    );
  }

  if (message.role === 'assistant') {
    const citations = (message.metadata?.citations as any[]) || [];

    return (
      <div className="flex items-end gap-3 max-w-[85%]">
        <div className="w-8 h-8 rounded-full bg-brand-500/20 flex items-center justify-center flex-shrink-0">
          <Bot className="w-5 h-5 text-brand-400" />
        </div>
        <div className="flex-1">
          <div className="glass-panel p-4 rounded-2xl rounded-br-md relative">
            <div
              className={cn('prose prose-invert max-w-none', isStreaming && 'animate-pulse')}
              dangerouslySetInnerHTML={{ __html: formatContent(message.content) }}
            />

            {/* Citations */}
            {citations.length > 0 && (
              <div className="mt-4">
                <button
                  onClick={() => setShowCitations(!showCitations)}
                  className="flex items-center gap-2 text-sm text-slate-400 hover:text-brand-400 transition-colors"
                >
                  <ChevronRight className={cn('w-4 h-4 transition-transform', showCitations && 'rotate-90')} />
                  <span>Sources ({citations.length})</span>
                </button>
                {showCitations && (
                  <div className="mt-3 space-y-2">
                    {citations.slice(0, 5).map((citation, i) => (
                      <div key={i} className="glass-panel p-3 rounded-lg text-sm">
                        <p className="font-medium text-white">{citation.source || 'Medical Document'}</p>
                        <div className="flex items-center gap-3 mt-1 text-xs text-slate-400">
                          {citation.specialty && <span>{citation.specialty}</span>}
                          {citation.similarity_score && (
                            <span>Relevance: {(citation.similarity_score * 100).toFixed(1)}%</span>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* Actions */}
            <div className="flex items-center gap-1 mt-3 opacity-0 group-hover:opacity-100 transition-colors">
              <button onClick={copyToClipboard} className="p-1.5 rounded text-slate-400 hover:text-white hover:bg-slate-800" aria-label="Copy">
                {copied ? <Check className="w-4 h-4 text-emerald-400" /> : <Copy className="w-4 h-4" />}
              </button>
              <button className="p-1.5 rounded text-slate-400 hover:text-white hover:bg-slate-800" aria-label="Regenerate" disabled>
                <RefreshCw className="w-4 h-4" />
              </button>
              {citations.length > 0 && (
                <button className="p-1.5 rounded text-slate-400 hover:text-white hover:bg-slate-800" aria-label="View sources">
                  <ChevronRight className="w-4 h-4" />
                </button>
              )}
            </div>
          </div>
        </div>
      </div>
    );
  }

  return null;
}