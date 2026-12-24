from functools import lru_cache

from openai import OpenAI

import config


@lru_cache(maxsize=1)
def get_client():
    if not config.OPENAI_API_KEY or config.OPENAI_API_KEY == "paste_your_key_here":
        raise ValueError("OPENAI_API_KEY is missing. Add it to your .env file.")
    return OpenAI(api_key=config.OPENAI_API_KEY)


def embed(texts):
    response = get_client().embeddings.create(model=config.EMBEDDING_MODEL, input=texts)
    return [item.embedding for item in response.data]
