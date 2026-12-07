"""Run fully offline with a local model through Ollama. No API key, no data leaves the machine.

Setup:
    1. Install Ollama: https://ollama.com
    2. ollama pull llama3.2
    3. pip install "docshape[openai]"   # Ollama speaks the OpenAI API
"""

from pathlib import Path

from docshape import extract

result = extract(
    Path(__file__).with_name("sample_invoice.pdf"),
    "invoice",
    llm="ollama:llama3.2",
    max_retries=3,  # small local models benefit from an extra retry
)
print(result.to_json())
