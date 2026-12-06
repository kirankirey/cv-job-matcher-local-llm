from matcher import embed, cosine

a = embed("I love cooking pasta at home")
b = embed("Pasta is my favorite dish to cook")
c = embed("The stock market fell sharply today")

print("similar sentences:", round(cosine(a, b), 3))
print("different sentences:", round(cosine(a, c), 3))