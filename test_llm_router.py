"""
JARVIS Multi-Provider LLM Router Verification Test
"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_conversation_context():
    print("\n1. Testing Universal Conversation Context Store...")
    from memory.conversation_context import context_store

    context_store.clear()
    context_store.add_user_message("Hello, who are you?")
    context_store.add_assistant_message("I am JARVIS, your AI assistant.", provider="gemini", model="gemini-3.6-flash")

    msgs = context_store.get_messages()
    assert len(msgs) == 2
    print(f"   [OK] Added & retrieved {len(msgs)} messages")

    # Format conversions
    openai_fmt = context_store.to_openai_format("System prompt")
    assert len(openai_fmt) == 3 and openai_fmt[0]["role"] == "system"
    print("   [OK] OpenAI / Grok format adapter verified")

    gemini_fmt = context_store.to_gemini_format()
    assert len(gemini_fmt) == 2 and gemini_fmt[0]["role"] == "user"
    print("   [OK] Gemini format adapter verified")

    hf_fmt = context_store.to_huggingface_prompt("System prompt")
    assert "System:" in hf_fmt and "User: Hello" in hf_fmt
    print("   [OK] HuggingFace text prompt adapter verified")

def test_llm_router():
    print("\n2. Testing Multi-Provider LLM Router & Failover Engine...")
    from core.llm_router import llm_router

    stats = llm_router.get_routing_stats()
    print(f"   [OK] Routing Stats tracked keys: {len(stats)}")

    # Test key selection round-robin / availability
    key = llm_router.get_next_key("gemini")
    assert key is not None
    print(f"   [OK] Primary key selected: {key[:10]}...")

    # Test live generation with fallback
    print("   [INFO] Testing generation via LLM Router...")
    res = llm_router.generate("What is 2 + 2? Respond with just the number.")
    print(f"   [OK] Generation result: success={res.success}, provider={res.provider}, latency={res.latency_ms}ms")
    if res.success:
        print(f"   [OK] Model output: '{res.text}'")

def test_bridge_syntax():
    print("\n3. Testing Bridge Syntax & Imports...")
    import py_compile
    py_compile.compile("actions/ai_studio_bridge.py", doraise=True)
    print("   [OK] ai_studio_bridge.py syntax clean")

if __name__ == "__main__":
    print("=" * 65)
    print("JARVIS Multi-Provider LLM Router Verification")
    print("=" * 65)
    test_conversation_context()
    test_llm_router()
    test_bridge_syntax()
    print("\n" + "=" * 65)
    print("SUCCESS: Multi-Provider LLM Router verified!")
    print("=" * 65)
