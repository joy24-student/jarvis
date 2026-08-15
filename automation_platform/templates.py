from typing import Dict, List
from models.workflow import Workflow
from models.node import WorkflowNode, NodePort
from models.edge import WorkflowEdge

class TemplateRegistry:
    """Registry of pre-built industrial workflow templates."""

    @classmethod
    def get_templates(cls) -> List[Dict[str, str]]:
        return [
            {
                "id": "chatgpt_prompt_loop",
                "name": "[CHATGPT] ChatGPT Continuous Prompt Loop",
                "description": "Submits prompts to ChatGPT, uses AI Vision to observe completion, and loops for continuous generation."
            },
            {
                "id": "form_auto_filler",
                "name": "[FORM] Form Auto-Filler & Submitter",
                "description": "Reads data file, inputs form fields, submits, waits for page reload, and repeats."
            },
            {
                "id": "web_scraper_ai_digest",
                "name": "[WEB] Web Scraper -> AI Summary -> Telegram",
                "description": "Scrapes website text, summarizes with Gemini LLM, and posts digest to Telegram channel."
            },
            {
                "id": "desktop_file_watcher",
                "name": "[FILES] Folder Watcher & Converter",
                "description": "Monitors folder for incoming files, runs processing macro, and saves converted result."
            }
        ]

    @classmethod
    def load_template(cls, template_id: str) -> Workflow:
        if template_id == "chatgpt_prompt_loop":
            wf = Workflow(name="ChatGPT Continuous Prompt Loop", description="Auto-prompt loop with AI Vision completion check")
            n1 = WorkflowNode("trigger_hotkey", "Hotkey F6", x=100, y=150, config={"hotkey": "F6"})
            n2 = WorkflowNode("type_text", "Type Prompt", x=320, y=150, config={"text": "Write a story about {{topic}}", "mode": "paste"})
            n3 = WorkflowNode("mouse_click", "Click Submit", x=540, y=150, config={"x": 950, "y": 820, "button": "left"})
            n4 = WorkflowNode("smart_wait", "Wait for AI Done", x=760, y=150, config={"watcher": "vision", "prompt": "Has ChatGPT finished outputting?", "timeout": 15})
            
            wf.add_node(n1); wf.add_node(n2); wf.add_node(n3); wf.add_node(n4)
            wf.add_edge(WorkflowEdge(n1.id, "out", n2.id, "in"))
            wf.add_edge(WorkflowEdge(n2.id, "out", n3.id, "in"))
            wf.add_edge(WorkflowEdge(n3.id, "out", n4.id, "in"))
            return wf

        elif template_id == "web_scraper_ai_digest":
            wf = Workflow(name="Web Scraper → AI Summary → Telegram", description="Scrapes URL, summarizes, and sends Telegram alert")
            n1 = WorkflowNode("trigger_timer", "Hourly Timer", x=100, y=150, config={"interval_seconds": 3600})
            n2 = WorkflowNode("http_request", "Scrape Website", x=320, y=150, config={"url": "https://news.ycombinator.com", "method": "GET", "output_var": "web_text"})
            n3 = WorkflowNode("ai_text", "Summarize Text", x=540, y=150, config={"prompt": "Summarize key news from: {{web_text}}", "output_var": "summary"})
            n4 = WorkflowNode("notify_telegram", "Post to Telegram", x=760, y=150, config={"message": "🚨 Daily AI News Digest:\n{{summary}}"})
            
            wf.add_node(n1); wf.add_node(n2); wf.add_node(n3); wf.add_node(n4)
            wf.add_edge(WorkflowEdge(n1.id, "out", n2.id, "in"))
            wf.add_edge(WorkflowEdge(n2.id, "out", n3.id, "in"))
            wf.add_edge(WorkflowEdge(n3.id, "out", n4.id, "in"))
            return wf

        else:
            # Default template
            wf = Workflow(name="Custom Workflow", description="Blank canvas")
            n1 = WorkflowNode("trigger_hotkey", "Start Trigger", x=100, y=150)
            n2 = WorkflowNode("type_text", "Sample Action", x=350, y=150)
            wf.add_node(n1); wf.add_node(n2)
            wf.add_edge(WorkflowEdge(n1.id, "out", n2.id, "in"))
            return wf
