"""One live, bounded Bedrock classification check for local setup."""
from .agent import decide


if __name__ == "__main__":
    result = decide({"conversation": [{"id": "smoke-1", "role": "user",
                                        "content": "The weekly report seems to miss some records. Please help me understand why."}]})
    print(result.model_dump_json())
