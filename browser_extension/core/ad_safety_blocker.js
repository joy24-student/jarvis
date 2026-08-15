/**
 * JARVIS Supreme Web Suite — Ad & Safety Blocker Engine
 * Filters harmful domains, ad networks, and blocks adult/pornographic keywords.
 */

(function () {
  const AD_TRACKER_DOMAINS = [
    "doubleclick.net", "googlesyndication.com", "adservice.google.com",
    "adnxs.com", "mediavine.com", "taboola.com", "outbrain.com",
    "criteo.com", "popads.net", "popcash.net", "propellerads.com"
  ];

  const ADULT_KEYWORDS = [
    "porn", "xxx", "xvideos", "pornhub", "xnxx", "hentai", "redtube",
    "youporn", "xhamster", "erotic", "nsfw", "sexvid", "camgirls", "nudity"
  ];

  function checkSafetyAndBlock() {
    const url = window.location.href.toLowerCase();
    const title = document.title.toLowerCase();
    const bodyText = (document.body ? document.body.innerText : "").slice(0, 3000).toLowerCase();

    // Check adult keywords
    let matchedKeyword = "";
    for (const kw of ADULT_KEYWORDS) {
      if (url.includes(kw) || title.includes(kw)) {
        matchedKeyword = kw;
        break;
      }
    }

    if (matchedKeyword) {
      blockPage(`Blocked Adult/Explicit Content (Keyword: "${matchedKeyword}")`);
      notifyJarvisSafetyBlock(url, `Adult Content (${matchedKeyword})`);
      return;
    }

    // Clean inline ads
    cleanAdElements();
  }

  function cleanAdElements() {
    const adSelectors = [
      "ins.adsbygoogle", "div[id*='google_ads']", "div[class*='ad-container']",
      "div[class*='ad-wrapper']", "iframe[src*='doubleclick']", "iframe[src*='adservice']",
      "div[id*='taboola']", "div[id*='outbrain']"
    ];

    let removedCount = 0;
    adSelectors.forEach(sel => {
      try {
        document.querySelectorAll(sel).forEach(el => {
          el.remove();
          removedCount++;
        });
      } catch (e) {}
    });

    if (removedCount > 0) {
      try {
        if (typeof chrome !== "undefined" && chrome.runtime) {
          chrome.runtime.sendMessage({
            target: "JARVIS_BACKEND",
            data: {
              type: "AD_BLOCKED",
              count: removedCount,
              url: window.location.href,
              timestamp: Date.now()
            }
          });
        }
      } catch (e) {}
    }
  }

  function blockPage(reason) {
    document.documentElement.innerHTML = `
      <div style="background:#000c14;color:#ff3355;height:100vh;display:flex;flex-direction:column;align-items:center;justify-content:center;font-family:'Segoe UI',sans-serif;text-align:center;padding:20px;">
        <div style="font-size:64px;margin-bottom:10px;">🛡️</div>
        <h1 style="color:#ff3355;margin:0 0 10px 0;font-size:28px;">ACCESS BLOCKED BY JARVIS SAFETY SHIELD</h1>
        <p style="color:#8ffcff;font-size:16px;max-width:500px;">This webpage has been blocked because it triggered safety policies.</p>
        <div style="background:#1a0005;border:1px solid #660018;color:#ff8899;padding:10px 20px;border-radius:6px;margin-top:15px;font-family:monospace;">${reason}</div>
      </div>
    `;
  }

  function notifyJarvisSafetyBlock(url, reason) {
    if (typeof chrome !== "undefined" && chrome.runtime) {
      chrome.runtime.sendMessage({
        target: "JARVIS_BACKEND",
        data: {
          type: "SAFETY_BLOCKED",
          url: url,
          reason: reason,
          timestamp: Date.now()
        }
      });
    }
  }

  // Run on load and DOM changes
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", checkSafetyAndBlock);
  } else {
    checkSafetyAndBlock();
  }

  // Observe dynamically inserted ads
  const adObserver = new MutationObserver(() => cleanAdElements());
  adObserver.observe(document.documentElement, { childList: true, subtree: true });

})();
