import asyncio
from datetime import datetime

class BatchRunner:
    def __init__(self):
        self.active_batches = {}

    async def run_batch(self, batch_id: str, items: list[dict], execution_fn, retry_limit: int = 2) -> dict:
        print(f"[Batch Runner] Starting Batch '{batch_id}' with {len(items)} items...")
        
        results = []
        status = {
            "batch_id": batch_id,
            "total": len(items),
            "completed": 0,
            "failed": 0,
            "status": "RUNNING",
            "start_time": datetime.now().isoformat()
        }
        self.active_batches[batch_id] = status

        for index, item in enumerate(items):
            item_success = False
            for attempt in range(1, retry_limit + 1):
                try:
                    res = await execution_fn(item)
                    if res.get("status") == "SUCCESS":
                        item_success = True
                        break
                except Exception as e:
                    print(f"[Batch Runner] Item {index + 1} attempt {attempt} error: {e}")
                
                await asyncio.sleep(1)

            if item_success:
                status["completed"] += 1
                results.append({"index": index, "item": item, "status": "SUCCESS"})
            else:
                status["failed"] += 1
                results.append({"index": index, "item": item, "status": "FAILED"})

        status["status"] = "COMPLETED"
        status["end_time"] = datetime.now().isoformat()
        status["results"] = results
        print(f"[Batch Runner] Batch '{batch_id}' Completed: {status['completed']} success, {status['failed']} failed.")
        return status

batch_runner = BatchRunner()
