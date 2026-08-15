/**
 * JARVIS Supreme Web Suite — Multi-Strategy Selector Engine
 * Generates enterprise-grade XPath, CSS selector, ID, and text anchor fallbacks for any DOM element.
 */

const SelectorEngine = {
  getSelector(el) {
    if (!el || el.nodeType !== Node.ELEMENT_NODE) return "body";
    if (el.id) return `#${el.id}`;
    if (el.getAttribute("data-testid")) return `[data-testid="${el.getAttribute('data-testid')}"]`;
    if (el.getAttribute("aria-label")) return `[aria-label="${el.getAttribute('aria-label')}"]`;
    if (el.name) return `[name="${el.name}"]`;

    // Try text anchor for buttons/links
    const text = (el.innerText || "").trim();
    if (text && text.length < 30 && ["BUTTON", "A", "SPAN"].includes(el.tagName)) {
      return `//${el.tagName.toLowerCase()}[contains(text(), "${text}")]`;
    }

    // Path construction
    const parts = [];
    let curr = el;
    while (curr && curr.nodeType === Node.ELEMENT_NODE && curr !== document.body) {
      let selector = curr.tagName.toLowerCase();
      if (curr.id) {
        selector += `#${curr.id}`;
        parts.unshift(selector);
        break;
      } else {
        let sibling = curr;
        let nth = 1;
        while (sibling = sibling.previousElementSibling) {
          if (sibling.tagName === curr.tagName) nth++;
        }
        if (nth > 1) selector += `:nth-of-type(${nth})`;
      }
      parts.unshift(selector);
      curr = curr.parentElement;
    }
    return parts.join(" > ") || el.tagName.toLowerCase();
  }
};
