/**
 * JARVIS Selector Engine - 7-Tier Multi-Strategy Resilient Selector Resolver
 */
const JARVIS_SelectorEngine = {

  /**
   * Generates a 7-tier selector object for any target DOM element.
   */
  buildSelectors(element) {
    if (!element || !(element instanceof Element)) return null;

    const selectors = {
      id: element.id ? element.id : null,
      dataTestId: element.getAttribute('data-testid') || element.getAttribute('data-test-id') || element.getAttribute('data-qa') || null,
      ariaLabel: element.getAttribute('aria-label') || element.getAttribute('aria-labelledby') || null,
      css: this.getStableCssSelector(element),
      xpath: this.getXPath(element),
      text: element.innerText ? element.innerText.trim().slice(0, 50) : null,
      tagName: element.tagName.toLowerCase()
    };

    return selectors;
  },

  /**
   * Generates a clean, stable CSS selector.
   */
  getStableCssSelector(el) {
    if (el.id) return `#${CSS.escape(el.id)}`;
    if (el.getAttribute('data-testid')) return `[data-testid="${CSS.escape(el.getAttribute('data-testid'))}"]`;
    if (el.name) return `[name="${CSS.escape(el.name)}"]`;
    
    let path = [];
    while (el && el.nodeType === Node.ELEMENT_NODE) {
      let selector = el.nodeName.toLowerCase();
      if (el.id) {
        selector += `#${CSS.escape(el.id)}`;
        path.unshift(selector);
        break;
      } else {
        let sib = el, nth = 1;
        while (sib = sib.previousElementSibling) {
          if (sib.nodeName.toLowerCase() === selector) nth++;
        }
        if (nth !== 1) selector += `:nth-of-type(${nth})`;
      }
      path.unshift(selector);
      el = el.parentNode;
    }
    return path.join(" > ");
  },

  /**
   * Generates XPath for DOM element.
   */
  getXPath(element) {
    if (element.id !== '') return `//*[@id="${element.id}"]`;
    if (element === document.body) return '/html/body';

    let ix = 0;
    const siblings = element.parentNode ? element.parentNode.childNodes : [];
    for (let i = 0; i < siblings.length; i++) {
      const sibling = siblings[i];
      if (sibling === element) {
        return `${this.getXPath(element.parentNode)}/${element.tagName.toLowerCase()}[${ix + 1}]`;
      }
      if (sibling.nodeType === 1 && sibling.tagName === element.tagName) {
        ix++;
      }
    }
    return null;
  },

  /**
   * Resolves element using 7-tier fallback cascade:
   * ID -> data-testid -> aria-label -> CSS -> XPath -> Text Match -> Tag Fallback
   */
  resolveElement(selectors) {
    if (!selectors) return null;

    // Tier 1: ID
    if (selectors.id) {
      const el = document.getElementById(selectors.id);
      if (el && this.isVisible(el)) return el;
    }

    // Tier 2: data-testid
    if (selectors.dataTestId) {
      const el = document.querySelector(`[data-testid="${CSS.escape(selectors.dataTestId)}"], [data-test-id="${CSS.escape(selectors.dataTestId)}"]`);
      if (el && this.isVisible(el)) return el;
    }

    // Tier 3: aria-label
    if (selectors.ariaLabel) {
      const el = document.querySelector(`[aria-label="${CSS.escape(selectors.ariaLabel)}"]`);
      if (el && this.isVisible(el)) return el;
    }

    // Tier 4: Stable CSS
    if (selectors.css) {
      try {
        const el = document.querySelector(selectors.css);
        if (el && this.isVisible(el)) return el;
      } catch (e) {}
    }

    // Tier 5: XPath
    if (selectors.xpath) {
      try {
        const result = document.evaluate(selectors.xpath, document, null, XPathResult.FIRST_ORDERED_NODE_TYPE, null);
        if (result.singleNodeValue && this.isVisible(result.singleNodeValue)) return result.singleNodeValue;
      } catch (e) {}
    }

    // Tier 6: Text Content Match
    if (selectors.text && selectors.tagName) {
      const elements = Array.from(document.querySelectorAll(selectors.tagName));
      for (const el of elements) {
        if (el.innerText && el.innerText.trim().includes(selectors.text) && this.isVisible(el)) {
          return el;
        }
      }
    }

    return null;
  },

  isVisible(el) {
    if (!el) return false;
    const style = window.getComputedStyle(el);
    return style.display !== 'none' && style.visibility !== 'hidden' && style.opacity !== '0';
  }
};

window.JARVIS_SelectorEngine = JARVIS_SelectorEngine;
