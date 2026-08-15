/**
 * JARVIS Ad & Popup Blocker Engine v1.0
 * Blocks intrusive popup windows, ad banners, sticky overlays, and tracking frames.
 */
(function () {
  let isAdBlockerActive = true;

  const AD_SELECTORS = [
    '.ad', '.ads', '.ad-banner', '.ad-container', '.ad-wrapper', '.ad-box',
    '.ad-slot', '.ad-unit', '.ad-placement', '.adsbygoogle', '.google-ad',
    '[id*="google_ads"]', '[id*="taboola"]', '[id*="outbrain"]',
    'iframe[src*="doubleclick.net"]', 'iframe[src*="googlesyndication.com"]',
    'iframe[src*="ad-delivery"]', 'iframe[src*="popads"]', 'iframe[src*="popcash"]',
    '.popup-ad', '.modal-ad', '.overlay-ad', '.ad-overlay', '.sticky-ad',
    'div[class*="AdSlot"]', 'div[class*="adSlot"]', 'div[class*="sponsored"]'
  ];

  const styleId = 'jarvis-adblocker-styles';

  function injectAdBlockerStyles() {
    if (document.getElementById(styleId)) return;
    const style = document.createElement('style');
    style.id = styleId;
    style.textContent = `
      ${AD_SELECTORS.join(', ')} {
        display: none !important;
        visibility: hidden !important;
        opacity: 0 !important;
        pointer-events: none !important;
        height: 0 !important;
        width: 0 !important;
      }
    `;
    (document.head || document.documentElement).appendChild(style);
  }

  function removeAdBlockerStyles() {
    const el = document.getElementById(styleId);
    if (el) el.remove();
  }

  function blockPopupWindows() {
    const originalOpen = window.open;
    window.open = function (url, name, specs) {
      if (isAdBlockerActive) {
        // Allow user-initiated same-origin navigation if needed, but block typical popup ad patterns
        if (!url || url === 'about:blank' || url.includes('pop') || url.includes('ad') || url.includes('click')) {
          console.log('[JARVIS AdBlocker] Blocked popup window:', url);
          return null;
        }
      }
      return originalOpen.apply(this, arguments);
    };
  }

  function purgeDOMAds() {
    if (!isAdBlockerActive) return;
    try {
      const nodes = document.querySelectorAll(AD_SELECTORS.join(', '));
      nodes.forEach(node => {
        node.remove();
      });
    } catch (e) {}
  }

  function init() {
    if (typeof chrome !== 'undefined' && chrome.storage && chrome.storage.local) {
      chrome.storage.local.get(['adBlockerEnabled'], (res) => {
        isAdBlockerActive = res.adBlockerEnabled !== false; // default to true
        if (isAdBlockerActive) {
          injectAdBlockerStyles();
          blockPopupWindows();
          purgeDOMAds();
        }
      });

      chrome.storage.onChanged.addListener((changes) => {
        if (changes.adBlockerEnabled) {
          isAdBlockerActive = !!changes.adBlockerEnabled.newValue;
          if (isAdBlockerActive) {
            injectAdBlockerStyles();
            purgeDOMAds();
          } else {
            removeAdBlockerStyles();
          }
        }
      });
    } else {
      injectAdBlockerStyles();
      blockPopupWindows();
    }

    const observer = new MutationObserver(() => {
      if (isAdBlockerActive) purgeDOMAds();
    });

    if (document.body) {
      observer.observe(document.body, { childList: true, subtree: true });
    } else {
      document.addEventListener('DOMContentLoaded', () => {
        observer.observe(document.body, { childList: true, subtree: true });
      });
    }
  }

  init();

  window.JARVIS_AdBlocker = {
    toggle(enabled) {
      isAdBlockerActive = enabled;
      if (enabled) {
        injectAdBlockerStyles();
        purgeDOMAds();
      } else {
        removeAdBlockerStyles();
      }
    },
    isActive() {
      return isAdBlockerActive;
    }
  };
})();
