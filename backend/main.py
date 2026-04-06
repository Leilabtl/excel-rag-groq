import os
import shutil
import pandas as pd
from typing import List
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv

from langchain_groq import ChatGroq
from langchain_community.vectorstores import FAISS
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.docstore.document import Document
from langchain.chains import RetrievalQA
from langchain.prompts import PromptTemplate

load_dotenv()

app = FastAPI(title="Excel RAG Backend")

# CORS setup
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global variables
vector_store = None
qa_chain = None
df_global = None  # ✅ NEW: store full dataframe

# Initialize Embeddings (Local)
embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")

class QueryRequest(BaseModel):
    query: str

@app.post("/upload")
async def upload_excel(file: UploadFile = File(...)):
    global vector_store, qa_chain, df_global
    
    if not file.filename.endswith(('.xlsx', '.xls')):
        raise HTTPException(status_code=400, detail="Invalid file format. Please upload an Excel file.")
    
    try:
        # Save uploaded file temporarily
        temp_file = f"temp_{file.filename}"
        with open(temp_file, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        # Load Excel using pandas
        df = pd.read_excel(temp_file)
        os.remove(temp_file)

        df_global = df  # ✅ SAVE FULL DATAFRAME
        
        print("Total rows processed:", len(df))  # optional debug
        
        # Convert each row into a document
        documents = []
        for index, row in df.iterrows():
            content = " | ".join([f"{col}: {val}" for col, val in row.items() if pd.notna(val)])
            documents.append(Document(page_content=content, metadata={"row": index}))
            
        # Split documents
        text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=100)
        split_docs = text_splitter.split_documents(documents)
        
        # Create Vector Store
        vector_store = FAISS.from_documents(split_docs, embeddings)
        
        # Initialize Groq LLM
        llm = ChatGroq(
            model="llama-3.3-70b-versatile",
            temperature=0,
            groq_api_key=os.getenv("GROQ_API_KEY")
        )
        
        # Prompt
        prompt_template = """Use the following pieces of context from the uploaded Excel file to answer the question at the end. 

Answer using ALL relevant rows from the context.
If multiple rows match, list them clearly.
Do not summarize to fewer entries than provided.
If you don't know the answer, just say that you don't know.

Context:
{context}

Question: {question}
Helpful Answer:"""
        
        QA_PROMPT = PromptTemplate(
            template=prompt_template, input_variables=["context", "question"]
        )
        
        # QA Chain with increased retrieval
        qa_chain = RetrievalQA.from_chain_type(
            llm=llm,
            chain_type="stuff",
            retriever=vector_store.as_retriever(search_kwargs={"k": 20}),  # ✅ FIXED
            chain_type_kwargs={"prompt": QA_PROMPT}
        )
        
        return {"message": f"Successfully processed {len(documents)} rows from {file.filename}."}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/query")
async def query_excel(request: QueryRequest):
    global qa_chain, df_global
    
    if qa_chain is None:
        raise HTTPException(status_code=400, detail="Please upload an Excel file first.")
    
    query_lower = request.query.lower()
    
    # ✅ HANDLE ROW COUNT PROPERLY (no RAG)
    if "how many rows" in query_lower or "number of rows" in query_lower:
        return {"answer": f"The file has {len(df_global)} rows."}
    
    try:
        response = qa_chain.invoke(request.query)
        return {"answer": response["result"]}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)