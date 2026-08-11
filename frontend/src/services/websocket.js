/**
 * WebSocket client for streaming AI responses and agent activity.
 */
import bus from '../utils/eventBus.js';

class WebSocketService {
  constructor() {
    this.ws = null;
    this.url = null;
    this.reconnectAttempts = 0;
    this.maxReconnect = 5;
    this.reconnectDelay = 1000;
    this.connected = false;
    this.messageQueue = [];
  }

  connect(url) {
    this.url = url || this._buildUrl();

    try {
      this.ws = new WebSocket(this.url);
    } catch (e) {
      console.warn('WebSocket connection failed:', e);
      bus.emit('ws:error', { error: e.message });
      return;
    }

    this.ws.onopen = () => {
      this.connected = true;
      this.reconnectAttempts = 0;
      bus.emit('ws:connected');
      // Flush queued messages
      while (this.messageQueue.length > 0) {
        this.ws.send(this.messageQueue.shift());
      }
    };

    this.ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        this._handleMessage(data);
      } catch (e) {
        console.warn('WebSocket message parse error:', e);
      }
    };

    this.ws.onclose = () => {
      this.connected = false;
      bus.emit('ws:disconnected');
      this._attemptReconnect();
    };

    this.ws.onerror = (err) => {
      console.warn('WebSocket error:', err);
      bus.emit('ws:error', { error: 'Connection error' });
    };
  }

  _buildUrl() {
    const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    return `${proto}//${window.location.host}/ws/chat`;
  }

  _handleMessage(data) {
    switch (data.type) {
      case 'token':
        bus.emit('ai:token', data);
        break;
      case 'message_start':
        bus.emit('ai:start', data);
        break;
      case 'message_end':
        bus.emit('ai:end', data);
        break;
      case 'activity':
        bus.emit('ai:activity', data);
        break;
      case 'tool_call':
        bus.emit('ai:tool_call', data);
        break;
      case 'tool_result':
        bus.emit('ai:tool_result', data);
        break;
      case 'error':
        bus.emit('ai:error', data);
        break;
      case 'file_change':
        bus.emit('file:changed', data);
        break;
      case 'goal_update':
        bus.emit('goal:update', data);
        break;
      default:
        bus.emit('ws:message', data);
    }
  }

  _attemptReconnect() {
    if (this.reconnectAttempts >= this.maxReconnect) {
      bus.emit('ws:reconnect_failed');
      return;
    }
    this.reconnectAttempts++;
    const delay = this.reconnectDelay * Math.pow(2, this.reconnectAttempts - 1);
    setTimeout(() => this.connect(this.url), delay);
  }

  send(type, payload = {}) {
    const message = JSON.stringify({ type, ...payload });
    if (this.connected && this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(message);
    } else {
      this.messageQueue.push(message);
    }
  }

  sendChat(message, chatId, context = {}) {
    this.send('chat', { message, chatId, ...context });
  }

  disconnect() {
    this.maxReconnect = 0;
    if (this.ws) {
      this.ws.close();
      this.ws = null;
    }
  }
}

export const wsService = new WebSocketService();
export default wsService;
