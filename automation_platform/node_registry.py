"""
NodeRegistry — extensible registry of all workflow node specs.
Includes 28 industrial-grade node types with Tabler icons.
"""
from typing import Any, Dict, List, Optional
from models.node import NodePort, WorkflowNode


class NodeSpec:
    """Specification metadata for a registered node type."""
    def __init__(
        self,
        node_type: str,
        title: str,
        category: str,
        icon: str,
        description: str,
        inputs: List[NodePort],
        outputs: List[NodePort],
        default_config: Dict[str, Any],
    ):
        self.node_type      = node_type
        self.title          = title
        self.category       = category
        self.icon           = icon
        self.description    = description
        self.inputs         = inputs
        self.outputs        = outputs
        self.default_config = default_config

    def create_instance(self, x: float = 100.0, y: float = 100.0,
                        node_id: Optional[str] = None) -> WorkflowNode:
        return WorkflowNode(
            node_type=self.node_type,
            title=self.title,
            x=x, y=y,
            node_id=node_id,
            config=dict(self.default_config),
            inputs=[NodePort(p.name, p.port_type, p.label) for p in self.inputs],
            outputs=[NodePort(p.name, p.port_type, p.label) for p in self.outputs],
            category=self.category,
            icon=self.icon,
        )


class NodeRegistry:
    """Extensible registry holding specifications for all visual workflow node types."""
    _specs: Dict[str, NodeSpec] = {}

    @classmethod
    def register(cls, spec: NodeSpec):
        cls._specs[spec.node_type] = spec

    @classmethod
    def get(cls, node_type: str) -> Optional[NodeSpec]:
        return cls._specs.get(node_type)

    @classmethod
    def all_specs(cls) -> List[NodeSpec]:
        return list(cls._specs.values())

    @classmethod
    def by_category(cls) -> Dict[str, List[NodeSpec]]:
        result: Dict[str, List[NodeSpec]] = {}
        for spec in cls._specs.values():
            result.setdefault(spec.category, []).append(spec)
        return result


# ──────────────────────────────────────────────────────────────────────────
# TRIGGERS
# ──────────────────────────────────────────────────────────────────────────
NodeRegistry.register(NodeSpec(
    node_type="trigger_timer",
    title="Timer Trigger",
    category="Triggers",
    icon="⏱",
    description="Fires periodically or on a cron schedule. Set interval_seconds or a cron expression.",
    inputs=[],
    outputs=[NodePort("out", "flow", "Out")],
    default_config={"interval_seconds": 60, "cron": ""},
))

NodeRegistry.register(NodeSpec(
    node_type="trigger_hotkey",
    title="Hotkey Trigger",
    category="Triggers",
    icon="⌨",
    description="Fires when a global keyboard shortcut is pressed.",
    inputs=[],
    outputs=[NodePort("out", "flow", "Out")],
    default_config={"hotkey": "Ctrl+Shift+R"},
))

NodeRegistry.register(NodeSpec(
    node_type="trigger_screen",
    title="Screen Match Trigger",
    category="Triggers",
    icon="👁",
    description="Fires when AI or vision confirms a condition is visible on screen.",
    inputs=[],
    outputs=[NodePort("out", "flow", "Out")],
    default_config={"prompt": "Has the target loaded?", "region": None, "timeout": 15},
))

NodeRegistry.register(NodeSpec(
    node_type="trigger_ai_screen",
    title="AI Screen Watch Trigger",
    category="Triggers",
    icon="🤖",
    description="Continuously monitors screen region; fires when Gemini Vision confirms the condition.",
    inputs=[],
    outputs=[NodePort("out", "flow", "Out")],
    default_config={
        "prompt": "Is there new content on screen?",
        "region": None,
        "interval_ms": 2000,
        "timeout": 60,
    },
))

NodeRegistry.register(NodeSpec(
    node_type="trigger_clipboard",
    title="Clipboard Trigger",
    category="Triggers",
    icon="📋",
    description="Fires when clipboard text changes. Sends the copied text to AI with a custom prompt.",
    inputs=[],
    outputs=[NodePort("out", "flow", "Out")],
    default_config={
        "prompt": "Process this clipboard text: {{clipboard}}",
        "output_var": "clipboard_result",
    },
))

# ──────────────────────────────────────────────────────────────────────────
# AUTOMATION
# ──────────────────────────────────────────────────────────────────────────
NodeRegistry.register(NodeSpec(
    node_type="macro_run",
    title="Run Macro",
    category="Automation",
    icon="▶",
    description="Executes a recorded click/keystroke macro from the macros library.",
    inputs=[NodePort("in", "flow", "In")],
    outputs=[NodePort("out", "flow", "Out")],
    default_config={"macro_name": "", "speed": 1.0},
))

NodeRegistry.register(NodeSpec(
    node_type="mouse_click",
    title="Mouse Click",
    category="Automation",
    icon="🖱",
    description="Moves mouse to (x, y) and clicks. Supports single/double click and left/right/middle buttons.",
    inputs=[NodePort("in", "flow", "In")],
    outputs=[NodePort("out", "flow", "Out")],
    default_config={"x": 500, "y": 500, "button": "left", "click_type": "single"},
))

NodeRegistry.register(NodeSpec(
    node_type="vision_click",
    title="Visual Find & Click",
    category="Automation",
    icon="🎯",
    description="Finds and clicks any visual button, text, or icon on screen using OCR + Vision.",
    inputs=[NodePort("in", "flow", "In")],
    outputs=[NodePort("out", "flow", "Out")],
    default_config={"target": "Submit", "mode": "auto", "wait_after": 1.0},
))

NodeRegistry.register(NodeSpec(
    node_type="type_text",
    title="Type Text",
    category="Automation",
    icon="⌨",
    description="Types or pastes text into the active window. Supports {{variable}} placeholders.",
    inputs=[NodePort("in", "flow", "In")],
    outputs=[NodePort("out", "flow", "Out")],
    default_config={"text": "Hello {{name}}", "mode": "paste"},
))

NodeRegistry.register(NodeSpec(
    node_type="screen_capture",
    title="Screen Capture",
    category="Automation",
    icon="📸",
    description="Captures a screen region (or full screen) and stores the image path in a variable.",
    inputs=[NodePort("in", "flow", "In")],
    outputs=[NodePort("out", "flow", "Out")],
    default_config={"region": None, "save_var": "captured_image"},
))

NodeRegistry.register(NodeSpec(
    node_type="ai_action_executor",
    title="AI Action Execute",
    category="Automation",
    icon="⚡",
    description="Executes an action command dict (click, type, scroll, key) produced by an AI node.",
    inputs=[NodePort("in", "flow", "In")],
    outputs=[NodePort("out", "flow", "Out")],
    default_config={"action_var": "received_action"},
))

NodeRegistry.register(NodeSpec(
    node_type="browser_reader",
    title="Browser DOM Reader",
    category="Automation",
    icon="🌐",
    description="Reads browser element text by CSS selector using automation bridge.",
    inputs=[NodePort("in", "flow", "In")],
    outputs=[NodePort("out", "flow", "Out")],
    default_config={"target_element": "h1, .response-text", "output_var": "browser_data"},
))

NodeRegistry.register(NodeSpec(
    node_type="browser_open_tab",
    title="Open Browser Tab",
    category="Automation",
    icon="🔗",
    description="Opens a new browser tab with the specified URL.",
    inputs=[NodePort("in", "flow", "In")],
    outputs=[NodePort("out", "flow", "Out")],
    default_config={"url": "https://google.com"},
))

NodeRegistry.register(NodeSpec(
    node_type="browser_close_tab",
    title="Close Browser Tab",
    category="Automation",
    icon="❌",
    description="Closes the currently active browser tab.",
    inputs=[NodePort("in", "flow", "In")],
    outputs=[NodePort("out", "flow", "Out")],
    default_config={},
))

NodeRegistry.register(NodeSpec(
    node_type="browser_switch_tab",
    title="Switch Browser Tab",
    category="Automation",
    icon="🔀",
    description="Switches active tab by matching URL or page title keyword.",
    inputs=[NodePort("in", "flow", "In")],
    outputs=[NodePort("out", "flow", "Out")],
    default_config={"match": "github"},
))

NodeRegistry.register(NodeSpec(
    node_type="browser_list_tabs",
    title="List Open Tabs",
    category="Automation",
    icon="📑",
    description="Queries all open browser tabs and stores tab array in output_var.",
    inputs=[NodePort("in", "flow", "In")],
    outputs=[NodePort("out", "flow", "Out")],
    default_config={"output_var": "open_tabs"},
))


# ──────────────────────────────────────────────────────────────────────────
# AI & INTELLIGENCE
# ──────────────────────────────────────────────────────────────────────────
NodeRegistry.register(NodeSpec(
    node_type="ai_vision",
    title="AI Vision Prompt",
    category="AI & Intelligence",
    icon="🔍",
    description="Captures screen region and sends to Gemini Vision. Stores AI response in output_var.",
    inputs=[NodePort("in", "flow", "In")],
    outputs=[NodePort("out", "flow", "Out")],
    default_config={
        "prompt": "Describe what is on screen. Has the AI finished responding?",
        "region": None,
        "output_var": "vision_result",
    },
))

NodeRegistry.register(NodeSpec(
    node_type="ai_text",
    title="AI Text Generation",
    category="AI & Intelligence",
    icon="🧠",
    description="Sends a prompt to Gemini LLM and stores response in output_var. Supports {{variable}} in prompt.",
    inputs=[NodePort("in", "flow", "In")],
    outputs=[NodePort("out", "flow", "Out")],
    default_config={
        "prompt": "Summarize this text: {{text_input}}",
        "output_var": "ai_response",
    },
))

NodeRegistry.register(NodeSpec(
    node_type="user_response_collector",
    title="User Response Collector",
    category="AI & Intelligence",
    icon="💬",
    description="Shows a dialog to collect user text input, then sends it to AI context.",
    inputs=[NodePort("in", "flow", "In")],
    outputs=[NodePort("out", "flow", "Out")],
    default_config={"prompt": "Please enter your response:", "output_var": "user_response"},
))

NodeRegistry.register(NodeSpec(
    node_type="ai_action_receiver",
    title="AI Action Task Receiver",
    category="AI & Intelligence",
    icon="📥",
    description="Parses structured action commands from AI response JSON and prepares for execution.",
    inputs=[NodePort("in", "flow", "In")],
    outputs=[NodePort("out", "flow", "Out")],
    default_config={"channel": "default", "output_var": "received_action"},
))

# ──────────────────────────────────────────────────────────────────────────
# NETWORK
# ──────────────────────────────────────────────────────────────────────────
NodeRegistry.register(NodeSpec(
    node_type="http_request",
    title="HTTP Request",
    category="Network",
    icon="🌍",
    description="Sends REST HTTP request (GET/POST/PUT/DELETE). Stores JSON response body in output_var.",
    inputs=[NodePort("in", "flow", "In")],
    outputs=[NodePort("out", "flow", "Out")],
    default_config={
        "url": "https://api.example.com/data",
        "method": "GET",
        "body": "",
        "headers": "",
        "output_var": "http_response",
    },
))

NodeRegistry.register(NodeSpec(
    node_type="notify_telegram",
    title="Telegram Notify",
    category="Network",
    icon="📨",
    description="Sends notification to your Telegram chat via bot. Supports {{variable}} placeholders.",
    inputs=[NodePort("in", "flow", "In")],
    outputs=[NodePort("out", "flow", "Out")],
    default_config={"message": "Task complete: {{output_var}}"},
))

# ──────────────────────────────────────────────────────────────────────────
# FILE SYSTEM
# ──────────────────────────────────────────────────────────────────────────
NodeRegistry.register(NodeSpec(
    node_type="file_read",
    title="Read File",
    category="File System",
    icon="📄",
    description="Reads text content from a local file into output_var.",
    inputs=[NodePort("in", "flow", "In")],
    outputs=[NodePort("out", "flow", "Out")],
    default_config={"file_path": "C:/data/input.txt", "output_var": "file_content"},
))

NodeRegistry.register(NodeSpec(
    node_type="file_write",
    title="Write File",
    category="File System",
    icon="💾",
    description="Writes text or a variable value to a file. Toggle append mode.",
    inputs=[NodePort("in", "flow", "In")],
    outputs=[NodePort("out", "flow", "Out")],
    default_config={"file_path": "C:/data/output.txt", "content": "{{ai_response}}", "append": False},
))

# ──────────────────────────────────────────────────────────────────────────
# LOGIC & CONTROL
# ──────────────────────────────────────────────────────────────────────────
NodeRegistry.register(NodeSpec(
    node_type="set_variable",
    title="Set Variable",
    category="Logic",
    icon="📌",
    description="Sets a workflow variable using a Python expression or literal value.",
    inputs=[NodePort("in", "flow", "In")],
    outputs=[NodePort("out", "flow", "Out")],
    default_config={"var_name": "my_var", "expression": "'Hello World'"},
))

NodeRegistry.register(NodeSpec(
    node_type="create_variable",
    title="Create Variable",
    category="Logic",
    icon="🗂",
    description="Defines a new workflow variable with a name, initial value, and type.",
    inputs=[NodePort("in", "flow", "In")],
    outputs=[NodePort("out", "flow", "Out")],
    default_config={"var_name": "counter", "var_value": "0", "var_type": "int"},
))

NodeRegistry.register(NodeSpec(
    node_type="condition_if",
    title="If Condition",
    category="Logic",
    icon="🔀",
    description="Branches execution on True/False based on a Python expression.",
    inputs=[NodePort("in", "flow", "In")],
    outputs=[NodePort("true", "flow", "True"), NodePort("false", "flow", "False")],
    default_config={"expression": "{{vision_result}} != ''"},
))

NodeRegistry.register(NodeSpec(
    node_type="smart_wait",
    title="Smart Wait",
    category="Logic",
    icon="⏳",
    description="Waits until AI/vision confirms condition (e.g. ChatGPT response complete). Configurable watcher type.",
    inputs=[NodePort("in", "flow", "In")],
    outputs=[NodePort("out", "flow", "Out")],
    default_config={
        "watcher": "chatgpt",
        "prompt": "Has the AI response finished generating?",
        "region": None,
        "timeout": 30,
    },
))

NodeRegistry.register(NodeSpec(
    node_type="wait_fixed",
    title="Fixed Wait",
    category="Logic",
    icon="⌛",
    description="Pauses execution for a fixed number of seconds.",
    inputs=[NodePort("in", "flow", "In")],
    outputs=[NodePort("out", "flow", "Out")],
    default_config={"seconds": 2.0},
))

NodeRegistry.register(NodeSpec(
    node_type="loop",
    title="Loop",
    category="Logic",
    icon="🔄",
    description="Repeats N times or iterates over an array variable.",
    inputs=[NodePort("in", "flow", "In")],
    outputs=[NodePort("loop", "flow", "Each"), NodePort("done", "flow", "Done")],
    default_config={"count": 5, "array_var": ""},
))

NodeRegistry.register(NodeSpec(
    node_type="form_load_waiter",
    title="Form Load Wait",
    category="Logic",
    icon="📝",
    description="Waits for a web form to submit and a new form to appear.",
    inputs=[NodePort("in", "flow", "In")],
    outputs=[NodePort("out", "flow", "Out")],
    default_config={"form_id": "main_form", "timeout": 15},
))

# ──────────────────────────────────────────────────────────────────────────
# DATA
# ──────────────────────────────────────────────────────────────────────────
NodeRegistry.register(NodeSpec(
    node_type="json_parse",
    title="JSON Parse",
    category="Data",
    icon="{ }",
    description="Parses a JSON string variable and extracts a field using a dot-path expression.",
    inputs=[NodePort("in", "flow", "In")],
    outputs=[NodePort("out", "flow", "Out")],
    default_config={"input_var": "http_response", "json_path": "data.result", "output_var": "parsed_value"},
))

NodeRegistry.register(NodeSpec(
    node_type="screen_region_picker",
    title="Screen Region Picker",
    category="Data",
    icon="🔲",
    description="Opens the region selection overlay and stores [x,y,w,h] into a variable for later use.",
    inputs=[NodePort("in", "flow", "In")],
    outputs=[NodePort("out", "flow", "Out")],
    default_config={"region": None, "output_var": "selected_region"},
))
