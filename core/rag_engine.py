import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer, CrossEncoder
from pathlib import Path
import logging
from typing import List, Dict
import pypdf
import docx
import re
from rank_bm25 import BM25Okapi
import numpy as np

logger = logging.getLogger(__name__)

class EnhancedRAGEngine:
    """Enhanced RAG with hybrid search and reranking"""
    
    def __init__(self, 
                 docs_path: Path,
                 db_path: Path,
                 embedding_model: str = "all-MiniLM-L6-v2",
                 rerank_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2",
                 chunk_size: int = 400,
                 chunk_overlap: int = 50):
        
        self.docs_path = docs_path
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        
        # Initialize embedding model
        logger.info(f"Loading embedding model: {embedding_model}")
        self.embedder = SentenceTransformer(embedding_model)
        
        # Initialize reranker
        logger.info(f"Loading reranking model: {rerank_model}")
        self.reranker = CrossEncoder(rerank_model)
        
        # ChromaDB
        self.client = chromadb.PersistentClient(
            path=str(db_path),
            settings=Settings(anonymized_telemetry=False))
        self.collection = self.client.get_or_create_collection(
            name="interview_docs",
            metadata={"hnsw:space": "cosine"}
        )
        
        # BM25 for keyword search
        self.bm25 = None
        self.documents = []
        self.doc_metadata = []
        
        # Index documents
        if self.collection.count() == 0:
            logger.info("Indexing documents...")
            self.index_documents()
        else:
            logger.info(f"Loaded {self.collection.count()} existing chunks")
            self._load_bm25()
    
    def index_documents(self):
        """Index all documents with better chunking"""
        all_chunks = []
        all_metadata = []
        all_ids = []
        
        for file_path in self.docs_path.rglob("*"):
            if file_path.is_file() and file_path.suffix.lower() in ['.pdf', '.docx', '.txt']:
                try:
                    text = self._extract_text(file_path)
                    if text:
                        chunks = self._smart_chunk(text)
                        
                        for i, chunk in enumerate(chunks):
                            all_chunks.append(chunk)
                            all_metadata.append({
                                "source": file_path.name,
                                "chunk_id": i,
                                "total_chunks": len(chunks)
                            })
                            all_ids.append(f"{file_path.stem}_{i}")
                        
                        logger.info(f"✅ {file_path.name}: {len(chunks)} chunks")
                
                except Exception as e:
                    logger.error(f"Failed to index {file_path.name}: {e}")
        
        if all_chunks:
            # Generate embeddings
            logger.info(f"Generating embeddings for {len(all_chunks)} chunks...")
            embeddings = self.embedder.encode(
                all_chunks, 
                show_progress_bar=True,
                batch_size=32
            )
            
            # Add to ChromaDB
            self.collection.add(
                documents=all_chunks,
                embeddings=embeddings.tolist(),
                metadatas=all_metadata,
                ids=all_ids
            )
            
            # Build BM25 index
            self.documents = all_chunks
            self.doc_metadata = all_metadata
            tokenized_docs = [doc.lower().split() for doc in all_chunks]
            self.bm25 = BM25Okapi(tokenized_docs)
            
            logger.info(f"✅ Indexed {len(all_chunks)} chunks")
        else:
            logger.warning("No documents found to index")
    
    def _load_bm25(self):
        """Load existing documents for BM25"""
        try:
            results = self.collection.get(include=['documents', 'metadatas'])
            self.documents = results['documents']
            self.doc_metadata = results['metadatas']
            tokenized_docs = [doc.lower().split() for doc in self.documents]
            self.bm25 = BM25Okapi(tokenized_docs)
            logger.info("✅ BM25 index loaded")
        except Exception as e:
            logger.error(f"Failed to load BM25: {e}")
    
    def _extract_text(self, file_path: Path) -> str:
        """Extract text from file"""
        ext = file_path.suffix.lower()
        
        try:
            if ext == ".pdf":
                return self._extract_pdf(file_path)
            elif ext == ".docx":
                return self._extract_docx(file_path)
            elif ext == ".txt":
                return file_path.read_text(encoding='utf-8', errors='ignore')
        except Exception as e:
            logger.error(f"Error extracting {file_path}: {e}")
            return ""
    
    def _extract_pdf(self, file_path: Path) -> str:
        """Extract text from PDF"""
        text = ""
        with open(file_path, 'rb') as f:
            pdf = pypdf.PdfReader(f)
            for page in pdf.pages:
                text += page.extract_text() + "\n"
        return text
    
    def _extract_docx(self, file_path: Path) -> str:
        """Extract text from DOCX"""
        doc = docx.Document(file_path)
        return "\n".join([para.text for para in doc.paragraphs])
    
    def _smart_chunk(self, text: str) -> List[str]:
        """Smart chunking with overlap"""
        # Clean text
        text = re.sub(r'\s+', ' ', text).strip()
        
        # Split by sentences
        sentences = re.split(r'(?<=[.!?])\s+', text)
        
        chunks = []
        current_chunk = []
        current_length = 0
        
        for sentence in sentences:
            words = sentence.split()
            sentence_length = len(words)
            
            if current_length + sentence_length > self.chunk_size and current_chunk:
                chunks.append(' '.join(current_chunk))
                # Keep overlap
                overlap_words = current_chunk[-self.chunk_overlap:] if len(current_chunk) > self.chunk_overlap else current_chunk
                current_chunk = overlap_words
                current_length = len(overlap_words)
            
            current_chunk.extend(words)
            current_length += sentence_length
        
        # Add final chunk
        if current_chunk:
            chunks.append(' '.join(current_chunk))
        
        return [c for c in chunks if len(c) > 50]  # Filter too-short chunks
    
    def retrieve(self, query: str, top_k: int = 5, rerank_top_k: int = 3) -> List[Dict]:
        """Hybrid retrieval with reranking"""
        
        # 1. Semantic search (vector)
        query_embedding = self.embedder.encode([query])[0]
        semantic_results = self.collection.query(
            query_embeddings=[query_embedding.tolist()],
            n_results=top_k
        )
        
        # 2. Keyword search (BM25)
        keyword_results = []
        if self.bm25:
            tokenized_query = query.lower().split()
            bm25_scores = self.bm25.get_scores(tokenized_query)
            top_indices = np.argsort(bm25_scores)[-top_k:][::-1]
            
            for idx in top_indices:
                if bm25_scores[idx] > 0:
                    keyword_results.append({
                        'text': self.documents[idx],
                        'metadata': self.doc_metadata[idx],
                        'score': float(bm25_scores[idx])
                    })
        
        # 3. Combine results
        combined = {}
        
        # Add semantic results
        if semantic_results['documents']:
            for i, doc in enumerate(semantic_results['documents'][0]):
                doc_id = semantic_results['ids'][0][i]
                combined[doc_id] = {
                    'text': doc,
                    'metadata': semantic_results['metadatas'][0][i],
                    'semantic_score': 1 - semantic_results['distances'][0][i]  # Convert distance to similarity
                }
        
        # Add keyword results
        for result in keyword_results:
            doc_id = f"{result['metadata']['source']}_{result['metadata']['chunk_id']}"
            if doc_id in combined:
                combined[doc_id]['keyword_score'] = result['score']
            else:
                combined[doc_id] = {
                    'text': result['text'],
                    'metadata': result['metadata'],
                    'keyword_score': result['score']
                }
        
        # 4. Rerank using cross-encoder
        candidates = list(combined.values())
        if not candidates:
            return []
        
        pairs = [[query, c['text']] for c in candidates]
        rerank_scores = self.reranker.predict(pairs)
        
        # Combine with original scores
        for i, candidate in enumerate(candidates):
            candidate['rerank_score'] = float(rerank_scores[i])
            candidate['final_score'] = (
                candidate.get('semantic_score', 0) * 0.3 +
                candidate.get('keyword_score', 0) * 0.2 +
                candidate['rerank_score'] * 0.5
            )
        
        # Sort by final score and return top K
        ranked = sorted(candidates, key=lambda x: x['final_score'], reverse=True)
        
        return ranked[:rerank_top_k]
    
    def get_context(self, query: str, top_k: int = 5, rerank_top_k: int = 3) -> str:
        """Get formatted context with confidence"""
        results = self.retrieve(query, top_k, rerank_top_k)
        
        if not results:
            return ""
        
        context = "📚 **Relevant Context from Documents:**\n\n"
        
        for i, result in enumerate(results, 1):
            confidence = result['final_score'] * 100
            source = result['metadata']['source']
            text = result['text']
            
            context += f"**[{i}] {source}** (Confidence: {confidence:.1f}%)\n{text}\n\n"
        
        return context