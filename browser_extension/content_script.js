/**
 * JARVIS Supreme Web Suite — Main Content Script
 * Loads and orchestrates all core engines (AI stream detection, DOM reader,
 * form submission, and command execution).
 */

(function () {
  console.log("[JARVIS Supreme Suite v4.1.0] Injected & Active on", window.location.href);

  const ORDINALS = { first: 1, "1st": 1, second: 2, "2nd": 2, third: 3, "3rd": 3, fourth: 4, "4th": 4, fifth: 5, "5th": 5 };
  const GENERIC_WORDS = new Set(["the", "a", "an", "click", "open", "select", "first", "second", "third", "fourth", "fifth", "1st", "2nd", "3rd", "4th", "5th", "link", "button", "icon", "result", "search"]);

  function elementText(el) {
    return [el.innerText, el.textContent, el.getAttribute("aria-label"), el.getAttribute("title"), el.getAttribute("alt"), el.value]
      .filter(Boolean).join(" ").replace(/\s+/g, " ").trim();
  }

  function isVisible(el) {
    const rect = el.getBoundingClientRect();
    const style = getComputedStyle(el);
    return rect.width > 1 && rect.height > 1 && style.visibility !== "hidden" && style.display !== "none" && Number(style.opacity || 1) > 0;
  }

  function interactiveElements(root = document) {
    const selector = "a[href],button,input,textarea,select,[role='button'],[role='link'],[tabindex]";
    const found = Array.from(root.querySelectorAll(selector));
    for (const node of root.querySelectorAll("*")) {
      if (node.shadowRoot) found.push(...interactiveElements(node.shadowRoot));
    }
    return found.filter((el, index, all) => all.indexOf(el) === index && isVisible(el) && !el.disabled);
  }

  function semanticElement(target) {
    const normalized = String(target || "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
    const words = normalized.split(/\s+/).filter(Boolean);
    const ordinalWord = words.find(word => ORDINALS[word]);
    const ordinal = ordinalWord ? ORDINALS[ordinalWord] : 1;
    const wanted = words.filter(word => !GENERIC_WORDS.has(word));
    const wantsLink = words.includes("link") || words.includes("result");

    let candidates = interactiveElements();
    if (wantsLink) {
      candidates = candidates.filter(el => el.matches("a[href],[role='link']"));
    }

    const ranked = candidates.map(el => {
      const text = elementText(el);
      const haystack = text.toLowerCase();
      const rect = el.getBoundingClientRect();
      let score = wanted.reduce((total, token) => total + (haystack.includes(token) ? 20 : -8), 0);
      if (wanted.length && haystack === wanted.join(" ")) score += 60;
      if (el.closest("main,[role='main'],#search")) score += 15;
      if (el.closest("nav,header,footer")) score -= 18;
      if (rect.top < 0 || rect.top > innerHeight) score -= 8;
      return { el, text, rect, score };
    }).filter(item => !wanted.length || item.score > 0);

    ranked.sort((a, b) => (b.score - a.score) || (a.rect.top - b.rect.top) || (a.rect.left - b.rect.left));
    return ranked[ordinal - 1] || null;
  }

  function describeElement(item) {
    if (!item) return { success: false, error: "No matching visible element" };
    const { el, rect, text } = item;
    return {
      success: true,
      text,
      tag: el.tagName.toLowerCase(),
      role: el.getAttribute("role") || "",
      href: el.href || "",
      selector: (typeof SelectorEngine !== "undefined") ? SelectorEngine.getSelector(el) : "",
      rect: { x: rect.x, y: rect.y, width: rect.width, height: rect.height },
      viewport: { width: innerWidth, height: innerHeight, devicePixelRatio: window.devicePixelRatio },
      url: location.href
    };
  }

  // Read DOM Helper
  function readDomContent(selector = "body", mode = "text") {
    let elements = [];
    if (selector && selector !== "body") {
      try {
        elements = Array.from(document.querySelectorAll(selector));
      } catch (e) {
        elements = [document.body];
      }
    } else {
      elements = [document.body];
    }

    if (elements.length === 0) {
      return { found: false, count: 0, content: "" };
    }

    const contents = elements.map(el => {
      return mode === "html" ? el.innerHTML : (el.innerText || el.textContent).trim();
    });

    return {
      found: true,
      count: elements.length,
      content: contents.length === 1 ? contents[0] : contents.join("\n\n---\n\n")
    };
  }

  // Command Listener (resynchronizes with background service worker & JARVIS backend)
  chrome.runtime.onMessage.addListener((command, sender, sendResponse) => {
    const action = command.action || command.type;

    try {
      if (action === "READ_DOM") {
        const res = readDomContent(command.selector || "body", command.mode || "text");
        sendResponse({ success: true, ...res });
      }
      else if (action === "CLICK_ELEMENT") {
        const el = String(command.selector || "").startsWith("//")
          ? document.evaluate(command.selector, document, null, XPathResult.FIRST_ORDERED_NODE_TYPE, null).singleNodeValue
          : document.querySelector(command.selector);
        if (el) {
          el.click();
          sendResponse({ success: true, message: `Clicked [${command.selector}]` });
        } else {
          sendResponse({ success: false, error: `Element [${command.selector}] not found` });
        }
      }
      else if (action === "LOCATE_SEMANTIC") {
        sendResponse(describeElement(semanticElement(command.target)));
      }
      else if (action === "CLICK_SEMANTIC") {
        const item = semanticElement(command.target);
        if (!item) {
          sendResponse({ success: false, error: `No visible element matching '${command.target}'` });
        } else {
          item.el.scrollIntoView({ block: "center", inline: "center", behavior: "instant" });
          item.el.focus({ preventScroll: true });
          const details = describeElement({ ...item, rect: item.el.getBoundingClientRect() });
          item.el.click();
          sendResponse({ ...details, success: true, message: `Clicked semantic target '${command.target}'` });
        }
      }
      else if (action === "LIST_INTERACTIVE") {
        const elements = interactiveElements().slice(0, Math.max(1, Math.min(Number(command.limit) || 200, 500)));
        sendResponse({ success: true, count: elements.length, elements: elements.map(el => describeElement({ el, rect: el.getBoundingClientRect(), text: elementText(el) })) });
      }
      else if (action === "TYPE_TEXT") {
        const el = document.querySelector(command.selector);
        if (el) {
          el.focus();
          el.value = command.text || "";
          el.dispatchEvent(new Event("input", { bubbles: true }));
          el.dispatchEvent(new Event("change", { bubbles: true }));
          sendResponse({ success: true, message: `Typed into [${command.selector}]` });
        } else {
          sendResponse({ success: false, error: `Element [${command.selector}] not found` });
        }
      }
      else if (action === "PING") {
        sendResponse({ success: true, message: "PONG", url: window.location.href, title: document.title });
      }
      else {
        sendResponse({ success: false, error: `Unknown command: ${action}` });
      }
    } catch (err) {
      sendResponse({ success: false, error: err.toString() });
    }

    return true;
  });

})();
