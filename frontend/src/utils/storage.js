/**
 * localStorage wrapper with JSON serialization and namespacing.
 */
const PREFIX = 'daisyai_';
const OLD_PREFIX = 'nexusai_';

export const storage = {
  get(key, fallback = null) {
    try {
      let raw = localStorage.getItem(PREFIX + key);
      if (raw === null) {
        raw = localStorage.getItem(OLD_PREFIX + key);
      }
      return raw !== null ? JSON.parse(raw) : fallback;
    } catch {
      return fallback;
    }
  },

  set(key, value) {
    try {
      localStorage.setItem(PREFIX + key, JSON.stringify(value));
    } catch (e) {
      console.warn('Storage write failed:', e);
    }
  },

  remove(key) {
    localStorage.removeItem(PREFIX + key);
  },

  clear() {
    Object.keys(localStorage)
      .filter(k => k.startsWith(PREFIX))
      .forEach(k => localStorage.removeItem(k));
  },
};

export default storage;
