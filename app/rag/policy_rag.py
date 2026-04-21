"""
LangChain-based RAG system for policy document retrieval.
Uses PDF loading, ChromaDB vector store, and embeddings for policy compliance checking.
"""

import os
from typing import List, Dict, Tuple
from dotenv import load_dotenv
import shutil

# LLM (Groq)
from langchain_groq import ChatGroq

# RAG components
from langchain_community.document_loaders import PyPDFLoader, TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import Chroma

# Prompt
from langchain_core.prompts import PromptTemplate

load_dotenv()


class PolicyRAG:
    """
    Retrieval-Augmented Generation system for expense policies.
    Uses LangChain with ChromaDB vector database for policy retrieval.
    """

    def __init__(self, policy_file: str, use_pdf: bool = True):
        self.policy_file = policy_file
        self.use_pdf = use_pdf
        self.vector_store = None
        self.persist_directory = "./chroma_db"

        # IMPORTANT: Clear corrupted ChromaDB database
        if os.path.exists(self.persist_directory):
            print(f"🗑️  Removing old ChromaDB at {self.persist_directory}")
            try:
                shutil.rmtree(self.persist_directory)
                print("✅ Old database cleared")
            except Exception as e:
                print(f"⚠️  Warning: Could not remove old database: {e}")

        # ✅ Groq LLM (ONLY)
        self.llm = ChatGroq(
            model="llama-3.3-70b-versatile",
            temperature=0,
            groq_api_key=os.getenv("GROQ_API_KEY")
        )

        self._load_and_embed_policy()

    def _load_and_embed_policy(self):
        """Load, split, embed, and store policy"""

        print(f"📄 Loading policy from: {self.policy_file}")

        # Step 1: Load document
        if self.use_pdf and self.policy_file.endswith(".pdf"):
            loader = PyPDFLoader(self.policy_file)
        else:
            # Use UTF-8 encoding to handle Unicode characters (₹, etc.)
            loader = TextLoader(self.policy_file, encoding='utf-8')

        documents = loader.load()

        # Step 2: Split text
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=500,
            chunk_overlap=50
        )
        chunks = text_splitter.split_documents(documents)

        print(f"✂️  Split into {len(chunks)} chunks")

        # Step 3: Embeddings (HuggingFace - FREE)
        print("📦 Loading embedding model...")
        embeddings = HuggingFaceEmbeddings(
            model_name="sentence-transformers/all-MiniLM-L6-v2",
            model_kwargs={'device': 'cpu'}
        )

        # Step 4: ChromaDB vector store
        print("🔄 Creating vector database...")
        self.vector_store = Chroma.from_documents(
            documents=chunks,
            embedding=embeddings,
            persist_directory=self.persist_directory
        )

        print(f"✅ Loaded {len(chunks)} policy chunks into ChromaDB")

    def get_policy_relevant_chunks(self, query: str, top_k: int = 3) -> List[str]:
        """Retrieve relevant policy chunks"""

        if not self.vector_store:
            raise ValueError("Vector store not initialized")

        docs = self.vector_store.similarity_search(query, k=top_k)
        return [doc.page_content for doc in docs]

    def check_policy_violation(self, receipt_data: Dict) -> Tuple[str, str]:
        """Check if expense violates policy"""

        amount = receipt_data.get("amount", 0)
        category = receipt_data.get("category", "other")
        merchant = receipt_data.get("merchant", "Unknown")
        date = receipt_data.get("date", "")

        # Query for RAG (FIX #1: Use INR currency)
        query = f"Policy rules for {category} expenses with amount ₹{amount} INR"
        relevant_chunks = self.get_policy_relevant_chunks(query, top_k=4)
        policy_context = "\n\n".join(relevant_chunks)

        # Prompt (FIX #1 & #5: Enforce INR policy, correct limits, no assumptions)
        prompt_template = """
You are a company expense policy auditor for an Indian company using INR (₹) currency.

Expense to Review:
- Merchant: {merchant}
- Amount: ₹{amount}
- Category: {category}
- Date: {date}

Company Policy (INR-based):
{policy_context}

IMPORTANT POLICY LIMITS:
- Food/Meal limit: ₹4,150 per meal
- Transport limit: ₹8,300 per trip
- Accommodation limit: ₹16,600 per night
- Office Supplies limit: ₹8,300 per purchase (without manager approval)
- Monthly limit: ₹1,66,000 per employee

DECISION RULES:
1. Compare expense amount with category-specific limit from policy
2. DO NOT assume missing data or "no itemized receipt" unless explicitly stated
3. ONLY reject if there is a clear policy violation
4. If data is incomplete or unclear, recommend ALLOWED with note for manual review
5. Use ONLY the information provided - no assumptions

Decide:
- ALLOWED (if within policy limits or data incomplete)
- NOT_ALLOWED (if clearly exceeds policy limits)

Format:
Status: ALLOWED or NOT_ALLOWED
Reason: <clear explanation based on policy context>
"""

        prompt = PromptTemplate(
            template=prompt_template,
            input_variables=["merchant", "amount", "category", "date", "policy_context"]
        )

        formatted_prompt = prompt.format(
            merchant=merchant,
            amount=amount,
            category=category,
            date=date,
            policy_context=policy_context
        )

        # LLM call
        response = self.llm.invoke(formatted_prompt)
        content = response.content

        # Parse output
        status = "not_allowed"
        reason = "Could not determine"

        for line in content.split("\n"):
            if "Status:" in line:
                if "ALLOWED" in line.upper() and "NOT_ALLOWED" not in line.upper():
                    status = "allowed"
                else:
                    status = "not_allowed"
            if "Reason:" in line:
                reason = line.split("Reason:")[1].strip()

        return status, reason

    def save_vector_store(self, path: str = "chroma_db"):
        """Save ChromaDB index"""
        if self.vector_store:
            self.vector_store.persist()
            print(f"✓ Saved vector store to {path}")

    def load_vector_store(self, path: str = "chroma_db"):
        """Load ChromaDB index"""

        embeddings = HuggingFaceEmbeddings(
            model_name="all-MiniLM-L6-v2"
        )

        self.vector_store = Chroma(
            persist_directory=path,
            embedding_function=embeddings
        )
        print(f"✓ Loaded vector store from {path}")