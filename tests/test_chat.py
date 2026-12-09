from langchain_ollama import ChatOllama
from langchain_core.messages import HumanMessage, SystemMessage


llm = ChatOllama(
    model="qwen3.5:2b",
    base_url="http://localhost:11434",
    temperature=0.7,
)

messages = [
    SystemMessage(content="You are a helpful AI assistant."),
    HumanMessage(content="What is LangChain?"),
]

response = llm.invoke(messages)

print(response.content)