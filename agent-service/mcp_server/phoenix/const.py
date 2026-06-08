CALL_LLM = "call_llm"
INVOCATION="invocation"

LLM_SPAN_KIND="llm"

FINAL_CALL_LLM_QUERY = f"span_kind == 'llm' and 'confidence' in output.value and 'outcome' in output.value"