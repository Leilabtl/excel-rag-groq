# Excel RAG

**Ask questions about an Excel file in plain language.**

You upload a spreadsheet, type a question, and the app finds the matching rows and writes an answer from them. This method is called retrieval-augmented generation (RAG): the AI model answers from your data, not from memory.

![Questions and answers about a file of car faults](docs/screenshot.png)

## How it works

1. Pandas reads the file. Each row becomes one short text.
2. A small model on your computer turns every row into numbers that represent its meaning (`all-MiniLM-L6-v2`).
3. FAISS stores them and finds up to 20 pieces of text closest to your question.
4. Llama 3.3 70B, running on Groq, writes the answer from those rows only.

Questions about the number of rows skip the AI and are counted directly, because language models count badly.

## Limits

- It is good at finding and explaining rows. It is **not** reliable for totals, averages or rankings, because the model sees only part of a large file.
- It reads the first sheet only.
- It holds one file at a time, in memory. A new upload replaces the old one.
- The rows found for a question are sent to Groq. Do not use confidential data.
- There is no login. It is meant to run on your own computer.

## Run it

You need Python 3.10 or later, Node.js 20 or later and a free [Groq API key](https://console.groq.com/).

Backend:

```bash
git clone https://github.com/Leilabtl/excel-rag-groq.git
cd excel-rag-groq/backend
pip install -r requirements.txt
echo "GROQ_API_KEY=your_key_here" > .env
python main.py
```

Frontend, in a second terminal:

```bash
cd excel-rag-groq/frontend
npm install
npm run dev
```

Open http://localhost:5173 and upload `sample-data/car-faults.xlsx`. Then try:

- What should I check if a 2018 Honda Civic AC is not blowing cold?
- How many rows are in the file?

## Built with

Python, FastAPI, LangChain, FAISS, Sentence Transformers, Groq, React, Vite
