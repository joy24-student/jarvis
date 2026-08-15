import re
import random
import uuid
from datetime import datetime, timedelta

class VariableEngine:
    def evaluate_expression(self, text: str, variables: dict) -> str:
        if not text or not isinstance(text, str):
            return text

        result = text

        # 1. Built-in dynamic tokens
        now = datetime.now()
        result = result.replace("{today}", now.strftime("%Y-%m-%d"))
        result = result.replace("{timestamp}", now.isoformat())
        result = result.replace("{uuid}", str(uuid.uuid4())[:8])
        result = result.replace("{random}", str(random.randint(1000, 9999)))

        # 2. Expression evaluation: {today+7}, {random(100)}
        m_today = re.search(r'\{today\+(\d+)\}', result)
        if m_today:
            days = int(m_today.group(1))
            future_date = (now + timedelta(days=days)).strftime("%Y-%m-%d")
            result = re.sub(r'\{today\+\d+\}', future_date, result)

        m_rand = re.search(r'\{random\((\d+)\)\}', result)
        if m_rand:
            limit = int(m_rand.group(1))
            rand_val = str(random.randint(1, limit))
            result = re.sub(r'\{random\(\d+\)\}', rand_val, result)

        # 3. Custom Variable Substitution & Transforms ({topic.upper()}, {topic.lower()})
        for key, val in variables.items():
            str_val = str(val)
            result = result.replace(f"{{{key}}}", str_val)
            result = result.replace(f"{{{key}.upper()}}", str_val.upper())
            result = result.replace(f"{{{key}.lower()}}", str_val.lower())
            result = result.replace(f"{{{key}.capitalize()}}", str_val.capitalize())

        return result

variable_engine = VariableEngine()
