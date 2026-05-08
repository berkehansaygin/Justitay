from services.nlp_service import NLPService

nlp = NLPService()

text = "telefon hırsızlığı suçu"
embedding = nlp.embed_text(text)

print(type(embedding))
print(len(embedding))
print(embedding[:5])