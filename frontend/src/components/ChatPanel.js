/**
 * ChatPanel — Message display, streaming, and input handling.
 */
import bus from '../utils/eventBus.js';
import { renderMarkdown } from '../utils/markdown.js';
import { wsService } from '../services/websocket.js';

export class ChatPanel {
  constructor(sidebar) {
    this.sidebar = sidebar;
    this.welcomeScreen = document.getElementById('welcome-screen');
    this.messagesContainer = document.getElementById('messages-container');
    this.messagesEl = document.getElementById('messages');
    this.agentActivity = document.getElementById('agent-activity');
    this.activityText = document.getElementById('activity-text');
    this.activitySteps = document.getElementById('activity-steps');
    this.input = document.getElementById('chat-input');
    this.sendBtn = document.getElementById('send-btn');
    this.attachBtn = document.getElementById('attach-btn');

    this.isStreaming = false;
    this.streamBuffer = '';
    this.currentStreamEl = null;

    this._bind();
  }

  _bind() {
    // Input auto-resize
    this.input.addEventListener('input', () => {
      this.input.style.height = 'auto';
      this.input.style.height = Math.min(this.input.scrollHeight, 200) + 'px';
      this.sendBtn.disabled = !this.input.value.trim();
    });

    // Send on Enter
    this.input.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        this._send();
      }
    });

    this.sendBtn.addEventListener('click', () => this._send());

    // Welcome chips
    document.querySelectorAll('.chip').forEach(chip => {
      chip.addEventListener('click', () => {
        this.input.value = chip.dataset.prompt;
        this.input.dispatchEvent(new Event('input'));
        this._send();
      });
    });

    // Attach file
    this.attachBtn.addEventListener('click', () => {
      const input = document.createElement('input');
      input.type = 'file';
      input.multiple = true;
      input.addEventListener('change', () => {
        if (input.files.length) {
          bus.emit('files:dropped', Array.from(input.files));
        }
      });
      input.click();
    });

    // Streaming events
    bus.on('ai:start', () => this._onStreamStart());
    bus.on('ai:token', (data) => this._onStreamToken(data));
    bus.on('ai:end', (data) => this._onStreamEnd(data));
    bus.on('ai:activity', (data) => this._onActivity(data));
    bus.on('ai:error', (data) => this._onError(data));

    // Chat switching
    bus.on('chat:active', (chat) => this._loadChat(chat));
    bus.on('chat:new', () => this._showWelcome());
  }

  _send() {
    const text = this.input.value.trim();
    if (!text || this.isStreaming) return;

    // Ensure there's an active chat
    let chat = this.sidebar.getActiveChat();
    if (!chat) {
      this.sidebar.newChat();
      chat = this.sidebar.getActiveChat();
    }

    // Hide welcome, show messages
    this.welcomeScreen.style.display = 'none';
    this.messagesContainer.style.display = 'block';

    // Add user message
    this._addMessage('user', text);
    this.sidebar.addMessageToChat(chat.id, { role: 'user', content: text });

    // Update chat title if first message
    if (chat.messages.length === 1) {
      const title = text.length > 40 ? text.substring(0, 40) + '...' : text;
      this.sidebar.updateChatTitle(chat.id, title);
    }

    // Clear input
    this.input.value = '';
    this.input.style.height = 'auto';
    this.sendBtn.disabled = true;

    // Send to AI via WebSocket
    bus.emit('chat:send', { message: text, chatId: chat.id });

    // Only simulate AI response if WebSocket backend is disconnected
    if (!wsService.connected) {
      this._simulateAIResponse(text, chat.id);
    }
  }

  _simulateAIResponse(userMessage, chatId) {
    this._onStreamStart();

    const responses = [
      `I understand you want to work on: **${userMessage}**\n\nLet me help you with that. Here's what I can do:\n\n1. **Write code** — I can generate, edit, and refactor code\n2. **Debug** — Analyze errors and fix issues\n3. **Research** — Search the web for information\n4. **File management** — Create, read, and modify project files\n\nWhat would you like me to start with?`,

      `Great question! Here's a quick example:\n\n\`\`\`python\ndef greet(name: str) -> str:\n    \"\"\"Generate a personalized greeting.\"\"\"\n    return f"Hello, {name}! Welcome to Daisy AI."\n\nif __name__ == "__main__":\n    print(greet("Developer"))\n\`\`\`\n\nThis creates a simple greeting function. Would you like me to expand on this or create something more complex?`,

      `Let me analyze that for you.\n\n### Key Points\n- The approach you're describing is solid\n- Consider using **async/await** for better performance\n- Error handling should be added at the API boundary\n\n> **Tip:** Always validate inputs before processing them.\n\nHere's a refined implementation:\n\n\`\`\`javascript\nasync function processData(input) {\n  if (!input) throw new Error('Input required');\n  \n  const result = await transform(input);\n  return { success: true, data: result };\n}\n\`\`\`\n\nShall I create this as a file in your project?`,
    ];

    const response = responses[Math.floor(Math.random() * responses.length)];
    let i = 0;

    // Simulate activity
    setTimeout(() => this._onActivity({ text: 'Analyzing your request...' }), 200);
    setTimeout(() => this._onActivity({ text: 'Generating response...' }), 800);

    // Stream tokens
    const interval = setInterval(() => {
      if (i < response.length) {
        // Stream 1-3 chars at a time for realistic effect
        const chunkSize = Math.floor(Math.random() * 3) + 1;
        const chunk = response.substring(i, i + chunkSize);
        i += chunkSize;
        this._onStreamToken({ content: chunk });
      } else {
        clearInterval(interval);
        this._onStreamEnd({ content: response });
      }
    }, 15);
  }

  _addMessage(role, content) {
    const msgEl = document.createElement('div');
    msgEl.className = 'message';
    msgEl.innerHTML = `
      <div class="message-avatar ${role}">
        ${role === 'user' ? 'Y' : '✦'}
      </div>
      <div class="message-body">
        <div class="message-sender">${role === 'user' ? 'You' : 'Daisy AI'}</div>
        <div class="message-content">${role === 'user' ? this._escapeHtml(content) : renderMarkdown(content)}</div>
      </div>
    `;
    this.messagesEl.appendChild(msgEl);
    this._scrollToBottom();
    return msgEl;
  }

  _onStreamStart() {
    this.isStreaming = true;
    this.streamBuffer = '';

    // Show activity
    this.agentActivity.style.display = 'block';
    this.activityText.textContent = 'Thinking...';
    this.activitySteps.innerHTML = '';

    // Create AI message placeholder
    const msgEl = document.createElement('div');
    msgEl.className = 'message';
    msgEl.innerHTML = `
      <div class="message-avatar ai">✦</div>
      <div class="message-body">
        <div class="message-sender">Daisy AI</div>
        <div class="message-content typing-cursor"></div>
      </div>
    `;
    this.messagesEl.appendChild(msgEl);
    this.currentStreamEl = msgEl.querySelector('.message-content');
    this._scrollToBottom();
  }

  _onStreamToken(data) {
    if (!this.currentStreamEl) return;
    this.streamBuffer += data.content;
    this.currentStreamEl.innerHTML = renderMarkdown(this.streamBuffer);
    this.currentStreamEl.classList.add('typing-cursor');
    this._scrollToBottom();
  }

  _onStreamEnd() {
    this.isStreaming = false;

    if (this.currentStreamEl) {
      this.currentStreamEl.innerHTML = renderMarkdown(this.streamBuffer);
      this.currentStreamEl.classList.remove('typing-cursor');
    }

    const chat = this.sidebar.getActiveChat();
    if (chat && this.streamBuffer) {
      this.sidebar.addMessageToChat(chat.id, { role: 'ai', content: this.streamBuffer });
    }

    this.currentStreamEl = null;
    this.streamBuffer = '';

    // Hide activity
    this.agentActivity.style.display = 'none';
    this._scrollToBottom();
  }

  _onActivity(data) {
    this.activityText.textContent = data.text;
    const step = document.createElement('div');
    step.className = 'activity-step';
    step.innerHTML = `
      <svg class="activity-step-icon" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polyline points="9 11 12 14 22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/></svg>
      <span>${data.text}</span>
    `;
    this.activitySteps.appendChild(step);
  }

  _onError(data) {
    this.isStreaming = false;
    this.agentActivity.style.display = 'none';
    if (this.currentStreamEl) {
      this.currentStreamEl.classList.remove('typing-cursor');
    }
    this._addMessage('ai', `⚠️ **Error:** ${data.error || 'Something went wrong.'}`);
  }

  _loadChat(chat) {
    if (!chat) {
      this._showWelcome();
      return;
    }

    this.welcomeScreen.style.display = 'none';
    this.messagesContainer.style.display = 'block';
    this.messagesEl.innerHTML = '';

    if (chat.messages.length === 0) {
      this._showWelcome();
      return;
    }

    chat.messages.forEach(msg => {
      this._addMessage(msg.role, msg.content);
    });
    this._scrollToBottom();
  }

  _showWelcome() {
    this.welcomeScreen.style.display = 'flex';
    this.messagesContainer.style.display = 'none';
    this.messagesEl.innerHTML = '';
  }

  _scrollToBottom() {
    requestAnimationFrame(() => {
      this.messagesContainer.scrollTop = this.messagesContainer.scrollHeight;
    });
  }

  _escapeHtml(str) {
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
  }
}

export default ChatPanel;
