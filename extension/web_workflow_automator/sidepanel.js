document.addEventListener("DOMContentLoaded", () => {
  const goalInput = document.getElementById("goal-input");
  const synthesizeBtn = document.getElementById("synthesize-btn");
  const trainAiBtn = document.getElementById("train-ai-btn");
  const macroNameInput = document.getElementById("macro-name");
  const macroVarsInput = document.getElementById("macro-vars");
  const stepContainer = document.getElementById("step-container");
  const runMacroBtn = document.getElementById("run-macro-btn");
  const exportJsonBtn = document.getElementById("export-json-btn");
  const clearStepsBtn = document.getElementById("clear-steps-btn");
  const auditLog = document.getElementById("audit-log");

  let currentSteps = [];

  function log(msg) {
    const time = new Date().toLocaleTimeString();
    auditLog.textContent += `\n[${time}] ${msg}`;
    auditLog.scrollTop = auditLog.scrollHeight;
  }

  function renderSteps(steps) {
    currentSteps = steps || [];
    stepContainer.innerHTML = "";

    if (currentSteps.length === 0) {
      stepContainer.innerHTML = `
        <div style="text-align: center; color: #3a8a9a; font-size: 11px; padding: 20px;">
          No steps recorded yet. Click 🔴 Record in popup or ⚡ Synthesize above.
        </div>
      `;
      return;
    }

    currentSteps.forEach((step, index) => {
      const card = document.createElement("div");
      card.className = "step-card";
      
      const header = document.createElement("div");
      header.className = "step-header";

      const typeSpan = document.createElement("span");
      typeSpan.className = "step-type";
      typeSpan.textContent = `${index + 1}. ${step.type}`;

      const delBtn = document.createElement("button");
      delBtn.className = "btn";
      delBtn.style.padding = "1px 5px";
      delBtn.style.fontSize = "9px";
      delBtn.textContent = "✕";
      delBtn.addEventListener("click", () => {
        currentSteps.splice(index, 1);
        chrome.storage.local.set({ activeRecording: currentSteps }, () => renderSteps(currentSteps));
      });

      header.appendChild(typeSpan);
      header.appendChild(delBtn);
      card.appendChild(header);

      // Detail summary
      const descDiv = document.createElement("div");
      descDiv.style.fontFamily = "monospace";
      descDiv.style.color = "#d8f8ff";
      descDiv.textContent = step.text || step.url || (step.selectors ? step.selectors.css : "Action");
      card.appendChild(descDiv);

      // Editable Reason / Intent Description
      const reasonInput = document.createElement("input");
      reasonInput.type = "text";
      reasonInput.className = "reason-input";
      reasonInput.placeholder = "Describe action reason for AI training (e.g. Clicks submit button to generate text)";
      reasonInput.value = step.reason_description || "";
      reasonInput.addEventListener("input", (e) => {
        currentSteps[index].reason_description = e.target.value;
        chrome.storage.local.set({ activeRecording: currentSteps });
      });
      card.appendChild(reasonInput);

      stepContainer.appendChild(card);
    });
  }

  // Load steps from chrome storage
  chrome.storage.local.get(["activeRecording", "lastMacro"], (data) => {
    const steps = data.activeRecording || data.lastMacro || [];
    renderSteps(steps);
  });

  // Listen for storage changes
  chrome.storage.onChanged.addListener((changes) => {
    if (changes.activeRecording) {
      renderSteps(changes.activeRecording.newValue);
    }
  });

  // ⚡ Goal Synthesizer
  synthesizeBtn.addEventListener("click", async () => {
    const goal = goalInput.value.trim();
    if (!goal) {
      log("ERROR: Enter a goal description to synthesize.");
      return;
    }

    log(`⚡ Synthesizing workflow for goal: "${goal}"...`);
    try {
      const res = await fetch("http://localhost:5050/api/macro/synthesize", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ goal: goal })
      });

      if (res.ok) {
        const data = await res.json();
        if (data.macro && data.macro.steps) {
          macroNameInput.value = data.macro.name || `Workflow: ${goal.slice(0, 30)}`;
          renderSteps(data.macro.steps);
          chrome.storage.local.set({ activeRecording: data.macro.steps });
          log(`✅ Workflow Synthesized Successfully (${data.macro.steps.length} steps)!`);
        }
      } else {
        log("❌ Synthesis request failed.");
      }
    } catch (err) {
      log(`❌ Error connecting to JARVIS Synthesizer: ${err.message}`);
    }
  });

  // 🧠 Train AI Knowledge Base
  trainAiBtn.addEventListener("click", async () => {
    if (currentSteps.length === 0) {
      log("ERROR: No steps to train.");
      return;
    }

    log("🧠 Training AI Knowledge Base with recorded steps & action reasons...");
    try {
      const res = await fetch("http://localhost:5050/api/macro/train_kb", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ steps: currentSteps })
      });

      if (res.ok) {
        log("✅ AI Knowledge Base trained successfully! Patterns & reasons stored.");
      } else {
        log("❌ Training request failed.");
      }
    } catch (err) {
      log(`❌ Error connecting to JARVIS Training Engine: ${err.message}`);
    }
  });

  clearStepsBtn.addEventListener("click", () => {
    currentSteps = [];
    chrome.storage.local.set({ activeRecording: [], lastMacro: [] }, () => {
      renderSteps([]);
      log("Cleared step timeline.");
    });
  });

  // Run Macro
  runMacroBtn.addEventListener("click", () => {
    if (currentSteps.length === 0) {
      log("ERROR: Step timeline is empty.");
      return;
    }

    const varsRaw = macroVarsInput.value.trim().split("\n");
    const variables = {};
    varsRaw.forEach(line => {
      const parts = line.split("=");
      if (parts.length >= 2) {
        variables[parts[0].trim()] = parts.slice(1).join("=").trim();
      }
    });

    const macroObj = {
      name: macroNameInput.value.trim() || "Web Macro Workflow",
      version: 4,
      created: new Date().toISOString(),
      steps: currentSteps
    };

    log(`Triggering execution of "${macroObj.name}" (${currentSteps.length} steps)...`);

    chrome.runtime.sendMessage({
      action: "PLAY_MACRO",
      macro: macroObj,
      variables: variables
    }, (response) => {
      if (response && response.status === "SUCCESS") {
        log("✅ Macro executed successfully!");
      } else {
        log(`❌ Macro execution failed: ${response ? JSON.stringify(response) : "Unknown error"}`);
      }
    });
  });

  // Export JSON Macro
  exportJsonBtn.addEventListener("click", () => {
    const macroObj = {
      name: macroNameInput.value.trim() || "Web Macro Workflow",
      version: 4,
      created: new Date().toISOString(),
      variables: macroVarsInput.value,
      steps: currentSteps
    };

    const dataStr = "data:text/json;charset=utf-8," + encodeURIComponent(JSON.stringify(macroObj, null, 2));
    const dlAnchor = document.createElement('a');
    dlAnchor.setAttribute("href", dataStr);
    dlAnchor.setAttribute("download", `${macroObj.name.replace(/[^a-z0-9]/gi, '_').toLowerCase()}.json`);
    document.body.appendChild(dlAnchor);
    dlAnchor.click();
    dlAnchor.remove();

    log("Exported macro JSON file.");
  });
});
