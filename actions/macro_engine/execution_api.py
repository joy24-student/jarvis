import json
from actions.macro_engine.macro_storage import macro_storage
from actions.macro_engine.variable_engine import variable_engine
from actions.macro_engine.execution_logger import execution_logger
from actions.macro_engine.ai_training_engine import ai_training_engine
from actions.macro_engine.workflow_synthesizer import synthesize_workflow_from_goal
from actions.macro_engine.checkpoint_gate import checkpoint_gate

def handle_macro_api_request(path: str, method: str, data: dict) -> tuple[int, dict]:
    if path == "/api/macro/list" and method == "GET":
        macros = macro_storage.load_all()
        return 200, {"status": "ok", "macros": macros.get("macros", {})}

    elif path == "/api/macro/save" and method == "POST":
        macro_name = data.get("name", "Untitled Macro")
        saved = macro_storage.save_macro(macro_name, data)
        return 200, {"status": "ok", "macro": saved}

    elif path == "/api/macro/evaluate" and method == "POST":
        text = data.get("text", "")
        vars_map = data.get("variables", {})
        evaluated = variable_engine.evaluate_expression(text, vars_map)
        return 200, {"status": "ok", "result": evaluated}

    elif path == "/api/macro/train_kb" and method == "POST":
        steps = data.get("steps", [])
        kb_result = ai_training_engine.train_from_macro_session({"steps": steps})
        return 200, {"status": "ok", "trained_domains": list(kb_result.get("trained_domains", {}).keys())}

    elif path == "/api/macro/synthesize" and method == "POST":
        goal = data.get("goal", "")
        macro_obj = synthesize_workflow_from_goal(goal)
        return 200, {"status": "ok", "macro": macro_obj}

    elif path == "/api/macro/checkpoint/approve" and method == "POST":
        chk_id = data.get("checkpoint_id", "")
        mod = data.get("modification", "")
        ok = checkpoint_gate.approve_checkpoint(chk_id, modification=mod)
        return 200, {"status": "ok", "approved": ok}

    elif path == "/api/vision/crop_analyze" and method == "POST":
        image_b64 = data.get("image_b64", "")
        rect = data.get("rect", {})
        prompt = data.get("prompt", "Analyze this cropped screen region in detail and list all detected text and visual elements.")

        try:
            import base64
            import io
            from PIL import Image

            if "," in image_b64:
                image_b64 = image_b64.split(",", 1)[1]

            img_bytes = base64.b64decode(image_b64)
            img = Image.open(io.BytesIO(img_bytes))

            l = int(rect.get("left", 0))
            t = int(rect.get("top", 0))
            w = int(rect.get("width", img.width))
            h = int(rect.get("height", img.height))

            if w > 0 and h > 0:
                box = (max(0, l), max(0, t), min(img.width, l + w), min(img.height, t + h))
                img = img.crop(box)

            buf = io.BytesIO()
            img.save(buf, format="PNG")
            cropped_b64 = base64.b64encode(buf.getvalue()).decode("utf-8")

            from or_client import client
            analysis = client.vision(prompt, cropped_b64)
            return 200, {"status": "ok", "analysis": analysis}
        except Exception as e:
            return 500, {"status": "error", "message": str(e)}

    elif path == "/api/browser/summarize" and method == "POST":
        title = data.get("title", "")
        url = data.get("url", "")
        text = data.get("text", "")

        try:
            from or_client import client
            sys_prompt = "You are an executive webpage summarizer. Produce a clear, concise bulleted summary of the provided text."
            user_prompt = f"Page Title: {title}\nURL: {url}\n\nWebpage Text Snippet:\n{text[:6000]}"
            summary = client.chat(user_prompt, system=sys_prompt)
            return 200, {"status": "ok", "summary": summary}
        except Exception as e:
            return 500, {"status": "error", "message": str(e)}

    elif path == "/api/ai/generate_content" and method == "POST":
        user_prompt = data.get("prompt", "")
        context = data.get("context", "")

        try:
            from or_client import client
            sys_prompt = "You are an AI content creator assistant. Generate high quality content according to user prompt."
            full_prompt = f"User Request: {user_prompt}\n\nPage Context:\n{context[:4000]}"
            content = client.chat(full_prompt, system=sys_prompt)
            return 200, {"status": "ok", "content": content}
        except Exception as e:
            return 500, {"status": "error", "message": str(e)}

    elif path in ("/api/extension/install_all", "/api/extension/install") and method in ("GET", "POST"):
        try:
            from actions.integrations.extension_installer import install_all_extensions
            report = install_all_extensions()
            return 200, report
        except Exception as e:
            return 500, {"status": "error", "message": str(e)}

    return 404, {"status": "error", "message": "Endpoint not found"}
