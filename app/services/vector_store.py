import chromadb

client = chromadb.PersistentClient(path="./memory_db")


collection = client.get_or_create_collection(name="autocomplete_memory")


def save_memory(text: str):

    collection.add(documents=[text], ids=[str(hash(text))])


def search_memory(
    text: str,
):

    result = collection.query(query_texts=[text], n_results=3)

    return result["documents"][0]
