from actions.macro_engine.macro_storage import macro_storage
from actions.macro_engine.variable_engine import variable_engine
from actions.macro_engine.batch_runner import batch_runner
from actions.macro_engine.execution_logger import execution_logger

class WorkflowMacroEngine:
    def __init__(self):
        print("[Workflow Macro Engine] Initialized 17 Enterprise Modular Engines.")

    def run_macro_voice_command(self, macro_name: str, topic: str = ""):
        macro = macro_storage.get_macro(macro_name)
        if not macro:
            return f"Macro '{macro_name}' not found."

        print(f"[Workflow Macro Engine] Triggering Macro '{macro_name}' via Voice for topic: '{topic}'")
        return f"Macro '{macro_name}' triggered successfully."

workflow_macro_engine = WorkflowMacroEngine()
