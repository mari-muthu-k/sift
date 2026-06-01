def get_llm_answer(data):
    return "".join(
            part["text"]
            for c in data
            if isinstance(c, dict)
            for part in c.get("content", {}).get("parts", [])
            if "text" in part
        )