import asyncio
from datetime import datetime
from actions.telegram_bot import telegram_bot

class CheckpointGate:
    def __init__(self):
        self.pending_checkpoints = {}

    def create_checkpoint(self, checkpoint_id: str, stage_name: str, reason_description: str, context_data: dict = None) -> dict:
        checkpoint = {
            "checkpoint_id": checkpoint_id,
            "stage_name": stage_name,
            "reason_description": reason_description,
            "status": "WAITING_FOR_REVIEW",
            "timestamp": datetime.now().isoformat(),
            "context_data": context_data or {}
        }
        self.pending_checkpoints[checkpoint_id] = checkpoint
        print(f"[Checkpoint Gate] Checkpoint Created: '{stage_name}' (ID: {checkpoint_id})")

        # Notify Telegram Bot with interactive buttons
        if telegram_bot.token and telegram_bot.chat_id:
            msg = (
                f"🛑 *HUMAN REVIEW CHECKPOINT*\n\n"
                f"*Stage:* {stage_name}\n"
                f"*Reason:* {reason_description}\n\n"
                f"Please select action or reply to modify next flow:"
            )
            buttons = {
                "inline_keyboard": [
                    [
                        {"text": "✅ Proceed", "callback_data": f"chk_proceed_{checkpoint_id}"},
                        {"text": "✏️ Modify Prompt", "callback_data": f"chk_modify_{checkpoint_id}"}
                    ],
                    [
                        {"text": "🔀 Branch Flow", "callback_data": f"chk_branch_{checkpoint_id}"},
                        {"text": "🛑 Pause", "callback_data": f"chk_pause_{checkpoint_id}"}
                    ]
                ]
            }
            telegram_bot.send_message(msg, reply_markup=buttons)

        return checkpoint

    def approve_checkpoint(self, checkpoint_id: str, modification: str = "") -> bool:
        if checkpoint_id in self.pending_checkpoints:
            self.pending_checkpoints[checkpoint_id]["status"] = "APPROVED"
            self.pending_checkpoints[checkpoint_id]["modification"] = modification
            print(f"[Checkpoint Gate] Checkpoint '{checkpoint_id}' APPROVED.")
            return True
        return False

    async def wait_for_approval(self, checkpoint_id: str, timeout_seconds: int = 300) -> tuple[bool, str]:
        start_time = datetime.now()
        while (datetime.now() - start_time).total_seconds() < timeout_seconds:
            chk = self.pending_checkpoints.get(checkpoint_id)
            if chk and chk.get("status") == "APPROVED":
                mod = chk.get("modification", "")
                return True, mod
            await asyncio.sleep(1)

        print(f"[Checkpoint Gate] ⚠️ Checkpoint '{checkpoint_id}' timed out after {timeout_seconds}s. Auto-resuming.")
        return True, ""

checkpoint_gate = CheckpointGate()
