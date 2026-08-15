console.log("[JARVIS AI Studio Bridge] Extension Content Script Loaded.");

let lastProcessedResponse = "";
let isObserving = false;
let isGenerating = false;

// JARVIS Bridge Server Endpoint
const JARVIS_BRIDGE_URL = "http://localhost:5050/api/ai_studio/response";

/**
 * Extract the latest AI Studio generated response text from the DOM.
 */
function getLatestAIResponseText() {
  const chatTurns = document.querySelectorAll('ms-chat-turn, .chat-turn, [data-test-id="chat-turn"]');
  if (!chatTurns || chatTurns.length === 0) {
    // Fallback: look for general response containers or markdown blocks
    const mdBlocks = document.querySelectorAll('.markdown-body, .model-response, [class*="response"]');
    if (mdBlocks.length > 0) {
      return mdBlocks[mdBlocks.length - 1].innerText.strip ? mdBlocks[mdBlocks.length - 1].innerText.trim() : mdBlocks[mdBlocks.length - 1].innerText;
    }
    return "";
  }
  
  const lastTurn = chatTurns[chatTurns.length - 1];
  return lastTurn ? lastTurn.innerText.trim() : "";
}

/**
 * Check if AI Studio is currently generating a response (spinner or disabled submit button).
 */
function checkIsGenerating() {
  const runBtn = document.querySelector('button[aria-label*="Run"], button[aria-label*="Cancel"], .run-button, button.run');
  if (!runBtn) return false;
  
  const ariaLabel = (runBtn.getAttribute('aria-label') || '').toLowerCase();
  const text = (runBtn.innerText || '').toLowerCase();
  
  // If button says Cancel or stop icon is visible, it's generating
  if (ariaLabel.includes('cancel') || ariaLabel.includes('stop') || text.includes('cancel') || text.includes('stop')) {
    return true;
  }
  
  // Check for spinner / loading elements
  const spinner = document.querySelector('.spinner, mat-spinner, [role="progressbar"], .loading-indicator');
  return !!spinner;
}

/**
 * Inject text into AI Studio input box and optionally click Submit/Run.
 */
async function injectPromptAndSubmit(promptText, autoSubmit = true) {
  console.log("[JARVIS AI Studio Bridge] Injecting new prompt:", promptText);
  
  // Find AI Studio input container
  let inputElem = document.querySelector('textarea, ms-prompt-input, [contenteditable="true"], .input-area textarea');
  if (!inputElem) {
    console.error("[JARVIS AI Studio Bridge] Could not locate AI Studio prompt input element.");
    return false;
  }
  
  inputElem.focus();
  
  if (inputElem.tagName.toLowerCase() === 'textarea') {
    inputElem.value = promptText;
    inputElem.dispatchEvent(new Event('input', { bubbles: true }));
    inputElem.dispatchEvent(new Event('change', { bubbles: true }));
  } else {
    inputElem.innerText = promptText;
    inputElem.dispatchEvent(new Event('input', { bubbles: true }));
  }
  
  await new Promise(r => setTimeout(r, 500));
  
  if (autoSubmit) {
    console.log("[JARVIS AI Studio Bridge] Auto-submitting prompt...");
    let runBtn = document.querySelector('button[aria-label*="Run"], .run-button, button.run, button[type="submit"]');
    if (runBtn && !runBtn.disabled) {
      runBtn.click();
      console.log("[JARVIS AI Studio Bridge] Run button clicked successfully!");
    } else {
      // Fallback: Dispatch Ctrl+Enter
      inputElem.dispatchEvent(new KeyboardEvent('keydown', {
        key: 'Enter', code: 'Enter', keyCode: 13, ctrlKey: true, bubbles: true
      }));
    }
  }
  return true;
}

/**
 * Handle AI Studio response completion event.
 */
async function onAIResponseCompleted(responseText) {
  if (!responseText || responseText === lastProcessedResponse) return;
  lastProcessedResponse = responseText;
  
  console.log("[JARVIS AI Studio Bridge] AI Response Generation Completed!");
  console.log("[JARVIS AI Studio Bridge] Extracted Response Length:", responseText.length);
  
  try {
    const res = await fetch(JARVIS_BRIDGE_URL, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        response_text: responseText,
        url: window.location.href,
        timestamp: new Date().toISOString()
      })
    });
    
    if (res.ok) {
      const data = await res.json();
      console.log("[JARVIS AI Studio Bridge] JARVIS Server Response:", data);
      
      if (data.next_prompt) {
        await injectPromptAndSubmit(data.next_prompt, data.auto_submit !== false);
      }
    } else {
      console.warn("[JARVIS AI Studio Bridge] JARVIS Server returned status:", res.status);
    }
  } catch (err) {
    console.error("[JARVIS AI Studio Bridge] Error connecting to JARVIS Bridge Server:", err);
  }
}

/**
 * Main DOM Mutation Observer to track AI Studio status.
 */
function initObserver() {
  if (isObserving) return;
  isObserving = true;
  
  console.log("[JARVIS AI Studio Bridge] Initializing DOM Observer...");
  
  const observer = new MutationObserver(() => {
    const currentlyGenerating = checkIsGenerating();
    
    if (isGenerating && !currentlyGenerating) {
      // Transitioned from generating -> finished!
      console.log("[JARVIS AI Studio Bridge] Generation finished transition detected!");
      setTimeout(() => {
        const responseText = getLatestAIResponseText();
        onAIResponseCompleted(responseText);
      }, 1000);
    }
    
    isGenerating = currentlyGenerating;
  });
  
  observer.observe(document.body, {
    childList: true,
    subtree: true,
    characterData: true
  });
}

// Start observer when DOM is ready
if (document.readyState === "complete" || document.readyState === "interactive") {
  initObserver();
} else {
  document.addEventListener("DOMContentLoaded", initObserver);
}
