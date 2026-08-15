# actions/supreme/workflow_orchestrator.py
import re
import time
import uuid
import os
import threading
import subprocess
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
SCREENSHOT_DIR = BASE_DIR / "downloads" / "screenshots"

from actions.supreme.workflow_database import workflow_db
from actions.telegram_bot import telegram_bot
from actions.open_app import open_app
from actions.computer_control import _scroll, stop_scrolling
from actions.supreme.powershell_engine import powershell_engine
from actions.supreme.system_manager import system_manager

class WorkflowOrchestrator:
    def __init__(self):
        SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
        self._timer_thread = threading.Thread(target=self._background_timer_watchdog, daemon=True)
        self._timer_thread.start()

    def parse_workflow(self, text: str) -> list[dict]:
        """
        Decomposes complex 20+ step natural language commands into a structured executable pipeline.
        """
        # Split clauses by delimiters (commas, 'then', 'and then', 'after that', 'again', 'after X minute')
        split_pat = r",|\bthen\b|\band then\b|\bafter that\b|\bagain\b"
        raw_clauses = [c.strip() for c in re.split(split_pat, text, flags=re.IGNORECASE) if c.strip()]
        
        # Secondary clause refining
        final_clauses = []
        for clause in raw_clauses:
            if re.search(r"\band\b", clause, re.IGNORECASE):
                sub_parts = re.split(r"\band\s+(?=(?:open|scroll|take|send|close|set|play|go|reduce|start|auto|wait)\b)", clause, flags=re.IGNORECASE)
                final_clauses.extend([s.strip() for s in sub_parts if s.strip()])
            else:
                final_clauses.append(clause)

        steps = []
        for cl in final_clauses:
            cl_lower = cl.lower()
            
            # 1. Timer / Delay / Wait clause
            delay_match = re.search(r"(?:wait|delay|pause|timer|after|set reminder for)\s*(\d+)\s*(m|min|minute|minutes|s|sec|second|seconds)?", cl_lower)
            if delay_match:
                val = int(delay_match.group(1))
                unit = delay_match.group(2) or "m"
                seconds = val * 60 if unit.startswith("m") else val
                steps.append({
                    "action": "delayed_timer",
                    "params": {"duration_seconds": seconds, "description": cl}
                })
                continue

            # 2. Screenshot clause
            if any(k in cl_lower for k in ("screenshot", "screen shot", "capture screen")):
                steps.append({
                    "action": "take_screenshot",
                    "params": {"description": cl}
                })
                continue

            # 3. Telegram photo dispatch clause
            if any(k in cl_lower for k in ("telegram", "send to telegram", "send it telegram")):
                steps.append({
                    "action": "send_telegram_photo",
                    "params": {"description": cl}
                })
                continue

            # 4. Scroll duration clause
            if "scroll" in cl_lower:
                dur_match = re.search(r"(\d+)\s*(?:s|sec|second|seconds|m|min)?", cl_lower)
                dur = int(dur_match.group(1)) if dur_match else 20
                direction = "up" if "up" in cl_lower else "down"
                steps.append({
                    "action": "scroll_duration",
                    "params": {"direction": direction, "duration_seconds": dur}
                })
                continue

            # 5. Volume control clause
            if "volume" in cl_lower:
                vol_match = re.search(r"(\d+)", cl_lower)
                vol = int(vol_match.group(1)) if vol_match else 50
                steps.append({
                    "action": "set_volume",
                    "params": {"level": vol}
                })
                continue

            # 6. Close browser / app clause
            if any(k in cl_lower for k in ("close browser", "close chrome", "close edge", "close app")):
                steps.append({
                    "action": "close_browser",
                    "params": {"target": cl}
                })
                continue

            # 7. Play music / YouTube clause
            if any(k in cl_lower for k in ("youtube", "play music", "play a music", "song")):
                steps.append({
                    "action": "play_youtube_music",
                    "params": {"target": cl}
                })
                continue

            # 8. Visual Action step clause (click icon, click text, drag and drop)
            if any(k in cl_lower for k in ("click icon", "click button", "visual click", "drag and drop", "drag")):
                clean_target = cl
                for prefix in ("click icon", "click button", "visual click", "click on", "click"):
                    if clean_target.lower().startswith(prefix):
                        clean_target = clean_target[len(prefix):].strip()
                steps.append({
                    "action": "visual_action",
                    "params": {"description": cl, "clause": clean_target if clean_target else cl}
                })
                continue

            # 9. Web Form Automator & Macro step clause
            if any(k in cl_lower for k in ("fill form", "submit form", "form automator", "run macro", "web workflow")):
                steps.append({
                    "action": "web_workflow_form_step",
                    "params": {"description": cl, "clause": cl}
                })
                continue

            # 10. AI follow-up call / user prompt request clause
            if any(k in cl_lower for k in ("ai call", "ai calling", "next task", "request to uer")):
                steps.append({
                    "action": "ai_followup_call",
                    "params": {"description": cl}
                })
                continue

            # 11. Generic open app / navigate URL clause
            steps.append({
                "action": "open_app_or_url",
                "params": {"target": cl}
            })

        # Append auto AI call follow-up step if missing from long workflows
        if len(steps) >= 3 and not any(s["action"] == "ai_followup_call" for s in steps):
            steps.append({
                "action": "ai_followup_call",
                "params": {"description": "Automated workflow complete follow-up"}
            })

        return steps

    def execute_workflow_pipeline(self, raw_command: str, start_step_index: int = 0, pipeline_id: str | None = None) -> str:
        """
        Executes a decomposed multi-step workflow pipeline from start_step_index.
        """
        if not pipeline_id:
            pipeline_id = f"pipe_{str(uuid.uuid4())[:8]}"
            steps = self.parse_workflow(raw_command)
            workflow_db.save_pipeline(pipeline_id, raw_command, steps)
        else:
            steps = self.parse_workflow(raw_command)

        print(f"[WorkflowOrchestrator] 🚀 Running Pipeline {pipeline_id} (Starting from Step {start_step_index+1}/{len(steps)})")
        
        output_logs = []
        last_screenshot_path = ""

        for idx in range(start_step_index, len(steps)):
            step = steps[idx]
            action = step["action"]
            params = step.get("params", {})
            
            print(f"[WorkflowOrchestrator] Executing Step {idx+1}/{len(steps)}: {action} ({params})")

            if action == "delayed_timer":
                seconds = params.get("duration_seconds", 1800)
                execute_at = time.time() + seconds
                step["execute_at"] = execute_at
                workflow_db.update_step_status(pipeline_id, idx, "WAITING_TIMER", f"Delayed for {seconds}s (resuming at {time.ctime(execute_at)})")
                
                # Schedule background wake-up
                threading.Timer(seconds, self._resume_pipeline, args=(pipeline_id, idx+1)).start()
                
                msg = f"⏱️ Step {idx+1}: Workflow paused for {seconds//60} mins. Will automatically resume at {time.strftime('%H:%M:%S', time.localtime(execute_at))}!"
                output_logs.append(msg)
                telegram_bot.send_message(f"⌛ *JARVIS Workflow Delayed Task*\n\n{msg}")
                break # Pause synchronous thread execution for delayed wake-up

            elif action == "open_app_or_url":
                target = params.get("target", "")
                if "gmail" in target.lower():
                    import webbrowser
                    webbrowser.open("https://mail.google.com")
                    res = "Opened Gmail in Browser"
                elif "facebook" in target.lower() or "fscebook" in target.lower():
                    import webbrowser
                    webbrowser.open("https://facebook.com")
                    res = "Opened Facebook in Browser"
                elif "browser" in target.lower():
                    res = open_app(parameters={"app_name": "chrome"})
                else:
                    res = open_app(parameters={"app_name": target})
                
                time.sleep(2.5) # Allow window to render
                output_logs.append(f"Step {idx+1}: [{target}] -> {res}")
                workflow_db.update_step_status(pipeline_id, idx, "COMPLETED", res)

            elif action == "scroll_duration":
                sec = params.get("duration_seconds", 20)
                direction = params.get("direction", "down")
                res = _scroll(direction=direction, seconds=sec)
                output_logs.append(f"Step {idx+1}: [Scroll {direction} {sec}s] -> {res}")
                workflow_db.update_step_status(pipeline_id, idx, "COMPLETED", res)

            elif action == "take_screenshot":
                filename = f"screenshot_{int(time.time())}.png"
                filepath = str(SCREENSHOT_DIR / filename)
                try:
                    import pyautogui
                    img = pyautogui.screenshot()
                    img.save(filepath)
                    last_screenshot_path = filepath
                    res = f"Saved local screenshot: {filename}"
                except Exception as e:
                    res = f"Screenshot error: {e}"
                output_logs.append(f"Step {idx+1}: [Take Screenshot] -> {res}")
                workflow_db.update_step_status(pipeline_id, idx, "COMPLETED", res)

            elif action == "send_telegram_photo":
                if last_screenshot_path and os.path.exists(last_screenshot_path):
                    try:
                        with open(last_screenshot_path, "rb") as photo_file:
                            telegram_bot.send_photo(photo_file.read(), caption="📸 *JARVIS Automated Workflow Screenshot*")
                        res = "Dispatched screenshot to Telegram!"
                    except Exception as e:
                        res = f"Telegram photo send error: {e}"
                else:
                    # Fallback capture
                    filename = f"screenshot_{int(time.time())}.png"
                    filepath = str(SCREENSHOT_DIR / filename)
                    try:
                        import pyautogui
                        img = pyautogui.screenshot()
                        img.save(filepath)
                        with open(filepath, "rb") as photo_file:
                            telegram_bot.send_photo(photo_file.read(), caption="📸 *JARVIS Automated Workflow Screenshot*")
                        res = "Captured & sent photo to Telegram!"
                    except Exception as e:
                        res = f"Telegram capture error: {e}"
                output_logs.append(f"Step {idx+1}: [Send Telegram Photo] -> {res}")
                workflow_db.update_step_status(pipeline_id, idx, "COMPLETED", res)

            elif action == "close_browser":
                target = params.get("target", "chrome")
                proc_name = "msedge.exe" if "edge" in target.lower() else "chrome.exe"
                ok, res = system_manager.kill_process(proc_name)
                output_logs.append(f"Step {idx+1}: [Close Browser] -> {res}")
                workflow_db.update_step_status(pipeline_id, idx, "COMPLETED", res)

            elif action == "play_youtube_music":
                import webbrowser
                webbrowser.open("https://www.youtube.com/results?search_query=relaxing+lofi+music")
                time.sleep(3)
                output_logs.append(f"Step {idx+1}: [Play YouTube Music] -> Opened YouTube Music Stream")
                workflow_db.update_step_status(pipeline_id, idx, "COMPLETED", "Opened YouTube Music Stream")

            elif action == "set_volume":
                level = params.get("level", 50)
                ok, res = powershell_engine.set_volume(level)
                output_logs.append(f"Step {idx+1}: [Set Volume {level}%] -> {res}")
                workflow_db.update_step_status(pipeline_id, idx, "COMPLETED", res)

            elif action == "visual_action":
                clause = params.get("clause", "")
                from actions.vision.manager import vision_manager
                act_res = vision_manager.click_element(clause, profile="fast")
                msg = f"Clicked '{clause}' (Duration: {act_res.duration_ms}ms, Verified: {act_res.verification})" if act_res.success else f"Visual action error: {act_res.error}"
                output_logs.append(f"Step {idx+1}: [Visual Action] -> {msg}")
                workflow_db.update_step_status(pipeline_id, idx, "COMPLETED" if act_res.success else "FAILED", msg)

            elif action == "ai_followup_call":
                summary_text = f"Executed {idx+1}/{len(steps)} workflow steps successfully!"
                telegram_bot.send_workflow_completion_buttons(summary_text)
                
                # TTS Speech Audio Call notification
                def _voice_prompt():
                    try:
                        cmd = 'PowerShell -Command "Add-Type –AssemblyName System.Speech; (New-Object System.Speech.Synthesis.SpeechSynthesizer).Speak(\'Sir, all workflow tasks have been executed cleanly! Ready for your next command!\')"'
                        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, shell=True)
                    except Exception:
                        pass
                threading.Thread(target=_voice_prompt, daemon=True).start()

                output_logs.append(f"Step {idx+1}: [AI Follow-up Call] -> Contacted user with interactive buttons & TTS Voice")
                workflow_db.update_step_status(pipeline_id, idx, "COMPLETED", "Contacted user for next task")

        return "\n".join(output_logs)

    def _resume_pipeline(self, pipeline_id: str, next_step_index: int):
        """Resumes a paused workflow pipeline after a delayed timer expires."""
        print(f"[WorkflowOrchestrator] 🔔 Resuming Pipeline {pipeline_id} at Step {next_step_index}")
        # Fetch raw command from database and execute remaining steps
        try:
            with workflow_db._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT raw_command FROM pipelines WHERE pipeline_id=?", (pipeline_id,))
                row = cursor.fetchone()
                if row:
                    raw_command = row[0]
                    self.execute_workflow_pipeline(raw_command, start_step_index=next_step_index, pipeline_id=pipeline_id)
        except Exception as e:
            print(f"[WorkflowOrchestrator] Error resuming pipeline {pipeline_id}: {e}")

    def _background_timer_watchdog(self):
        """Watchdog checking SQLite database for expired pending timer steps."""
        while True:
            try:
                pending = workflow_db.get_pending_timer_steps()
                for item in pending:
                    pid = item["pipeline_id"]
                    step_idx = item["step_index"]
                    print(f"[WorkflowOrchestrator] ⏰ Expiration trigger for pipeline {pid} step {step_idx}")
                    workflow_db.update_step_status(pid, step_idx, "COMPLETED", "Timer expired cleanly")
                    self._resume_pipeline(pid, step_idx + 1)
            except Exception:
                pass
            time.sleep(10)

workflow_orchestrator = WorkflowOrchestrator()
