from langchain_core.prompts import ChatPromptTemplate
from chatbot.providers.llm_factory import create_llm


class ChatService:

    def __init__(self):
        self.llm = create_llm()

        self.prompt = ChatPromptTemplate.from_messages([
            ("system", "You are a helpful teacher."),
            ("human", "{question}"),
        ])

        self.chain = self.prompt | self.llm

    def chat(self, question: str) -> str:
        response = self.chain.invoke({
            "question": question
        })

        return response.content

    async def stream_chat(self, question: str):

        async for chunk in self.chain.astream({
            "question": question
        }):
            if chunk.content:
                yield chunk.content