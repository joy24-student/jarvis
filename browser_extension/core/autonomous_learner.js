/**
 * JARVIS Supreme Web Suite — Enterprise Autonomous User Pattern Learner v4.2.0
 * Features:
 * - Enterprise PII & Security Sanitization (Redacts passwords, tokens, emails, CCs)
 * - Resilient Multi-Strategy CSS & ARIA Selector Builder
 * - Input Debouncing & Form Transaction Clustering
 * - Page Lifecycle Auto-Flush (beforeunload / pagehide)
 */

(function () {
  let interactionBuffer = [];
  let lastEventTime = Date.now();
  let inputDebounceTimers = new Map();

  // PII & Sensitive Field Blacklist Rules
  const SENSITIVE_KEYWORDS = [
    "password", "passwd", "pwd", "secret", "token", "apikey", "api_key",
    "auth", "creditcard", "cardnum", "ccnum", "cvv", "cvc", "ssn", "pin"
  ];

  // Regex Patterns for PII Redaction
  const EMAIL_REGEX = /[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}/g;
  const CREDIT_CARD_REGEX = /\b(?:\d[ -]*?){13,16}\b/g;

  function isSensitiveField(el) {
    if (!el) return true;
    const type = (el.type || "").toLowerCase();
    if (["password", "hidden", "file"].includes(type)) return true;

    const attributesStr = [
      el.name, el.id, el.autocomplete,
      el.getAttribute("aria-label"), el.getAttribute("placeholder")
    ].filter(Boolean).join(" ").toLowerCase();

    return SENSITIVE_KEYWORDS.some(kw => attributesStr.includes(kw));
  }

  function sanitizeText(text) {
    if (!text || typeof text !== "string") return "";
    let cleaned = text.slice(0, 100).trim();
    cleaned = cleaned.replace(EMAIL_REGEX, "[REDACTED_EMAIL]");
    cleaned = cleaned.replace(CREDIT_CARD_REGEX, "[REDACTED_CARD]");
    return cleaned;
  }

  function buildRobustSelector(el) {
    if (!el || el === document.body || el === document.documentElement) return "body";

    // 1. Static ID (Skip dynamic framework IDs like ember123, react-aria-4, guid-xyz)
    if (el.id && !/\d{4,}/.test(el.id) && !/^(ember|react|vue|ng-|css-)/i.test(el.id)) {
      return `#${CSS.escape(el.id)}`;
    }

    // 2. High-priority Data & ARIA Attributes
    const testAttr = el.getAttribute("data-testid") || el.getAttribute("data-id") || el.getAttribute("data-cy") || el.getAttribute("data-action");
    if (testAttr) {
      return `[data-testid="${CSS.escape(testAttr)}"]`;
    }

    if (el.name && ["INPUT", "SELECT", "TEXTAREA"].includes(el.tagName)) {
      return `${el.tagName.toLowerCase()}[name="${CSS.escape(el.name)}"]`;
    }

    const ariaLabel = el.getAttribute("aria-label");
    if (ariaLabel && ariaLabel.length < 50) {
      return `[aria-label="${CSS.escape(ariaLabel)}"]`;
    }

    const role = el.getAttribute("role");
    if (role && ["button", "link", "searchbox", "tab"].includes(role)) {
      return `${el.tagName.toLowerCase()}[role="${role}"]`;
    }

    // 3. Fallback Hierarchical DOM Path
    let path = el.tagName.toLowerCase();
    if (el.className && typeof el.className === "string") {
      const validClasses = el.className
        .split(/\s+/)
        .filter(c => c && !c.includes(":") && !c.includes("/") && !/\d{3,}/.test(c))
        .slice(0, 2);
      if (validClasses.length > 0) {
        path += `.${validClasses.map(c => CSS.escape(c)).join(".")}`;
      }
    }

    if (el.parentElement && el.parentElement !== document.body) {
      const parentSelector = buildRobustSelector(el.parentElement);
      return `${parentSelector} > ${path}`;
    }

    return path;
  }

  // Click Event Listener
  document.addEventListener("click", (e) => {
    const target = e.target;
    if (!target || isSensitiveField(target)) return;

    const now = Date.now();
    const timeDelta = now - lastEventTime;
    lastEventTime = now;

    const step = {
      action: "click",
      selector: buildRobustSelector(target),
      text: sanitizeText(target.innerText || target.value || target.getAttribute("title")),
      tagName: target.tagName ? target.tagName.toLowerCase() : "unknown",
      url: window.location.href,
      delay_ms: timeDelta,
      timestamp: now
    };

    bufferAndSync(step);
  }, true);

  // Debounced Input Change Listener
  document.addEventListener("input", (e) => {
    const target = e.target;
    if (!target || !["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName) || isSensitiveField(target)) {
      return;
    }

    const selector = buildRobustSelector(target);
    clearTimeout(inputDebounceTimers.get(selector));

    const timer = setTimeout(() => {
      const now = Date.now();
      const val = target.value || "";
      const step = {
        action: "input",
        selector: selector,
        value_length: val.length,
        text_sample: val.length > 0 ? sanitizeText(val.slice(0, 15)) : "",
        url: window.location.href,
        timestamp: now
      };
      bufferAndSync(step);
      inputDebounceTimers.delete(selector);
    }, 600);

    inputDebounceTimers.set(selector, timer);
  }, true);

  function bufferAndSync(step) {
    interactionBuffer.push(step);
    if (interactionBuffer.length >= 3) {
      flushBuffer();
    }
  }

  function flushBuffer() {
    if (interactionBuffer.length === 0) return;
    const payload = {
      type: "AUTONOMOUS_PATTERN_LOGGED",
      url: window.location.href,
      domain: window.location.hostname,
      title: document.title,
      sequence: [...interactionBuffer],
      timestamp: Date.now()
    };
    notifyJarvisPattern(payload);
    interactionBuffer = [];
  }

  function notifyJarvisPattern(data) {
    if (typeof chrome !== "undefined" && chrome.runtime) {
      chrome.runtime.sendMessage({
        target: "JARVIS_BACKEND",
        data: data
      });
    }
  }

  // Page Lifecycle Flush (Ensure no pattern loss on navigation)
  window.addEventListener("beforeunload", flushBuffer);
  window.addEventListener("pagehide", flushBuffer);

})();
