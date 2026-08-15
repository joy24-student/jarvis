/**
 * JARVIS Supreme Web Suite — Media & Document Extractor Engine
 * Scans webpage for high-res images, videos, audio, and downloadable documents.
 * Connects to JARVIS download manager via voice command or 1-click trigger.
 */

(function () {

  function scanPageMedia() {
    const images = Array.from(document.querySelectorAll("img"))
      .map(img => img.src || img.dataset.src)
      .filter(src => src && src.startsWith("http") && !src.includes("icon") && !src.includes("logo") && !src.includes("avatar"))
      .slice(0, 20);

    const videos = Array.from(document.querySelectorAll("video, video source"))
      .map(v => v.src)
      .filter(src => src && src.startsWith("http"));

    const docs = Array.from(document.querySelectorAll("a"))
      .map(a => a.href)
      .filter(href => href && (href.endsWith(".pdf") || href.endsWith(".docx") || href.endsWith(".zip") || href.endsWith(".xlsx")))
      .slice(0, 10);

    return {
      images: Array.from(new Set(images)),
      videos: Array.from(new Set(videos)),
      docs: Array.from(new Set(docs)),
      url: window.location.href,
      title: document.title
    };
  }

  // Listen for commands from JARVIS or SidePanel
  if (typeof chrome !== "undefined" && chrome.runtime) {
    chrome.runtime.onMessage.addListener((cmd, sender, sendResponse) => {
      if (cmd.action === "EXTRACT_MEDIA" || cmd.type === "EXTRACT_MEDIA") {
        const media = scanPageMedia();
        sendResponse({ success: true, media: media });

        // Notify JARVIS backend for download manager
        chrome.runtime.sendMessage({
          target: "JARVIS_BACKEND",
          data: {
            type: "MEDIA_EXTRACTED",
            ...media,
            timestamp: Date.now()
          }
        });
      }
      return true;
    });
  }

})();
