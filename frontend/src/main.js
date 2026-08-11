/**
 * Daisy AI — Main Application Entry Point
 *
 * Initializes all components and services.
 */
import './styles/index.css';
import 'highlight.js/styles/github-dark.min.css';

import { Sidebar } from './components/Sidebar.js';
import { ChatPanel } from './components/ChatPanel.js';
import { CodeEditor } from './components/CodeEditor.js';
import { Terminal } from './components/Terminal.js';
import { FileUpload } from './components/FileUpload.js';
import { ThemeToggle } from './components/ThemeToggle.js';
import { GoalsDashboard } from './components/GoalsDashboard.js';
import { wsService } from './services/websocket.js';
import { terminal as terminalApi } from './services/api.js';
import fileManager from './services/fileManager.js';
import bus from './utils/eventBus.js';

class App {
  constructor() {
    this.sidebar = null;
    this.chatPanel = null;
    this.codeEditor = null;
    this.terminal = null;
    this.fileUpload = null;
    this.themeToggle = null;
    this.goalsDashboard = null;
  }

  init() {
    // Initialize components in dependency order
    this.themeToggle = new ThemeToggle();
    this.sidebar = new Sidebar();
    this.chatPanel = new ChatPanel(this.sidebar);
    this.codeEditor = new CodeEditor();
    this.terminal = new Terminal();
    this.fileUpload = new FileUpload();
    this.goalsDashboard = new GoalsDashboard();

    // Connect WebSocket (will gracefully fail if backend isn't running)
    this._connectWebSocket();

    // Wire up chat sending to WebSocket
    bus.on('chat:send', (data) => {
      wsService.sendChat(data.message, data.chatId);
    });

    // Wire up terminal execution to backend API
    bus.on('terminal:execute', async ({ command }) => {
      if (wsService.connected) {
        try {
          const res = await terminalApi.run(command, fileManager.activeProjectId);
          let out = res.stdout || '';
          if (res.stderr) out += (out ? '\n' : '') + `STDERR:\n${res.stderr}`;
          bus.emit('terminal:output', { text: out || '(no output)', type: res.returncode === 0 ? 'output' : 'error' });
        } catch (err) {
          bus.emit('terminal:output', { text: `Error: ${err.message}`, type: 'error' });
        }
      }
    });

    // Web search toggle
    document.getElementById('web-search-toggle').addEventListener('click', () => {
      bus.emit('web:search_toggle');
    });

    console.log('🚀 Daisy AI initialized');
  }

  _connectWebSocket() {
    try {
      wsService.connect();
    } catch (e) {
      console.info('Backend not available — running in demo mode');
    }

    bus.on('ws:connected', () => {
      console.log('✅ Connected to backend');
    });

    bus.on('ws:disconnected', () => {
      console.info('WebSocket disconnected — demo mode active');
    });
  }
}

// Boot
const app = new App();

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', () => app.init());
} else {
  app.init();
}

export default app;

