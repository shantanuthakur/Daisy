/**
 * ThemeToggle — Dark/light mode with smooth transition.
 */
import bus from '../utils/eventBus.js';
import storage from '../utils/storage.js';

export class ThemeToggle {
  constructor() {
    this.btn = document.getElementById('theme-toggle');
    this.theme = storage.get('theme', 'dark');
    this._apply(this.theme);
    this._bind();
  }

  _bind() {
    this.btn.addEventListener('click', () => this.toggle());

    // Respect system preference on first visit
    if (!storage.get('theme')) {
      const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
      this._apply(prefersDark ? 'dark' : 'light');
    }
  }

  toggle() {
    this.theme = this.theme === 'dark' ? 'light' : 'dark';
    this._apply(this.theme);
    storage.set('theme', this.theme);
    bus.emit('theme:changed', this.theme);
  }

  _apply(theme) {
    document.documentElement.dataset.theme = theme;
    this.theme = theme;
  }
}

export default ThemeToggle;
