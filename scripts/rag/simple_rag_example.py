"""
Simple RAG Example for LG Customer Service Data

This is a minimal RAG implementation that demonstrates:
1. Loading consultation summaries from DynamoDB
2. Generating embeddings
3. Performing semantic search
4. Generating answers with LLM

Requirements:
    pip install chromadb sentence-transformers openai boto3

For AWS Bedrock version, see simple_rag_bedrock.py
"""

import os
import sys
import json
from typing import List, Dict, Optional

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

try:
    from config import (
        DYNAMODB_TABLE_NAME, DYNAMODB_REGION,
        RDS_ENDPOINT, RDS_USER, RDS_PASSWORD, RDS_DATABASE
    )
except ImportError:
    print("ERROR: config.py not found")
    sys.exit(1)

# Optional: Set OpenAI API key for LLM
# os.environ["OPENAI_API_KEY"] = "your-key-here"

try:
    import chromadb
    from chromadb.config import Settings
    from sentence_transformers import SentenceTransformer
    import boto3
    from botocore.exceptions import ClientError
except ImportError:
    print("ERROR: Missing dependencies. Install with:")
    print("  pip install chromadb sentence-transformers boto3")
    sys.exit(1)


class SimpleRAG:
    """
    Simple RAG system for customer service data
    """
    
    def __init__(self, use_local_llm: bool = False):
        """
        Initialize RAG system
        
        Args:
            use_local_llm: If True, uses simple template responses (no LLM)
                          If False, requires OpenAI API key
        """
        self.use_local_llm = use_local_llm
        
        # Initialize embedding model (free, local)
        print("Loading embedding model...")
        self.embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
        
        # Initialize ChromaDB (local vector database)
        print("Initializing vector database...")
        self.chroma_client = chromadb.Client(Settings(
            chroma_db_impl="duckdb+parquet",
            persist_directory="./chroma_db"
        ))
        
        # Create or get collection
        self.collection = self.chroma_client.get_or_create_collection(
            name="lg_consultations",
            metadata={"description": "LG Customer Service Consultation Summaries"}
        )
        
        # Initialize DynamoDB
        self.dynamodb = boto3.resource('dynamodb', region_name=DYNAMODB_REGION)
        self.table = self.dynamodb.Table(DYNAMODB_TABLE_NAME)
        
        print("✓ RAG system initialized")
    
    def load_consultations_to_vector_db(self, limit: Optional[int] = None):
        """
        Load consultation summaries from DynamoDB and create embeddings
        
        Args:
            limit: Maximum number of consultations to load (None = all)
        """
        print(f"\nLoading consultations from DynamoDB...")
        
        # Check if already loaded
        if self.collection.count() > 0:
            print(f"  Vector DB already has {self.collection.count()} documents")
            response = input("  Reload? (y/n): ")
            if response.lower() != 'y':
                return
        
        # Scan DynamoDB table
        items = []
        scan_kwargs = {}
        if limit:
            scan_kwargs['Limit'] = limit
        
        try:
            done = False
            start_key = None
            while not done:
                if start_key:
                    scan_kwargs['ExclusiveStartKey'] = start_key
                
                response = self.table.scan(**scan_kwargs)
                items.extend(response.get('Items', []))
                
                start_key = response.get('LastEvaluatedKey', None)
                done = start_key is None
                
                print(f"  Loaded {len(items)} items...", end='\r')
        except ClientError as e:
            print(f"\n✗ Error scanning DynamoDB: {e}")
            return
        
        print(f"\n  Total items from DynamoDB: {len(items)}")
        
        # Process and embed
        print("Generating embeddings...")
        texts = []
        metadatas = []
        ids = []
        
        for item in items:
            interaction_id = item.get('interaction_id', 'unknown')
            consult_content = item.get('consultation_content', {})
            
            # Extract text to embed
            raw_text = consult_content.get('raw_text', '')
            if not raw_text:
                # Try to reconstruct from sections
                sections = []
                if consult_content.get('customer_issues'):
                    sections.append(f"Customer Issues: {consult_content['customer_issues']}")
                if consult_content.get('consultation_contents'):
                    sections.append(f"Consultation: {consult_content['consultation_contents']}")
                ai_summary = consult_content.get('ai_summary', {})
                if ai_summary.get('executive_summary'):
                    sections.append(f"Summary: {ai_summary['executive_summary']}")
                raw_text = ' '.join(sections)
            
            if not raw_text or len(raw_text) < 50:  # Skip very short texts
                continue
            
            texts.append(raw_text)
            metadatas.append({
                "interaction_id": interaction_id,
                "customer_id": item.get('customer_id', ''),
                "product_id": str(item.get('product_id', '')),
                "model_code": item.get('model_code', ''),
                "interaction_date": item.get('interaction_date', '')
            })
            ids.append(interaction_id)
        
        print(f"  Processing {len(texts)} consultations...")
        
        # Generate embeddings in batches
        batch_size = 100
        for i in range(0, len(texts), batch_size):
            batch_texts = texts[i:i+batch_size]
            batch_ids = ids[i:i+batch_size]
            batch_metadatas = metadatas[i:i+batch_size]
            
            # Generate embeddings
            embeddings = self.embedding_model.encode(
                batch_texts,
                show_progress_bar=False
            ).tolist()
            
            # Add to ChromaDB
            self.collection.add(
                embeddings=embeddings,
                documents=batch_texts,
                metadatas=batch_metadatas,
                ids=batch_ids
            )
            
            print(f"  Processed {min(i+batch_size, len(texts))}/{len(texts)}...", end='\r')
        
        print(f"\n✓ Loaded {len(texts)} consultations into vector database")
    
    def retrieve(self, query: str, top_k: int = 5) -> List[Dict]:
        """
        Retrieve relevant consultations based on query
        
        Args:
            query: User question
            top_k: Number of results to return
            
        Returns:
            List of relevant consultation documents with metadata
        """
        # Generate query embedding
        query_embedding = self.embedding_model.encode([query])[0].tolist()
        
        # Search in vector database
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k
        )
        
        # Format results
        retrieved_docs = []
        if results['documents'] and len(results['documents'][0]) > 0:
            for i in range(len(results['documents'][0])):
                retrieved_docs.append({
                    "text": results['documents'][0][i],
                    "metadata": results['metadatas'][0][i],
                    "distance": results['distances'][0][i] if 'distances' in results else None
                })
        
        return retrieved_docs
    
    def generate_answer(self, query: str, retrieved_docs: List[Dict]) -> str:
        """
        Generate answer using retrieved context
        
        Args:
            query: User question
            retrieved_docs: Retrieved consultation summaries
            
        Returns:
            Generated answer
        """
        if not retrieved_docs:
            return "I couldn't find relevant information to answer your question."
        
        # Build context from retrieved documents
        context_parts = []
        for i, doc in enumerate(retrieved_docs, 1):
            metadata = doc['metadata']
            text = doc['text'][:500]  # Limit text length
            context_parts.append(
                f"[Document {i}]\n"
                f"Interaction ID: {metadata.get('interaction_id', 'N/A')}\n"
                f"Product: {metadata.get('model_code', 'N/A')}\n"
                f"Date: {metadata.get('interaction_date', 'N/A')}\n"
                f"Content: {text}\n"
            )
        
        context = "\n\n".join(context_parts)
        
        if self.use_local_llm:
            # Simple template-based response (no LLM required)
            return self._template_response(query, context, retrieved_docs)
        else:
            # Use OpenAI (requires API key)
            return self._openai_response(query, context)
    
    def _template_response(self, query: str, context: str, docs: List[Dict]) -> str:
        """Simple template-based response"""
        num_docs = len(docs)
        return f"""Based on {num_docs} relevant consultation records, here's what I found:

{context[:1000]}...

[Note: This is a template response. For full LLM capabilities, set up OpenAI API key or use AWS Bedrock]"""
    
    def _openai_response(self, query: str, context: str) -> str:
        """Generate response using OpenAI"""
        try:
            import openai
        except ImportError:
            return "OpenAI library not installed. Install with: pip install openai"
        
        if not os.getenv("OPENAI_API_KEY"):
            return "OpenAI API key not set. Set OPENAI_API_KEY environment variable."
        
        prompt = f"""You are a helpful assistant analyzing LG customer service data.

User Question: {query}

Relevant Consultation Summaries:
{context}

Based on the above consultation summaries, provide a clear and helpful answer to the user's question.
Focus on patterns, common issues, and actionable insights."""

        try:
            response = openai.ChatCompletion.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "You are a helpful assistant analyzing customer service data."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=500,
                temperature=0.7
            )
            return response.choices[0].message.content
        except Exception as e:
            return f"Error calling OpenAI: {e}"
    
    def query(self, question: str, top_k: int = 5) -> Dict:
        """
        Complete RAG pipeline: retrieve + generate
        
        Args:
            question: User question
            top_k: Number of documents to retrieve
            
        Returns:
            Dictionary with answer and retrieved documents
        """
        print(f"\nQuery: {question}")
        print("Retrieving relevant consultations...")
        
        # Retrieve
        retrieved_docs = self.retrieve(question, top_k=top_k)
        print(f"  Found {len(retrieved_docs)} relevant consultations")
        
        # Generate
        print("Generating answer...")
        answer = self.generate_answer(question, retrieved_docs)
        
        return {
            "question": question,
            "answer": answer,
            "sources": retrieved_docs,
            "num_sources": len(retrieved_docs)
        }


def main():
    """Example usage"""
    print("=" * 80)
    print("Simple RAG System for LG Customer Service Data")
    print("=" * 80)
    
    # Initialize RAG system
    rag = SimpleRAG(use_local_llm=True)  # Set to False if you have OpenAI API key
    
    # Load consultations (first time only, or if you want to reload)
    if rag.collection.count() == 0:
        print("\nVector database is empty. Loading consultations...")
        rag.load_consultations_to_vector_db(limit=1000)  # Load first 1000 for testing
    else:
        print(f"\nVector database has {rag.collection.count()} consultations")
    
    # Example queries
    example_queries = [
        "What are common issues with refrigerators?",
        "How do customers report problems with French Door models?",
        "What solutions are provided for product defects?",
    ]
    
    print("\n" + "=" * 80)
    print("Example Queries")
    print("=" * 80)
    
    for query in example_queries:
        result = rag.query(query, top_k=3)
        print(f"\nQ: {result['question']}")
        print(f"A: {result['answer']}")
        print(f"\nSources: {result['num_sources']} consultations")
        print("-" * 80)
    
    # Interactive mode
    print("\n" + "=" * 80)
    print("Interactive Mode (type 'exit' to quit)")
    print("=" * 80)
    
    while True:
        question = input("\nYour question: ").strip()
        if question.lower() in ['exit', 'quit', 'q']:
            break
        
        if not question:
            continue
        
        result = rag.query(question, top_k=5)
        print(f"\nAnswer:\n{result['answer']}")
        print(f"\n[Based on {result['num_sources']} consultation summaries]")


if __name__ == "__main__":
    main()



