from matcher import client, EMBED_MODEL

print("Models LM Studio sees:")
for m in client.models.list().data:
    print(" -", m.id)

print("Asking for:", EMBED_MODEL)
r = client.embeddings.create(model=EMBED_MODEL, input="hello world")
print("Answered by:", r.model)
print("Vector length:", len(r.data[0].embedding))