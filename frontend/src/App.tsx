import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent, type ReactNode } from "react";

import { chatApi } from "./api";
import type { ChatMessage, ChatSummary } from "./types";

type IconName =
  | "search"
  | "collapse"
  | "new"
  | "images"
  | "library"
  | "plugins"
  | "more"
  | "spark"
  | "chevron"
  | "send"
  | "close"
  | "plus"
  | "brain"
  | "microphone"
  | "waveform"
  | "temporary";
type Section = "chat" | "images" | "library" | "plugins";
type Popover = "plus" | "think" | "more" | "upgrade" | null;

function Icon({ name, size = 20 }: { name: IconName; size?: number }) {
  const paths: Record<IconName, ReactNode> = {
    search: <><circle cx="11" cy="11" r="7" /><path d="m20 20-4-4" /></>,
    collapse: <><rect x="3" y="4" width="18" height="16" rx="2" /><path d="M9 4v16" /></>,
    new: <><path d="M14 4H5a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-7" /><path d="m17 3 4 4-9 9-4 1 1-4z" /></>,
    images: <><rect x="3" y="4" width="18" height="16" rx="2" /><circle cx="8.5" cy="9" r="1.5" /><path d="m21 15-5-5L5 20" /></>,
    library: <><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v17H6.5A2.5 2.5 0 0 1 4 17.5z" /><path d="M4 17.5A2.5 2.5 0 0 1 6.5 15H20M8 7h8" /></>,
    plugins: <><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /><path d="M7.5 4.5 9 7M16.5 4.5 15 7" /></>,
    more: <><circle cx="5" cy="12" r="1" /><circle cx="12" cy="12" r="1" /><circle cx="19" cy="12" r="1" /></>,
    spark: <><path d="m12 3 1.9 5.8L20 11l-6.1 2.2L12 19l-1.9-5.8L4 11l6.1-2.2z" /><path d="m19 14 1.2 2.8L23 18l-2.8 1.2L19 22l-1.2-2.8L15 18l2.8-1.2z" /></>,
    chevron: <><path d="m9 18 6-6-6-6" /></>,
    send: <><path d="M12 19V5M5 12l7-7 7 7" /></>,
    close: <><path d="m6 6 12 12M18 6 6 18" /></>,
    plus: <><path d="M12 5v14M5 12h14" /></>,
    brain: <><path d="M12 18V5a3 3 0 0 0-5.8-1A3.5 3.5 0 0 0 4 10a3.5 3.5 0 0 0 1 6.8A3 3 0 0 0 12 18Z" /><path d="M12 18V5a3 3 0 0 1 5.8-1A3.5 3.5 0 0 1 20 10a3.5 3.5 0 0 1-1 6.8A3 3 0 0 1 12 18Z" /><path d="M8 8h1m6 4h1M7 14h1m8-9v2" /></>,
    microphone: <><rect x="9" y="2" width="6" height="13" rx="3" /><path d="M5 10v2a7 7 0 0 0 14 0v-2M12 19v3m-4 0h8" /></>,
    waveform: <><path d="M3 10v4m4-8v12m4-16v20m4-14v8m4-12v16m4-11v6" /></>,
    temporary: <><path d="M3 20a9 9 0 0 1 18 0" /><circle cx="12" cy="8" r="4" /><path d="M19 3v4m-2-2h4" /></>,
  };

  return (
    <svg
      aria-hidden="true"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {paths[name]}
    </svg>
  );
}

function App() {
  const [chats, setChats] = useState<ChatSummary[]>([]);
  const [activeChatId, setActiveChatId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [sendingRequest, setSendingRequest] = useState<{ id: string; version: number } | null>(null);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [section, setSection] = useState<Section>("chat");
  const [searchOpen, setSearchOpen] = useState(false);
  const [search, setSearch] = useState("");
  const [popover, setPopover] = useState<Popover>(null);
  const [thinkMode, setThinkMode] = useState(true);
  const [temporaryChat, setTemporaryChat] = useState(false);
  const [notice, setNotice] = useState("");
  const activeChatIdRef = useRef<string | null>(null);
  const temporaryChatIdRef = useRef<string | null>(null);
  const skipChatLoadRef = useRef<string | null>(null);
  const conversationVersionRef = useRef(0);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const sending = sendingRequest !== null;
  const sendingInCurrentView = sendingRequest?.version === conversationVersionRef.current;

  useEffect(() => {
    let cancelled = false;
    const versionAtLoad = conversationVersionRef.current;
    void chatApi.listChats().then((items) => {
      if (cancelled) return;
      if (versionAtLoad === conversationVersionRef.current) setNotice("");
      setChats((current) => {
        if (versionAtLoad === conversationVersionRef.current) return items;
        const merged = new Map(items.map((chat) => [chat.id, chat]));
        current.forEach((chat) => merged.set(chat.id, chat));
        return [...merged.values()].sort((a, b) => b.updatedAt - a.updatedAt);
      });
      if (items.length && versionAtLoad === conversationVersionRef.current) {
        activateChat(items[0].id);
      }
    }).catch((loadError: unknown) => {
      if (!cancelled) {
        setNotice(loadError instanceof Error ? loadError.message : "Could not load saved chats.");
      }
    });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!activeChatId) {
      setMessages([]);
      return;
    }
    if (skipChatLoadRef.current === activeChatId) {
      skipChatLoadRef.current = null;
      return;
    }
    let cancelled = false;
    void chatApi.getChat(activeChatId).then((chat) => {
      if (!cancelled && activeChatIdRef.current === activeChatId) {
        setMessages(chat?.messages ?? []);
      }
    }).catch((loadError: unknown) => {
      if (!cancelled && activeChatIdRef.current === activeChatId) {
        setNotice(loadError instanceof Error ? loadError.message : "Could not load this chat.");
      }
    });
    return () => {
      cancelled = true;
    };
  }, [activeChatId]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sendingInCurrentView]);

  function activateChat(chatId: string | null) {
    if (skipChatLoadRef.current && skipChatLoadRef.current !== chatId) {
      skipChatLoadRef.current = null;
    }
    activeChatIdRef.current = chatId;
    setActiveChatId(chatId);
  }

  function activateTemporaryChat(chatId: string | null) {
    temporaryChatIdRef.current = chatId;
  }

  function startNewChat() {
    conversationVersionRef.current += 1;
    activateChat(null);
    activateTemporaryChat(null);
    setMessages([]);
    setDraft("");
    setSection("chat");
    setTemporaryChat(false);
    setNotice("");
    setPopover(null);
    setSearchOpen(false);
    setSearch("");
    setSidebarOpen(false);
    if (textareaRef.current) textareaRef.current.style.height = "auto";
    textareaRef.current?.focus();
  }

  function selectChat(chatId: string) {
    conversationVersionRef.current += 1;
    activateChat(chatId);
    activateTemporaryChat(null);
    setSection("chat");
    setTemporaryChat(false);
    setNotice("");
    setSearchOpen(false);
    setSearch("");
    setSidebarOpen(false);
  }

  function openSection(nextSection: Section) {
    if (nextSection === "chat") {
      startNewChat();
      return;
    }
    conversationVersionRef.current += 1;
    setSection(nextSection);
    activateChat(null);
    activateTemporaryChat(null);
    setMessages([]);
    setTemporaryChat(false);
    setPopover(null);
    setSidebarOpen(false);
    setNotice("");
    setSearchOpen(false);
    setSearch("");
  }

  function toggleTemporaryChat() {
    const nextTemporaryChat = !temporaryChat;
    conversationVersionRef.current += 1;
    activateChat(null);
    activateTemporaryChat(nextTemporaryChat ? `temporary-${crypto.randomUUID()}` : null);
    setSection("chat");
    setTemporaryChat(nextTemporaryChat);
    setMessages([]);
    setDraft("");
    setPopover(null);
    setNotice(nextTemporaryChat ? "Temporary chat is on. This conversation will not be saved." : "");
  }

  async function sendMessage(event?: FormEvent) {
    event?.preventDefault();
    const text = draft.trim();
    if (!text || sending) return;
    if (section !== "chat") {
      setNotice("This frontend section is a visual preview and is not connected yet.");
      return;
    }

    setDraft("");
    setNotice("");
    setPopover(null);
    if (textareaRef.current) textareaRef.current.style.height = "auto";
    const requestId = crypto.randomUUID();
    const requestVersion = conversationVersionRef.current;
    const isTemporary = temporaryChat;
    const history = isTemporary ? messages : [];
    const userMessage: ChatMessage = {
      id: crypto.randomUUID(),
      role: "user",
      content: text,
      tools: [],
    };
    const assistantId = crypto.randomUUID();
    setSendingRequest({ id: requestId, version: requestVersion });

    try {
      let chatId = isTemporary
        ? temporaryChatIdRef.current
        : activeChatIdRef.current;
      if (isTemporary && !chatId) {
        chatId = `temporary-${crypto.randomUUID()}`;
        activateTemporaryChat(chatId);
      } else if (!isTemporary && !chatId) {
        const chat = await chatApi.createChat();
        if (requestVersion !== conversationVersionRef.current) return;
        chatId = chat.id;
        skipChatLoadRef.current = chat.id;
        activateChat(chatId);
        const optimisticChat = {
          ...chat,
          title: text.slice(0, 40) || "New chat",
        };
        setChats((items) => [
          optimisticChat,
          ...items.filter((item) => item.id !== chat.id),
        ]);
      }

      if (requestVersion === conversationVersionRef.current) {
        setMessages((items) => [
          ...items,
          userMessage,
          { id: assistantId, role: "assistant", content: "", tools: [] },
        ]);
      }

      if (!chatId) throw new Error("Could not start this chat.");
      const reply = await chatApi.sendMessage(chatId, text, {
        temporary: isTemporary,
        history,
        onEvent: (streamEvent) => {
          if (requestVersion !== conversationVersionRef.current) return;
          if (streamEvent.type === "token") {
            setMessages((items) => items.map((message) =>
              message.id === assistantId
                ? { ...message, content: message.content + streamEvent.text }
                : message,
            ));
          } else if (streamEvent.type === "tool_start") {
            setMessages((items) => items.map((message) =>
              message.id === assistantId
                ? { ...message, tools: [...message.tools, streamEvent.tool] }
                : message,
            ));
          } else {
            setMessages((items) => items.map((message) =>
              message.id === assistantId
                ? {
                    ...message,
                    tools: message.tools.map((tool) =>
                      tool.id === streamEvent.id
                        ? { ...tool, result: streamEvent.result, status: "complete" }
                        : tool,
                    ),
                  }
                : message,
            ));
          }
        },
      });

      if (requestVersion === conversationVersionRef.current) {
        setMessages((items) => items.map((message) =>
          message.id === assistantId ? { ...reply, id: assistantId } : message,
        ));
      }
      if (!isTemporary) setChats(await chatApi.listChats());
    } catch (sendError) {
      if (requestVersion === conversationVersionRef.current) {
        setNotice(
          sendError instanceof Error
            ? sendError.message
            : "Could not send your message. Please try again.",
        );
      }
    } finally {
      setSendingRequest((current) => current?.id === requestId ? null : current);
      if (requestVersion === conversationVersionRef.current) {
        textareaRef.current?.focus();
      }
    }
  }

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void sendMessage();
    }
  }

  function handleDraftChange(value: string) {
    setDraft(value);
    const textarea = textareaRef.current;
    if (textarea) {
      textarea.style.height = "auto";
      textarea.style.height = `${Math.min(textarea.scrollHeight, 180)}px`;
    }
  }

  function showNotice(message: string) {
    setNotice(message);
    setPopover(null);
  }

  const filteredChats = chats.filter((chat) =>
    chat.title.toLowerCase().includes(search.toLowerCase()),
  );
  const sectionContent: Record<Exclude<Section, "chat">, { title: string; subtitle: string }> = {
    images: {
      title: "Create images",
      subtitle: "Describe an image you’d like to make. Image generation will be connected later.",
    },
    library: {
      title: "Your library",
      subtitle: "Your saved files and creations will appear here.",
    },
    plugins: {
      title: "Explore tools",
      subtitle: "Tools and integrations will be available here.",
    },
  };

  return (
    <div className={`app-shell ${sidebarCollapsed ? "sidebar-is-collapsed" : ""}`}>
      {sidebarOpen && (
        <button
          className="sidebar-backdrop"
          aria-label="Close navigation"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      <aside className={`sidebar ${sidebarOpen ? "sidebar-open" : ""}`}>
        <div className="sidebar-top">
          <button className="brand-wordmark" onClick={startNewChat} aria-label="ChatGPT home">
            <span className="brand-symbol"><img src="/chatgpt-logo.png" alt="" /></span>
            <span className="brand-name">ChatGPT</span>
          </button>
          <div className="sidebar-top-actions">
            <button
              className={`icon-button ${searchOpen ? "icon-button-selected" : ""}`}
              aria-label="Search chats"
              title="Search chats"
              onClick={() => {
                setSearchOpen((open) => !open);
                setSearch("");
              }}
            >
              <Icon name="search" />
            </button>
            <button
              className="icon-button sidebar-collapse-button"
              aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
              title={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
              onClick={() => setSidebarCollapsed((collapsed) => !collapsed)}
            >
              <Icon name="collapse" />
            </button>
            <button
              className="icon-button mobile-close"
              aria-label="Close navigation"
              onClick={() => setSidebarOpen(false)}
            >
              <Icon name="close" />
            </button>
          </div>
        </div>

        <nav className="primary-nav" aria-label="Main navigation">
          <button
            className={`nav-item ${section === "chat" ? "nav-item-active" : ""}`}
            onClick={startNewChat}
            aria-label="New chat"
          >
            <Icon name="new" />
            <span>New chat</span>
          </button>
          <button
            className={`nav-item ${section === "images" ? "nav-item-active" : ""}`}
            onClick={() => openSection("images")}
            aria-label="Images"
          >
            <Icon name="images" />
            <span>Images</span>
          </button>
          <button
            className={`nav-item ${section === "library" ? "nav-item-active" : ""}`}
            onClick={() => openSection("library")}
            aria-label="Library"
          >
            <Icon name="library" />
            <span>Library</span>
          </button>
          <button
            className={`nav-item ${section === "plugins" ? "nav-item-active" : ""}`}
            onClick={() => openSection("plugins")}
            aria-label="Plugins"
          >
            <Icon name="plugins" />
            <span>Plugins</span>
          </button>
          <div className="more-wrap">
            <button
              className={`nav-item ${popover === "more" ? "nav-item-active" : ""}`}
              onClick={() => setPopover(popover === "more" ? null : "more")}
              aria-expanded={popover === "more"}
              aria-label="More"
            >
              <Icon name="more" />
              <span>More</span>
            </button>
            {popover === "more" && (
              <div className="sidebar-popover">
                <button onClick={() => showNotice("Settings are a frontend preview and are not connected yet.")}>Settings</button>
                <button onClick={() => showNotice("Help is a frontend preview and is not connected yet.")}>Help</button>
                <button onClick={() => showNotice("Tasks are a frontend preview and are not connected yet.")}>Tasks</button>
              </div>
            )}
          </div>
        </nav>

        <div className="history-section">
          {searchOpen ? (
            <label className="search-field">
              <Icon name="search" size={16} />
              <input
                autoFocus
                aria-label="Filter chats"
                placeholder="Search your chats"
                value={search}
                onChange={(event) => setSearch(event.target.value)}
              />
            </label>
          ) : (
            <p className="section-label">Recents</p>
          )}
          {filteredChats.length ? (
            <div className="chat-list">
              {filteredChats.map((chat) => (
                <button
                  key={chat.id}
                  className={`chat-history-item ${activeChatId === chat.id ? "chat-history-active" : ""}`}
                  onClick={() => selectChat(chat.id)}
                  title={chat.title}
                >
                  <span>{chat.title}</span>
                </button>
              ))}
            </div>
          ) : (
            <p className="empty-history">{searchOpen ? "No matching chats." : "Your recent chats will appear here."}</p>
          )}
        </div>

        <div className="sidebar-footer">
          <button className="profile-button" onClick={() => showNotice("Account settings are a frontend preview.")}>
            <span className="user-avatar">G</span>
            <span className="user-details">
              <span className="user-name">Guest</span>
              <span className="user-plan">Free</span>
            </span>
          </button>
          <button className="footer-upgrade" onClick={() => setPopover(popover === "upgrade" ? null : "upgrade")}>
            Upgrade
          </button>
        </div>
      </aside>

      <main className={`main-panel ${messages.length || section !== "chat" ? "main-panel-active" : "main-panel-welcome"}`}>
        <header className="topbar">
          <button className="mobile-menu icon-button" aria-label="Open navigation" onClick={() => setSidebarOpen(true)}>
            <Icon name="collapse" />
          </button>
          <div className="topbar-spacer" />
          <button className="top-upgrade" onClick={() => setPopover(popover === "upgrade" ? null : "upgrade")}>
            <Icon name="spark" size={18} />
            <span>Upgrade</span>
          </button>
          <button
            className={`temporary-button ${temporaryChat ? "temporary-button-active" : ""}`}
            onClick={toggleTemporaryChat}
            aria-label="Temporary chat"
            title="Temporary chat"
            aria-pressed={temporaryChat}
          >
            <Icon name="temporary" size={20} />
          </button>
          {popover === "upgrade" && (
            <div className="upgrade-popover">
              <strong>Upgrade your plan</strong>
              <span>Plan options will be available when account features are connected.</span>
              <button onClick={() => setPopover(null)}>Got it</button>
            </div>
          )}
        </header>

        <section className={`conversation ${messages.length || section !== "chat" ? "conversation-active" : "conversation-empty"}`}>
          {section !== "chat" ? (
            <div className="section-preview">
              <h1>{sectionContent[section].title}</h1>
              <p>{sectionContent[section].subtitle}</p>
            </div>
          ) : messages.length === 0 ? (
            <div className="welcome-panel">
              <h1>Where should we begin?</h1>
            </div>
          ) : (
            <div className="message-list">
              {messages.map((message) => <Message key={message.id} message={message} />)}
              {sendingInCurrentView && (
                <div className="message-row assistant-row">
                  <div className="assistant-avatar"><img src="/chatgpt-logo.png" alt="" /></div>
                  <div className="typing-indicator" aria-label="ChatGPT is responding">
                    <span /><span /><span />
                  </div>
                </div>
              )}
              <div ref={messagesEndRef} />
            </div>
          )}
        </section>

        <div className={`composer-area ${messages.length || section !== "chat" ? "composer-area-bottom" : "composer-area-centered"}`}>
          {notice && <p className="inline-notice" role="status">{notice}</p>}
          <form className="composer" onSubmit={(event) => void sendMessage(event)}>
            <div className="composer-left">
              <button
                type="button"
                className="composer-icon-button"
                aria-label="Add attachments"
                title="Add attachments"
                onClick={() => setPopover(popover === "plus" ? null : "plus")}
              >
                <Icon name="plus" size={23} />
              </button>
              {popover === "plus" && (
                <div className="composer-popover attachment-popover">
                  <button type="button" onClick={() => showNotice("File attachments are not connected yet.")}>Add photos &amp; files</button>
                  <button type="button" onClick={() => showNotice("Camera is a frontend preview.")}>Take a photo</button>
                  <button type="button" onClick={() => showNotice("More tools will be connected later.")}>More</button>
                </div>
              )}
            </div>
            <textarea
              ref={textareaRef}
              value={draft}
              onChange={(event) => handleDraftChange(event.target.value)}
              onKeyDown={handleKeyDown}
              placeholder={section === "images" ? "Describe an image" : "Ask ChatGPT"}
              aria-label="Message ChatGPT"
              rows={1}
            />
            <div className="composer-actions">
              <div className="think-wrap">
                <button
                  type="button"
                  className={`think-button ${thinkMode ? "think-button-active" : ""}`}
                  onClick={() => setPopover(popover === "think" ? null : "think")}
                  aria-expanded={popover === "think"}
                >
                  <Icon name="brain" size={20} />
                  <span>{thinkMode ? "Think" : "Fast"}</span>
                </button>
                {popover === "think" && (
                  <div className="composer-popover think-popover">
                    <button type="button" onClick={() => { setThinkMode(true); setPopover(null); }}>
                      <Icon name="brain" size={18} /><span><strong>Think</strong><small>Reason through more complex tasks</small></span>
                    </button>
                    <button type="button" onClick={() => { setThinkMode(false); setPopover(null); }}>
                      <Icon name="spark" size={18} /><span><strong>Fast</strong><small>Get a quick response</small></span>
                    </button>
                  </div>
                )}
              </div>
              <button
                type="button"
                className="composer-icon-button microphone-button"
                aria-label="Voice input"
                title="Voice input"
                onClick={() => showNotice("Voice input is a frontend preview and is not connected yet.")}
              >
                <Icon name="microphone" size={21} />
              </button>
              <button
                type={draft.trim() ? "submit" : "button"}
                className={`voice-button ${draft.trim() ? "voice-button-send" : ""}`}
                aria-label={draft.trim() ? "Send message" : "Start voice mode"}
                title={draft.trim() ? "Send message" : "Voice mode"}
                disabled={sending}
                onClick={!draft.trim() ? () => showNotice("Voice mode is a frontend preview and is not connected yet.") : undefined}
              >
                <Icon name={draft.trim() ? "send" : "waveform"} size={21} />
              </button>
            </div>
          </form>
          <p className="disclaimer">
            Chat responses are generated by the connected FastAPI backend.
          </p>
        </div>
      </main>
    </div>
  );
}

function Message({ message }: { message: ChatMessage }) {
  if (message.role === "user") {
    return <div className="message-row user-row"><div className="user-message">{message.content}</div></div>;
  }
  return (
    <div className="message-row assistant-row">
      <div className="assistant-avatar"><img src="/chatgpt-logo.png" alt="" /></div>
      <div className="assistant-message-content">
        {message.tools.length > 0 && (
          <div className="tool-activity-list">
            {message.tools.map((tool) => (
              <details className="tool-activity" key={tool.id}>
                <summary>
                  {tool.name === "web_search" ? "Searched the web" : `Used ${tool.name}`}
                  {tool.query ? `: ${tool.query}` : ""}
                  {tool.status === "running" && <span> · Working</span>}
                </summary>
                {tool.result && <p>{tool.result}</p>}
              </details>
            ))}
          </div>
        )}
        {message.content && <div className="assistant-message">{message.content}</div>}
      </div>
    </div>
  );
}

export default App;
