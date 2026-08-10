/**
 * Terminal — Command execution panel.
 */
import bus from '../utils/eventBus.js';
import { wsService } from '../services/websocket.js';

export class Terminal {
  constructor() {
    this.panel = document.getElementById('terminal-panel');
    this.output = document.getElementById('terminal-output');
    this.input = document.getElementById('terminal-input');
    this.history = [];
    this.historyIndex = -1;

    this._bind();
  }

  _bind() {
    // Toggle
    document.getElementById('terminal-toggle').addEventListener('click', () => this.toggle());

    // Clear
    document.getElementById('terminal-clear').addEventListener('click', () => this.clear());

    // Input
    this.input.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        e.preventDefault();
        this._execute();
      } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        this._historyUp();
      } else if (e.key === 'ArrowDown') {
        e.preventDefault();
        this._historyDown();
      }
    });

    // Resize handle
    const handle = document.getElementById('terminal-resize');
    let startY, startH;
    handle.addEventListener('mousedown', (e) => {
      startY = e.clientY;
      startH = this.panel.offsetHeight;
      handle.classList.add('active');
      const onMove = (e2) => {
        const h = startH + (startY - e2.clientY);
        this.panel.style.height = Math.max(100, Math.min(500, h)) + 'px';
      };
      const onUp = () => {
        handle.classList.remove('active');
        document.removeEventListener('mousemove', onMove);
        document.removeEventListener('mouseup', onUp);
      };
      document.addEventListener('mousemove', onMove);
      document.addEventListener('mouseup', onUp);
    });

    // Terminal events from agent
    bus.on('terminal:output', (data) => this.appendOutput(data.text, data.type));
    bus.on('terminal:run', (data) => {
      this.show();
      this.appendOutput(`$ ${data.command}`, 'cmd');
      if (data.output) {
        this.appendOutput(data.output, 'output');
      } else if (!wsService.connected) {
        setTimeout(() => {
          this.appendOutput('Command executed.', 'output');
        }, 300);
      }
    });
  }

  toggle() {
    const isVisible = this.panel.style.display !== 'none';
    this.panel.style.display = isVisible ? 'none' : 'flex';
    if (!isVisible) this.input.focus();
  }

  show() {
    this.panel.style.display = 'flex';
  }

  clear() {
    this.output.innerHTML = '';
  }

  appendOutput(text, type = 'output') {
    const line = document.createElement('div');
    line.className = type === 'cmd' ? 'cmd-line' : type === 'error' ? 'cmd-error' : 'cmd-output';
    line.textContent = text;
    this.output.appendChild(line);
    this.output.scrollTop = this.output.scrollHeight;
  }

  _execute() {
    const cmd = this.input.value.trim();
    if (!cmd) return;

    this.history.push(cmd);
    this.historyIndex = this.history.length;
    this.input.value = '';

    this.appendOutput(`$ ${cmd}`, 'cmd');

    // Emit for backend handling
    bus.emit('terminal:execute', { command: cmd });

    // Only simulate if backend is disconnected
    if (!wsService.connected) {
      this._simulateCommand(cmd);
    }
  }

  _simulateCommand(cmd) {
    const responses = {
      'ls': 'main.py\nindex.html\nstyles.css\npackage.json',
      'pwd': '/workspace/project',
      'echo hello': 'hello',
      'node --version': 'v20.15.0',
      'python --version': 'Python 3.12.4',
      'npm --version': '10.8.1',
    };

    setTimeout(() => {
      if (cmd.startsWith('echo ')) {
        this.appendOutput(cmd.slice(5), 'output');
      } else if (responses[cmd]) {
        this.appendOutput(responses[cmd], 'output');
      } else if (cmd === 'clear') {
        this.clear();
      } else {
        this.appendOutput(`Command simulation: "${cmd}" would run on the backend.`, 'output');
      }
    }, 200);
  }

  _historyUp() {
    if (this.historyIndex > 0) {
      this.historyIndex--;
      this.input.value = this.history[this.historyIndex];
    }
  }

  _historyDown() {
    if (this.historyIndex < this.history.length - 1) {
      this.historyIndex++;
      this.input.value = this.history[this.historyIndex];
    } else {
      this.historyIndex = this.history.length;
      this.input.value = '';
    }
  }
}

export default Terminal;
