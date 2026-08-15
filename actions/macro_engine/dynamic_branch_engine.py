class DynamicBranchEngine:
    def adapt_workflow_steps(self, macro_steps: list[dict], current_index: int, user_instruction: str) -> list[dict]:
        """
        Dynamically adapts remaining macro steps based on intermediate feedback or user instructions.
        """
        print(f"[Dynamic Branch Engine] 🔀 Adapting workflow at step {current_index + 1} with instruction: '{user_instruction}'")
        
        # Insert a new child step dynamically at current index
        new_step = {
            "type": "input",
            "text": f"Instruction update: {user_instruction}",
            "reason_description": f"Dynamically injected step for instruction: {user_instruction}",
            "timestamp": ""
        }
        
        macro_steps.insert(current_index + 1, new_step)
        return macro_steps

dynamic_branch_engine = DynamicBranchEngine()
