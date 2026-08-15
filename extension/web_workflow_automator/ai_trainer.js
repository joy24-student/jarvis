/**
 * JARVIS AI Self-Training Content Script
 * Extracts DOM landmarks, scroll offsets, and action context for self-training knowledge base.
 */
const JARVIS_AITrainer = {

  captureStepContext(element, actionType) {
    if (!element) return {};

    const rect = element.getBoundingClientRect();
    const scrollY = window.scrollY || window.pageYOffset || 0;
    
    return {
      scroll_offset: Math.round(scrollY),
      element_bounds: {
        x: Math.round(rect.left),
        y: Math.round(rect.top),
        width: Math.round(rect.width),
        height: Math.round(rect.height)
      },
      page_title: document.title,
      domain: window.location.hostname
    };
  }
};

window.JARVIS_AITrainer = JARVIS_AITrainer;
