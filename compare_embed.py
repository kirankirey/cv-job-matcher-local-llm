import numpy as np
from matcher import client

models = [
    "text-embedding-nomic-embed-text-v1.5@q2_k",
    "text-embedding-nomic-embed-text-v1.5@q4_k_m",
    "text-embedding-qwen3-embedding-0.6b",
    "text-embedding-embeddinggemma-300m-qat",
]

def emb(model, text):
    r = client.embeddings.create(model=model, input=text)
    return np.array(r.data[0].embedding)

def cos(a, b):
    return float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b)))

for m in models:
    try:
        a = emb(m, "I love cooking pasta at home")
        b = emb(m, "Pasta is my favorite dish to cook")
        c = emb(m, "The stock market fell sharply today")
        similar, different = cos(a, b), cos(a, c)
        print(f"{m}\n  similar={similar:.3f} different={different:.3f} gap={similar - different:.3f}")
    except Exception as e:
        print(f"{m}\n  failed: {str(e)[:100]}")