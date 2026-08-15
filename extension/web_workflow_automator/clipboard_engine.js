/**
 * JARVIS Hybrid Clipboard Engine
 * Prefers direct DOM value injection to preserve user clipboard, falling back to Clipboard API.
 */
const JARVIS_ClipboardEngine = {
  
  async injectValue(element, text) {
    if (!element) return false;

    element.focus();

    // 1. Standard Input & Textarea with React Native Setter support
    const tag = element.tagName.toLowerCase();
    if (tag === 'input' || tag === 'textarea') {
      try {
        const proto = tag === 'textarea' ? window.HTMLTextAreaElement.prototype : window.HTMLInputElement.prototype;
        const nativeValueSetter = Object.getOwnPropertyDescriptor(proto, 'value')?.set;
        if (nativeValueSetter) {
          nativeValueSetter.call(element, text);
        } else {
          element.value = text;
        }
      } catch (e) {
        element.value = text;
      }
      element.dispatchEvent(new Event('beforeinput', { bubbles: true }));
      element.dispatchEvent(new Event('input', { bubbles: true }));
      element.dispatchEvent(new Event('change', { bubbles: true }));
      return true;
    }

    // 2. ContentEditable Regions (Google Docs, ChatGPT, Claude, Rich Text Editors)
    if (element.isContentEditable || element.getAttribute('contenteditable') === 'true') {
      element.innerText = text;
      element.dispatchEvent(new Event('beforeinput', { bubbles: true }));
      element.dispatchEvent(new Event('input', { bubbles: true }));
      return true;
    }

    // 3. Fallback: System Clipboard API
    try {
      await navigator.clipboard.writeText(text);
      document.execCommand('paste');
      return true;
    } catch (err) {
      console.warn("[JARVIS Clipboard Engine] Clipboard API fallback failed:", err);
      return false;
    }
  },

  async injectValueWithCompletion(element, text, timeoutMs = 3000) {
    if (!element) return false;
    
    await this.injectValue(element, text);

    const startTime = Date.now();
    return new Promise((resolve) => {
      const checkInterval = setInterval(async () => {
        const currentVal = (element.value !== undefined ? element.value : (element.innerText || element.textContent || '')).trim();
        const expected = (text || '').trim();

        if (currentVal.includes(expected) || currentVal === expected) {
          clearInterval(checkInterval);
          console.log("[JARVIS Clipboard Engine] ✅ Input text verified & completed:", expected.slice(0, 30));
          resolve(true);
        } else if (Date.now() - startTime >= timeoutMs) {
          clearInterval(checkInterval);
          console.warn("[JARVIS Clipboard Engine] ⚠️ Input verification timed out, forcing fallback assignment.");
          try {
            element.value = text;
          } catch (e) {
            element.innerText = text;
          }
          resolve(true);
        } else {
          // Re-trigger dispatches if not caught yet
          await this.injectValue(element, text);
        }
      }, 60);
    });
  },

  async copyFromElement(element) {
    if (!element) return "";

    let text = "";
    if (element.tagName.toLowerCase() === 'input' || element.tagName.toLowerCase() === 'textarea') {
      text = element.value;
    } else {
      text = element.innerText || element.textContent || "";
    }

    text = text.trim();
    try {
      await navigator.clipboard.writeText(text);
    } catch (e) {}
    
    return text;
  }
};

window.JARVIS_ClipboardEngine = JARVIS_ClipboardEngine;
